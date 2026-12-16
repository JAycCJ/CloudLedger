#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if command -v colima >/dev/null; then
  export DOCKER_CONTEXT=colima
fi
docker compose stop -t 3
