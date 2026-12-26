#!/bin/bash
# 2. Installs the shared proxy (Caddy) that owns ports 80 and 443. From your own computer:
#      ssh root@<ip> bash -s < infra/server/proxy.sh
# It gets the HTTPS certificates and sends each domain to its app (route.sh). Safe to run again.
set -euo pipefail

install_caddy() {
  export DEBIAN_FRONTEND=noninteractive
  apt-get install -yq curl gnupg debian-keyring debian-archive-keyring apt-transport-https
  local repo=https://dl.cloudsmith.io/public/caddy/stable # Caddy's official repository
  curl -fsSL "$repo/gpg.key" | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -fsSL "$repo/debian.deb.txt" -o /etc/apt/sources.list.d/caddy-stable.list
  chmod 644 /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -q
  apt-get install -yq caddy
}

configure() {
  mkdir -p /etc/caddy/sites
  # By default any user on the server can rewrite Caddy's configuration on localhost:2019.
  # A socket only Caddy can open closes that.
  cat > /etc/caddy/Caddyfile <<'EOF'
{
	admin unix//run/caddy/admin.sock|0600
}
import sites/*.caddy
EOF
  mkdir -p /etc/systemd/system/caddy.service.d
  printf '[Service]\nRuntimeDirectory=caddy\nRuntimeDirectoryMode=0700\n' \
    > /etc/systemd/system/caddy.service.d/admin-socket.conf
  systemctl daemon-reload
  systemctl enable caddy
  systemctl restart caddy
}

main() {
  [ "$(id -u)" -eq 0 ] || { echo "Run as root." >&2; exit 1; }
  install_caddy
  configure
  echo "Done. Add domains with route.sh."
}

main "$@" </dev/null
