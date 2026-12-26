#!/bin/bash
# 3. Sends a domain, or one path of it, to an app on this server. From your own computer:
#      ssh root@<ip> bash -s -- example.com/app 8100 < infra/server/route.sh   # one path -> port 8100
#      ssh root@<ip> bash -s -- example.com /app/    < infra/server/route.sh   # front page -> /app/
#      ssh root@<ip> bash -s -- example.org 3000     < infra/server/route.sh   # whole domain -> port 3000
#      ssh root@<ip> bash -s -- example.com page     < infra/server/route.sh   # front page -> /srv/www/example.com/index.html
# An app behind a path sees requests without that path. Apps must listen on 127.0.0.1. Running it again
# with the same address replaces that route. To remove one, delete its file and reload Caddy.
set -euo pipefail

SITES=/etc/caddy/sites
fail() { echo "$1" >&2; exit 1; }

rule() { # path target domain
  local path=$1 target=$2 domain=$3
  if [ "$target" = page ]; then
    printf 'handle / {\n\troot * /srv/www/%s\n\theader X-Content-Type-Options nosniff\n\theader X-Frame-Options DENY\n\tfile_server\n}\n' "$domain"
  elif [[ "$target" == /* ]]; then
    printf 'handle / {\n\tredir * %s 302\n}\n' "$target"
  elif [ -z "$path" ]; then
    printf 'handle {\n\treverse_proxy 127.0.0.1:%s\n}\n' "$target"
  else
    printf 'redir %s %s/ 308\nhandle_path %s/* {\n\treverse_proxy 127.0.0.1:%s\n}\n' \
      "$path" "$path" "$path" "$target"
  fi
}

main() {
  [ "$(id -u)" -eq 0 ] || fail "Run as root."
  [ $# -eq 2 ] || fail "usage: route.sh <domain>[/path] <port | /path/ to redirect the front page to | page>"
  local domain=${1%%/*} path="" target=$2 name file backup
  [[ "$1" == */* ]] && path="/${1#*/}" && path=${path%/}
  [[ "$domain" =~ ^[a-z0-9-]+(\.[a-z0-9-]+)+$ ]] || fail "Not a domain: $domain"
  [[ "$path" =~ ^(/[A-Za-z0-9_-]+)?$ ]] || fail "The path must be one word, like /app"
  [[ "$target" =~ ^(/([A-Za-z0-9_-]+/)+|[0-9]{4,5}|page)$ ]] || fail "Not a port (1024 or higher), /path/ or page: $target"
  [[ ! "$target" =~ ^[0-9]+$ && -n "$path" ]] && fail "Only the front page can redirect or be a page."

  # One file per domain, which includes one file per route.
  mkdir -p "$SITES/$domain"
  printf '%s {\n\timport %s/*.route\n\thandle {\n\t\trespond "Not found" 404\n\t}\n}\n' "$domain" "$domain" \
    > "$SITES/$domain.caddy"
  name=${path#/}
  [[ "$target" =~ ^[0-9]+$ ]] || name=_front
  [ "$target" != page ] || install -d -m 755 /srv/www "/srv/www/$domain"
  file="$SITES/$domain/${name:-_all}.route" backup=$(mktemp)
  [ ! -e "$file" ] || cp "$file" "$backup"
  rule "$path" "$target" "$domain" > "$file"

  if ! caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>"$backup.log"; then
    if [ -s "$backup" ]; then cp "$backup" "$file"; else rm -f "$file"; fi
    tail -3 "$backup.log" >&2
    fail "Caddy refused this route; nothing changed."
  fi
  systemctl reload caddy
  rm -f "$backup" "$backup.log"
  echo "$1 -> $target. The certificate is created once the domain's A record points here."
}

main "$@" </dev/null
