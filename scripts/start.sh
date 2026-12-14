#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"
ace="$project_root/.tools/bin/acemusic"
[[ -x "$ace" ]] || { echo 'Run bash scripts/setup.sh first.' >&2; exit 1; }
export ACE_MUSIC_URL='http://127.0.0.1:23765'
export ACEMUSIC_HOST="$ACE_MUSIC_URL"
"$ace" service start --port 23765 --models "$project_root/.runtime/data/acemusic/models" --out "$project_root/outputs/linux" --precision int4 --staged
exec python3 app.py --port "${1:-8765}"
