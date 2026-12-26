#!/bin/sh
# Writes .env.prod with fresh random secrets. Usage: infra/prod/new-env.sh example.com/askyourerp
# Then add SARVAM_API_KEY to the file yourself. Never commit it (.gitignore covers .env.*).
set -eu
SITE="${1:?usage: infra/prod/new-env.sh <domain>[/path]}"
DOMAIN="${SITE%%/*}"
BASE_PATH="${SITE#"$DOMAIN"}"; BASE_PATH="${BASE_PATH%/}/"
cd "$(dirname "$0")/../.."
[ -e .env.prod ] && { echo ".env.prod already exists; its passwords are in use, so not replacing it." >&2; exit 1; }
umask 077
secret() { openssl rand -hex "$1"; }
cat > .env.prod <<EOF
SITE_DOMAIN=$DOMAIN
BASE_PATH=$BASE_PATH
SARVAM_API_KEY=
SESSION_SECRET=$(secret 32)
ADMIN_USERNAME=admin
ADMIN_PASSWORD=$(secret 12)
APP_DB_PASSWORD=$(secret 20)
ERP_DB_ADMIN_PASSWORD=$(secret 20)
ERP_DB_READONLY_PASSWORD=$(secret 20)
MONTHLY_BUDGET_INR=500
DAILY_BUDGET_INR=50
QUESTIONS_PER_DAY_PER_IP=30
EOF
echo "Wrote .env.prod. Next: put your key in SARVAM_API_KEY."
