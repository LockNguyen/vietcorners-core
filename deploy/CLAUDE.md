# deploy

## What it does
- Claims the core's own Oracle Cloud Always Free VM: Ampere A1, named `vietcorners-core`, 2 OCPU / 12 GB (or 1 / 6 if only that is free).
- `claim_vm.sh` asks once in every availability domain. `.github/workflows/claim-vm.yml` repeats it every 5 minutes, in 5-hour runs that start the next run themselves, and switches itself off once the VM exists.
- Both are ported from VietCorner's `oracle-vm-retry.yml` and `retry-launch.sh` (removed in VietCorner commit `b9498e4`), which got VietCorner's VM this way.
- `compose.yaml` runs the services: `gateway` (published on `127.0.0.1:8100` only, `cpus: 0.5`) and `tts-kokoro` (internal only, `cpus: 1.0`). Both restart unless stopped and use their Dockerfile's health check.
- `Caddyfile` is the gateway's block: HTTPS for `gateway.vietcorners.org`, uploads capped at 11 MB, forwarded to `gateway:8000` by name.
- **Where they run today: VietCorner's VM** (`129.158.245.210`, ARM), next to VietCorner's `ai`, Boaz and the Claude endpoint. That VM's Caddy belongs to VietCorner's compose, so:
  - `compose.vietcorner-vm.yaml` joins the gateway to VietCorner's network (`oracle_default`), where that Caddy finds containers by name.
  - The `Caddyfile` block is pasted into VietCorner's Caddyfile on the VM, next to Boaz's.
  - Live at `https://gateway.vietcorners.org` since 2026-12-10. The VM's Caddyfile before the gateway's block is in `~/Caddyfile.before-gateway`. After editing that file, append rather than replace it (it is mounted into Caddy as one file), then `docker exec oracle-caddy-1 caddy validate --config /etc/caddy/Caddyfile` and `… caddy reload …` (no downtime).
- **Later: the core owns Caddy.** Every app on the VM is reached through it, so one shared Caddyfile belongs in the core, not in one app. That move comes with the core's own VM, or before it if the VM's Caddyfile changes again.

## Inputs and outputs
Repository settings → Secrets and variables → Actions. These are the same names and values VietCorner used, so you can copy them over.

| Name | Kind | Value |
|---|---|---|
| `OCI_CLI_USER` | secret | Your user OCID (Profile → My profile) |
| `OCI_CLI_TENANCY` | secret | Tenancy OCID. Also used as the compartment (the root compartment's id) |
| `OCI_CLI_FINGERPRINT` | secret | The API key's fingerprint (Profile → API keys) |
| `OCI_CLI_KEY_CONTENT` | secret | The API private key's whole PEM text |
| `OCI_SUBNET_ID` | secret | The public subnet's OCID (the same VCN as VietCorner's VM is fine) |
| `OCI_SSH_PUBLIC_KEY` | secret | The `.pub` file's text, without a Windows line ending. Not secret itself, but kept with the others so all six live in one place |

- The region is fixed in the workflow: `us-ashburn-1`.
- The image (newest Ubuntu 24.04 for the shape) and the availability domains are looked up by the script.
- Outputs: `result=created` or `result=exists` in `$GITHUB_OUTPUT`. On success, an issue titled "Core VM is ready", which emails you.

## How to test
**Deploy or update on the VM:**
```bash
ssh -i ~/.ssh/vietcorner_oracle ubuntu@129.158.245.210
cd ~/vietcorners-core && git pull
docker compose -f deploy/compose.yaml -f deploy/compose.vietcorner-vm.yaml up -d --build
```
The `.env` is copied from the PC once (and after a change), never committed:
```powershell
Get-Content services\gateway\.env | ssh -i $HOME\.ssh\vietcorner_oracle ubuntu@129.158.245.210 'umask 077; cat > vietcorners-core/services/gateway/.env'
```
On the VM, `APPS` lists only the real Supabase projects and `ALLOWED_ORIGINS` only the real app addresses. Check: `curl https://gateway.vietcorners.org/health` gives `{"status":"ok"}`, and `POST /llm` with no token gives 401.

**The services on a PC:** copy `services/gateway/.env.example` to `.env` and fill it in, then `docker compose -f deploy/compose.yaml up -d --build`. `curl 127.0.0.1:8100/health` gives `{"status":"ok"}`; `docker stats` shows `tts-kokoro` at most 100% while speaking; `docker compose -f deploy/compose.yaml stop gateway` writes the `quota day=…` lines to `docker compose logs gateway`.

**The VM claim:** Actions tab → Claim VM → Run workflow. Expected log lines:

| Outcome | Log line | Run |
|---|---|---|
| Zone full | `AD-1 at 2 OCPU / 12 GB: out of capacity.` … `No capacity anywhere this time.` every 5 minutes | Keeps going, then starts the next run |
| Created | `Created vietcorners-core: 2 OCPU / 12 GB in AD-2.` | Disables itself, opens the issue |
| Exists | `vietcorners-core already exists. Nothing to do.` | Disables itself |
| Wrong key, subnet, missing secret | Oracle's error, or `parameter null or not set` | Fails; GitHub emails you |

## Pitfalls
- Free tier: 4 OCPU / 24 GB per account, and VietCorner's VM uses 2 / 12. Never raise the sizes in `claim_vm.sh`.
- Never commit the private key. It lives only in the `OCI_CLI_KEY_CONTENT` secret.
- Oracle may reclaim an Always Free VM that sits idle for 7 days. Keep it busy.
- Delete the workflow and the `OCI_*` secrets once the VM exists, as VietCorner did. A key that can create VMs should not sit in a repository longer than needed.
- Paste the SSH key without a Windows line ending (`\r`), or the VM rejects it. VietCorner hit this (commit `69ef1f1`).
