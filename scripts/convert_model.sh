#!/usr/bin/env bash
# Convert a Whisper model from Hugging Face (transformers) to CTranslate2 for faster-whisper.
#
#   scripts/convert_model.sh <hf-repo> [name] [quantization]
#
#   scripts/convert_model.sh jacktol/whisper-large-v3-finetuned-for-ATC atc-large-v3
#   scripts/convert_model.sh jlvdoorn/whisper-large-v3-atco2-asr-atcosim atco2-large-v3
#   scripts/convert_model.sh SingularityUS/ATC-whisper-turbo-v1 atc-turbo
#
# The conversion runs in a throwaway container (python:3.13-slim + transformers,
# torch for the CPU and ctranslate2), so these large packages never get into the
# API image. The result lands in the Docker volume of the API (whisper-models) as
# ct2/<name>; use it with ASR_ATC_MODEL=<name> or WHISPER_MODEL=<name>.
# OUTPUT_DIR=/some/host/folder writes to a host folder instead of the volume.
#
# Models that are already in CTranslate2 format (e.g. jacktol/whisper-medium.en-
# fine-tuned-for-ATC-faster-whisper) need no conversion: set the repository name
# directly as ASR_ATC_MODEL.
#
# float16 is the stored format; the CPU loads it with WHISPER_COMPUTE_TYPE=int8.
# Converting a large-v3 model needs about 8 GB of free RAM.
set -euo pipefail

REPO="${1:-}"
if [[ -z "$REPO" || "$REPO" == -h || "$REPO" == --help ]]; then
  sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'
  exit 1
fi
NAME="${2:-$(basename "$REPO" | tr '[:upper:]' '[:lower:]')}"
QUANT="${3:-float16}"
if [[ ! "$NAME" =~ ^[a-z0-9][a-z0-9._-]*$ ]]; then
  echo "Invalid name: $NAME (lower case letters, digits, . _ -)" >&2
  exit 1
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
if [[ -n "${OUTPUT_DIR:-}" ]]; then
  mkdir -p "$OUTPUT_DIR"
  MOUNT="$(cd "$OUTPUT_DIR" && pwd):/models"
  TARGET="/models/$NAME"
else
  VOLUME="$(docker volume ls -q --filter label=com.docker.compose.volume=whisper-models | head -n1)"
  if [[ -z "$VOLUME" ]]; then
    echo "Volume whisper-models not found — start the stack once or set OUTPUT_DIR" >&2
    exit 1
  fi
  MOUNT="$VOLUME:/models"
  TARGET="/models/ct2/$NAME"
fi

echo "Converting $REPO → $TARGET ($QUANT)"
# The API runs as uid 1000 (radiouser): the result must belong to it.
docker run --rm -i \
  -v "$MOUNT" \
  -v "$HERE/convert_model.py:/convert_model.py:ro" \
  -e HF_HOME=/tmp/hf \
  ${HF_TOKEN:+-e HF_TOKEN="$HF_TOKEN"} \
  python:3.13-slim sh -euc "
    pip install --quiet --no-cache-dir --root-user-action=ignore \
      --extra-index-url https://download.pytorch.org/whl/cpu \
      'ctranslate2>=4.6,<5' 'transformers>=4.46,<5' torch huggingface_hub
    mkdir -p \"\$(dirname '$TARGET')\"
    python /convert_model.py '$REPO' --output '$TARGET' --quantization '$QUANT'
    chown -R 1000:1000 \"\$(dirname '$TARGET')\"
  "
echo "Done. Set ASR_ATC_MODEL=${OUTPUT_DIR:+<path to }$NAME${OUTPUT_DIR:+>} and recreate radio-api."
