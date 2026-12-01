"""
Tags for single aircraft (ADS-B), e.g. "REGA", "Swiss Air Force", "German Air Force".

- One entry per ICAO address in Redis (hash `aircraft_tags`): tags, note, registration, time.
- Every tag has one of a few fixed colours (hash `aircraft_tag_colors`), given on first use and
  changeable. The Kibana map and the web UI draw an aircraft in the colour of its first tag.
- Every ADS-B document stored afterwards carries `tags` (all tags), `tag` (the first one) and
  `tag_color` (its colour name); storage/base.py:prepare_event adds them.
- Saving or removing tags also rewrites the documents already stored for that aircraft
  (radio-adsb-* and its tracks in radio-tracks-*), so a filter on a tag covers the past too.

Kibana cannot write documents; the tags are set on the page "ADS-B · AIS · ISM" (the ICAO
address in Kibana links there).
"""

import json
import logging
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from radiomoni.redis_client import get_redis

logger = logging.getLogger(__name__)

KEY = 'aircraft_tags'
COLORS_KEY = 'aircraft_tag_colors'
# colour names as stored in the documents -> hex (Kibana map: build_dashboards.py, web UI: Decoders.svelte)
COLORS = {'rot': '#DC2626', 'orange': '#EA580C', 'gelb': '#CA8A04', 'gruen': '#16A34A',
          'tuerkis': '#0D9488', 'violett': '#7C3AED', 'pink': '#DB2777', 'braun': '#92400E',
          'oliv': '#6B8E23'}
MAX_TAGS = 5
MAX_TAG_LEN = 30
CACHE_SECONDS = 10.0
ICAO_RE = re.compile(r'^[0-9A-F]{6}$')
FIELDS = ('tags', 'tag', 'tag_color')
RETAG_TRIES = 5

_lock = threading.Lock()
_retag_lock = threading.Lock()     # one rewrite at a time in this process
_cache: tuple[float, dict[str, dict[str, Any]]] = (0.0, {})


def normalize_icao(icao: str) -> str:
    value = str(icao or '').strip().upper()
    if not ICAO_RE.match(value):
        raise ValueError('ICAO address: 6 hex digits')
    return value


def normalize_tags(tags: list[str]) -> list[str]:
    """Trimmed, single spaces, without duplicates (case-insensitive), at most MAX_TAGS.
    No slash: a tag is part of the URL /decoders/adsb/tag-colors/<tag>."""
    out: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        value = ' '.join(str(tag).replace('/', ' ').split())[:MAX_TAG_LEN]
        if value and value.lower() not in seen:
            seen.add(value.lower())
            out.append(value)
    return out[:MAX_TAGS]


def list_tags() -> list[dict[str, Any]]:
    items = [json.loads(v) for v in get_redis().hgetall(KEY).values()]
    items.sort(key=lambda x: (x.get('tags') or [''])[0].lower() + x.get('icao', ''))
    return items


def get(icao: str) -> Optional[dict[str, Any]]:
    raw = get_redis().hget(KEY, normalize_icao(icao))
    return json.loads(raw) if raw else None


def _colors() -> dict[str, str]:
    """tag (lower case) -> colour name"""
    return {k: v for k, v in get_redis().hgetall(COLORS_KEY).items() if v in COLORS}


def color_of(tag: str, assign: bool = False) -> str:
    """The colour name of a tag; a new tag gets the least used colour when `assign` is set."""
    colors = _colors()
    if tag.lower() in colors:
        return colors[tag.lower()]
    used = list(colors.values())
    color = min(COLORS, key=lambda c: (used.count(c), list(COLORS).index(c)))
    if assign:
        get_redis().hset(COLORS_KEY, tag.lower(), color)
    return color


def names() -> list[dict[str, Any]]:
    """All tags in use with their colour and the number of aircraft, most used first."""
    counts: dict[str, int] = {}
    for item in list_tags():
        for tag in item.get('tags', []):
            counts[tag] = counts.get(tag, 0) + 1
    colors = _colors()
    return [{'tag': k, 'aircraft': v, 'color': colors.get(k.lower()) or color_of(k)}
            for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))]


