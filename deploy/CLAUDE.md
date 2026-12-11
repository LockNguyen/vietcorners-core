# deploy

## What it does
Runs the core's services on the one Oracle VM there is. Oracle lowered the Always Free Ampere limit in 2026 and has enforced it on existing accounts since 2026-08-18, so there is no second VM to claim. The claim script and its workflow were removed on 2026-12-11 (they are in the git history, before commit "deploy: one VM").

- `compose.yaml` runs the services: `gateway` (published on `127.0.0.1:8100` only, `cpus: 0.5`) and `tts-kokoro` (internal only, `cpus: 1.0`). Both restart unless stopped and use their Dockerfile's health check.
- `Caddyfile` is the gateway's block: HTTPS for `gateway.vietcorners.org`, uploads capped at 11 MB, forwarded to `gateway:8000` by name.
- **Where they run: VietCorner's VM** (`129.158.245.210`, ARM), next to VietCorner's `ai`, Boaz and the Claude endpoint. That VM's Caddy belongs to VietCorner's compose, so:
  - `compose.vietcorner-vm.yaml` joins the gateway to VietCorner's network (`oracle_default`), where that Caddy finds containers by name.
  - The `Caddyfile` block is pasted into VietCorner's Caddyfile on the VM, next to Boaz's.
  - Live at `https://gateway.vietcorners.org` since 2026-12-10. The VM's Caddyfile before the gateway's block is in `~/Caddyfile.before-gateway`. After editing that file, append rather than replace it (it is mounted into Caddy as one file), then `docker exec oracle-caddy-1 caddy validate --config /etc/caddy/Caddyfile` and `… caddy reload …` (no downtime).
- **Later: the core owns Caddy.** Every app on the VM is reached through it, so one shared Caddyfile belongs in the core, not in one app. That move comes the next time the VM's Caddyfile has to change: the core's compose then runs Caddy, and VietCorner's `ai` and Boaz join the core's network.

## Inputs and outputs
- `services/gateway/.env` on the VM (copied from the PC, never committed; the names are in `services/gateway/CLAUDE.md`). `tts-kokoro` needs none.
- The SSH key `~/.ssh/vietcorner_oracle` on the owner's PC, the same one VietCorner's guide uses.
- DNS: `gateway.vietcorners.org` is an `A` record to the VM, proxied by Cloudflare like `ai` and `coach`.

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

## Pitfalls
- **The VM is shared and has two cores.** VietCorner's `ai`, its keep-busy process, Boaz and Kokoro all use them. Keep every service's `cpus:` limit; never raise Kokoro past one core.
- Oracle may reclaim an Always Free VM that sits idle for 7 days. VietCorner's keep-busy container keeps it busy; leave it alone.
- **VietCorner's Caddyfile on the VM is mounted as one file:** edit it by appending (`>>`), not by an editor that writes a new file, or Caddy keeps reading the old one.
- Never commit `.env`.
