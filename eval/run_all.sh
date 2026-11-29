#!/usr/bin/env bash
# runs the eval at three chunk sizes, each from an empty database
set -euo pipefail
cd "$(dirname "$0")/.."

for size in 250 500 1000; do
  docker compose down -v
  CHUNK_SIZE_CHARS=$size CHUNK_OVERLAP_CHARS=$((size / 10)) docker compose up -d
  sleep 30
  python eval/run_eval.py --label "chunk$size"
done

# back to the default settings
docker compose down -v
docker compose up -d