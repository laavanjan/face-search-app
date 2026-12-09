#!/usr/bin/env bash
# Run ON the EC2 host, interactively (Session Manager):  sudo bash make-backend-env.sh
# Creates /opt/face-search/backend.env with production settings, generating the API
# tokens and encryption key. Prompts for the AWS key; the secret is not echoed.
set -euo pipefail

OUT=/opt/face-search/backend.env
BUCKET="${S3_BUCKET_NAME:-face-search-app-laavanjan}"
REGION="${AWS_REGION:-us-east-1}"

if [ -f "$OUT" ]; then
  echo "$OUT already exists. Delete it first if you want to regenerate."; exit 1
fi

read -r -p "AWS access key ID: " AK
read -r -s -p "AWS secret access key (hidden): " SK; echo
[ -n "$AK" ] && [ -n "$SK" ] || { echo "Both values are required."; exit 1; }

gen()  { python3 -c "import secrets; print(secrets.token_urlsafe(32))"; }
hash() { printf '%s' "$1" | sha256sum | cut -d' ' -f1; }

ADMIN=$(gen); REVIEWER=$(gen); OPERATOR=$(gen); ENC=$(gen)

umask 077
cat > "$OUT" <<EOF
AWS_ACCESS_KEY_ID=$AK
AWS_SECRET_ACCESS_KEY=$SK
AWS_REGION=$REGION
S3_BUCKET_NAME=$BUCKET
API_KEYS=admin:admin:sha256:$(hash "$ADMIN"),reviewer:reviewer:sha256:$(hash "$REVIEWER"),operator:operator:sha256:$(hash "$OPERATOR")
DATA_ENCRYPTION_KEY=$ENC
EOF
chmod 600 "$OUT"

echo
echo "Wrote $OUT"
echo "Sign-in tokens (shown ONCE, save them in your password manager):"
echo "  admin    : $ADMIN"
echo "  reviewer : $REVIEWER"
echo "  operator : $OPERATOR"
