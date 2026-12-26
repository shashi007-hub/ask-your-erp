#!/bin/bash
# 1. Hardens a new Ubuntu 24.04 server. Nothing to copy, run it from your own computer:
#      ssh root@<ip> bash -s < infra/server/harden.sh
# Key-only SSH, a firewall (22, 80, 443), automatic security updates and swap. Safe to run again.
set -euo pipefail

fail() { echo "$1" >&2; exit 1; }

check() {
  [ "$(id -u)" -eq 0 ] || fail "Run as root."
  # Before anything changes: without a key, turning passwords off would lock the owner out.
  grep -qE '^(ssh-|ecdsa-|sk-)' /root/.ssh/authorized_keys 2>/dev/null \
    || fail "No SSH key on this server yet. On your own computer run: ssh-copy-id root@<ip>"
}

updates() {
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q
  apt-get upgrade -yq
  apt-get install -yq unattended-upgrades ufw curl
  # Also Caddy's repository (proxy.sh). Kernel updates need a restart: at 04:00, and only when needed.
  cat > /etc/apt/apt.conf.d/52server <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Origins-Pattern { "site=dl.cloudsmith.io"; };
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "04:00";
EOF
}

ssh_keys_only() {
  # 00-: sshd keeps the first value it reads, and the provider's own file may allow passwords.
  cat > /etc/ssh/sshd_config.d/00-keys-only.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
X11Forwarding no
EOF
  sshd -t
  systemctl reload ssh
}

firewall() {
  # Docker's published ports bypass ufw, so apps must publish on 127.0.0.1 only.
  local port
  for port in $(sshd -T | awk '$1 == "port" {print $2}') 80 443; do ufw allow "$port/tcp" >/dev/null; done
  ufw default deny incoming >/dev/null
  ufw --force enable
}

swap() { # building the app needs more memory for a short time
  [ -z "$(swapon --show --noheadings)" ] || return 0
  fallocate -l 4G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
}

main() {
  check
  updates
  ssh_keys_only
  firewall
  swap
  echo "Done. Keep this window open and check in a second one that 'ssh root@<ip>' still works."
  [ ! -e /var/run/reboot-required ] || echo "An update needs a restart: run 'reboot' when convenient."
}

main "$@" </dev/null # the script itself arrives on stdin: do not let apt read it
