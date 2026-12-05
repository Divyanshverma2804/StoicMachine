# ReelForge on Google Cloud: master setup guide

The complete setup, from a new Google Cloud account to reels arriving on your phone.
Follow it top to bottom for a fresh setup; every step is safe to repeat.

| What | Value used in this guide |
|---|---|
| Machine | `e2-standard-4` (4 vCPU, 16 GB RAM), region `asia-south1` (Mumbai) |
| OS | Debian 13 (Debian 12 and Ubuntu 24.04 also work) |
| Disks | 10 GB boot disk + **100 GB data disk mounted at `/data`** |
| Project folder | `/data/reelforge` (shortcut: `/opt/reelforge`) |
| Docker storage | `/data/docker` and `/data/containerd` (never the boot disk) |
| Phone access | `https://<name>.duckdns.org` via Caddy (free certificate; port 8000 stays closed) |

**You don't install Node, PM2, Python or ffmpeg on the VM.** Everything runs inside
one Docker container (Python, ffmpeg, Chatterbox, the web portal). The portal's built
files (`portal/dist`) are committed to git. Node is only needed on your PC if you change
the portal's code (`cd portal && npm run build`, then commit `portal/dist`). The VM only
needs **git** and **Docker**, and `setup-vm.sh` installs Docker for you.

---

## 1. Google Cloud account and billing

1. Go to https://console.cloud.google.com and sign in.
2. Start the **free trial** ($300 credit for 90 days). A card is needed for verification.
3. **Billing → Budgets & alerts → Create budget**: amount **$10**, alerts at 50%, 90% and
   100%. You'll get an email before anything costs real money.

> **Keep the VM's account separate from the YouTube side.** The OAuth client
> (`client_secret.json`) can live in any Google Cloud project, even one with no billing.
> If the VM's account is ever suspended or its credit runs out, only the server is
> affected and the channel stays safe.

**Cost:** about **$110–130/month** for e2-standard-4 plus the disks in Mumbai, so the trial
credit lasts the full 90 days. For about half the cost, use `e2-standard-2` (8 GB) and set
`MEM_LIMIT=6g` in `.env`. Renders take longer, which doesn't matter for a few Shorts a day.

## 2. Create a project

1. Top bar → project picker → **New project**, e.g. `reelforge-vm` → **Create**, then select it.
2. Left menu → **Compute Engine → VM instances** → **Enable** the Compute Engine API
   (takes a minute).

## 3. Create the VM

**Compute Engine → VM instances → Create instance**

| Section | Setting |
|---|---|
| Name | `reelforge` |
| Region / zone | `asia-south1` (Mumbai), any zone |
| Machine configuration | **E2 → e2-standard-4** |
| OS and storage → Boot disk | **Change** → Debian GNU/Linux 13 (or 12) or Ubuntu 24.04 LTS **x86/64**, **Balanced persistent disk, 10 GB** |
| OS and storage → **Add new disk** | Name `reelforge-data`, **Blank disk**, **Balanced** (or Standard, which is cheaper), **100 GB**, Deletion rule: **Keep disk** |
| Networking → Firewall | Tick **Allow HTTP traffic** and **Allow HTTPS traffic** (used by the HTTPS address in step 10) |

Click **Create**.

