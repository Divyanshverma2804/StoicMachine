#!/usr/bin/env bash
# deploy-oracle.sh — Bootstrap ReelForge on an Oracle Cloud Always Free VM
# (Ampere A1 / ARM64, Ubuntu 22.04 or 24.04). Also works on any x86 Ubuntu VM.
#
# Usage (on the VM):
#   git clone https://github.com/<you>/StoicMachine.git ~/reelforge   # or let this script clone
#   cd ~/reelforge && sudo bash deploy-oracle.sh
#
# Options (environment variables):
#   REPO_URL=...        git URL to clone if PROJECT_DIR has no checkout yet
#   PROJECT_DIR=...     install location (default: /opt/reelforge)
#   SWAP_GB=4           swap file size; 0 to skip
#   OPEN_PORT=1         open TCP 8000 in the VM's iptables (only needed if you
#                       expose the portal publicly instead of using a tunnel)
#
# Safe to re-run: every step checks before it changes anything.
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/reelforge}"
REPO_URL="${REPO_URL:-}"
SWAP_GB="${SWAP_GB:-4}"
OPEN_PORT="${OPEN_PORT:-0}"
RUN_USER="${SUDO_USER:-ubuntu}"

say()  { printf '\n\033[1;36m→ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*"; }

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo: sudo bash deploy-oracle.sh"; exit 1; }

echo "======================================================"
echo "  ReelForge — Oracle Cloud bootstrap ($(uname -m))"
echo "======================================================"

# ── 1. Base packages ──────────────────────────────────────
say "Installing base packages"
apt-get update -qq
apt-get install -y -qq ca-certificates curl gnupg git

# ── 2. Docker Engine + Compose plugin (official repo, arm64/amd64) ──
if ! command -v docker >/dev/null 2>&1; then
    say "Installing Docker"
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
        | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
    chmod a+r /etc/apt/keyrings/docker.gpg
    . /etc/os-release
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
        > /etc/apt/sources.list.d/docker.list
    apt-get update -qq
    apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-compose-plugin
else
    say "Docker already installed — skipping"
fi
systemctl enable --now docker
usermod -aG docker "$RUN_USER" 2>/dev/null || true

# ── 3. Swap (safety net for the torch/pip build and peak render RAM) ──
if [ "$SWAP_GB" -gt 0 ] && ! swapon --show | grep -q '/swapfile'; then
    say "Creating ${SWAP_GB}G swap file"
    fallocate -l "${SWAP_GB}G" /swapfile
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
    swapon /swapfile
    grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# ── 4. Project checkout ───────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ ! -f "$PROJECT_DIR/docker-compose.yml" ]; then
    if [ -f "$SCRIPT_DIR/docker-compose.yml" ] && [ "$SCRIPT_DIR" != "$PROJECT_DIR" ]; then
        say "Copying project from $SCRIPT_DIR to $PROJECT_DIR"
        mkdir -p "$PROJECT_DIR"
        cp -a "$SCRIPT_DIR/." "$PROJECT_DIR/"
    elif [ -n "$REPO_URL" ]; then
        say "Cloning $REPO_URL into $PROJECT_DIR"
        git clone "$REPO_URL" "$PROJECT_DIR"
    else
        echo "No project at $PROJECT_DIR. Re-run with REPO_URL=<git url>, or run this script from inside a checkout."
        exit 1
    fi
fi
cd "$PROJECT_DIR"
mkdir -p data output stock voices sound portal/dist
chown -R "$RUN_USER":"$RUN_USER" "$PROJECT_DIR"

# ── 5. .env ───────────────────────────────────────────────
if [ ! -f .env ]; then
    cp .env.example .env
    # Generate a real portal password instead of the placeholder
    PW="$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-20)"
    sed -i "s/^PORTAL_PASSWORD=.*/PORTAL_PASSWORD=${PW}/" .env
    chown "$RUN_USER":"$RUN_USER" .env
    chmod 600 .env
    say "Created .env — portal login: admin / ${PW}  (saved in $PROJECT_DIR/.env)"
    warn "Next: HTTPS for the phone app (ORACLE_SETUP.md step 7), then GROQ_API_KEY for autopilot (step 8)."
fi

# ── 6. Optional: open port 8000 in the VM firewall ────────
# Oracle's Ubuntu images ship iptables rules that REJECT everything except SSH,
# so a VCN security-list rule alone is not enough.
if [ "$OPEN_PORT" = "1" ]; then
    say "Opening TCP 8000 in iptables"
    if ! iptables -C INPUT -p tcp --dport 8000 -j ACCEPT 2>/dev/null; then
        # Insert at the top so it lands before Oracle's catch-all REJECT rule
        iptables -I INPUT 1 -m state --state NEW -p tcp --dport 8000 -j ACCEPT
    fi
    apt-get install -y -qq iptables-persistent >/dev/null 2>&1 || true
    netfilter-persistent save >/dev/null 2>&1 || true
    if grep -q '^PORTAL_BIND=' .env; then
        sed -i 's/^PORTAL_BIND=.*/PORTAL_BIND=0.0.0.0/' .env
    else
        printf '\n# Expose the portal publicly (set by deploy-oracle.sh OPEN_PORT=1)\nPORTAL_BIND=0.0.0.0\n' >> .env
    fi
    warn "Portal will be public on :8000 — also add an ingress rule for TCP 8000 in the VCN security list."
fi

# ── 7. systemd unit: start the stack on boot ──────────────
cat > /etc/systemd/system/reelforge.service <<EOF
[Unit]
Description=ReelForge Video Pipeline
After=docker.service network-online.target
Requires=docker.service
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=$PROJECT_DIR
ExecStart=/usr/bin/docker compose up -d
ExecStop=/usr/bin/docker compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable reelforge >/dev/null

# ── 8. Check the files that are NOT in git ────────────────
say "Checking assets that must be copied over manually"
MISSING=0
check() { if [ ! -e "$1" ]; then warn "missing: $1  — $2"; MISSING=1; fi; }
check client_secret.json          "YouTube OAuth client (from Google Cloud Console)"
check data/yt_token.json          "YouTube token (run gen_token.py on your PC, then copy)"
check music.mp3                   "background music"
check new_music_silent_banner.mp3 "second music track mounted by docker-compose.yml"
[ -n "$(ls -A stock 2>/dev/null)" ]  || { warn "stock/ is empty — add background images"; MISSING=1; }
ls voices/*.wav >/dev/null 2>&1      || { warn "voices/ has no .wav voice references"; MISSING=1; }

# Docker would create missing bind-mount sources as empty DIRECTORIES,
# which then break the app. Don't start until the files exist.
if [ "$MISSING" = "1" ]; then
    echo ""
    echo "======================================================"
    echo "  Bootstrap done, but assets are missing (see above)."
    echo "  Copy them in (see ORACLE_SETUP.md, step 6), then:"
    echo "    cd $PROJECT_DIR && sudo systemctl start reelforge"
    echo "  First start builds the image (~10-20 min on ARM)."
    echo "======================================================"
    exit 0
fi

say "Building and starting (first build takes ~10-20 min on ARM)"
docker compose up -d --build
systemctl start reelforge

echo ""
echo "======================================================"
echo "  ReelForge is running."
echo "  Logs:    cd $PROJECT_DIR && docker compose logs -f"
echo "  Phone app: put it on HTTPS with Tailscale or Cloudflare (ORACLE_SETUP.md step 7)"
echo "  Desktop:   ssh -L 8000:localhost:8000 $RUN_USER@<VM_IP>  →  http://localhost:8000"
echo "======================================================"
