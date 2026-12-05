#!/usr/bin/env bash
# setup-vm.sh — Bootstrap ReelForge on a fresh Linux VM.
# Works on Debian 12/13 and Ubuntu 22.04/24.04, x86_64 (Google Cloud) or
# arm64 (Oracle Ampere A1).
#
# Usage (on the VM):
#   sudo apt-get update && sudo apt-get install -y git
#   sudo git clone https://github.com/<you>/StoicMachine.git /data/reelforge
#   sudo DATA_ROOT=/data bash /data/reelforge/setup-vm.sh
#
# Options (environment variables):
#   DATA_ROOT=/data     a separate data disk, already formatted and mounted.
#                       Docker images/volumes, swap and the project all go
#                       there, so a small boot disk never fills up.
#   PROJECT_DIR=...     install location (default: $DATA_ROOT/reelforge,
#                       or /opt/reelforge without DATA_ROOT)
#   REPO_URL=...        git URL to clone if PROJECT_DIR has no checkout yet
#   SWAP_GB=4           swap file size; 0 to skip
#   OPEN_PORT=1         open TCP 8000 in the VM's iptables (only needed if you
#                       expose the portal publicly instead of using a tunnel)
#
# Safe to re-run: every step checks before it changes anything.
set -euo pipefail

DATA_ROOT="${DATA_ROOT:-}"
DATA_ROOT="${DATA_ROOT%/}"
if [ -n "$DATA_ROOT" ]; then
    PROJECT_DIR="${PROJECT_DIR:-$DATA_ROOT/reelforge}"
else
    PROJECT_DIR="${PROJECT_DIR:-/opt/reelforge}"
fi
REPO_URL="${REPO_URL:-}"
SWAP_GB="${SWAP_GB:-4}"
OPEN_PORT="${OPEN_PORT:-0}"
RUN_USER="${SUDO_USER:-$(logname 2>/dev/null || echo root)}"

say()  { printf '\n\033[1;36m→ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m✗ %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" -eq 0 ] || die "Run with sudo: sudo bash setup-vm.sh"

. /etc/os-release
case "${ID:-}" in
    debian|ubuntu) DISTRO="$ID" ;;
    *) case "${ID_LIKE:-}" in
           *ubuntu*) DISTRO=ubuntu ;;
           *debian*) DISTRO=debian ;;
           *) die "Unsupported OS '${ID:-?}'. Use Debian or Ubuntu." ;;
       esac ;;
esac

echo "======================================================"
echo "  ReelForge VM setup — ${PRETTY_NAME:-$DISTRO} ($(uname -m))"
echo "  project: $PROJECT_DIR   data disk: ${DATA_ROOT:-none}"
echo "======================================================"

# ── 0. Data disk sanity check ─────────────────────────────
if [ -n "$DATA_ROOT" ]; then
    mountpoint -q "$DATA_ROOT" \
        || die "$DATA_ROOT is not a mounted disk. Mount the data disk first (setup guide, 'Mount the data disk')."
fi

# ── 1. Base packages ──────────────────────────────────────
say "Installing base packages"
apt-get update -qq
apt-get install -y -qq ca-certificates curl gnupg git openssl

