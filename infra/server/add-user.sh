#!/bin/bash
# 4. Gives another person their own account on this server. From your own computer:
#      ssh root@<ip> bash -s -- alice '"ssh-ed25519 AAAA... alice"' < infra/server/add-user.sh
# No sudo and no Docker: either one would let them read every secret here. They run their app as a user
# service on a port of 127.0.0.1, and route.sh sends their domain to it. At most 2 GB and 2 cores.
set -euo pipefail

fail() { echo "$1" >&2; exit 1; }

main() {
  [ "$(id -u)" -eq 0 ] || fail "Run as root."
  local name=${1:-} key=${2:-} id
  [[ "$name" =~ ^[a-z][a-z0-9-]{1,30}$ ]] || fail "usage: add-user.sh <name> \"<their ssh-ed25519 public key>\""
  [[ "$key" == ssh-ed25519\ * && "$key" != *$'\n'* ]] || fail "Expected one ssh-ed25519 public key."
  [ "$name" != deploy ] || fail "deploy is reserved for the site (infra/prod/setup-server.sh)."
  if id "$name" >/dev/null 2>&1; then
    [ "$(id -u "$name")" -ge 1000 ] || fail "$name is a system account."
  else
    adduser --disabled-password --gecos "" "$name"
  fi
  chmod 750 "/home/$name"
  install -d -m 700 -o "$name" -g "$name" "/home/$name/.ssh"
  touch "/home/$name/.ssh/authorized_keys"
  grep -qxF "$key" "/home/$name/.ssh/authorized_keys" || echo "$key" >> "/home/$name/.ssh/authorized_keys"
  chown "$name:$name" "/home/$name/.ssh/authorized_keys"
  chmod 600 "/home/$name/.ssh/authorized_keys"

  id=$(id -u "$name")
  mkdir -p "/etc/systemd/system/user-$id.slice.d"
  printf '[Slice]\nMemoryMax=2G\nCPUQuota=200%%\nTasksMax=1000\n' > "/etc/systemd/system/user-$id.slice.d/limits.conf"
  systemctl daemon-reload
  loginctl enable-linger "$name" # their services keep running when they log out
  echo "Done. $name can log in with: ssh $name@<ip>"
}

main "$@" </dev/null