def set_color(tag: str, color: str) -> list[str]:
    """Change the colour of a tag; rewrites the aircraft whose first tag it is. Returns their ICAO addresses."""
    tag = ' '.join(str(tag).split())
    if color not in COLORS:
        raise ValueError(f"colour: one of {', '.join(COLORS)}")
    if not tag:
        raise ValueError('tag missing')
    get_redis().hset(COLORS_KEY, tag.lower(), color)
    _invalidate()
    changed = [item['icao'] for item in list_tags() if item.get('tags') and item['tags'][0].lower() == tag.lower()]
    if changed:
        _retag(changed, lambda: {'tag_color': color_of(tag)})
    return changed


def _invalidate() -> None:
    global _cache
    with _lock:
        _cache = (0.0, {})


def _fields(item: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """The fields an ADS-B document of this aircraft gets (None: untagged)."""
    tags = (item or {}).get('tags') or []
    if not tags:
        return None
    return {'tags': list(tags), 'tag': tags[0], 'tag_color': color_of(tags[0])}


def tag_map() -> dict[str, dict[str, Any]]:
    """ICAO -> {tags, tag, tag_color}, cached for a few seconds (called for every stored ADS-B document)."""
    global _cache
    with _lock:
        loaded, data = _cache
        if time.time() - loaded < CACHE_SECONDS:
            return data
    try:
        items = [json.loads(v) for v in get_redis().hgetall(KEY).values()]
        colors = _colors()
        data = {item['icao']: {'tags': item['tags'], 'tag': item['tags'][0],
                               'tag_color': colors.get(item['tags'][0].lower(), 'rot')}
                for item in items if item.get('tags')}
    except Exception as e:     # Redis away: store without tags rather than not at all
        logger.debug(f"Aircraft tags not available: {e}")
        return data
    with _lock:
        _cache = (time.time(), data)
    return data


def apply(doc: dict[str, Any]) -> dict[str, Any]:
    """Set tags / tag / tag_color of an ADS-B document from the tag list (removes them for untagged aircraft)."""
    for field in FIELDS:
        doc.pop(field, None)
    fields = tag_map().get(str(doc.get('icao') or '').upper())
    if fields:
        doc.update({**fields, 'tags': list(fields['tags'])})
    return doc


def save(icao: str, tags: list[str], note: str = '', registration: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Save the tags of one aircraft (no tags: remove it) and rewrite its stored documents."""
    icao = normalize_icao(icao)
    tags = normalize_tags(tags)
    r = get_redis()
    if not tags:
        r.hdel(KEY, icao)
        item = None
    else:
        prev = get(icao) or {}
        item = {'icao': icao, 'tags': tags, 'note': (note or '').strip()[:200],
                'registration': (registration or prev.get('registration') or '').strip().upper()[:12] or None,
                'updated_at': datetime.now(timezone.utc).isoformat()}
        r.hset(KEY, icao, json.dumps(item))
        for tag in tags:
            color_of(tag, assign=True)
    _invalidate()
    _retag([icao], lambda: _fields(get(icao)))
    return item


def delete(icao: str) -> bool:
    icao = normalize_icao(icao)
    removed = bool(get_redis().hdel(KEY, icao))
    _invalidate()
    if removed:
        _retag([icao], lambda: _fields(get(icao)))
    return removed


def _retag(icaos: list[str], fields: Callable[[], Optional[dict[str, Any]]]) -> None:
    """Rewrite the stored documents of these aircraft, one rewrite at a time. Documents skipped because they
    changed meanwhile (an aircraft stored a new position, a track was rebuilt) are rewritten again with the
    state in Redis at that moment, so the last saved tags win."""
    try:
        from radiomoni.storage.base import get_storage
        with _retag_lock:
            for _ in range(RETAG_TRIES):
                if not get_storage().retag_aircraft(icaos, fields()):
                    return
                time.sleep(1.5)     # skipped documents are found again after the next refresh (1 s)
            logger.warning(f"Stored documents of {', '.join(icaos)} kept changing; tags may be outdated on some")
    except Exception as e:     # the tag is saved; new documents get it in any case
        logger.warning(f"Could not update the stored documents of {', '.join(icaos)}: {e}")
