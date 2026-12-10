#!/usr/bin/env bash
# Run ON the EC2 host, interactively (Session Manager):  sudo bash set-admin-password.sh
# Sets the admin username + password (typed here, hidden, never stored in plain text),
# turns on the public "find yourself" search and the single-admin review settings, and
# restarts the backend. Re-run it any time to change the password.
set -euo pipefail

APP=/opt/face-search
ENV="$APP/backend.env"
[ -f "$ENV" ] || { echo "Missing $ENV. Run make-backend-env.sh first."; exit 1; }
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }

read -r -p "Admin username [admin]: " USERNAME
USERNAME=${USERNAME:-admin}
[[ "$USERNAME" =~ ^[A-Za-z0-9._-]{3,40}$ ]] || { echo "Username: 3-40 letters, digits, . _ -"; exit 1; }
read -r -s -p "Admin password (min 10 characters, hidden): " PW; echo
read -r -s -p "Repeat the password: " PW2; echo
[ "$PW" = "$PW2" ] || { echo "Passwords differ."; exit 1; }
[ "${#PW}" -ge 10 ] || { echo "Use at least 10 characters."; exit 1; }

# scrypt hash, same format as app/services/passwords.py (no "$" or "=", safe in an env file)
HASH=$(PW="$PW" python3 - <<'PY'
import base64, hashlib, os
b = lambda x: base64.urlsafe_b64encode(x).decode().rstrip("=")
salt = os.urandom(16)
dk = hashlib.scrypt(os.environ["PW"].encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
print(f"scrypt:{2**14}:8:1:{b(salt)}:{b(dk)}")
PY
)
unset PW PW2

cp -p "$ENV" "$ENV.bak-$(date +%Y%m%d%H%M%S)"
# Drop the settings this script owns, then write them fresh.
sed -i -E '/^(ADMIN_USERNAME|ADMIN_PASSWORD_HASH|PUBLIC_SEARCH_ENABLED|TRUST_PROXY_HEADERS|REQUIRE_INDEX_REVIEW|REQUIRE_SEARCH_REVIEW|ALLOW_SELF_REVIEW|API_KEYS|ALLOWED_ROLE_BUNDLES)=/d' "$ENV"
umask 077
cat >> "$ENV" <<EOT
ADMIN_USERNAME=$USERNAME
ADMIN_PASSWORD_HASH=$HASH
PUBLIC_SEARCH_ENABLED=true
TRUST_PROXY_HEADERS=true
REQUIRE_INDEX_REVIEW=false
REQUIRE_SEARCH_REVIEW=false
ALLOW_SELF_REVIEW=true
API_KEYS=
EOT
chmod 600 "$ENV"

cd "$APP/repo"
docker compose --project-name face-search --env-file "$APP/stack.env" -f infra/docker-compose.prod.yml up -d --force-recreate backend

echo
echo "Done. Admin sign-in: https://$(grep ^SITE_ADDRESS "$APP/stack.env" | cut -d= -f2)/signin"
echo "Next: sign in, open Admin, and approve the configuration once (the review settings changed)."
echo "Old API keys were switched off (API_KEYS is now empty). Backup: $ENV.bak-*"
