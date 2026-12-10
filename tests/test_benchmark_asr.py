"""ATC text normalisation and the benchmark script (scripts/benchmark_asr.py)."""

import csv
import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Optional

import numpy as np
import pytest
from scipy.io import wavfile

from radiomoni.asr import textnorm
from radiomoni.asr.profile import AtcProfile

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(scope='module')
def bench() -> ModuleType:
    spec = importlib.util.spec_from_file_location('benchmark_asr', REPO / 'scripts' / 'benchmark_asr.py')
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules['benchmark_asr'] = module
    spec.loader.exec_module(module)
    return module


class TestNormalize:
    @pytest.mark.parametrize('text,expected', [
        ('Swiss 123, contact Zurich Approach 118.1.', 'swiss 1 2 3 contact zurich approach 1 1 8 decimal 1'),
        ('swiss one two three contact zurich approach one one eight decimal one',
         'swiss 1 2 3 contact zurich approach 1 1 8 decimal 1'),
        ('one one eight point one', '1 1 8 decimal 1'),
        ('holding point runway 28', 'holding point runway 2 8'),
        ('Climb FL120, QNH 1013', 'climb flight level 1 2 0 qnh 1 0 1 3'),
        ('two thousand feet', '2 0 0 0 feet'),
        ('twenty eight', '2 8'),
        ('runway twenty', 'runway 2 0'),
        ('niner tree fife', '9 3 5'),
        ('X-ray, alfa, Juliet', 'xray alpha juliett'),
        ('Squawk 7000!', 'squawk 7 0 0 0'),
        ('-', ''),
    ])
    def test_normalize(self, text: str, expected: str) -> None:
        assert textnorm.normalize(text) == expected

    def test_token_classes(self) -> None:
        assert textnorm.token_class('7') == 'number' and textnorm.token_class('decimal') == 'number'
        assert textnorm.token_class('swiss') == 'callsign' and textnorm.token_class('bravo') == 'callsign'
        assert textnorm.token_class('runway') == 'word'


class TestScoring:
    def test_class_errors(self, bench: ModuleType) -> None:
        refs = ['swiss 1 2 3 runway 2 8', 'edelweiss 4 5']
        hyps = ['swiss 1 2 4 runway 2 8', 'edelweiss']
        errors = bench.class_errors(refs, hyps)
        assert errors['number'] == pytest.approx(3 / 7)      # of 7 digits: 3→4 substituted, 4 and 5 deleted
        assert errors['callsign'] == 0.0

    def test_silence_references(self, bench: ModuleType) -> None:
        samples = [bench.Sample('a.wav', 'a.wav', 'Swiss 123', 1.0), bench.Sample('b.wav', 'b.wav', '-', 1.0),
                   bench.Sample('c.wav', 'c.wav', '-', 1.0)]
        score = bench.score(bench.Score('m', 'atc'), samples, ['Swiss 123', '', 'Thanks for watching'])
        assert score.wer == 0.0 and score.silence == 2 and score.silence_with_text == 1


def _write(path: Path, seconds: float) -> None:
    t = np.arange(int(16000 * seconds)) / 16000
    audio = np.concatenate([np.zeros(8000), 0.5 * np.sin(2 * np.pi * 800 * t), np.zeros(8000)])
    wavfile.write(path, 16000, (audio * 32767).astype(np.int16))


class TestRun:
    def test_load_samples_skips_missing_references(self, bench: ModuleType, tmp_path: Path) -> None:
        _write(tmp_path / 'a.wav', 1.0)
        (tmp_path / 'a.txt').write_text('Swiss 123\n')
        _write(tmp_path / 'b.wav', 1.0)
        (tmp_path / 'b.txt').write_text('')
        _write(tmp_path / 'c.wav', 1.0)
        samples = bench.load_samples(str(tmp_path))
        assert [s.name for s in samples] == ['a.wav'] and samples[0].seconds == pytest.approx(2.0)

    def test_variants_and_output(self, bench: ModuleType, tmp_path: Path) -> None:
        data = tmp_path / 'data'
        data.mkdir()
        for name, text in [('a', 'Swiss 123, runway 28'), ('b', 'Edelweiss 45, QNH 1013')]:
            _write(data / f'{name}.wav', 1.0)
            (data / f'{name}.txt').write_text(text)
        samples = bench.load_samples(str(data))
        seen: list[Optional[AtcProfile]] = []

        def transcriber(sample: Any, profile: Optional[AtcProfile]) -> tuple[str, int]:
            seen.append(profile)
            if profile is None:
                return 'Swiss one two three runway two eight' if sample.name == 'a.wav' else '', 0
            return ('Swiss 123 runway 28' if sample.name == 'a.wav' else 'Edelweiss 45 QNH 1013'), 1

        base = AtcProfile(prompt='Zurich Tower', hotwords='QNH')
        legacy = bench.run_variant('m', 'legacy', transcriber, samples, base)
        atc = bench.run_variant('m', 'atc-raw-noprompt', transcriber, samples, base)
        assert seen[0] is None
        assert seen[2] is not None and seen[2].prompt is None and not seen[2].preprocess.enabled
        assert legacy.wer == pytest.approx(8 / 15) and legacy.empty == 1    # b: 8 words deleted
        assert atc.wer == 0.0 and atc.rejected_segments == 2

        settings = {'started': '2026-12-10 10:00', 'device': 'cpu', 'compute_type': 'int8', 'threads': 2}
        base_path = bench.write_results([legacy, atc], samples, str(tmp_path / 'results'), settings)
        table = Path(base_path + '.md').read_text()
        assert '| m | atc-raw-noprompt | 0.0% |' in table
        assert table.index('atc-raw-noprompt') < table.index('| m | legacy')      # sorted by WER
        with open(base_path + '_files.csv') as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 4 and rows[0]['reference_norm'] == 'swiss 1 2 3 runway 2 8'

    def test_unknown_variant(self, bench: ModuleType, tmp_path: Path) -> None:
        assert bench.main(['run', '--data', str(tmp_path), '--variants', 'magic']) == 2
        assert bench.main(['run', '--data', str(tmp_path)]) == 1          # no data
