"""ATC speech recognition profile: vocabulary, preprocessing, hallucination guard, pipeline, dataset."""

import csv
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy.io import wavfile

from radiomoni import config
from radiomoni.asr import filters, pipeline
from radiomoni.asr import profile as asr_profile
from radiomoni.asr.dataset import DatasetWriter
from radiomoni.asr.preprocess import (RATE, PreprocessOptions, load_audio, normalize, preprocess,
                                      signal_bounds)
from radiomoni.asr.profile import AtcProfile, parse_band, parse_vocabulary

REPO = Path(__file__).resolve().parent.parent


@dataclass
class Seg:
    start: float
    end: float
    text: str
    avg_logprob: float = -0.3
    no_speech_prob: float = 0.05
    compression_ratio: float = 1.2


@dataclass
class Info:
    language: str = 'en'
    language_probability: float = 0.99
    duration: float = 3.0


class FakeModel:
    def __init__(self, segments: list[Seg]) -> None:
        self.segments = segments
        self.calls: list[tuple[Any, dict[str, Any]]] = []

    def transcribe(self, audio: Any, **options: Any) -> tuple[Any, Info]:
        self.calls.append((audio, options))
        return iter(self.segments), Info()


def fake_service(segments: list[Seg]) -> Any:
    from radiomoni.transcription_service import TranscriptionService
    service = TranscriptionService(model='atc-test')
    service.model = FakeModel(segments)
    service.simulation_mode = False
    return service


def tone(seconds: float, freq: float = 1000.0, amp: float = 0.5) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def noise(seconds: float, amp: float = 0.005, seed: int = 1) -> np.ndarray:
    return (np.random.default_rng(seed).normal(size=int(seconds * RATE)) * amp).astype(np.float32)


def transmission(path: Path) -> Path:
    """0.5 s noise, 1 s 'speech' (tone), 1.5 s squelch tail — like a VOX segment."""
    audio = np.concatenate([noise(0.5), tone(1.0) + noise(1.0, seed=2), noise(1.5, seed=3)])
    wavfile.write(path, RATE, (audio * 32767).astype(np.int16))
    return path


# ---------------------------------------------------------------------------- vocabulary
class TestVocabulary:
    def test_sections(self) -> None:
        vocab = parse_vocabulary("""
            # comment
            [prompt]
            Zurich Tower, Swiss 123.
            Runway 28.
            [hotwords]
            QNH, squawk
            LSZH
            [hallucinations]
            Thanks for watching
            [unknown]
            ignored
        """)
        assert vocab.prompt == 'Zurich Tower, Swiss 123. Runway 28.'
        assert vocab.hotwords == 'QNH squawk LSZH'
        assert vocab.hallucinations == ('thanks for watching',)

    def test_shipped_file(self) -> None:
        vocab = asr_profile.load_vocabulary(str(REPO / 'config' / 'atc_vocabulary.txt'))
        assert 'Zurich Tower' in vocab.prompt and 'LSZH' in vocab.hotwords
        assert 'thanks for watching' in vocab.hallucinations
        # Whisper keeps 223 tokens of each
        assert len(vocab.prompt.split()) < 120 and len(vocab.hotwords.split()) < 120

    def test_reload_on_change_and_missing_file(self, tmp_path: Path) -> None:
        path = tmp_path / 'vocab.txt'
        path.write_text('[prompt]\nfirst\n')
        assert asr_profile.load_vocabulary(str(path)).prompt == 'first'
        path.write_text('[prompt]\nsecond\n')
        os.utime(path, (1, 1))   # different modification time
        assert asr_profile.load_vocabulary(str(path)).prompt == 'second'
        assert asr_profile.load_vocabulary(str(tmp_path / 'missing.txt')).prompt == ''

    def test_parse_band(self) -> None:
        assert parse_band('300-3400') == (300.0, 3400.0)
        assert parse_band('') is None and parse_band('off') is None
        with pytest.raises(ValueError):
            parse_band('3400-300')


