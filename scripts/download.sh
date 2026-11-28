#!/usr/bin/env bash
# Download the pinned nebius/SWE-agent-trajectories parquet shards and verify sha256.
set -euo pipefail
REV=68195a1450865274106246d0d0296a1d6807b88e
BASE="https://huggingface.co/datasets/nebius/SWE-agent-trajectories/resolve/${REV}/data"
DEST="${1:-data/raw}"
mkdir -p "$DEST"
here="$(cd "$(dirname "$0")" && pwd)"
while read -r sha name; do
  [ -z "$name" ] && continue
  f="$DEST/$name"
  if [ -f "$f" ] && [ "$(shasum -a 256 "$f" | cut -d' ' -f1)" = "$sha" ]; then
    echo "ok (cached) $name"; continue
  fi
  echo "downloading $name"
  curl -fsSL --retry 3 -o "$f.part" "$BASE/$name"
  got="$(shasum -a 256 "$f.part" | cut -d' ' -f1)"
  if [ "$got" != "$sha" ]; then echo "sha256 mismatch for $name: $got" >&2; exit 1; fi
  mv "$f.part" "$f"
done < "$here/shards.sha256"
echo "all shards verified"
