# ReelForge on Oracle Cloud Always Free

Runs the whole pipeline (Chatterbox TTS → MoviePy render → YouTube upload) 24/7 on
Oracle's **Always Free Ampere A1** VM: 4 ARM cores, 24 GB RAM, up to 200 GB disk, no
expiry. That's more RAM than the old GCP `e2-standard-4`, for $0.

Expect **~20–30 min per reel** (CPU-only on ARM), so roughly 50+ reels/day of capacity,
which is far more than YouTube's upload quota allows (~6 uploads/day by default).

---

## 1. Create the Oracle account

1. Sign up at https://signup.cloud.oracle.com. A card is needed for identity checks
   but Always Free resources are never charged.
2. **Pick the home region carefully. It can't be changed later**, and Always Free A1
   VMs can only be created there. Busy regions (Ashburn, Frankfurt, Mumbai) often say
   *"Out of host capacity"*. Less busy ones (e.g. Hyderabad, Osaka, Zurich, Stockholm,
   Chicago, Phoenix) usually work first try.
3. *(Recommended)* Upgrade to **Pay As You Go** (Billing → Upgrade). As long as you
   stay inside Always Free limits it still costs nothing, but it:
   - makes A1 capacity much easier to get, and
   - stops Oracle from reclaiming the VM if it looks idle (Always Free-only accounts
     can lose instances that sit below ~20% CPU for 7 days).

   Then set a **budget alert at $1** (Billing → Budgets) so any accidental paid
   resource emails you right away.

## 2. Create the VM

Compute → Instances → **Create instance**:

| Setting | Value |
|---|---|
| Image | **Canonical Ubuntu 24.04** (or 22.04). Pick the aarch64 build, which Oracle selects automatically for A1. |
| Shape | Change shape → Ampere → **VM.Standard.A1.Flex**, **4 OCPU, 24 GB** |
| Networking | Create new VCN + public subnet, **assign a public IPv4** |
| SSH keys | *Generate a key pair for me* → **download the private key** (keep it safe) |
| Boot volume | Specify custom size → **100–150 GB** (Always Free covers 200 GB total) |

If you get *"Out of host capacity"*, try another Availability Domain, retry in a few
hours, or temporarily try 2 OCPU / 12 GB and resize later.

## 3. Connect from Windows

Fix the key's permissions once (OpenSSH refuses keys other users can read):

```powershell
icacls "$HOME\.ssh\oracle.key" /inheritance:r /grant:r "$($env:USERNAME):R"
```

```powershell
ssh -i "$HOME\.ssh\oracle.key" ubuntu@<VM_PUBLIC_IP>
```

## 4. Bootstrap the server

On the VM:

```bash
sudo REPO_URL=https://github.com/Divyanshverma2804/StoicMachine.git bash -c \
  'git clone "$REPO_URL" /opt/reelforge && bash /opt/reelforge/deploy-oracle.sh'
```

`deploy-oracle.sh` installs Docker, adds a 4 GB swap file, creates `.env` with a
**random portal password** (printed once and saved in `/opt/reelforge/.env`),
registers a systemd service so it starts on boot, and lists the assets still missing.
It's safe to re-run.

## 5. YouTube OAuth (do this on your PC, not the server)

### 5a. Google Cloud console checks (one-time)

1. **OAuth consent screen → Publishing status → "In production"**.
   While it's in *Testing*, Google expires refresh tokens **every 7 days** and
   uploads silently stop. An unverified app in production is fine for your own
   channel; you'll just click through a warning when authorising.
2. **YouTube Data API v3** must be enabled in the same project as `client_secret.json`.
   Billing is *not* required; the old project still works even though its credits ran out.
