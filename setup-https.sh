#!/usr/bin/env bash
# setup-https.sh — Put the ReelForge portal on HTTPS with Caddy + Let's Encrypt.
#
# Usage (on the VM, after setup-vm.sh):
#   sudo bash /opt/reelforge/setup-https.sh silenor.duckdns.org
#
# Before running:
#   - the domain must point at this VM's public IP (DuckDNS: set the IP on duckdns.org)
#   - ports 80 and 443 must be open in the cloud firewall
#     (Google Cloud: "Allow HTTP/HTTPS traffic" on the VM)
#
# Safe to re-run, e.g. with a new domain.
set -euo pipefail

DOMAIN="${1:-}"
PROJECT_DIR="${PROJECT_DIR:-/opt/reelforge}"

say()  { printf '\n\033[1;36m→ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m✗ %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" -eq 0 ] || die "Run with sudo: sudo bash setup-https.sh <domain>"
[ -n "$DOMAIN" ] || die "Usage: sudo bash setup-https.sh <domain>   e.g. silenor.duckdns.org"
DOMAIN="${DOMAIN#https://}"; DOMAIN="${DOMAIN#http://}"; DOMAIN="${DOMAIN%%/*}"
[ -f "$PROJECT_DIR/.env" ] || die "No $PROJECT_DIR/.env. Run setup-vm.sh first."

# ── 1. Does the domain point here? ────────────────────────
say "Checking that $DOMAIN points at this VM"
MY_IP="$(curl -fsS -4 --max-time 10 https://api.ipify.org || true)"
DNS_IP="$(getent ahostsv4 "$DOMAIN" | awk 'NR==1{print $1}' || true)"
echo "  this VM: ${MY_IP:-unknown}   $DOMAIN: ${DNS_IP:-not found}"
if [ -z "$DNS_IP" ]; then
    die "$DOMAIN doesn't resolve yet. Set its IP to ${MY_IP:-the external IP of this VM} and try again in a minute."
elif [ -n "$MY_IP" ] && [ "$DNS_IP" != "$MY_IP" ]; then
    die "$DOMAIN points at $DNS_IP, but this VM is $MY_IP. Update the IP and try again in a minute."
fi

# ── 2. Caddy ──────────────────────────────────────────────
if ! command -v caddy >/dev/null 2>&1; then
    say "Installing Caddy"
    apt-get update -qq
    apt-get install -y -qq caddy
fi

say "Writing /etc/caddy/Caddyfile"
cat > /etc/caddy/Caddyfile <<EOF
# Managed by setup-https.sh. HTTPS certificate is automatic (Let's Encrypt).
$DOMAIN {
    encode gzip
    reverse_proxy 127.0.0.1:8000
    header {
        Strict-Transport-Security "max-age=31536000"
        X-Content-Type-Options nosniff
        Referrer-Policy same-origin
        -Server
    }
}
EOF
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null
systemctl enable caddy >/dev/null 2>&1
systemctl restart caddy

# ── 3. Tell the app its public address ────────────────────
say "Setting PORTAL_PUBLIC_URL in .env"
ENV="$PROJECT_DIR/.env"
if grep -q '^PORTAL_PUBLIC_URL=' "$ENV"; then
    sed -i "s|^PORTAL_PUBLIC_URL=.*|PORTAL_PUBLIC_URL=https://$DOMAIN|" "$ENV"
else
    printf '\nPORTAL_PUBLIC_URL=https://%s\n' "$DOMAIN" >> "$ENV"
fi
(cd "$PROJECT_DIR" && docker compose up -d >/dev/null)

# ── 4. Wait for the certificate ───────────────────────────
say "Getting the certificate (up to a minute)"
for i in $(seq 1 30); do
    if curl -fsS --max-time 5 "https://$DOMAIN/health" >/dev/null 2>&1; then
        echo ""
        echo "======================================================"
        echo "  Portal is live:  https://$DOMAIN"
        echo "  Log in with admin + PORTAL_PASSWORD from $ENV"
        echo "======================================================"
        exit 0
    fi
    sleep 2
done

warn "https://$DOMAIN isn't answering yet. Check:"
echo "  - ports 80 and 443 are allowed in the cloud firewall"
echo "  - logs: sudo journalctl -u caddy --no-pager -n 50"
exit 1
