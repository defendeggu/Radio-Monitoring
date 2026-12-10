"""
Audio preprocessing for speech recognition of AM voice (airband).

    load_audio ─► 16 kHz mono float32
               ─► band-pass 300-3400 Hz (removes hum, carrier thumps and hiss)
               ─► trim squelch noise at start and end
               ─► level normalisation (peak or RMS)

Trimming works on the band-passed level: 20 ms frames more than trim_db above
the noise floor of the segment (10th percentile) count as signal. On real
airband VOX segments the squelch tail is 15-20 dB below the speech.
Only the audio handed to Whisper is changed; recordings stay untouched.
"""

from dataclasses import dataclass
from math import gcd
from typing import Optional

import numpy as np
from numpy.typing import NDArray
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfiltfilt

from radiomoni.asr.profile import PreprocessOptions

RATE = 16_000
FRAME_SECONDS = 0.02
TRIM_PAD_SECONDS = 0.2
PEAK_TARGET = 0.89          # -1 dBFS
RMS_TARGET_DB = -20.0

Audio = NDArray[np.float32]


@dataclass
class PreprocessResult:
    audio: Audio
    original_seconds: float
    trimmed_start: float = 0.0
    trimmed_end: float = 0.0
    too_short: bool = False

    @property
    def seconds(self) -> float:
        return len(self.audio) / RATE

    def info(self) -> dict[str, float | bool]:
        return {'original_seconds': round(self.original_seconds, 2), 'seconds': round(self.seconds, 2),
                'trimmed_start': round(self.trimmed_start, 2), 'trimmed_end': round(self.trimmed_end, 2),
                'too_short': self.too_short}


def to_float(samples: NDArray[np.generic]) -> Audio:
    """PCM of any WAV sample type → float32 in [-1, 1], mono."""
    data = np.asarray(samples)
    if data.ndim == 2:
        data = data.astype(np.float64).mean(axis=1)
    if data.dtype == np.uint8:
        out = (data.astype(np.float64) - 128.0) / 128.0
    elif np.issubdtype(data.dtype, np.integer):
        out = data.astype(np.float64) / float(np.iinfo(data.dtype).max)
    else:
        out = data.astype(np.float64)
    return out.astype(np.float32)


def resample(audio: Audio, rate: int, target: int = RATE) -> Audio:
    if rate == target:
        return audio
    g = gcd(rate, target)
    out: Audio = resample_poly(audio, target // g, rate // g).astype(np.float32)
    return out


def load_audio(path: str) -> Audio:
    """Any audio file → 16 kHz mono float32 (WAV via scipy, everything else via PyAV)."""
    try:
        rate, samples = wavfile.read(path)
    except ValueError:
        from faster_whisper import decode_audio   # mp3, flac, ogg ...
        return np.asarray(decode_audio(path, sampling_rate=RATE), dtype=np.float32)
    return resample(to_float(samples), int(rate))


def bandpass(audio: Audio, low: float, high: float, rate: int = RATE, order: int = 4) -> Audio:
    high = min(high, rate / 2 * 0.95)
    if len(audio) < 64 or low >= high:
        return audio
    sos = butter(order, [low, high], btype='band', fs=rate, output='sos')
    out: Audio = sosfiltfilt(sos, audio).astype(np.float32)
    return out


def frame_levels_db(audio: Audio, rate: int = RATE, frame_seconds: float = FRAME_SECONDS) -> NDArray[np.float64]:
    frame = max(1, int(rate * frame_seconds))
    count = len(audio) // frame
    if count == 0:
        return np.zeros(0)
    frames = audio[:count * frame].astype(np.float64).reshape(count, frame)
    levels: NDArray[np.float64] = 10.0 * np.log10(np.mean(frames ** 2, axis=1) + 1e-12)
    return levels


def signal_bounds(audio: Audio, trim_db: float, rate: int = RATE) -> tuple[int, int]:
    """Sample range that holds the signal (whole range when no clear signal/noise contrast)."""
    levels = frame_levels_db(audio, rate)
    if len(levels) < 5:
        return 0, len(audio)
    floor = float(np.percentile(levels, 10))
    active = np.flatnonzero(levels > floor + trim_db)
    if len(active) == 0 or float(levels.max()) - floor < trim_db:
        return 0, len(audio)
    frame = int(rate * FRAME_SECONDS)
    pad = int(rate * TRIM_PAD_SECONDS)
    start = max(0, int(active[0]) * frame - pad)
    end = min(len(audio), (int(active[-1]) + 1) * frame + pad)
    return start, end


def normalize(audio: Audio, mode: str) -> Audio:
    if mode == 'off' or len(audio) == 0:
        return audio
    if mode == 'rms':
        rms = float(np.sqrt(np.mean(audio.astype(np.float64) ** 2)))
        if rms < 1e-6:
            return audio
        gain = 10 ** (RMS_TARGET_DB / 20) / rms
        clipped: Audio = np.clip(audio * gain, -1.0, 1.0).astype(np.float32)
        return clipped
    peak = float(np.max(np.abs(audio)))
    if peak < 1e-6:
        return audio
    return (audio * (PEAK_TARGET / peak)).astype(np.float32)


def preprocess(audio: Audio, options: PreprocessOptions, rate: int = RATE) -> PreprocessResult:
    """Run the enabled steps; ``audio`` must already be mono float32."""
    audio = resample(audio, rate)
    result = PreprocessResult(audio=audio, original_seconds=len(audio) / RATE)
    if not options.enabled:
        return result
    if options.bandpass:
        audio = bandpass(audio, *options.bandpass)
    if options.trim:
        start, end = signal_bounds(audio, options.trim_db)
        result.trimmed_start = start / RATE
        result.trimmed_end = (len(audio) - end) / RATE
        audio = audio[start:end]
    audio = normalize(audio, options.normalize)
    result.audio = audio
    result.too_short = result.seconds < options.min_seconds
    return result


def preprocess_file(path: str, options: Optional[PreprocessOptions]) -> PreprocessResult:
    audio = load_audio(path)
    return preprocess(audio, options or PreprocessOptions(enabled=False))


def to_pcm16(audio: Audio) -> NDArray[np.int16]:
    pcm: NDArray[np.int16] = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    return pcm
