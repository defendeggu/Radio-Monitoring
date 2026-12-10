#!/usr/bin/env python3
"""
Benchmark Whisper models on your own ATC recordings.

    benchmark/data/<name>.wav   audio (any format PyAV reads)
    benchmark/data/<name>.txt   what was really said (reference, written by hand)

Every model runs in these variants:

    legacy        today's default path: language auto, no preprocessing/guard
    atc           ATC profile: preprocessing + prompt/hotwords
    atc-noprompt  ATC profile without prompt and hotwords
    atc-raw       ATC profile without preprocessing
    atc-raw-noprompt

Metrics: WER and CER (after radiomoni.asr.textnorm), error rate of number
and call sign tokens, real-time factor (processing time / audio time), RAM
(peak RSS above the level before loading) and VRAM (nvidia-smi, if present).
Results: benchmark/results/<timestamp>.md (table), .csv and _files.csv (each
transcript).

Runs inside the API image (scripts/benchmark_asr.sh). Examples:

    benchmark_asr.py run --models small,jacktol/whisper-medium.en-fine-tuned-for-ATC-faster-whisper
    benchmark_asr.py run --models small --variants legacy,atc --limit 20 --threads 4
    benchmark_asr.py sample --count 50 --frequency 118.1     # copy recordings + empty .txt to fill in
"""

import argparse
import csv
import gc
import glob
import logging
import os
import random
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from radiomoni.asr import textnorm  # noqa: E402
from radiomoni.asr.preprocess import load_audio  # noqa: E402
from radiomoni.asr.profile import AtcProfile, atc_profile  # noqa: E402

logger = logging.getLogger('benchmark_asr')

AUDIO_EXTENSIONS = ('.wav', '.mp3', '.flac', '.ogg', '.m4a')
VARIANTS: dict[str, Optional[dict[str, bool]]] = {
    'legacy': None,
    'atc': {'preprocess': True, 'prompt': True},
    'atc-noprompt': {'preprocess': True, 'prompt': False},
    'atc-raw': {'preprocess': False, 'prompt': True},
    'atc-raw-noprompt': {'preprocess': False, 'prompt': False},
}


@dataclass
class Sample:
    name: str
    audio: str
    reference: str
    seconds: float


@dataclass
class Score:
    model: str
    variant: str
    files: int = 0
    audio_seconds: float = 0.0
    processing_seconds: float = 0.0
    load_seconds: float = 0.0
    ram_mb: Optional[float] = None
    vram_mb: Optional[float] = None
    wer: float = 0.0
    cer: float = 0.0
    number_error: Optional[float] = None
    callsign_error: Optional[float] = None
    empty: int = 0
    silence: int = 0               # references without speech ("-")
    silence_with_text: int = 0     # ... for which the model still produced text
    rejected_segments: int = 0
    transcripts: list[dict[str, Any]] = field(default_factory=list)

    @property
    def rtf(self) -> float:
        return self.processing_seconds / self.audio_seconds if self.audio_seconds else 0.0


# ---------------------------------------------------------------------------- data
def load_samples(data_dir: str, limit: Optional[int] = None) -> list[Sample]:
    samples: list[Sample] = []
    skipped = 0
    for path in sorted(glob.glob(os.path.join(data_dir, '*'))):
        stem, ext = os.path.splitext(path)
        if ext.lower() not in AUDIO_EXTENSIONS:
            continue
        ref_path = stem + '.txt'
        reference = open(ref_path, encoding='utf-8').read().strip() if os.path.exists(ref_path) else ''
        if not reference:
            skipped += 1
            continue
        seconds = len(load_audio(path)) / 16000
        samples.append(Sample(os.path.basename(path), path, reference, seconds))
    if skipped:
        logger.warning(f"{skipped} audio file(s) without reference text skipped (fill in the .txt files)")
    return samples[:limit] if limit else samples


# ---------------------------------------------------------------------------- scoring
def class_errors(references: list[str], hypotheses: list[str]) -> dict[str, Optional[float]]:
    """Share of reference tokens per class that were substituted or deleted."""
    import jiwer
    totals = {'number': 0, 'callsign': 0}
    errors = {'number': 0, 'callsign': 0}
    output = jiwer.process_words(references, hypotheses)
    for ref_words, chunks in zip(output.references, output.alignments, strict=True):
        wrong = [False] * len(ref_words)
        for chunk in chunks:
            if chunk.type in ('substitute', 'delete'):
                for i in range(chunk.ref_start_idx, chunk.ref_end_idx):
                    wrong[i] = True
        for word, is_wrong in zip(ref_words, wrong, strict=True):
            cls = textnorm.token_class(word)
            if cls in totals:
                totals[cls] += 1
                errors[cls] += int(is_wrong)
    return {cls: (errors[cls] / totals[cls] if totals[cls] else None) for cls in totals}


