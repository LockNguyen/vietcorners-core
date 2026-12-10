#!/usr/bin/env bash
# Asks Oracle once for the core's free Ampere VM, in every availability domain, at 2 OCPU / 12 GB and then 1 OCPU / 6 GB.
#
# What it does:   Stops if a VM named vietcorners-core already exists. Otherwise it tries each size in each
#                 availability domain until one launch succeeds or all of them report "out of capacity".
# Concept:        Free Ampere capacity is handed out when someone else releases a VM. Nobody can reserve it, so the
#                 only way in is to ask again and again. .github/workflows/claim-vm.yml runs this every 5 minutes.
# Why this design: Ported from VietCorner's retry-launch.sh, which got its VM this way (2026-11). The OCI CLI reads
#                 its login from OCI_CLI_* environment variables, so no key file sits on disk. The existence check
#                 comes first, so a VM is never created twice.
# Inputs:         OCI_CLI_USER, OCI_CLI_TENANCY, OCI_CLI_FINGERPRINT, OCI_CLI_KEY_CONTENT, OCI_CLI_REGION (the API key),
#                 OCI_SUBNET_ID (the public subnet), OCI_SSH_PUBLIC_KEY (the .pub file's text).
# Outputs:        Exit 0 and "result=created" / "result=exists" in $GITHUB_OUTPUT when the VM exists. Exit 0 and no
#                 result when every try was out of capacity. Exit 1 on any other error, with Oracle's message.
# Common pitfalls:
#   - Treating every error as "no capacity". A wrong key or subnet would then retry forever without anyone noticing;
#     only capacity and rate-limit errors are retried.
#   - Removing the existence check. A 1 OCPU / 6 GB VM still fits the free tier, so Oracle would not refuse a second.
set -euo pipefail

: "${OCI_CLI_TENANCY:?}" "${OCI_SUBNET_ID:?}" "${OCI_SSH_PUBLIC_KEY:?}"

NAME=vietcorners-core
SHAPE=VM.Standard.A1.Flex
COMPARTMENT=$OCI_CLI_TENANCY # the root compartment's id is the tenancy's id
RESULT_FILE=${GITHUB_OUTPUT:-/dev/null}

existing=$(oci compute instance list --compartment-id "$COMPARTMENT" --display-name "$NAME" \
  --query "data[?\"lifecycle-state\"!='TERMINATED'].id" --raw-output)
if [[ "$existing" == *ocid1.instance* ]]; then
  echo "$NAME already exists. Nothing to do."
  echo "result=exists" >> "$RESULT_FILE"
  exit 0
fi

image_id=$(oci compute image list --compartment-id "$COMPARTMENT" --operating-system "Canonical Ubuntu" \
  --operating-system-version "24.04" --shape "$SHAPE" --sort-by TIMECREATED --sort-order DESC --limit 1 \
  --query 'data[0].id' --raw-output)
mapfile -t domains < <(oci iam availability-domain list --compartment-id "$COMPARTMENT" --query 'data[].name' \
  --raw-output | jq -r '.[]')
# An empty answer here would otherwise look like "no capacity anywhere" and hide the real problem.
: "${image_id:?No Ubuntu 24.04 image for $SHAPE found}"
(( ${#domains[@]} > 0 )) || { echo "No availability domains returned"; exit 1; }

key_file=$(mktemp)
error_file=$(mktemp)
printf '%s\n' "$OCI_SSH_PUBLIC_KEY" > "$key_file"

# VietCorner's VM uses 2 / 12 of the account's free 4 OCPU / 24 GB, so 2 / 12 is the most this one can have.
for size in "2 12" "1 6"; do
  read -r ocpus memory <<< "$size"
  for domain in "${domains[@]}"; do
    # --no-retry: "out of capacity" is an HTTP 500, which the CLI otherwise retries itself for up to ~10 minutes
    # per call. This script is the retry loop; one quick answer per zone is what it needs.
    if oci --no-retry compute instance launch --compartment-id "$COMPARTMENT" --availability-domain "$domain" \
      --display-name "$NAME" --shape "$SHAPE" --shape-config "{\"ocpus\": $ocpus, \"memoryInGBs\": $memory}" \
      --image-id "$image_id" --subnet-id "$OCI_SUBNET_ID" --assign-public-ip true \
      --ssh-authorized-keys-file "$key_file" > /dev/null 2> "$error_file"; then
      echo "Created $NAME: $ocpus OCPU / $memory GB in ${domain##*:}."
      echo "result=created" >> "$RESULT_FILE"
      exit 0
    fi
    # 500 "Out of host capacity" and 429 "TooManyRequests" mean "ask again later"; anything else is a real problem.
    if grep -qiE "out of (host )?capacity|TooManyRequests" "$error_file"; then
      echo "${domain##*:} at $ocpus OCPU / $memory GB: out of capacity."
    else
      cat "$error_file"
      exit 1
    fi
  done
done

echo "No capacity anywhere this time."
