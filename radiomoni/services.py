"""
Shared service singletons and file helpers used by blueprints and jobs.

Kept separate from the Flask app so that blueprints, background jobs and the
scheduler can import them without circular imports.
"""

import os
import re
import shutil
import threading
from typing import Optional

from radiomoni import config
from radiomoni.decoders.aprs import APRSDecoder
from radiomoni.decoders.pocsag import POCSAGDecoder
from radiomoni.transcription_service import TranscriptionService

RECORDING_DIR = config.RECORDING_DIR

_lock = threading.Lock()
_transcription: Optional[TranscriptionService] = None
_atc_transcription: Optional[TranscriptionService] = None
_aprs: Optional[APRSDecoder] = None
_pocsag: Optional[POCSAGDecoder] = None

SAFE_FILENAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,200}$')


def get_transcription_service() -> TranscriptionService:
    """Lazy-load the Whisper model (it is large)."""
    global _transcription
    if _transcription is None:
        with _lock:
            if _transcription is None:
                _transcription = TranscriptionService(
                    model=config.WHISPER_MODEL,
                    device=config.WHISPER_DEVICE,
                    compute_type=config.WHISPER_COMPUTE_TYPE,
                )
    return _transcription


def atc_model_is_separate() -> bool:
    """True when the ATC profile needs its own model instance (ASR_ATC_MODEL/DEVICE/COMPUTE_TYPE)."""
    wanted = (config.ASR_ATC_MODEL or config.WHISPER_MODEL, config.ASR_ATC_DEVICE, config.ASR_ATC_COMPUTE_TYPE)
    return wanted != (config.WHISPER_MODEL, config.WHISPER_DEVICE, config.WHISPER_COMPUTE_TYPE)


def get_atc_transcription_service() -> TranscriptionService:
    """Model of the ATC profile: the shared instance unless ASR_ATC_MODEL & co. ask for another one."""
    global _atc_transcription
    if not atc_model_is_separate():
        return get_transcription_service()
    if _atc_transcription is None:
        with _lock:
            if _atc_transcription is None:
                _atc_transcription = TranscriptionService(
                    model=config.ASR_ATC_MODEL or config.WHISPER_MODEL,
                    device=config.ASR_ATC_DEVICE,
                    compute_type=config.ASR_ATC_COMPUTE_TYPE,
                )
    return _atc_transcription


def _service_status(service: Optional[TranscriptionService], model: str, device: str) -> dict[str, object]:
    if service is None:
        return {'loaded': False, 'requested_device': device, 'model': model}
    return {'loaded': True, 'model': service.model_name, 'device': service.device,
            'compute_type': service.compute_type, 'requested_device': device,
            'fallback_reason': service.fallback_reason}


def whisper_status() -> dict[str, object]:
    """Device actually used by Whisper (the model is loaded on first use)."""
    status = _service_status(_transcription, config.WHISPER_MODEL, config.WHISPER_DEVICE)
    if config.ASR_ATC_ENABLED or atc_model_is_separate():
        status['atc'] = {'enabled': config.ASR_ATC_ENABLED, 'separate_model': atc_model_is_separate(),
                         **_service_status(_atc_transcription, config.ASR_ATC_MODEL or config.WHISPER_MODEL,
                                           config.ASR_ATC_DEVICE)}
    return status


def get_aprs_decoder() -> APRSDecoder:
    global _aprs
    if _aprs is None:
        _aprs = APRSDecoder()
    return _aprs


def get_pocsag_decoder() -> POCSAGDecoder:
    global _pocsag
    if _pocsag is None:
        _pocsag = POCSAGDecoder()
    return _pocsag


def recording_dir() -> str:
    """Current recording directory (read at call time so tests can override it)."""
    return os.getenv('AUDIO_OUTPUT_DIR', RECORDING_DIR)


def validate_file_path(file_path: str, base_dir: Optional[str] = None) -> str:
    """
    Resolve a user-supplied path and make sure it stays inside base_dir.

    Symlinks are resolved, so a link pointing outside the directory is rejected.
    Raises ValueError on traversal attempts.
    """
    base = os.path.realpath(base_dir or recording_dir())
    candidate = file_path if os.path.isabs(file_path) else os.path.join(base, file_path)
    resolved = os.path.realpath(candidate)
    try:
        common = os.path.commonpath([base, resolved])
    except ValueError:
        raise ValueError("Invalid file path: path traversal detected")
    if common != base:
        raise ValueError("Invalid file path: access outside the recordings directory is not allowed")
    return resolved


def safe_recording_path(filename: str) -> str:
    """Path of a recording given only its file name (no directories allowed)."""
    if not SAFE_FILENAME.match(filename):
        raise ValueError("Invalid file name")
    return validate_file_path(filename)


def ensure_disk_space(path: Optional[str] = None) -> None:
    """Refuse new recordings when the disk is nearly full."""
    target = path or recording_dir()
    os.makedirs(target, exist_ok=True)
    free_mb = shutil.disk_usage(target).free / (1024 * 1024)
    if free_mb < config.MIN_FREE_DISK_MB:
        raise OSError(f"Not enough free disk space ({free_mb:.0f} MB < {config.MIN_FREE_DISK_MB} MB)")
