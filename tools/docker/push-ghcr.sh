#!/usr/bin/env bash
# Push the flake's docker image (nix build .#docker-image) to ghcr.io with crane.
# No docker daemon needed: crane reads the gzipped docker-archive tarball `nix build` produced.
# Usage: tools/docker/push-ghcr.sh [IMAGE[:TAG]] [tarball]
#   IMAGE defaults to ghcr.io/<repo-owner>/<repo>:latest; tarball defaults to ./result (builds if missing).
#   Token: $GHCR_TOKEN, else $GITHUB_PERSONAL_ACCESS_TOKEN (PAT with write:packages), else ~/.docker/config.json's ghcr.io auth.
#   Auth goes to a temporary DOCKER_CONFIG; the user's ~/.docker/config.json is never modified.
set -euo pipefail
cd "$(dirname "$0")/../.."
URL=$(git remote get-url origin)
# scp-style (git@host:owner/repo) or https-style (https://host/owner/repo)
OWNER=$(sed -n 's#^[^:]*:\([^/]*\)/\([^/]*\)$#\1#p; s#^https\?://[^/]*/\([^/]*\)/\([^/]*\)$#\1#p' <<<"$URL")
REPO=$(sed -n 's#^[^:]*:\([^/]*\)/\([^/]*\)$#\2#p; s#^https\?://[^/]*/\([^/]*\)/\([^/]*\)$#\2#p' <<<"$URL")
REPO=${REPO%.git}
IMAGE=${1:-ghcr.io/$OWNER/$REPO:latest}
TAR=${2:-result}
if [ ! -e "$TAR" ]; then
  TAR=$(nix build .#docker-image --no-link --print-out-paths)
fi
CRANE=$(nix build --no-link --print-out-paths nixpkgs#crane)/bin/crane
TOKEN=${GHCR_TOKEN:-${GITHUB_PERSONAL_ACCESS_TOKEN:-}}
if [ -z "$TOKEN" ] && [ -r "$HOME/.docker/config.json" ]; then
  TOKEN=$(python3 -c "import json,os,base64;print(base64.b64decode(json.load(open(os.path.expanduser('~/.docker/config.json')))['auths']['ghcr.io']['auth']).decode().split(':',1)[1])")
fi
[ -n "$TOKEN" ] || { echo "push-ghcr: set GHCR_TOKEN or GITHUB_PERSONAL_ACCESS_TOKEN (PAT with write:packages)" >&2; exit 2; }
export DOCKER_CONFIG=$(mktemp -d)
trap 'rm -rf "$DOCKER_CONFIG"' EXIT
printf '{"auths":{"ghcr.io":{"auth":"%s"}}}' "$(printf 'celesrenata:%s' "$TOKEN" | base64 -w0)" > "$DOCKER_CONFIG/config.json"
echo "push-ghcr: $TAR -> $IMAGE"
"$CRANE" push "$TAR" "$IMAGE"
echo "push-ghcr: done; digest: $("$CRANE" digest "$IMAGE")"
echo "pull with: docker pull $IMAGE"