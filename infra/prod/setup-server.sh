#!/bin/bash
# Run once on a new Ubuntu 24.04 server, as root, from the repository cloned to /opt/ask-your-erp:
#   infra/prod/setup-server.sh "ssh-ed25519 AAAA... deploy"
# Installs Docker, turns off password logins and creates the user "deploy", who owns the site. The given
# public key (GitHub Actions) can run deploy.sh and nothing else. Safe to run again.
set -euo pipefail

fail() { echo "$1" >&2; exit 1; }

KEY="${1:?usage: infra/prod/setup-server.sh \"<public key for GitHub Actions>\"}"
[[ "$KEY" == ssh-ed25519\ * && "$KEY" != *$'\n'* ]] || fail "Expected one ssh-ed25519 public key."
[ "$(id -u)" -eq 0 ] || fail "Run as root, or with sudo."
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
ADMIN_KEYS="$(getent passwd "${SUDO_USER:-root}" | cut -d: -f6)/.ssh/authorized_keys"
# Checked before anything changes: without a key, turning passwords off would lock the owner out.
grep -qE '^(ssh-|ecdsa-|sk-)' "$ADMIN_KEYS" 2>/dev/null \
  || fail "No SSH key in $ADMIN_KEYS. On your own computer run: ssh-copy-id ${SUDO_USER:-root}@<server>"

apt-get update -q
DEBIAN_FRONTEND=noninteractive apt-get install -yq \
  docker.io docker-buildx docker-compose-v2 git curl openssl unattended-upgrades
systemctl enable --now docker

id deploy >/dev/null 2>&1 || adduser --disabled-password --gecos "" deploy
usermod -aG docker deploy
chown -R deploy:deploy "$REPO"
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
printf 'restrict,command="%s/infra/prod/deploy.sh" %s\n' "$REPO" "$KEY" > /home/deploy/.ssh/authorized_keys
chown deploy:deploy /home/deploy/.ssh/authorized_keys
chmod 600 /home/deploy/.ssh/authorized_keys

# 00-: sshd keeps the first value it reads, and the provider's own file may allow passwords.
printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n' \
  > /etc/ssh/sshd_config.d/00-keys-only.conf
sshd -t
systemctl reload ssh

echo "Done. Password logins are off: before you close this window, check in a second one that you can log in."