"Keep disk" means deleting the VM leaves your data disk (with the database, renders and
token) behind, so a new VM can reuse it (see [Moving to a new VM](#moving-to-a-new-vm)).

## 4. Connect to the VM

Easiest: on the VM instances list, click **SSH** next to `reelforge`. A terminal opens in
the browser. All `bash` commands below run there.

From your PC instead (optional): install the
[gcloud CLI](https://cloud.google.com/sdk/docs/install), then:

```powershell
gcloud compute ssh reelforge --zone <your-zone>
```

## 5. Mount the data disk at `/data`

Find the 100 GB disk. It's the one with **100G and no mount point**, normally `sdb`:

```bash
lsblk
```

> **Only for a brand-new, blank disk:** the first command below erases the disk.
> When reusing a data disk from an old VM, **skip `mkfs`** and run the rest.

```bash
sudo mkfs.ext4 -m 0 -E lazy_itable_init=0,lazy_journal_init=0,discard /dev/sdb
sudo mkdir -p /data
sudo mount -o discard,defaults /dev/sdb /data
echo "UUID=$(sudo blkid -s UUID -o value /dev/sdb) /data ext4 discard,defaults,nofail 0 2" | sudo tee -a /etc/fstab
df -h /data
```

`df` should show about 98G at `/data`. The `/etc/fstab` line remounts it on every boot.
It uses the disk's UUID, so it still works if the disk name changes.

## 6. Install git, get the code, run the setup script

```bash
sudo apt-get update && sudo apt-get install -y git
sudo git clone https://github.com/Divyanshverma2804/StoicMachine.git /data/reelforge
sudo DATA_ROOT=/data bash /data/reelforge/setup-vm.sh
```

If the repo is private, git asks for your GitHub username and a **personal access token**
(GitHub → Settings → Developer settings → Personal access tokens), not your password.

`setup-vm.sh`:

- installs Docker from Docker's official repository for your OS;
- keeps **all Docker storage on `/data`** (images, volumes, model cache), so the 10 GB
  boot disk never fills up, and makes Docker wait for `/data` at boot;
- adds a 4 GB swap file at `/data/swapfile`;
- creates `.env` with a **random portal password**. It's printed once and saved in
  `/data/reelforge/.env`, so `sudo grep PORTAL_PASSWORD /opt/reelforge/.env` shows it again;
- registers a `reelforge` systemd service so everything starts on boot;
- creates the `/opt/reelforge` shortcut;
- lists the files still missing. At this point that's the two YouTube files below.

Stock images, music, sounds and voice references are in git, so the clone already
brought them.

Check Docker's storage is on the data disk:

```bash
sudo docker info --format '{{.DockerRootDir}}'
```

It should print `/data/docker`.

## 7. YouTube access (on your PC)

### 7a. Google Cloud console, in the project that has your OAuth client

Do this once per OAuth client. This is the **YouTube project**, not necessarily the VM's.

1. **APIs & Services → Library → YouTube Data API v3 → Enable** (if not already).
2. **Google Auth Platform → Branding**: fill in only **App name** (e.g. `ReelForge`),
   **User support email** and **Developer contact email**. Leave logo, home page,
   privacy policy and domains **empty**, because those trigger verification. **Save.**
3. **Google Auth Platform → Audience → Publishing status → Publish app → Confirm.**
   It must say **In production**. In *Testing*, Google expires the token **every 7 days**
   and uploads silently stop. Don't submit for verification; it's not needed for your own channel.
4. Need a new OAuth client? **Clients → Create client → Desktop app** → download the JSON
   and save it as `client_secret.json` in the project folder on your PC.

### 7b. Generate the token

In the project folder on your PC:

```powershell
pip install google-auth-oauthlib
```

```powershell
python gen_token.py
```

In the browser, pick the Google account that owns the channel. On **"Google hasn't
verified this app"** click **Advanced → Go to ReelForge (unsafe) → Continue**, and allow
both permissions. This writes `data/yt_token.json`.

If you change the publishing status later, run `gen_token.py` again. Tokens issued while
the app was in Testing still expire.

## 8. Copy the two secret files to the VM

### Option A: browser SSH window

1. In the SSH window, click **Upload file** (top right) and choose `client_secret.json`.
   Do it again for `data/yt_token.json`. Both land in your home folder on the VM.
2. Move them into place:

```bash
sudo mv ~/client_secret.json /opt/reelforge/
sudo mv ~/yt_token.json /opt/reelforge/data/
sudo chown $USER:$USER /opt/reelforge/client_secret.json /opt/reelforge/data/yt_token.json
```

### Option B: gcloud CLI from your PC (in the project folder)

```powershell
gcloud compute scp client_secret.json data/yt_token.json reelforge:~ --zone <your-zone>
```

Then run the same `sudo mv` and `chown` commands on the VM.

To keep your job history, diary and view counts from an old server, copy its
`data/reelforge.db` into `/opt/reelforge/data/` the same way.

## 9. Build and start

```bash
sudo bash /opt/reelforge/setup-vm.sh
```

With nothing missing, it builds the image and starts everything. The first build takes
**10–20 min**. Watch it:

```bash
cd /opt/reelforge && sudo docker compose logs -f --tail 100
```

Press `Ctrl+C` to stop watching; the app keeps running. The first render also downloads
the Chatterbox and aligner models (about 3 GB, once).

To run `docker` without `sudo`, close the SSH window and open it again (your user was
added to the `docker` group).

## 10. HTTPS address (needed for the phone app)

Phones only install the app and allow push notifications over **HTTPS**. You get a free
address like `https://silenor.duckdns.org` that points at the VM. **Caddy** runs in front
of the portal and gets a free Let's Encrypt certificate, which it renews automatically.
No app is needed on the phone, and it opens from anywhere.

### 10a. Give the VM a fixed IP

**VPC network → IP addresses** → find the VM's external IP → **⋮ → Promote to static IP address**,
name it `reelforge-ip`. The address then survives VM stops and restarts. An IP attached to a
running VM costs the same whether it's static or not (about $3.60/month); a reserved IP that
isn't attached to anything costs a little more, so release it when you delete the VM.

### 10b. Free domain name (DuckDNS)

1. Type **duckdns.org** in the address bar yourself and sign in (GitHub or Google).
   Don't use search-result links; look-alike sites show ads and redirects.
2. Under **domains**, add a name, e.g. `silenor` → `silenor.duckdns.org`.
3. Set its **current ip** to the VM's static IP and click **update ip**.

Prefer your own domain? Any domain works. Add an **A record** pointing at the VM's IP
and use that name in 10c.

### 10c. Firewall

The VM must allow ports 80 and 443: **Compute Engine → VM instances → reelforge → Edit →
Firewalls → tick Allow HTTP traffic and Allow HTTPS traffic → Save** (skip if you did it in step 3).
Port 80 is only used by Let's Encrypt to issue the certificate and to redirect to HTTPS.

### 10d. Turn on HTTPS

```bash
sudo bash /opt/reelforge/setup-https.sh silenor.duckdns.org
```

The script checks that the domain points at this VM, installs Caddy, sets
`PORTAL_PUBLIC_URL` in `.env`, restarts the app and waits until the certificate works.
It ends with **Portal is live: https://silenor.duckdns.org**.

The portal port (8000) stays closed to the internet; only Caddy talks to it. The login page
is public, protected by the long random password and a limit of 10 login attempts per
minute per address. Everything else needs you to be logged in.

**Tailscale instead (private, nothing public):** `curl -fsSL https://tailscale.com/install.sh | sh`,
`sudo tailscale up --hostname reelforge`, `sudo tailscale serve --bg 8000`, then put the
`https://reelforge.<tailnet>.ts.net` address in `PORTAL_PUBLIC_URL`. The phone needs the
Tailscale app connected to open the portal.

Desktop without HTTPS: `gcloud compute ssh reelforge --zone <zone> -- -N -L 8000:localhost:8000`,
then open http://localhost:8000. That's fine on a PC, but a phone can't install the app this way.

**Quick start without HTTPS (plain `http://<VM-IP>:8000`):** works in any browser, including
the phone's, but the app can't be installed and there are no push notifications, and the
password crosses the internet unencrypted. Add to `.env`:

```
PORTAL_BIND=0.0.0.0
FORWARDED_ALLOW_IPS=127.0.0.1
```

run `cd /opt/reelforge && docker compose up -d`, and in **VPC network → Firewall → Create
firewall rule** allow ingress **TCP 8000** from `0.0.0.0/0` (name `allow-reelforge`,
targets: all instances). Undo both when you move to HTTPS.

## 11. Finish `.env`

```bash
nano /opt/reelforge/.env
```

`PORTAL_PUBLIC_URL` was already set by step 10. Set these too (`Ctrl+O`, `Enter` to save, `Ctrl+X` to exit):

```
VAPID_SUBJECT=mailto:<your email>                     # Apple rejects pushes without a real one
GROQ_API_KEY=gsk_...                                  # free key: https://console.groq.com/keys
YT_PRIVACY=public
# only on e2-standard-2 (8 GB):
# MEM_LIMIT=6g
```

Apply:

```bash
cd /opt/reelforge && docker compose up -d
```

## 12. Phone app and notifications

1. Open your `https://<name>.duckdns.org` address on the phone and sign in: user `admin`, password from `.env`.
   The device stays signed in for 90 days.
2. Install it:
   - **Android (Chrome):** menu ⋮ → **Install app**.
   - **iPhone (Safari, iOS 16.4+):** Share → **Add to Home Screen**, then open it from the
     home-screen icon (iPhone only allows push for installed apps).
3. **Settings → Notifications → enable on this device → Allow**, then **send test**.

From here the app opens on **Review**, a full-screen feed of rendered reels:
**✓ approve** (next free slot, upload now, or pick a time) or **✕ reject** (tap twice).
When your queue runs dry, **autopilot** writes new scripts with Groq, renders them and
notifies you. **Nothing autopilot makes is uploaded until you approve it.**
Details: [ORACLE_SETUP.md, step 8](ORACLE_SETUP.md#8-install-the-app-on-your-phone--turn-on-notifications)
(the app works the same on any server).

## 13. First real run, as a checklist

- [ ] `sudo docker compose ps` shows the container **Up**
- [ ] Portal opens on the phone, test push arrives
- [ ] Settings → Autopilot shows **on** with the model name
- [ ] Queue one script from **New**; it renders and appears in **Review**
- [ ] Approve with **Upload now**; it appears on the channel with the right privacy

---

## Day-to-day

All commands run in `/opt/reelforge`.

| Task | Command |
|---|---|
| Logs | `docker compose logs -f --tail 200` |
| Update code (after a `git push` from your PC) | `git pull && docker compose up -d --build` |
| Restart | `docker compose restart` |
| Change `.env` | edit it, then `docker compose up -d` |
| Disk space | `df -h / /data` |
| Back up DB, token and push keys | `tar czf ~/reelforge-backup-$(date +%F).tgz -C /opt/reelforge data` |
| Download that backup | browser SSH → **Download file** → `/home/<you>/reelforge-backup-<date>.tgz` |

Stopping the VM in the console stops the compute charges (disks still cost a little).
Starting it again brings everything back automatically.

## Moving to a new VM

New account, new project or new machine:

1. **Back up** on the old VM (table above) and download the `.tgz`. Or, in the same
   project, keep the `reelforge-data` disk and attach it to the new VM.
2. Do steps 3–6 on the new VM. With a **reused disk**, skip `mkfs` in step 5, and in
   step 6 skip `git clone` (the code is already on the disk) and just run `setup-vm.sh`.
3. With a backup instead, upload the `.tgz` and unpack it:
   `tar xzf ~/reelforge-backup-*.tgz -C /opt/reelforge`.
4. Step 9 to start it, then step 10: give the new VM a static IP, update the IP on
   duckdns.org, and run `setup-https.sh` again.
5. On the phone, **disable and re-enable notifications** if the push keys
   (`data/vapid_private.pem`) changed.

## Troubleshooting

| Problem | Fix |
|---|---|
| `git: command not found` | `sudo apt-get install -y git` (step 6) |
| `/data is not a mounted disk` | Do step 5 first. After a reboot: `sudo mount -a` |
| Boot disk full (`df -h /` near 100%) | Check `sudo docker info --format '{{.DockerRootDir}}'` says `/data/docker` and `findmnt /var/lib/containerd` shows `/data/containerd`. If not, re-run `sudo DATA_ROOT=/data bash /opt/reelforge/setup-vm.sh`. Free space: `sudo docker system prune -af` |
| `client_secret.json` is a folder | Docker created it because the file was missing. `docker compose down`, re-run `setup-vm.sh` (it removes the empty folder), copy the file, start again. |
| Uploads fail with `invalid_grant` | Token expired: consent screen not **In production** (step 7a). Run `gen_token.py` again and copy the token (step 8). |
| `quotaExceeded` | About 6 uploads/day on the default YouTube quota. Spread upload times out. |
| Uploads always private | The API project hasn't passed YouTube's audit. Publish in YouTube Studio, or request the [API audit](https://support.google.com/youtube/contact/yt_api_form). |
| Job stuck in `rendering` | The watchdog resets it after `RENDER_TIMEOUT_MINUTES` (60). Check the logs for an out-of-memory kill and lower `MEM_LIMIT` or use a bigger machine. |
| "enable on this device" greyed out | Not on HTTPS (use the duckdns.org address), iPhone not opened from the home-screen icon, or notifications blocked in phone settings. |
| `setup-https.sh` says the domain points elsewhere | Update the IP on duckdns.org to the VM's external IP, wait a minute, re-run. |
| HTTPS page doesn't load | Ports 80/443 allowed (step 10c)? Logs: `sudo journalctl -u caddy -n 50 --no-pager` |
| Trial credit about to run out | Back up (Day-to-day table), then move per [Moving to a new VM](#moving-to-a-new-vm), or to Oracle Always Free with [ORACLE_SETUP.md](ORACLE_SETUP.md). |
