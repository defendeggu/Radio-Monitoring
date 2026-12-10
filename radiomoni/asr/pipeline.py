"""
Transcription with an optional speech recognition profile.

    transcribe(path, profile_choice='auto', frequency=..., modulation=...)

picks the profile (radiomoni.asr.profile.resolve). Without a profile the call
is passed unchanged to TranscriptionService.transcribe (behaviour as before).
With the ATC profile:

    WAV ─► preprocess ─► faster-whisper (ATC decoding options) ─► hallucination guard
                                                                └► dataset export (optional)
"""

import logging
import os
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any, Optional

from radiomoni import config
from radiomoni.asr import filters
from radiomoni.asr.preprocess import PreprocessResult, preprocess_file
from radiomoni.asr.profile import AtcProfile, resolve
from radiomoni.transcription_service import SegmentDict, TranscriptionResult, TranscriptionService

logger = logging.getLogger(__name__)


def _weighted(segments: list[Any], attr: str) -> Optional[float]:
    """Duration-weighted mean of a segment attribute (avg_logprob, no_speech_prob)."""
    weights = [max(0.01, float(s.end) - float(s.start)) for s in segments]
    if not weights:
        return None
    total = sum(float(getattr(s, attr)) * w for s, w in zip(segments, weights, strict=True))
    return round(total / sum(weights), 3)


def transcribe_with_profile(service: TranscriptionService, audio_file: str, profile: AtcProfile,
                            language: Optional[str] = None, task: str = 'transcribe',
                            initial_prompt: Optional[str] = None, hotwords: Optional[str] = None,
                            ) -> tuple[TranscriptionResult, Optional[PreprocessResult]]:
    """Transcribe one file with the profile; returns the result and the audio Whisper heard."""
    if not os.path.exists(audio_file):
        raise FileNotFoundError(f"Audio file not found: {os.path.basename(audio_file)}")
    if service.model is None and service.simulation_mode:
        return service.transcribe(audio_file, language), None

    prep = preprocess_file(audio_file, profile.preprocess)
    result: TranscriptionResult = {
        'text': '', 'language': language or profile.language or '', 'language_probability': 0.0,
        'duration': round(prep.original_seconds, 2), 'segments': [], 'rejected_segments': [],
        'audio_file': os.path.basename(audio_file), 'timestamp': datetime.now(timezone.utc).isoformat(),
        'model': service.model_name, 'asr_profile': profile.name, 'preprocess': prep.info(),
    }
    if prep.too_short:
        result['rejected'] = 'too_short'
        return result, prep

    prompt = initial_prompt or profile.prompt
    segments, info = service.run(
        prep.audio,
        language=language or profile.language,
        task=task,
        beam_size=profile.beam_size,
        vad_filter=profile.vad_filter,
        vad_parameters=profile.vad_parameters or None,
        condition_on_previous_text=False,
        initial_prompt=prompt,
        hotwords=hotwords or profile.hotwords,
        no_speech_threshold=profile.no_speech_max,
        log_prob_threshold=profile.logprob_min,
        compression_ratio_threshold=profile.compression_max,
    )
    guard = profile if prompt == profile.prompt else replace(profile, prompt=prompt)
    offset = prep.trimmed_start   # timestamps relative to the stored WAV
    kept: list[Any] = []
    out: list[SegmentDict] = []
    rejected: list[dict[str, Any]] = []
    for seg in segments:
        reason = filters.rejection_reason(seg, guard)
        entry = {'start': round(seg.start + offset, 2), 'end': round(seg.end + offset, 2), 'text': seg.text}
        if reason:
            rejected.append({**entry, 'reason': reason, 'avg_logprob': round(float(seg.avg_logprob), 3),
                             'no_speech_prob': round(float(seg.no_speech_prob), 3)})
        else:
            kept.append(seg)
            out.append({'start': entry['start'], 'end': entry['end'], 'text': entry['text']})
    result.update({
        'text': ' '.join(s.text.strip() for s in kept if s.text.strip()),
        'language': info.language,
        'language_probability': info.language_probability,
        'segments': out,
        'rejected_segments': rejected,
        'avg_logprob': _weighted(kept, 'avg_logprob'),
        'no_speech_prob': _weighted(kept, 'no_speech_prob'),
    })
    if rejected:
        logger.info(f"ATC: {len(rejected)} segment(s) rejected in {result['audio_file']}: "
                    f"{', '.join(r['reason'] for r in rejected)}")
    return result, prep


def asr_fields(result: Any) -> dict[str, Any]:
    """Fields of a profile transcription for the capture document (empty without a profile)."""
    if not result.get('asr_profile'):
        return {}
    fields = {'asr_profile': result['asr_profile'], 'asr_model': result.get('model'),
              'avg_logprob': result.get('avg_logprob'), 'no_speech_prob': result.get('no_speech_prob'),
              'rejected_segments': result.get('rejected_segments') or []}
    if result.get('rejected'):
        fields['asr_rejected'] = result['rejected']
    return fields


def export(result: TranscriptionResult, prep: PreprocessResult, metadata: dict[str, Any]) -> None:
    """Add the transmission to the fine-tuning dataset (ASR_DATASET_DIR)."""
    if not config.ASR_DATASET_DIR or len(prep.audio) == 0:
        return
    from radiomoni.asr.dataset import get_writer
    try:
        get_writer(config.ASR_DATASET_DIR, config.ASR_DATASET_MAX_MB).add(prep.audio, result.get('text', ''), {
            **metadata, 'model': result.get('model'), 'avg_logprob': result.get('avg_logprob'),
            'no_speech_prob': result.get('no_speech_prob'), 'duration': round(prep.seconds, 2),
            'language': result.get('language'), 'source_file': result.get('audio_file')})
    except OSError as e:
        logger.warning(f"ASR dataset export failed: {e}")


def transcribe(audio_file: str, *, profile_choice: str = 'auto', frequency: Optional[float] = None,
               modulation: Optional[str] = None, language: Optional[str] = None, task: str = 'transcribe',
               beam_size: Optional[int] = None, vad_filter: bool = True, initial_prompt: Optional[str] = None,
               hotwords: Optional[str] = None, created_at: Optional[str] = None) -> TranscriptionResult:
    """Transcribe with the profile that applies to this frequency/modulation (see resolve)."""
    from radiomoni.services import get_atc_transcription_service, get_transcription_service
    profile = resolve(profile_choice, frequency, modulation)
    if profile is None:
        kwargs: dict[str, Any] = {'task': task, 'vad_filter': vad_filter, 'initial_prompt': initial_prompt,
                                  'hotwords': hotwords}
        if beam_size is not None:
            kwargs['beam_size'] = beam_size
        return get_transcription_service().transcribe(audio_file, language, **kwargs)
    result, prep = transcribe_with_profile(get_atc_transcription_service(), audio_file, profile,
                                           language=language, task=task, initial_prompt=initial_prompt,
                                           hotwords=hotwords)
    if prep is not None:
        export(result, prep, {'frequency': int(frequency) if frequency else '',
                              'time': created_at or result.get('timestamp', '')})
    return result
