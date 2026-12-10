"""Kibana objects: filter controls of the dashboards, runtime fields they use, generated files up to date."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

KIBANA = Path(__file__).resolve().parent.parent / 'monitoring' / 'kibana'


@pytest.fixture(scope='module')
def build() -> ModuleType:
    spec = importlib.util.spec_from_file_location('build_dashboards', KIBANA / 'build_dashboards.py')
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _data_views() -> dict[str, dict[str, Any]]:
    lines = (KIBANA / 'dashboards' / 'index-patterns.ndjson').read_text(encoding='utf-8').splitlines()
    return {o['id']: o['attributes'] for o in map(json.loads, lines) if o['type'] == 'index-pattern'}


def _controls(build: ModuleType, name: str) -> list[dict[str, Any]]:
    dash = build.DASHBOARDS[name]()[-1]
    panels = json.loads(dash['attributes']['controlGroupInput']['panelsJSON'])
    return [p['explicitInput'] for p in sorted(panels.values(), key=lambda p: p['order'])]


def test_adsb_tag_control(build: ModuleType) -> None:
    assert [(c['fieldName'], c['title']) for c in _controls(build, 'adsb')] == [('tags', 'Tag'),
                                                                                ('empfaenger', 'Empfänger')]


def test_pocsag_tone_control_uses_runtime_field(build: ModuleType) -> None:
    controls = _controls(build, 'pocsag')
    assert controls[0]['fieldName'] == 'inhalt' and controls[0]['dataViewId'] == build.POCSAG
    runtime = json.loads(_data_views()[build.POCSAG]['runtimeFieldMap'])
    assert "emit('Nur Ton')" in runtime['inhalt']['script']['source']


def test_controls_point_to_known_data_views(build: ModuleType) -> None:
    views = _data_views()
    for name in build.DASHBOARDS:
        dash = build.DASHBOARDS[name]()[-1]
        if 'controlGroupInput' in dash['attributes']:
            for control in _controls(build, name):
                assert control['dataViewId'] in views


def test_generated_files_up_to_date(build: ModuleType) -> None:
    for name, make in build.DASHBOARDS.items():
        expected = ''.join(json.dumps(o, ensure_ascii=False) + '\n' for o in make())
        assert (KIBANA / 'dashboards' / f'{name}-dashboard.ndjson').read_text(encoding='utf-8') == expected, \
            f'{name}: run python monitoring/kibana/build_dashboards.py'
