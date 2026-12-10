#!/usr/bin/env bash
# Run scripts/benchmark_asr.py in a one-off container of the API image.
#
#   scripts/benchmark_asr.sh sample --count 30 --frequency 118.1
#   scripts/benchmark_asr.sh run --models small,jacktol/whisper-medium.en-fine-tuned-for-ATC-faster-whisper
#   scripts/benchmark_asr.sh run --help
#
# The running radio-api container is not touched (no restart, an SDR session
# keeps running). The one-off container uses the same image, environment,
# model volume and recordings; benchmark/ is mounted from the repository.
# Whisper on the CPU competes with the live transcription: --threads limits it.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p benchmark/data benchmark/results
exec docker compose run --rm --no-deps -T \
  -v "$PWD/benchmark:/app/benchmark" \
  -v "$PWD/scripts/benchmark_asr.py:/app/scripts/benchmark_asr.py:ro" \
  radio-api python scripts/benchmark_asr.py "$@"
