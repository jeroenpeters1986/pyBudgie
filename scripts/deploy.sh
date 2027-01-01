#!/usr/bin/env bash
# Deploy origin/master to production server
set -euo pipefail

fail() { echo "FOUT: $*" >&2; exit 1; }

cd "$(dirname "$0")/.."
[ -f .env.deploy ] || fail ".env.deploy ontbreekt (kopieer .env.deploy.example, zie README.md)"
source .env.deploy
for var in ALWAYSDATA_TOKEN ALWAYSDATA_ACCOUNT ALWAYSDATA_SITE_ID SSH_TARGET REMOTE_DIR REMOTE_VENV SITE_URL; do
    [ -n "${!var:-}" ] || fail "$var is leeg in .env.deploy"
done

# Only deploy a clean local master that matches origin/master, so the
# tests below run on exactly the commit that goes live
[ "$(git symbolic-ref --short -q HEAD)" = "master" ] || fail "je zit niet op master"
git diff --quiet && git diff --cached --quiet || fail "er zijn niet-gecommitte wijzigingen"
git fetch -q origin master
sha=$(git rev-parse HEAD)
[ "$sha" = "$(git rev-parse origin/master)" ] \
    || fail "lokale master is niet gelijk aan origin/master (eerst pullen of pushen)"

PY=.venv/bin/python
[ -x "$PY" ] || fail "$PY ontbreekt"
echo "==> Packages in .venv controleren"
"$PY" scripts/check_venv.py requirements.txt requirements-dev.txt \
    || fail ".venv wijkt af van de requirements (pip install -r requirements.txt -r requirements-dev.txt)"

# Same checks as CI (.github/workflows/ci.yml)
echo "==> pylama"
.venv/bin/pylama || fail "pylama geeft fouten"
echo "==> Tests"
"$PY" manage.py compilemessages --settings=pybudgie.config.settings_ci >/dev/null
"$PY" manage.py test --noinput --settings=pybudgie.config.settings_ci \
    || fail "tests falen"

echo "==> $sha uitrollen"
ssh "$SSH_TARGET" bash -s -- "$sha" "$REMOTE_DIR" "$REMOTE_VENV" <<'REMOTE'
set -euo pipefail
# REMOTE_DIR and REMOTE_VENV are relative to the home directory on the server
cd ~/"$2"
[ -d .git ] || { echo "FOUT: ~/$2 is nog geen git-checkout (zie README.md)" >&2; exit 1; }
source ~/"$3"/bin/activate

git fetch origin master
git merge --ff-only "$1"
# merge also succeeds when the server is ahead of $1
[ "$(git rev-parse HEAD)" = "$1" ] || { echo "FOUT: server staat niet op $1" >&2; exit 1; }

pip install --no-cache-dir -r requirements.txt
python manage.py migrate --noinput
python manage.py compilemessages
python manage.py collectstatic --noinput

# Save disk space: drop unused translations and timezones
sp=$(python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
for app in admin gis auth humanize admindocs; do
    find "$sp/django/contrib/$app/locale" -mindepth 1 -maxdepth 1 -type d \
        ! -name nl ! -name en ! -name en_GB -exec rm -rf {} +
done
rm -rf "$sp/pytz/zoneinfo/America" "$sp/pytz/zoneinfo/Asia"
REMOTE

echo "==> Site herstarten"
# The token goes through stdin, so it does not show up in the process list
curl -fsS -X POST --basic -K - \
    "https://api.alwaysdata.com/v1/site/$ALWAYSDATA_SITE_ID/restart/" \
    <<< "user = \"$ALWAYSDATA_TOKEN account=$ALWAYSDATA_ACCOUNT:\""

for _ in 1 2 3 4 5 6; do
    sleep 10
    page=$(curl -fsSL -m 20 "$SITE_URL" || true)
    if [[ "$page" == *Gebruikersnaam* ]]; then
        echo "==> Uitgerold: $sha"
        exit 0
    fi
done
fail "$SITE_URL toont na de herstart geen loginpagina"
