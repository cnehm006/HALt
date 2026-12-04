#!/usr/bin/env bash
set -euo pipefail
image="${1:-halt:ci}"
name="halt-check-${RANDOM}-${RANDOM}"
cleanup() { docker logs "$name" 2>&1 || true; docker rm -f "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT
docker run --detach --name "$name" "$image"
for attempt in $(seq 1 30); do
  if docker exec "$name" python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/state', timeout=2)"; then
    docker exec "$name" python -m pytest python/tests -v
    exit 0
  fi
  sleep 1
done
echo 'Container did not become ready' >&2
exit 1
