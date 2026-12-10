#!/usr/bin/env python3
"""
Convert a Whisper model from the Hugging Face hub (transformers format) to
CTranslate2 for faster-whisper.

Runs inside the throwaway container of scripts/convert_model.sh (needs
ctranslate2, transformers, torch and huggingface_hub), not in the API image.

    python convert_model.py jacktol/whisper-large-v3-finetuned-for-ATC --output /models/ct2/atc-large-v3

Fine-tuned repositories often lack tokenizer.json or preprocessor_config.json.
faster-whisper then falls back to the 80-mel tokenizer of whisper-tiny, which
breaks large-v3 derivatives (128 mel bins). Missing files are therefore taken
from the base model (--base, default: guessed from num_mel_bins), and the
result is checked: feature_size in preprocessor_config.json must equal
num_mel_bins of the model.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

COPY_FILES = ['tokenizer.json', 'preprocessor_config.json']


def guess_base(num_mel_bins: int, vocab_size: int) -> str:
    if num_mel_bins == 128:
        return 'openai/whisper-large-v3'
    return 'openai/whisper-medium.en' if vocab_size < 51865 else 'openai/whisper-medium'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('repo', help='Hugging Face repository (transformers Whisper model)')
    parser.add_argument('--output', required=True, help='Target folder (must not exist)')
    parser.add_argument('--quantization', default='float16',
                        help='Stored weights (float16 = GPU; CPU loads it as int8 with WHISPER_COMPUTE_TYPE=int8)')
    parser.add_argument('--base', help='Repository to take missing tokenizer/preprocessor files from')
    parser.add_argument('--revision', help='Branch, tag or commit of the repository')
    args = parser.parse_args()

    from huggingface_hub import hf_hub_download, list_repo_files

    if os.path.exists(args.output):
        print(f"{args.output} exists already — remove it first", file=sys.stderr)
        return 1
    files = set(list_repo_files(args.repo, revision=args.revision))
    with open(hf_hub_download(args.repo, 'config.json', revision=args.revision)) as f:
        model_config = json.load(f)
    mels = int(model_config.get('num_mel_bins', 80))
    base = args.base or guess_base(mels, int(model_config.get('vocab_size', 51865)))
    print(f"{args.repo}: num_mel_bins={mels}, files from {base} where missing")

    present = [name for name in COPY_FILES if name in files]
    cmd = ['ct2-transformers-converter', '--model', args.repo, '--output_dir', args.output,
           '--quantization', args.quantization]
    if present:
        cmd += ['--copy_files', *present]
    if args.revision:
        cmd += ['--revision', args.revision]
    print('$', ' '.join(cmd))
    result = subprocess.run(cmd)
    if result.returncode != 0:
        return result.returncode
    for name in COPY_FILES:
        if name not in present:
            print(f"  {name} missing in {args.repo} → copied from {base}")
            shutil.copy(hf_hub_download(base, name), os.path.join(args.output, name))

    with open(os.path.join(args.output, 'preprocessor_config.json')) as f:
        feature_size = int(json.load(f).get('feature_size', 80))
    if feature_size != mels:
        print(f"ERROR: preprocessor_config.json has feature_size={feature_size}, the model needs {mels}",
              file=sys.stderr)
        return 1
    print(f"OK: {args.output} ({mels} mel bins, {args.quantization})")
    return 0


if __name__ == '__main__':
    sys.exit(main())
