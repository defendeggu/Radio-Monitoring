"""Tags for single aircraft: storage in Redis, tags on new and stored ADS-B documents, API, tracks."""

from datetime import datetime, timedelta, timezone

import pytest

from radiomoni import aircraft_tags, tracks
from radiomoni.storage.base import get_storage


@pytest.fixture(autouse=True)
def fresh_cache():
    aircraft_tags._invalidate()     # the tag map of an earlier test must not leak in
    yield
    aircraft_tags._invalidate()


def _store(icao: str, **extra):
    get_storage().index_event('adsb', {'icao': icao, 'flight': 'TST1', 'latitude': 46.9, 'longitude': 7.4, **extra})


def _stored(icao: str) -> list[dict]:
    return get_storage().search_events('adsb', hours=1, limit=100, term={'icao': icao})['hits']


def test_normalize_tags():
    assert aircraft_tags.normalize_tags(['  REGA ', 'rega', 'Swiss   Air Force', '', 'x' * 40, 'A/B']) == \
        ['REGA', 'Swiss Air Force', 'x' * 30, 'A B']
    assert len(aircraft_tags.normalize_tags([f't{i}' for i in range(9)])) == aircraft_tags.MAX_TAGS


@pytest.mark.parametrize('icao', ['', '4B1', 'XYZXYZ', '4B12345'])
def test_invalid_icao(icao):
    with pytest.raises(ValueError):
        aircraft_tags.save(icao, ['REGA'])


def test_new_documents_get_tags():
    aircraft_tags.save('4b1a2c', ['REGA', 'Helikopter'], note='Basis Bern')
    _store('4B1A2C')
    _store('4B9999')
    tagged, = _stored('4B1A2C')
    assert tagged['tags'] == ['REGA', 'Helikopter'] and tagged['tag'] == 'REGA' and tagged['tag_color'] == 'rot'
    untagged, = _stored('4B9999')
    assert 'tags' not in untagged and 'tag' not in untagged


def test_save_and_remove_rewrite_stored_documents():
    _store('3E0001')
    _store('3E0001')
    aircraft_tags.save('3E0001', ['German Air Force'])
    assert all(d['tags'] == ['German Air Force'] and d['tag'] == 'German Air Force' for d in _stored('3E0001'))
    aircraft_tags.save('3E0001', [])           # no tags: removed from the list and the documents
    assert aircraft_tags.get('3E0001') is None
    assert all('tags' not in d and 'tag' not in d and 'tag_color' not in d for d in _stored('3E0001'))


def test_colors_assigned_and_changed():
    aircraft_tags.save('4B0001', ['REGA'])
    aircraft_tags.save('4B0002', ['Swiss Air Force', 'REGA'])
    aircraft_tags.save('4B0003', ['swiss air force'])     # same tag, other spelling: same colour
    assert aircraft_tags.color_of('REGA') == 'rot'
    assert aircraft_tags.color_of('Swiss Air Force') == 'orange'
    _store('4B0002')
    assert _stored('4B0002')[0]['tag_color'] == 'orange'
    assert sorted(aircraft_tags.set_color('swiss AIR force', 'violett')) == ['4B0002', '4B0003']
    assert _stored('4B0002')[0]['tag_color'] == 'violett'
    with pytest.raises(ValueError):
        aircraft_tags.set_color('REGA', 'blau')


def test_documents_without_tags_drop_stale_fields():
    # a document that arrives with old tag fields (e.g. copied) gets the current state
    _store('4B0000', tags=['Alt'], tag='Alt')
    assert 'tags' not in _stored('4B0000')[0]


def test_api(client):
    r = client.put('/decoders/adsb/tags/4b1a2c', json={'tags': ['REGA'], 'note': 'Christophorus', 'registration': 'hb-zrc'})
    assert r.status_code == 200
    assert r.get_json()['aircraft'] == {**r.get_json()['aircraft'], 'icao': '4B1A2C', 'tags': ['REGA'],
                                        'registration': 'HB-ZRC'}
    client.put('/decoders/adsb/tags/4B1A2D', json={'tags': ['REGA', 'Helikopter']})
    client.put('/decoders/adsb/tags/4B7001', json={'tags': ['Swiss Air Force']})
    data = client.get('/decoders/adsb/tags').get_json()
    assert [a['icao'] for a in data['aircraft']] == ['4B1A2C', '4B1A2D', '4B7001']
    assert data['tags'][0] == {'tag': 'REGA', 'aircraft': 2, 'color': 'rot'}
    assert data['colors']['rot'].startswith('#')
    r = client.put('/decoders/adsb/tag-colors/Swiss Air Force', json={'color': 'tuerkis'})
    assert r.status_code == 200 and r.get_json()['aircraft'] == ['4B7001']
    assert client.put('/decoders/adsb/tag-colors/REGA', json={'color': 'blau'}).status_code == 400

    _store('4B1A2C')
    _store('4B7001')
    found = client.get('/decoders/adsb/latest', query_string={'tag': 'rega'}).get_json()['results']
    assert [d['icao'] for d in found] == ['4B1A2C']
    found = client.get('/decoders/adsb/search', query_string={'tag': 'Swiss Air Force'}).get_json()['results']
    assert [d['icao'] for d in found] == ['4B7001']

    assert client.put('/decoders/adsb/tags/nothex', json={'tags': ['x']}).status_code == 400
    assert client.put('/decoders/adsb/tags/4B1A2C', json={'tags': ['x'] * 6}).status_code == 400
    assert client.delete('/decoders/adsb/tags/4B7001').status_code == 200
    assert client.delete('/decoders/adsb/tags/4B7001').status_code == 404
    assert 'tags' not in _stored('4B7001')[0]


def test_track_carries_tags():
    t0 = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
    points = [{'@timestamp': (t0 + timedelta(minutes=i)).isoformat(), 'icao': '4B1A2C', 'latitude': 46.9 + i / 100,
               'longitude': 7.4, 'tags': ['REGA'], 'tag': 'REGA', 'tag_color': 'rot'} for i in range(3)]
    seg, = tracks.segments(tracks.KINDS['adsb'], points)
    doc = tracks.track_document(tracks.KINDS['adsb'], '4B1A2C', seg)
    assert doc is not None and doc['tags'] == ['REGA'] and doc['tag'] == 'REGA' and doc['tag_color'] == 'rot'


def test_retag_retries_skipped_documents_with_the_current_state(monkeypatch):
    # Elasticsearch skips documents changed meanwhile (conflicts=proceed); the rewrite is repeated with
    # the tags in Redis at that moment, so the last saved state wins.
    calls = []

    class Storage:
        def retag_aircraft(self, icaos, fields):
            calls.append((list(icaos), fields))
            return 3 if len(calls) == 1 else 0

    monkeypatch.setattr('radiomoni.storage.base.get_storage', lambda: Storage())
    monkeypatch.setattr(aircraft_tags.time, 'sleep', lambda s: None)
    aircraft_tags.save('4B32FD', ['REGA'])
    aircraft_tags.save('4B3301', ['REGA'])
    calls.clear()
    assert aircraft_tags.set_color('rega', 'gelb') == ['4B32FD', '4B3301']
    assert calls == [(['4B32FD', '4B3301'], {'tag_color': 'gelb'})] * 2     # one call for all aircraft, repeated once