# ---------------------------------------------------------------------------- profile choice
class TestResolve:
    def test_off_by_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(config, 'ASR_ATC_ENABLED', False)
        assert asr_profile.resolve('auto', 118_100_000, 'AM') is None
        assert asr_profile.resolve('atc') is not None          # explicit choice always works

    def test_auto_airband_am(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(config, 'ASR_ATC_ENABLED', True)
        profile = asr_profile.resolve('auto', 118_100_000, 'AM')
        assert profile is not None and profile.language == 'en'
        assert profile.vad_parameters['min_silence_duration_ms'] == config.ASR_ATC_VAD_MIN_SILENCE_MS
        assert asr_profile.resolve('auto', 118_100_000, 'FM') is None
        assert asr_profile.resolve('auto', 145_500_000, 'AM') is None
        assert asr_profile.resolve('auto', 112_000_000, 'AM') is None   # VOR/ILS
        assert asr_profile.resolve('default', 118_100_000, 'AM') is None

    def test_prompt_switch(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(config, 'ASR_ATC_PROMPT', False)
        monkeypatch.setattr(config, 'ASR_ATC_VOCABULARY', str(REPO / 'config' / 'atc_vocabulary.txt'))
        profile = asr_profile.atc_profile()
        assert profile.prompt is None and profile.hotwords
        assert profile.with_options(prompt=False).hotwords is None
        assert profile.with_options(preprocess=False).preprocess.enabled is False


# ---------------------------------------------------------------------------- preprocessing
class TestPreprocess:
    def test_trims_squelch_tail(self) -> None:
        audio = np.concatenate([noise(0.5), tone(1.0), noise(1.5, seed=3)])
        result = preprocess(audio, PreprocessOptions())
        assert result.original_seconds == pytest.approx(3.0)
        assert 1.2 <= result.seconds <= 1.5            # 1 s signal + 2 × 0.2 s pad
        assert result.trimmed_end == pytest.approx(1.3, abs=0.1)
        assert float(np.max(np.abs(result.audio))) == pytest.approx(0.89, abs=0.01)
        assert not result.too_short

    def test_no_trim_without_contrast(self) -> None:
        audio = tone(2.0)
        assert signal_bounds(audio, 8.0) == (0, len(audio))

    def test_bandpass_removes_hum(self) -> None:
        audio = tone(1.0, freq=50, amp=0.5) + tone(1.0, freq=1000, amp=0.1)
        out = preprocess(audio, PreprocessOptions(trim=False, normalize='off')).audio
        spectrum = np.abs(np.fft.rfft(out))
        freqs = np.fft.rfftfreq(len(out), 1 / RATE)
        assert spectrum[np.argmin(abs(freqs - 50))] < 0.05 * spectrum[np.argmin(abs(freqs - 1000))]

    def test_rms_normalisation(self) -> None:
        out = normalize(tone(1.0, amp=0.01), 'rms')
        assert 20 * np.log10(np.sqrt(np.mean(out ** 2))) == pytest.approx(-20.0, abs=0.1)
        silent = np.zeros(100, dtype=np.float32)
        assert normalize(silent, 'peak') is silent

    def test_too_short_and_disabled(self) -> None:
        short = preprocess(np.concatenate([noise(1.0), tone(0.1), noise(1.0, seed=4)]),
                           PreprocessOptions(min_seconds=0.6))
        assert short.too_short
        audio = noise(1.0)
        assert preprocess(audio, PreprocessOptions(enabled=False)).audio is audio

    def test_load_audio_resamples_and_mixes(self, tmp_path: Path) -> None:
        path = tmp_path / 'stereo.wav'
        rate = 48_000
        t = np.arange(rate) / rate
        stereo = np.stack([np.sin(2 * np.pi * 440 * t)] * 2, axis=1)
        wavfile.write(path, rate, (stereo * 16000).astype(np.int16))
        audio = load_audio(str(path))
        assert audio.dtype == np.float32 and audio.ndim == 1 and len(audio) == RATE


# ---------------------------------------------------------------------------- hallucination guard
class TestFilters:
    profile = AtcProfile(hallucinations=('thanks for watching', 'see you next time'),
                         prompt='Zurich Tower, Swiss 123, wind 250 degrees 8 knots, runway 28, cleared to land.')

    @pytest.mark.parametrize('segment,reason', [
        (Seg(0, 1, ' Swiss 456, runway 34, cleared to land.'), None),
        (Seg(0, 1, ' Swiss 123, runway 28, cleared to land.'), None),   # short overlap with the prompt
        (Seg(0, 1, ' ...'), 'empty'),
        (Seg(0, 1, ' Okay.', avg_logprob=-1.2, no_speech_prob=0.8), 'no_speech'),
        (Seg(0, 1, ' Swiss 1 2 3', avg_logprob=-1.8), 'low_confidence'),
        (Seg(0, 1, ' runway runway runway', compression_ratio=3.0), 'repetition'),
        (Seg(0, 1, " I'll see you next time. Bye."), 'hallucination'),
        (Seg(0, 1, ' THANKS FOR WATCHING!'), 'hallucination'),
        (Seg(0, 1, ' Swiss 123, wind 250 degrees 8 knots, runway 28, cleared to land.'), 'prompt_echo'),
        (Seg(0, 1, ' Thank you, bye.'), None),          # real ATC phrase, not on the list
    ])
    def test_reasons(self, segment: Seg, reason: str | None) -> None:
        assert filters.rejection_reason(segment, self.profile) == reason


# ---------------------------------------------------------------------------- pipeline
class TestPipeline:
    def test_profile_options_and_rejection(self, tmp_path: Path) -> None:
        path = transmission(tmp_path / 'vox_a.wav')
        service = fake_service([Seg(0.1, 0.9, ' Swiss 123, QNH 1013.', avg_logprob=-0.2),
                                Seg(0.9, 1.2, ' Thanks for watching!')])
        profile = AtcProfile(prompt='Zurich Tower', hotwords='QNH squawk',
                             hallucinations=('thanks for watching',))
        result, prep = pipeline.transcribe_with_profile(service, str(path), profile)
        audio, options = service.model.calls[0]
        assert isinstance(audio, np.ndarray) and len(audio) < 3 * RATE        # trimmed samples
        assert options['language'] == 'en' and options['condition_on_previous_text'] is False
        assert options['initial_prompt'] == 'Zurich Tower' and options['hotwords'] == 'QNH squawk'
        assert result['text'] == 'Swiss 123, QNH 1013.'
        assert result['asr_profile'] == 'atc' and result['model'] == 'atc-test'
        assert result['avg_logprob'] == pytest.approx(-0.2)
        assert [r['reason'] for r in result['rejected_segments']] == ['hallucination']
        # timestamps refer to the stored WAV, not to the trimmed audio
        assert result['segments'][0]['start'] == pytest.approx(0.1 + result['preprocess']['trimmed_start'], abs=0.01)
        assert prep is not None and prep.seconds < prep.original_seconds

    def test_too_short_skips_whisper(self, tmp_path: Path) -> None:
        path = tmp_path / 'blip.wav'
        wavfile.write(path, RATE, (tone(0.2) * 32767).astype(np.int16))
        service = fake_service([])
        result, _ = pipeline.transcribe_with_profile(service, str(path), AtcProfile())
        assert result['rejected'] == 'too_short' and result['text'] == ''
        assert service.model.calls == []

    def test_default_path_unchanged(self, sample_audio_file: str, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(config, 'ASR_ATC_ENABLED', False)
        result = pipeline.transcribe(sample_audio_file, frequency=118_100_000, modulation='AM')
        assert 'asr_profile' not in result and result.get('simulation_mode')
        assert pipeline.asr_fields(result) == {}

    def test_auto_profile_and_dataset_export(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        from radiomoni import services
        path = transmission(tmp_path / 'vox_b.wav')
        service = fake_service([Seg(0.0, 0.8, ' Edelweiss 45, line up runway 16.')])
        monkeypatch.setattr(config, 'ASR_ATC_ENABLED', True)
        monkeypatch.setattr(config, 'ASR_DATASET_DIR', str(tmp_path / 'dataset'))
        monkeypatch.setattr(services, 'get_atc_transcription_service', lambda: service)
        result = pipeline.transcribe(str(path), frequency=118_100_000, modulation='AM',
                                     created_at='2026-12-10T10:00:00+00:00')
        fields = pipeline.asr_fields(result)
        assert fields['asr_profile'] == 'atc' and fields['asr_model'] == 'atc-test'
        with open(tmp_path / 'dataset' / 'metadata.csv') as f:
            rows = list(csv.DictReader(f))
        assert rows[0]['file_name'] == 'audio/vox_b.wav'
        assert rows[0]['transcription'] == 'Edelweiss 45, line up runway 16.'
        assert rows[0]['frequency'] == '118100000' and rows[0]['time'].startswith('2026-12-10')
        rate, samples = wavfile.read(tmp_path / 'dataset' / 'audio' / 'vox_b.wav')
        assert rate == RATE and len(samples) < 3 * RATE


# ---------------------------------------------------------------------------- dataset
class TestDataset:
    def test_rotation_removes_oldest(self, tmp_path: Path) -> None:
        writer = DatasetWriter(str(tmp_path), max_mb=1)
        audio = tone(13.0, amp=0.3)            # ~416 kB as 16-bit WAV
        names = [writer.add(audio, f'text {i}, with comma', {'source_file': f'vox_{i}.wav'}) for i in range(4)]
        with open(tmp_path / 'metadata.csv') as f:
            rows = list(csv.DictReader(f))
        kept = [r['file_name'] for r in rows]
        assert kept == names[-len(kept):] and len(kept) == 2
        assert sorted(os.listdir(tmp_path / 'audio')) == sorted(n.split('/')[1] for n in kept)
        assert rows[-1]['transcription'] == 'text 3, with comma'

    def test_duplicate_names(self, tmp_path: Path) -> None:
        writer = DatasetWriter(str(tmp_path), max_mb=10)
        first = writer.add(tone(0.5), 'a', {'source_file': 'x.wav'})
        second = writer.add(tone(0.5), 'b', {'source_file': 'x.wav'})
        assert first != second and os.path.exists(tmp_path / second)


# ---------------------------------------------------------------------------- model selection
class TestModels:
    def test_resolve_converted_model(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        from radiomoni.transcription_service import resolve_model
        monkeypatch.setenv('HF_HOME', str(tmp_path))
        (tmp_path / 'ct2' / 'atc-large').mkdir(parents=True)
        (tmp_path / 'ct2' / 'atc-large' / 'model.bin').write_bytes(b'x')
        assert resolve_model('atc-large') == str(tmp_path / 'ct2' / 'atc-large')
        assert resolve_model('small') == 'small'
        assert resolve_model('jacktol/some-repo') == 'jacktol/some-repo'

    def test_separate_atc_instance(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from radiomoni import services
        monkeypatch.setattr(services, '_atc_transcription', None)
        monkeypatch.setattr(config, 'ASR_ATC_MODEL', '')
        assert services.get_atc_transcription_service() is services.get_transcription_service()
        monkeypatch.setattr(config, 'ASR_ATC_MODEL', 'medium.en')
        monkeypatch.setattr(config, 'ASR_ATC_ENABLED', True)
        atc = services.get_atc_transcription_service()
        assert atc is not services.get_transcription_service() and atc.model_name == 'medium.en'
        status = services.whisper_status()
        assert status['atc'] == {'enabled': True, 'separate_model': True, 'loaded': True, 'model': 'medium.en',
                                 'device': atc.device, 'compute_type': atc.compute_type,
                                 'requested_device': config.ASR_ATC_DEVICE, 'fallback_reason': None}


# ---------------------------------------------------------------------------- VOX AM level
class TestVoxAmGain:
    def _am(self, carrier: float, depth: float, rate: int) -> np.ndarray:
        t = np.arange(int(rate * 0.05)) / rate
        return (carrier * (1 + depth * np.sin(2 * np.pi * 1000 * t))).astype(np.complex64)

    def test_carrier_gain_keeps_modulation_depth(self, mock_sdr_hardware: Any, tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
        from radiomoni.decoders.vox import VoxRecorder
        rec = VoxRecorder(frequency=118_100_000, duration=60, gain=20, sample_rate=2_000_000, modulation='AM',
                          transcribe=False, output_dir=str(tmp_path))
        monkeypatch.setattr(config, 'VOX_AM_GAIN', 'carrier')
        weak, strong = (rec._demodulate(self._am(c, 0.3, rec.sample_rate)) for c in (0.01, 0.5))
        for pcm in (weak, strong):
            assert np.max(np.abs(pcm[50:-50])) / 32767 == pytest.approx(0.27, abs=0.03)   # 0.9 × 30 %
        monkeypatch.setattr(config, 'VOX_AM_GAIN', 'peak')
        assert np.max(np.abs(rec._demodulate(self._am(0.01, 0.3, rec.sample_rate)))) > 30000


def test_schemas_accept_profile() -> None:
    from pydantic import ValidationError

    from radiomoni.schemas import TranscribeRequest, VoxRequest
    assert TranscribeRequest(audio_file='x.wav', asr_profile='atc').asr_profile == 'atc'
    assert VoxRequest(frequency=118_100_000, modulation='AM').asr_profile == 'auto'
    with pytest.raises(ValidationError):
        TranscribeRequest(audio_file='x.wav', asr_profile='pilot')  # type: ignore[arg-type]
