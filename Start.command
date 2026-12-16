#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if command -v colima >/dev/null; then
  colima status >/dev/null 2>&1 || colima start
  export DOCKER_CONTEXT=colima
fi
docker compose up --build -d
for i in {1..45}; do
  if curl -fsS http://127.0.0.1:8765/api/session >/dev/null 2>&1; then
    open http://127.0.0.1:8765
    exit 0
  fi
  sleep 1
done
docker compose logs --tail 20
exit 1