def score(result: Score, samples: list[Sample], hypotheses: list[str]) -> Score:
    import jiwer
    pairs = [(textnorm.normalize(s.reference), textnorm.normalize(h)) for s, h in zip(samples, hypotheses,
                                                                                      strict=True)]
    result.silence = sum(1 for ref, _ in pairs if not ref)
    result.silence_with_text = sum(1 for ref, hyp in pairs if not ref and hyp)
    refs = [ref for ref, _ in pairs if ref]
    hyps = [hyp for ref, hyp in pairs if ref]
    result.empty = sum(1 for h in hyps if not h)
    if not refs:
        return result
    result.wer = float(jiwer.wer(refs, hyps))
    result.cer = float(jiwer.cer(refs, hyps))
    classes = class_errors(refs, hyps)
    result.number_error, result.callsign_error = classes['number'], classes['callsign']
    return result


# ---------------------------------------------------------------------------- memory
class PeakRss:
    """Peak resident memory of this process while active (sampled every 100 ms)."""

    def __init__(self) -> None:
        import psutil
        self._process = psutil.Process()
        self.baseline = self._process.memory_info().rss
        self.peak = self.baseline
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(0.1):
            self.peak = max(self.peak, self._process.memory_info().rss)

    def stop(self) -> float:
        self._stop.set()
        self._thread.join()
        self.peak = max(self.peak, self._process.memory_info().rss)
        return (self.peak - self.baseline) / 1048576


def vram_used_mb() -> Optional[float]:
    if not shutil.which('nvidia-smi'):
        return None
    try:
        out = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'],
                             capture_output=True, text=True, timeout=10, check=True).stdout
        return float(sum(float(v) for v in out.split()))
    except (subprocess.SubprocessError, ValueError):
        return None


# ---------------------------------------------------------------------------- runs
Transcriber = Callable[[Sample, Optional[AtcProfile]], tuple[str, int]]


def make_transcriber(service: Any) -> Transcriber:
    from radiomoni.asr.pipeline import transcribe_with_profile

    def run(sample: Sample, profile: Optional[AtcProfile]) -> tuple[str, int]:
        if profile is None:
            result = service.transcribe(sample.audio)
            return result.get('text', ''), 0
        result, _ = transcribe_with_profile(service, sample.audio, profile)
        return result.get('text', ''), len(result.get('rejected_segments') or [])
    return run


def run_variant(model: str, variant: str, transcriber: Transcriber, samples: list[Sample],
                base_profile: AtcProfile) -> Score:
    options = VARIANTS[variant]
    profile = None if options is None else base_profile.with_options(**options)
    result = Score(model=model, variant=variant, files=len(samples),
                   audio_seconds=sum(s.seconds for s in samples))
    hypotheses: list[str] = []
    for sample in samples:
        started = time.perf_counter()
        try:
            text, rejected = transcriber(sample, profile)
        except Exception as e:                      # one broken file must not stop the benchmark
            logger.warning(f"{model}/{variant}: {sample.name} failed: {e}")
            text, rejected = '', 0
        result.processing_seconds += time.perf_counter() - started
        result.rejected_segments += rejected
        hypotheses.append(text)
        result.transcripts.append({'model': model, 'variant': variant, 'file': sample.name,
                                   'reference': sample.reference, 'hypothesis': text,
                                   'reference_norm': textnorm.normalize(sample.reference),
                                   'hypothesis_norm': textnorm.normalize(text)})
    return score(result, samples, hypotheses)


def benchmark_model(model: str, variants: list[str], samples: list[Sample], device: str, compute_type: str,
                    threads: int, base_profile: AtcProfile) -> list[Score]:
    from radiomoni.transcription_service import TranscriptionService
    gc.collect()
    memory = PeakRss()
    vram_before = vram_used_mb()
    started = time.perf_counter()
    service = TranscriptionService(model=model, device=device, compute_type=compute_type, cpu_threads=threads)
    load_seconds = time.perf_counter() - started
    logger.info(f"{model}: loaded on {service.device}/{service.compute_type} in {load_seconds:.1f} s")
    transcriber = make_transcriber(service)
    scores: list[Score] = []
    vram_peak = vram_before
    for variant in variants:
        result = run_variant(model, variant, transcriber, samples, base_profile)
        vram_now = vram_used_mb()
        if vram_now is not None:
            vram_peak = max(vram_peak or 0.0, vram_now)
        logger.info(f"{model}/{variant}: WER {result.wer:.1%}  CER {result.cer:.1%}  RTF {result.rtf:.2f}")
        scores.append(result)
    ram = memory.stop()
    for result in scores:
        result.load_seconds = load_seconds
        result.ram_mb = ram
        if vram_peak is not None and vram_before is not None:
            result.vram_mb = vram_peak - vram_before
    del service, transcriber
    gc.collect()
    return scores