# ── 2. Point Docker's storage at the data disk (before Docker exists) ──
# Docker keeps volumes etc. under data-root; newer Docker also keeps image
# layers in containerd (/var/lib/containerd). Both must live on the big disk.
if [ -n "$DATA_ROOT" ]; then
    mkdir -p /etc/docker "$DATA_ROOT/docker" "$DATA_ROOT/containerd"
    if [ ! -s /etc/docker/daemon.json ]; then
        printf '{ "data-root": "%s/docker" }\n' "$DATA_ROOT" > /etc/docker/daemon.json
    elif ! grep -q "\"data-root\"" /etc/docker/daemon.json; then
        warn "/etc/docker/daemon.json exists without data-root. Add \"data-root\": \"$DATA_ROOT/docker\" to it."
    fi

    if ! mountpoint -q /var/lib/containerd; then
        if [ -d /var/lib/containerd ] && [ -n "$(ls -A /var/lib/containerd 2>/dev/null)" ]; then
            say "Moving existing containerd data to $DATA_ROOT/containerd"
            systemctl stop docker docker.socket containerd 2>/dev/null || true
            cp -a /var/lib/containerd/. "$DATA_ROOT/containerd/"
            rm -rf /var/lib/containerd
        fi
        mkdir -p /var/lib/containerd
        grep -q " /var/lib/containerd " /etc/fstab \
            || echo "$DATA_ROOT/containerd /var/lib/containerd none bind,nofail,x-systemd.requires-mounts-for=$DATA_ROOT 0 0" >> /etc/fstab
        systemctl daemon-reload
        mount /var/lib/containerd
    fi

    # Never let Docker start before the data disk is mounted (it would
    # silently write to the boot disk instead).
    for unit in docker containerd; do
        mkdir -p "/etc/systemd/system/$unit.service.d"
        printf '[Unit]\nRequiresMountsFor=%s /var/lib/containerd\n' "$DATA_ROOT" \
            > "/etc/systemd/system/$unit.service.d/data-disk.conf"
    done
    systemctl daemon-reload
fi

# ── 3. Docker Engine + Compose plugin (official repo) ─────
if ! command -v docker >/dev/null 2>&1; then
    say "Installing Docker"
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL "https://download.docker.com/linux/$DISTRO/gpg" \
        | gpg --dearmor --yes -o /etc/apt/keyrings/docker.gpg
    chmod a+r /etc/apt/keyrings/docker.gpg
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/$DISTRO ${VERSION_CODENAME} stable" \
        > /etc/apt/sources.list.d/docker.list
    apt-get update -qq
    apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
else
    say "Docker already installed — skipping"
fi
systemctl enable --now containerd docker
systemctl restart docker
if [ "$RUN_USER" != "root" ]; then usermod -aG docker "$RUN_USER" 2>/dev/null || true; fi

if [ -n "$DATA_ROOT" ]; then
    ROOT_DIR="$(docker info --format '{{.DockerRootDir}}' 2>/dev/null || true)"
    [ "$ROOT_DIR" = "$DATA_ROOT/docker" ] \
        || warn "Docker Root Dir is '$ROOT_DIR', expected $DATA_ROOT/docker. Check /etc/docker/daemon.json."
fi

# ── 4. Swap (safety net for the build and peak render RAM) ──
SWAPFILE="${DATA_ROOT:-}/swapfile"
if [ "$SWAP_GB" -gt 0 ] && ! swapon --show=NAME --noheadings | grep -qx "$SWAPFILE"; then
    say "Creating ${SWAP_GB}G swap file at $SWAPFILE"
    [ -f "$SWAPFILE" ] || fallocate -l "${SWAP_GB}G" "$SWAPFILE"
    chmod 600 "$SWAPFILE"
    mkswap "$SWAPFILE" >/dev/null
    swapon "$SWAPFILE"
    grep -q "^$SWAPFILE " /etc/fstab || echo "$SWAPFILE none swap sw,nofail 0 0" >> /etc/fstab
fi

# ── 5. Project checkout ───────────────────────────────────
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
        die "No project at $PROJECT_DIR. Re-run with REPO_URL=<git url>, or run this script from inside a checkout."
    fi
fi
cd "$PROJECT_DIR"
mkdir -p data output stock voices sound portal/dist
chown -R "$RUN_USER":"$RUN_USER" "$PROJECT_DIR"
git config --system --add safe.directory "$PROJECT_DIR" 2>/dev/null || true

# Short, stable path for day-to-day use
if [ "$PROJECT_DIR" != /opt/reelforge ] && [ ! -e /opt/reelforge ]; then
    ln -s "$PROJECT_DIR" /opt/reelforge
fi

# ── 6. .env ───────────────────────────────────────────────
if [ ! -f .env ]; then
    cp .env.example .env
    PW="$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-20)"
    sed -i "s/^PORTAL_PASSWORD=.*/PORTAL_PASSWORD=${PW}/" .env
    chown "$RUN_USER":"$RUN_USER" .env
    chmod 600 .env
    say "Created .env — portal login: admin / ${PW}  (saved in $PROJECT_DIR/.env)"
