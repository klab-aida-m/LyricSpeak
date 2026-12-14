#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"
command -v python3 >/dev/null || { echo 'Install Python 3.10+ first.' >&2; exit 1; }
command -v curl >/dev/null || { echo 'Install curl first.' >&2; exit 1; }
[[ "$(uname -m)" == x86_64 ]] || { echo 'This setup script requires x86_64 Linux / WSL.' >&2; exit 1; }
mkdir -p .tools/bin
ace="$project_root/.tools/bin/acemusic"
export UV_CACHE_DIR="$project_root/.runtime/uv-cache-linux"
if [[ ! -x "$ace" ]]; then
  base='https://github.com/ACE-Music/ACE-Music-V1-Flash/releases/download/v0.1.2'
  archive='.tools/bin/acemusic-linux-x86_64.tar.gz'
  curl -fL --retry 3 "$base/acemusic-linux-x86_64.tar.gz" -o "$archive"
  curl -fL --retry 3 "$base/acemusic-linux-x86_64.tar.gz.sha256" -o "$archive.sha256"
  expected="$(awk 'NR == 1 { print $1 }' "$archive.sha256")"
  actual="$(sha256sum "$archive" | awk '{print $1}')"
  [[ "$expected" == "$actual" ]] || { echo 'ACE Music archive checksum mismatch.' >&2; exit 1; }
  tar -xOf "$archive" acemusic > "$ace"
  chmod 755 "$ace"
  "$ace" --version
fi
"$ace" setup --models "$project_root/.runtime/data/acemusic/models" --precision int4
"$ace" download --models "$project_root/.runtime/data/acemusic/models" --precision int4
echo 'Setup complete. Run: bash scripts/start.sh'