# ---------------------------------------------------------------------------- output
def _pct(value: Optional[float]) -> str:
    return '–' if value is None else f"{value:.1%}"


def _num(value: Optional[float], fmt: str = '.0f') -> str:
    return '–' if value is None else format(value, fmt)


def markdown(scores: list[Score], samples: list[Sample], settings: dict[str, Any]) -> str:
    total = sum(s.seconds for s in samples)
    lines = [f"# ASR-Benchmark {settings['started']}", '',
             f"{len(samples)} Dateien, {total / 60:.1f} min Audio · Gerät {settings['device']} "
             f"({settings['compute_type']}) · Threads {settings['threads'] or 'auto'}", '',
             '| Modell | Variante | WER | CER | Zahlen | Rufzeichen | RTF | RAM MB | VRAM MB | Laden s '
             '| leer | Stille→Text | verworfen |',
             '|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|']
    for s in sorted(scores, key=lambda r: (r.wer, r.cer)):
        lines.append(f"| {s.model} | {s.variant} | {_pct(s.wer)} | {_pct(s.cer)} | {_pct(s.number_error)} "
                     f"| {_pct(s.callsign_error)} | {s.rtf:.2f} | {_num(s.ram_mb)} | {_num(s.vram_mb)} "
                     f"| {s.load_seconds:.1f} | {s.empty} | {s.silence_with_text}/{s.silence} "
                     f"| {s.rejected_segments} |")
    lines += ['', 'WER/CER nach Normalisierung (radiomoni/asr/textnorm.py). Zahlen/Rufzeichen: Anteil der '
              'Zahl- bzw. Rufzeichen-Wörter der Referenz, die falsch erkannt wurden oder fehlen. '
              'RTF < 1 = schneller als Echtzeit. RAM: Spitze über dem Stand vor dem Laden des Modells. '
              'leer: Funksprüche ohne erkannten Text. Stille→Text: Aufnahmen ohne Sprache (Referenz "-"), '
              'zu denen das Modell trotzdem Text erfand. verworfen: Segmente, die der Halluzinationsfilter '
              'entfernt hat.', '']
    return '\n'.join(lines)


def write_results(scores: list[Score], samples: list[Sample], out_dir: str, settings: dict[str, Any]) -> str:
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, settings['started'].replace(':', '').replace(' ', '_'))
    with open(base + '.md', 'w', encoding='utf-8') as f:
        f.write(markdown(scores, samples, settings))
    columns = ['model', 'variant', 'files', 'audio_seconds', 'wer', 'cer', 'number_error', 'callsign_error',
               'rtf', 'ram_mb', 'vram_mb', 'load_seconds', 'empty', 'silence', 'silence_with_text',
               'rejected_segments', 'device', 'compute_type']
    with open(base + '.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for s in scores:
            writer.writerow({'model': s.model, 'variant': s.variant, 'files': s.files,
                             'audio_seconds': round(s.audio_seconds, 1), 'wer': round(s.wer, 4),
                             'cer': round(s.cer, 4),
                             'number_error': None if s.number_error is None else round(s.number_error, 4),
                             'callsign_error': None if s.callsign_error is None else round(s.callsign_error, 4),
                             'rtf': round(s.rtf, 3), 'ram_mb': _num(s.ram_mb), 'vram_mb': _num(s.vram_mb),
                             'load_seconds': round(s.load_seconds, 1), 'empty': s.empty, 'silence': s.silence,
                             'silence_with_text': s.silence_with_text,
                             'rejected_segments': s.rejected_segments, 'device': settings['device'],
                             'compute_type': settings['compute_type']})
    with open(base + '_files.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['model', 'variant', 'file', 'reference', 'hypothesis',
                                               'reference_norm', 'hypothesis_norm'])
        writer.writeheader()
        for s in scores:
            writer.writerows(s.transcripts)
    return base