fi

# ── 7. Optional: open port 8000 in the VM firewall ────────
# Oracle's Ubuntu images REJECT everything except SSH in iptables. Google
# Cloud uses VPC firewall rules instead (create one in the console).
if [ "$OPEN_PORT" = "1" ]; then
    say "Opening TCP 8000 in iptables"
    if command -v iptables >/dev/null 2>&1 && ! iptables -C INPUT -p tcp --dport 8000 -j ACCEPT 2>/dev/null; then
        iptables -I INPUT 1 -m state --state NEW -p tcp --dport 8000 -j ACCEPT
        apt-get install -y -qq iptables-persistent >/dev/null 2>&1 || true
        netfilter-persistent save >/dev/null 2>&1 || true
    fi
    if grep -q '^PORTAL_BIND=' .env; then
        sed -i 's/^PORTAL_BIND=.*/PORTAL_BIND=0.0.0.0/' .env
    else
        printf '\n# Expose the portal publicly (set by setup-vm.sh OPEN_PORT=1)\nPORTAL_BIND=0.0.0.0\n' >> .env
    fi
    # Public port: don't trust X-Forwarded-For from strangers (rate limits)
    if grep -q '^FORWARDED_ALLOW_IPS=' .env; then
        sed -i 's/^FORWARDED_ALLOW_IPS=.*/FORWARDED_ALLOW_IPS=127.0.0.1/' .env
    else
        printf 'FORWARDED_ALLOW_IPS=127.0.0.1\n' >> .env
    fi
    warn "Portal will be public on :8000 over plain HTTP — also allow TCP 8000 in the cloud firewall."
fi

# ── 8. systemd unit: start the stack on boot ──────────────
cat > /etc/systemd/system/reelforge.service <<EOF
[Unit]
Description=ReelForge Video Pipeline
After=docker.service network-online.target
Requires=docker.service
Wants=network-online.target
RequiresMountsFor=$PROJECT_DIR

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

# ── 9. Check the files that are NOT in git ────────────────
say "Checking files that must be copied over manually"
MISSING=0
check() { if [ ! -f "$1" ]; then warn "missing: $1  — $2"; MISSING=1; fi; }
for f in client_secret.json data/yt_token.json; do
    if [ -d "$f" ]; then rm -rf "$f"; warn "removed empty folder $f (Docker made it when the file was missing)"; fi
done
check client_secret.json          "YouTube OAuth client (from Google Cloud Console)"
check data/yt_token.json          "YouTube token (run gen_token.py on your PC, then copy)"
check music.mp3                   "background music (in git — try: git pull)"
check new_music_silent_banner.mp3 "second music track (in git — try: git pull)"
[ -n "$(ls -A stock 2>/dev/null)" ]  || { warn "stock/ is empty — add background images"; MISSING=1; }
ls voices/*.wav >/dev/null 2>&1      || { warn "voices/ has no .wav voice references"; MISSING=1; }

# Docker would create missing bind-mount sources as empty DIRECTORIES,
# which then break the app. Don't start until the files exist.
if [ "$MISSING" = "1" ]; then
    echo ""
    echo "======================================================"
    echo "  Setup done, but files are missing (see above)."
    echo "  Copy them in (setup guide, 'Copy the two secret files'), then:"
    echo "    sudo bash $PROJECT_DIR/setup-vm.sh"
    echo "  That re-check builds and starts it (first build ~10-20 min)."
    echo "======================================================"
    exit 0
fi

say "Building and starting (first build takes ~10-20 min)"
docker compose up -d --build
systemctl start reelforge

echo ""
echo "======================================================"
echo "  ReelForge is running."
echo "  Logs:      cd /opt/reelforge && docker compose logs -f"
echo "  Phone app: sudo bash /opt/reelforge/setup-https.sh <your-name>.duckdns.org"
echo "======================================================"
