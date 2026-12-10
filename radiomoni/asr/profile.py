"""
Settings of the ATC speech recognition profile and the vocabulary file.

The vocabulary file (ASR_ATC_VOCABULARY, default config/atc_vocabulary.txt) has
three sections; lines starting with # are comments:

    [prompt]          text given to Whisper as initial_prompt (lines are joined)
    [hotwords]        words and phrases given as hotwords (one or more per line)
    [hallucinations]  phrases Whisper invents on noise; matching segments are rejected

The file is read again when it changes, so edits apply without a restart.
"""

import logging
import os
import threading
from dataclasses import dataclass, field, replace
from typing import Any, Literal, Optional

from radiomoni import config

logger = logging.getLogger(__name__)

ProfileChoice = Literal['auto', 'default', 'atc']

# Voice part of the airband (108-118 MHz is navigation: VOR/ILS)
AIRBAND_VOICE_HZ = (118_000_000, 137_000_000)


@dataclass(frozen=True)
class Vocabulary:
    prompt: str = ''
    hotwords: str = ''
    hallucinations: tuple[str, ...] = ()


@dataclass(frozen=True)
class PreprocessOptions:
    enabled: bool = True
    bandpass: Optional[tuple[float, float]] = (300.0, 3400.0)
    normalize: str = 'peak'        # peak | rms | off
    trim: bool = True
    trim_db: float = 8.0
    min_seconds: float = 0.5


@dataclass(frozen=True)
class AtcProfile:
    name: str = 'atc'
    language: Optional[str] = 'en'
    beam_size: int = 5
    vad_filter: bool = True
    vad_parameters: dict[str, Any] = field(default_factory=dict)
    prompt: Optional[str] = None
    hotwords: Optional[str] = None
    hallucinations: tuple[str, ...] = ()
    no_speech_max: float = 0.6
    logprob_min: float = -1.0
    logprob_floor: float = -1.5
    compression_max: float = 2.4
    preprocess: PreprocessOptions = PreprocessOptions()

    def with_options(self, *, preprocess: Optional[bool] = None, prompt: Optional[bool] = None) -> 'AtcProfile':
        """Copy with preprocessing and/or prompt + hotwords switched (benchmark)."""
        profile = self
        if preprocess is not None:
            profile = replace(profile, preprocess=replace(profile.preprocess, enabled=preprocess))
        if prompt is False:
            profile = replace(profile, prompt=None, hotwords=None)
        return profile


def parse_vocabulary(text: str) -> Vocabulary:
    sections: dict[str, list[str]] = {'prompt': [], 'hotwords': [], 'hallucinations': []}
    current: Optional[str] = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('[') and line.endswith(']'):
            current = line[1:-1].strip().lower()
            if current not in sections:
                logger.warning(f"ATC vocabulary: unknown section [{current}] ignored")
            continue
        if current in sections:
            sections[current].append(line)
    hotwords = [w.strip() for line in sections['hotwords'] for w in line.split(',') if w.strip()]
    return Vocabulary(prompt=' '.join(sections['prompt']),
                      hotwords=' '.join(hotwords),
                      hallucinations=tuple(h.lower() for h in sections['hallucinations']))


_vocab_lock = threading.Lock()
_vocab_cache: dict[str, tuple[float, Vocabulary]] = {}


def load_vocabulary(path: Optional[str] = None) -> Vocabulary:
    """Vocabulary file, cached until its modification time changes. Missing file = empty."""
    path = path or config.ASR_ATC_VOCABULARY
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        logger.warning(f"ATC vocabulary {path} not found — no prompt, hotwords or hallucination list")
        return Vocabulary()
    with _vocab_lock:
        cached = _vocab_cache.get(path)
        if cached and cached[0] == mtime:
            return cached[1]
        with open(path, encoding='utf-8') as f:
            vocab = parse_vocabulary(f.read())
        if len(vocab.prompt.split()) > 120 or len(vocab.hotwords.split()) > 120:
            logger.warning("ATC vocabulary: prompt or hotwords longer than ~120 words — Whisper keeps "
                           "only 223 tokens of each")
        _vocab_cache[path] = (mtime, vocab)
        logger.info(f"ATC vocabulary loaded from {path}")
        return vocab


def parse_band(value: str) -> Optional[tuple[float, float]]:
    """'300-3400' → (300.0, 3400.0); empty or 'off' → None."""
    if not value or value.lower() in ('off', 'none', '0'):
        return None
    low, _, high = value.partition('-')
    band = (float(low), float(high))
    if not 0 < band[0] < band[1]:
        raise ValueError(f"Invalid band-pass '{value}' (expected e.g. 300-3400)")
    return band


def atc_profile(vocabulary_path: Optional[str] = None) -> AtcProfile:
    """The ATC profile from the configuration and the vocabulary file."""
    vocab = load_vocabulary(vocabulary_path)
    return AtcProfile(
        language=config.ASR_ATC_LANGUAGE,
        beam_size=config.ASR_ATC_BEAM_SIZE,
        vad_filter=config.ASR_ATC_VAD,
        vad_parameters={'threshold': config.ASR_ATC_VAD_THRESHOLD,
                        'min_silence_duration_ms': config.ASR_ATC_VAD_MIN_SILENCE_MS,
                        'speech_pad_ms': config.ASR_ATC_VAD_SPEECH_PAD_MS},
        prompt=(vocab.prompt or None) if config.ASR_ATC_PROMPT else None,
        hotwords=(vocab.hotwords or None) if config.ASR_ATC_HOTWORDS else None,
        hallucinations=vocab.hallucinations,
        no_speech_max=config.ASR_ATC_NO_SPEECH_MAX,
        logprob_min=config.ASR_ATC_LOGPROB_MIN,
        logprob_floor=config.ASR_ATC_LOGPROB_FLOOR,
        compression_max=config.ASR_ATC_COMPRESSION_MAX,
        preprocess=PreprocessOptions(
            enabled=config.ASR_PREPROCESS,
            bandpass=parse_band(config.ASR_PREPROCESS_BANDPASS),
            normalize=config.ASR_PREPROCESS_NORMALIZE,
            trim=config.ASR_PREPROCESS_TRIM,
            trim_db=config.ASR_PREPROCESS_TRIM_DB,
            min_seconds=config.ASR_PREPROCESS_MIN_SECONDS,
        ),
    )


def is_airband_voice(frequency: Optional[float], modulation: Optional[str]) -> bool:
    if frequency is None or (modulation or '').upper() != 'AM':
        return False
    return AIRBAND_VOICE_HZ[0] <= frequency <= AIRBAND_VOICE_HZ[1]


def resolve(choice: str = 'auto', frequency: Optional[float] = None,
            modulation: Optional[str] = None) -> Optional[AtcProfile]:
    """
    Profile for one transcription: None = default behaviour.

    'atc' always selects the ATC profile, 'default' never; 'auto' selects it for
    AM in the airband when ASR_ATC_ENABLED is set.
    """
    if choice == 'atc':
        return atc_profile()
    if choice == 'auto' and config.ASR_ATC_ENABLED and is_airband_voice(frequency, modulation):
        return atc_profile()
    return None