# ---------------------------------------------------------------------------- commands
def cmd_run(args: argparse.Namespace) -> int:
    variants = [v.strip() for v in args.variants.split(',') if v.strip()]
    unknown = [v for v in variants if v not in VARIANTS]
    if unknown:
        logger.error(f"Unknown variant(s): {', '.join(unknown)} (known: {', '.join(VARIANTS)})")
        return 2
    samples = load_samples(args.data, args.limit)
    if not samples:
        logger.error(f"No audio with reference text in {args.data} — see benchmark/README.md")
        return 1
    base_profile = atc_profile(args.vocabulary)
    settings = {'started': datetime.now().strftime('%Y-%m-%d %H:%M'), 'device': args.device,
                'compute_type': args.compute_type, 'threads': args.threads}
    logger.info(f"{len(samples)} files, {sum(s.seconds for s in samples) / 60:.1f} min audio")
    scores: list[Score] = []
    for model in [m.strip() for m in args.models.split(',') if m.strip()]:
        try:
            scores += benchmark_model(model, variants, samples, args.device, args.compute_type, args.threads,
                                      base_profile)
        except Exception as e:
            logger.error(f"{model}: {e}")
    if not scores:
        return 1
    base = write_results(scores, samples, args.out, settings)
    print(markdown(scores, samples, settings))
    print(f"Results: {base}.md, {base}.csv, {base}_files.csv")
    return 0


def cmd_sample(args: argparse.Namespace) -> int:
    """Copy random VOX recordings into the data folder with an empty reference file each."""
    names: list[str]
    if args.frequency:
        from radiomoni.storage.base import get_storage
        hz = int(round(args.frequency * 1_000_000))
        hits = get_storage().search_captures(mode='vox', frequency_min=hz - 12_500, frequency_max=hz + 12_500,
                                             hours=24 * 365, limit=1000)['hits']
        names = [h['audio_file'] for h in hits if h.get('audio_file')
                 and (h.get('duration_seconds') or 0) >= args.min_seconds]
    else:
        names = [os.path.basename(p) for p in glob.glob(os.path.join(args.source, 'vox_*.wav'))]
    names = [n for n in names if os.path.exists(os.path.join(args.source, n))
             and not os.path.exists(os.path.join(args.data, n))]
    if not names:
        logger.error("No matching recordings found")
        return 1
    os.makedirs(args.data, exist_ok=True)
    chosen = random.Random(args.seed).sample(names, min(args.count, len(names)))
    for name in chosen:
        shutil.copy(os.path.join(args.source, name), os.path.join(args.data, name))
        open(os.path.join(args.data, os.path.splitext(name)[0] + '.txt'), 'a').close()
    print(f"{len(chosen)} recordings copied to {args.data}. Listen to each one and write what was said "
          f"into the .txt file of the same name, then run the benchmark.")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    for noisy in ('faster_whisper', 'httpx', 'huggingface_hub', 'elastic_transport'):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run', help='Run the benchmark')
    run.add_argument('--data', default='benchmark/data')
    run.add_argument('--out', default='benchmark/results')
    run.add_argument('--models', default=os.getenv('WHISPER_MODEL', 'small'),
                     help='Comma-separated model names, repositories or paths')
    run.add_argument('--variants', default='legacy,atc,atc-noprompt,atc-raw,atc-raw-noprompt')
    run.add_argument('--device', default=os.getenv('WHISPER_DEVICE', 'cpu'))
    run.add_argument('--compute-type', default=os.getenv('WHISPER_COMPUTE_TYPE', 'int8'))
    run.add_argument('--threads', type=int, default=0, help='CPU threads (0 = all)')
    run.add_argument('--limit', type=int, help='Only the first N files')
    run.add_argument('--vocabulary', help='Vocabulary file (default ASR_ATC_VOCABULARY)')
    sample = sub.add_parser('sample', help='Copy recordings to label into the data folder')
    sample.add_argument('--count', type=int, default=30)
    sample.add_argument('--source', default=os.getenv('AUDIO_OUTPUT_DIR', 'recordings'))
    sample.add_argument('--data', default='benchmark/data')
    sample.add_argument('--frequency', type=float, help='Only VOX recordings on this frequency (MHz)')
    sample.add_argument('--min-seconds', type=float, default=2.0)
    sample.add_argument('--seed', type=int, default=None)
    args = parser.parse_args(argv)
    return cmd_run(args) if args.command == 'run' else cmd_sample(args)


if __name__ == '__main__':
    sys.exit(main())
