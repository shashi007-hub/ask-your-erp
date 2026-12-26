#!/bin/bash
# Runs on the server: updates the site to one commit of main, or puts the previous one back.
# GitHub Actions (.github/workflows/deploy-server.yml) calls it over SSH. Its key is limited to this
# script in authorized_keys (setup-server.sh), so the commit id arrives in SSH_ORIGINAL_COMMAND.
# By hand, as the user "deploy": infra/prod/deploy.sh [commit]
set -euo pipefail

compose() { docker compose -f docker-compose.prod.yml --env-file .env.prod "$@"; }

setting() { sed -n "s/^$1=//p" .env.prod | tail -1; }

healthy() {
  local site port
  site=$(setting SITE_ADDRESS) port=$(setting HTTPS_PORT)
  # -k: only asks "is the app up?". The workflow checks the real certificate from outside.
  for _ in $(seq 30); do
    curl -fsSk -m 5 --resolve "$site:${port:-443}:127.0.0.1" -o /dev/null \
      "https://$site:${port:-443}/api/health" 2>/dev/null && return 0
    sleep 2
  done
  return 1
}

start() { git checkout -q --detach "$1" && compose up -d --build --quiet-pull && healthy; }

main() {
  cd "$(dirname "$(readlink -f "$0")")/../.."
  exec 9>.git/deploy.lock
  flock -w 1800 9 || { echo "Another deployment is still running." >&2; exit 1; }

  git fetch -q origin main
  local target previous
  target="${SSH_ORIGINAL_COMMAND:-${1:-$(git rev-parse origin/main)}}"
  previous=$(git rev-parse HEAD)
  [[ "$target" =~ ^[0-9a-f]{40}$ ]] || { echo "Expected a full commit id." >&2; exit 2; }
  git merge-base --is-ancestor "$target" origin/main 2>/dev/null \
    || { echo "Commit is not on main, refusing." >&2; exit 2; }
  if [ "$target" != "$previous" ] && git merge-base --is-ancestor "$target" "$previous"; then
    echo "A newer commit is already deployed, nothing to do."
    return
  fi

  echo "Deploying ${target:0:7} (now ${previous:0:7})"
  if start "$target"; then
    docker image prune -f >/dev/null
    docker builder prune -f --filter until=168h >/dev/null
    echo "Deployed ${target:0:7}"
    return
  fi
  compose logs --tail 30 backend web || true
  [ "$target" = "$previous" ] && { echo "Deployment failed." >&2; exit 1; }
  echo "Deployment failed, putting ${previous:0:7} back" >&2
  start "$previous" || echo "The previous version did not start either." >&2
  exit 1
}

[ "$(id -u)" -ne 0 ] || { echo "Run as the user deploy: su - deploy" >&2; exit 1; } # root would own new files

# The deployment writes to a file and ignores hangups, so it finishes even if the SSH connection drops;
# half a deployment would leave the site down. Everything is in functions: bash has read them before git
# replaces this file.
log=$(mktemp)
(trap '' HUP && main "$@") >"$log" 2>&1 </dev/null &
worker=$!
tail -n +1 -f --pid="$worker" "$log" &
reader=$!
wait "$worker" && status=0 || status=$?
wait "$reader" || true
rm -f "$log"
exit "$status"
