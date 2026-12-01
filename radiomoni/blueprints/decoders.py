"""
Read access to ADS-B, AIS and ISM sensor data plus decoder availability.
"""

from typing import Any, Optional

from flask import Blueprint, Response, jsonify

from radiomoni import aircraft_tags, airsquitter
from radiomoni.api_docs import api, parse_body, parse_query
from radiomoni.errors import ApiError
from radiomoni.decoders.external import DEFAULT_FREQUENCIES, TOOLS, tool_available
from radiomoni.schemas import AircraftTagModel, EventSearchQuery, TagColorModel, TagRuleModel
from radiomoni.storage.base import get_storage

decoders_bp = Blueprint('decoders', __name__)

KINDS = ('adsb', 'ais', 'ism')
OWN_RECEIVER = 'radiomoni'


def _receiver_filter(docs: list[dict[str, Any]], receiver: Optional[str]) -> list[dict[str, Any]]:
    """ADS-B documents of one receiver; documents without `receiver` (before 5.8.0) are the own SDR."""
    if not receiver:
        return docs
    return [d for d in docs if (d.get('receiver') or OWN_RECEIVER) == receiver]


def _tag_filter(docs: list[dict[str, Any]], tag: Optional[str]) -> list[dict[str, Any]]:
    """ADS-B documents of aircraft with this tag (current tag list, case-insensitive)."""
    if not tag:
        return docs
    wanted = tag.strip().lower()
    return [d for d in docs
            if wanted in (t.lower() for t in (aircraft_tags.fields_for(str(d.get('icao') or '')) or {}).get('tags', []))]


@decoders_bp.get('/decoders')
@api('Available external decoders', tags=['Decoders'])
def list_decoders() -> Response:
    return jsonify({'decoders': [
        {'decoder': kind, 'tool': TOOLS[kind], 'installed': tool_available(kind),
         'default_frequency': DEFAULT_FREQUENCIES[kind], 'hardware': 'rtlsdr'}
        for kind in KINDS]})


@decoders_bp.get('/decoders/<kind>/search')
@api('Search stored ADS-B / AIS / ISM documents', tags=['Decoders'], query=EventSearchQuery)
def search(kind: str) -> Response:
    if kind not in KINDS:
        raise ApiError('Unknown decoder', 404)
    q = parse_query(EventSearchQuery)
    term: dict[str, Any] = {}
    if q.icao:
        term['icao'] = q.icao.upper()
    if q.mmsi:
        term['mmsi'] = q.mmsi
    if q.model:
        term['model'] = q.model
    if q.sensor_id:
        term['sensor_id'] = q.sensor_id
    if q.receiver and q.receiver != OWN_RECEIVER:
        term['receiver'] = q.receiver
    post_filter = q.receiver == OWN_RECEIVER or bool(q.tag)
    limit = min(q.limit * 10, 5000) if post_filter else q.limit
    results = get_storage().search_events(kind, hours=q.hours, limit=limit, term=term or None)
    if post_filter:
        hits = _tag_filter(_receiver_filter(results['hits'], q.receiver), q.tag)[:q.limit]
        return jsonify({'status': 'success', 'count': len(hits), 'results': hits})
    return jsonify({'status': 'success', 'count': results['total'], 'results': results['hits']})


@decoders_bp.get('/decoders/<kind>/latest')
@api('Latest document per aircraft / ship / sensor', tags=['Decoders'], query=EventSearchQuery)
def latest(kind: str) -> Response:
    if kind not in KINDS:
        raise ApiError('Unknown decoder', 404)
    q = parse_query(EventSearchQuery)
    key = {'adsb': 'icao', 'ais': 'mmsi', 'ism': 'sensor_id'}[kind]
    hits = get_storage().search_events(kind, hours=q.hours, limit=min(q.limit * 20, 5000))['hits']
    hits = _tag_filter(_receiver_filter(hits, q.receiver), q.tag)
    seen: dict[str, dict[str, Any]] = {}
    for doc in hits:  # newest first
        ident = str(doc.get(key) or '')
        if ident and ident not in seen:
            seen[ident] = doc
    items = list(seen.values())[:q.limit]
    return jsonify({'status': 'success', 'count': len(items), 'results': items})


@decoders_bp.get('/decoders/airsquitter/status')
@api('Jetvision AirSquitter / Radarcape as network ADS-B source: reachable, aircraft by ADS-B / MLAT / FLARM',
     tags=['Decoders'])
def airsquitter_status() -> Response:
    return jsonify({'status': 'success', **airsquitter.status()})


@decoders_bp.get('/decoders/adsb/tags')
@api('Tagged aircraft (e.g. REGA, Swiss Air Force) and the tags in use', tags=['Decoders'])
def list_aircraft_tags() -> Response:
    return jsonify({'status': 'success', 'aircraft': aircraft_tags.list_tags(), 'rules': aircraft_tags.list_rules(),
                    'tags': aircraft_tags.names(), 'colors': aircraft_tags.COLORS})


@decoders_bp.put('/decoders/adsb/tag-rules')
@api('Give tags to all aircraft of an ICAO range (prefix 4B7F or 4B7F00-4B7FFF); replaces a rule with the same '
     'range and rewrites the stored documents of the range. Tags of single aircraft take precedence.',
     tags=['Decoders'], body=TagRuleModel)
def save_tag_rule() -> Response:
    body = parse_body(TagRuleModel)
    try:
        rule = aircraft_tags.save_rule(body.range, body.tags, body.note)
    except ValueError as e:
        raise ApiError(str(e), 400)
    return jsonify({'status': 'success', 'rule': rule})


@decoders_bp.delete('/decoders/adsb/tag-rules/<rule_id>')
@api('Remove a rule (id: 4B7F00-4B7FFF)', tags=['Decoders'], responses={404: 'Not found'})
def delete_tag_rule(rule_id: str) -> Response:
    try:
        removed = aircraft_tags.delete_rule(rule_id)
    except ValueError as e:
        raise ApiError(str(e), 400)
    if not removed:
        raise ApiError('No such rule', 404)
    return jsonify({'status': 'success'})


@decoders_bp.put('/decoders/adsb/tags/<icao>')
@api('Set the tags of one aircraft (ICAO address); also rewrites its stored documents and tracks',
     tags=['Decoders'], body=AircraftTagModel)
def save_aircraft_tags(icao: str) -> Response:
    body = parse_body(AircraftTagModel)
    try:
        item = aircraft_tags.save(icao, body.tags, body.note, body.registration)
    except ValueError as e:
        raise ApiError(str(e), 400)
    return jsonify({'status': 'success', 'aircraft': item})


@decoders_bp.put('/decoders/adsb/tag-colors/<tag>')
@api('Set the colour of a tag (map in Kibana and in the web UI); rewrites the aircraft whose first tag it is',
     tags=['Decoders'], body=TagColorModel)
def save_tag_color(tag: str) -> Response:
    color = parse_body(TagColorModel).color
    try:
        changed = aircraft_tags.set_color(tag, color)
    except ValueError as e:
        raise ApiError(str(e), 400)
    return jsonify({'status': 'success', 'tag': tag, 'color': color, 'aircraft': changed})


@decoders_bp.delete('/decoders/adsb/tags/<icao>')
@api('Remove all tags of one aircraft', tags=['Decoders'], responses={404: 'Not found'})
def delete_aircraft_tags(icao: str) -> Response:
    try:
        removed = aircraft_tags.delete(icao)
    except ValueError as e:
        raise ApiError(str(e), 400)
    if not removed:
        raise ApiError('Aircraft has no tags', 404)
    return jsonify({'status': 'success'})
