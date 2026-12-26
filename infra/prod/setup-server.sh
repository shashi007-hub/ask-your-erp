#!/bin/bash
# Run once on a new Ubuntu 24.04 server, as root, from the repository cloned to /opt/ask-your-erp:
#   infra/prod/setup-server.sh "ssh-ed25519 AAAA... deploy"
# Installs Docker and creates the user "deploy", who owns the site. The given public key (GitHub Actions)
# can run deploy.sh and nothing else. Run infra/server/harden.sh first. Safe to run again.
set -euo pipefail

fail() { echo "$1" >&2; exit 1; }

KEY="${1:?usage: infra/prod/setup-server.sh \"<public key for GitHub Actions>\"}"
[[ "$KEY" == ssh-ed25519\ * && "$KEY" != *$'\n'* ]] || fail "Expected one ssh-ed25519 public key."
[ "$(id -u)" -eq 0 ] || fail "Run as root, or with sudo."
REPO="$(cd "$(dirname "$0")/../.." && pwd)"

apt-get update -q
DEBIAN_FRONTEND=noninteractive apt-get install -yq \
  docker.io docker-buildx docker-compose-v2 git curl openssl
systemctl enable --now docker

id deploy >/dev/null 2>&1 || adduser --disabled-password --gecos "" deploy
usermod -aG docker deploy
chown -R deploy:deploy "$REPO"
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
printf 'restrict,command="%s/infra/prod/deploy.sh" %s\n' "$REPO" "$KEY" > /home/deploy/.ssh/authorized_keys
chown deploy:deploy /home/deploy/.ssh/authorized_keys
chmod 600 /home/deploy/.ssh/authorized_keys

echo "Done. Next: su - deploy"