3. **Upload privacy:** API projects that haven't passed Google's
   [API compliance audit](https://support.google.com/youtube/contact/yt_api_form)
   can only upload **private** videos. If uploads keep coming out private no matter
   what `YT_PRIVACY` says, that's why. Either request the audit, or publish
   manually in YouTube Studio.

### 5b. Generate the token

In the project folder on your PC:

```powershell
pip install google-auth-oauthlib
```

```powershell
python gen_token.py
```

A browser opens. Log in with the channel's Google account and allow access. This
writes `data/yt_token.json` with both the upload and readonly (stats) scopes.

> Use `gen_token.py`, not `yt_auth.py`. `yt_auth.py` uses Google's retired
> copy-paste ("oob") flow and only requests the upload scope, so the stats refresh
> would fail.

## 6. Copy the two secret files

Stock images, music, sounds and voice references are in git, so `git clone` already
brought them. Only the YouTube credentials are kept out of git. From the project
folder on your PC (PowerShell has `scp` built in):

```powershell
scp -i "$HOME\.ssh\oracle.key" client_secret.json ubuntu@<VM_PUBLIC_IP>:/opt/reelforge/
scp -i "$HOME\.ssh\oracle.key" data/yt_token.json ubuntu@<VM_PUBLIC_IP>:/opt/reelforge/data/
```

If you still have `data/reelforge.db` from the old VM, copy it into `data/` too to keep
your job history, diary and view counts.

Then on the VM:

```bash
cd /opt/reelforge
sudo bash deploy-oracle.sh   # re-checks assets, then builds and starts
docker compose logs -f       # watch: first build ~10-20 min, first render downloads models (~3 GB)
```

## 7. Put the portal on HTTPS (needed for the phone app)

The portal is a **PWA**: you install it on your phone's home screen and it works like an
app. You can watch rendered reels, approve or reject them, and get native push
notifications. Browsers only allow installing and push over **HTTPS**, so pick one of
these. The container itself stays bound to `127.0.0.1`, and the HTTPS front end
connects to it locally.

### Option A: Tailscale (free, no domain, private to your devices). Recommended.

Your phone and the VM join your private Tailscale network. The portal gets a real HTTPS
address like `https://reelforge.tail1234.ts.net` that only your devices can open.

1. Create a free account at https://tailscale.com (Personal plan is free).
2. On the VM:
   ```bash
   curl -fsSL https://tailscale.com/install.sh | sh
   sudo tailscale up --hostname reelforge       # open the printed link to log in
   sudo tailscale serve --bg 8000               # HTTPS → localhost:8000, survives reboots
   tailscale serve status                       # shows your https://reelforge.<tailnet>.ts.net URL
   ```
   If `serve` says HTTPS isn't enabled, turn on **MagicDNS** and **HTTPS Certificates**
   in the Tailscale admin console (DNS page), then run it again.
3. Install the **Tailscale app** on your phone and log in with the same account.

Push notifications arrive through Google or Apple, not through Tailscale, so they still
come in when the Tailscale VPN on your phone is off. Opening the app needs Tailscale
on (you can set the phone's Tailscale app to always stay connected).

### Option B: Cloudflare Tunnel (public URL, needs a domain on Cloudflare)

If you own a domain (about $10/year; Cloudflare's plan itself is free), you get an
address like `https://reels.yourdomain.com` that opens from any device with no VPN.

1. Cloudflare dashboard → **Zero Trust → Networks → Tunnels → Create tunnel** →
   choose *cloudflared*, then run the install command it shows on the VM (Debian/Ubuntu, **arm64**).
2. Add a **public hostname**: `reels.yourdomain.com` → `http://localhost:8000`.
3. *(Recommended)* **Zero Trust → Access → Applications** → protect that hostname with
   an email one-time-code policy for your own email. The portal's own login still applies on top.

### Option C: SSH tunnel (desktop only, no phone app)

```powershell
ssh -i "$HOME\.ssh\oracle.key" -N -L 8000:localhost:8000 ubuntu@<VM_PUBLIC_IP>
```

Then open http://localhost:8000 on your PC. This is fine for desktop use, but a phone
can't install the app or get push this way.

After choosing A or B, put the URL in `/opt/reelforge/.env`:

```
PORTAL_PUBLIC_URL=https://reelforge.tail1234.ts.net
VAPID_SUBJECT=mailto:<your email>
```

and run `docker compose up -d`. `VAPID_SUBJECT` is the contact Apple and Google see for
your push sender. Apple rejects pushes without a real `mailto:` or `https:` value.

## 8. Install the app on your phone + turn on notifications

1. Open your HTTPS portal URL on the phone and sign in (admin + the password from
   `.env`). The device stays signed in for 90 days.
2. Install it:
   - **Android (Chrome):** menu ⋮ → **Install app** (or Settings tab → *install ReelForge*).
   - **iPhone (Safari, iOS 16.4+):** Share → **Add to Home Screen**. iPhone only allows
     push for installed apps, so open ReelForge **from the home-screen icon** for the next step.
3. In the app: **Settings → Notifications → enable on this device** → allow. Then tap
   **send test**. Each phone or computer you enable gets its own notifications.

### Reviewing reels

The app opens on **Review**: a full-screen vertical feed (like Shorts) of every rendered
reel that has no upload time yet, autopilot ones first.

- Videos autoplay muted. Tap the video for sound.
- **✓ approve** → pick privacy, then:
  - **Next free slot**: the next publishing slot from `PUBLISH_SLOTS`
    (default 09:00, 13:00, 18:00, 21:00 IST) that's at least 15 min away and not within an
    hour of another scheduled upload;
  - **Upload now**; or
  - **Pick a time** (in your phone's time zone).
- **✕ reject**: tap twice. Deletes the job, the video and its thumbnail.
- **script**: read the text.

Tapping a "Reel ready for review" notification opens the app on that exact reel. The
home-screen icon shows a badge with how many reels are waiting (Android/desktop
Chrome, and iOS when installed).

Other tabs on the phone: **Queue** (everything, with filters), **New** (paste a script
batch), **Settings** (notifications, autopilot status + *write new reels now*, and
calendar/diary/analytics).

### Autopilot

When you haven't queued anything, **autopilot** asks a Groq-hosted LLM to write fresh
scripts and renders them, and you get *"Reel ready for review"* on your phone. This keeps
the channel consistent and keeps the VM busy, which helps against Oracle's idle reclaim
(the Pay As You Go upgrade in step 1 is still the real protection).

**Nothing autopilot makes is uploaded until you approve it.**

1. Create a free key at https://console.groq.com/keys and put it in `.env` as
   `GROQ_API_KEY=gsk_...`, then run `docker compose up -d`.

| When | What happens |
|---|---|
| Every 30 min | Checks: is anything pending/rendering, or due to upload in the next 24h? If yes → does nothing. |
| Queue idle | Writes 2 scripts (max 4/day) and queues them with no upload time. |
| Each one rendered | Push: *"Reel ready for review: <name>"* with its hook and punch line. |
| You don't review | Pauses once 6 reels await review. Unreviewed ones are deleted after 7 days, then it resumes. |
| Anything fails | Push for failed renders/uploads; Groq errors at most once per 12h. |

The LLM sees your last 40 reel names (to avoid repeats) and your top 5 reels by views
(to copy what works), and picks categories weighted by their average views with 30%
random exploration. All numbers are tunable in `.env` (`AUTOPILOT_*`).

*Optional backup channel:* set `NTFY_TOPIC` (long random name) and install the ntfy app.
It gets the same alerts and doesn't need HTTPS, which is handy before step 7 is done.

---

## Day-to-day

| Task | Command (on the VM, in `/opt/reelforge`) |
|---|---|
| Logs | `docker compose logs -f --tail 200` |
| Update code | `git pull && docker compose up -d --build` |
| Restart | `docker compose restart` |
| Disk usage | `df -h / && du -sh output data` |
| Back up DB + token | `tar czf ~/reelforge-backup-$(date +%F).tgz data/` and `scp` it home now and then |

Rendered videos are deleted automatically 24h after upload (keeps the 5 most
recent, `CLEANUP_KEEP_RECENT`).

## Tuning

| `.env` var | Default | Notes |
|---|---|---|
| `RENDER_TIMEOUT_MINUTES` | `60` | Watchdog limit. Raise it if logs show healthy renders being reset. |
| `MEM_LIMIT` | `12g` | Container memory cap (VM has 24 GB). |
| `PORTAL_BIND` | `127.0.0.1` | Keep it: Tailscale/Cloudflare connect locally. `0.0.0.0` exposes plain HTTP publicly. |
| `PUBLISH_SLOTS` | `09:00,13:00,18:00,21:00` | Times "Next free slot" picks from, in `PUBLISH_TZ_OFFSET` (default `+05:30`). |
| `SESSION_DAYS` | `90` | How long a device stays signed in. Changing `PORTAL_PASSWORD` signs out every device. |
| `TTS_FORCE_GLOBAL` | unset | `1` = apply `TTS_EXAGGERATION`/`TTS_CFG_WEIGHT` to every section. |

## Troubleshooting

- **Build fails on a pip package** → `docker compose build --no-cache` and read the
  first error. The image includes `build-essential` for packages without ARM wheels.
- **`client_secret.json` is a directory** → Docker created it because the file was
  missing at start. Run `docker compose down && sudo rm -rf client_secret.json`, copy the real file, and start again.
- **Uploads fail with `invalid_grant`** → token expired or was revoked. Check the
  consent screen is *In production* (step 5a), regenerate with `gen_token.py`, copy it again.
- **`quotaExceeded`** → the default quota is 10,000 units/day and each upload costs
  1,600, so ~6 uploads/day. Spread upload times out, or request more quota.
- **"enable on this device" is greyed out** → the note above it says why: not HTTPS,
  iPhone not opened from the home-screen icon, or notifications blocked in phone settings.
- **Test push works on one phone but not another** → enable it on each device separately;
  after restoring an old `data/` folder, disable and re-enable (push keys live in `data/vapid_private.pem`).
- **Job stuck in `rendering`** → the watchdog resets it after `RENDER_TIMEOUT_MINUTES`.
  Check `docker compose logs` for an OOM kill.
