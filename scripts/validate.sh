#!/usr/bin/env bash
# Lint the app with Umbrel's App Store linter and check that Docker Compose accepts it.
# Needs gh, node, npm and docker.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
# Commit of getumbrel/umbrel-apps whose .tools/lint-apps.mjs checks App Store submissions
umbrel_apps=bff5358fe4df365fdea8e1ff31c14e009b2249c8

tools="$(mktemp -d)"
trap 'rm -rf "$tools"' EXIT
mkdir "$tools/.tools"
for file in .tools/lint-apps.mjs package.json package-lock.json; do
  gh api "repos/getumbrel/umbrel-apps/contents/$file?ref=$umbrel_apps" \
    -H "Accept: application/vnd.github.raw" > "$tools/$file"
done
npm ci --prefix "$tools" --ignore-scripts --no-audit --no-fund
node "$tools/.tools/lint-apps.mjs" --root "$root" --all --check-images

# umbrelOS sets these when it starts the app
export APP_DATA_DIR=/app-data
while read -r variable; do
  export "$variable=dummy"
done < <(grep -o '^export APP_[A-Z0-9_]*' "$root/opentubex-web/exports.sh" | cut -d' ' -f2)
# umbrelOS adds the image and the rest of app_proxy from its own compose file
printf 'services:\n  app_proxy:\n    image: app-proxy\n' > "$tools/app-proxy.yml"
docker compose --file "$root/opentubex-web/docker-compose.yml" --file "$tools/app-proxy.yml" config --quiet
