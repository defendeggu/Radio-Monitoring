"""
Tags for single aircraft (ADS-B), e.g. "REGA", "Swiss Air Force", "German Air Force".

- One entry per ICAO address in Redis (hash `aircraft_tags`): tags, note, registration, time.
- Every tag has one of a few fixed colours (hash `aircraft_tag_colors`), given on first use and
  changeable. The Kibana map and the web UI draw an aircraft in the colour of its first tag.
- Every ADS-B document stored afterwards carries `tags` (all tags), `tag` (the first one) and
  `tag_color` (its colour name); storage/base.py:prepare_event adds them.
- Saving or removing tags also rewrites the documents already stored for that aircraft
  (radio-adsb-* and its tracks in radio-tracks-*), so a filter on a tag covers the past too.
- Rules give tags to a range of ICAO addresses (hash `aircraft_tag_rules`), e.g. 4B7F00-4B7FFF, the block of
  the Swiss Air Force: every aircraft of the range gets them, also one never received before. Tags set on a
  single aircraft take precedence; several rules on one aircraft add up, the narrowest range first.

Kibana cannot write documents; the tags are set on the page "ADS-B · AIS · ISM" (the ICAO
address in Kibana links there).
"""

import functools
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
RULES_KEY = 'aircraft_tag_rules'
MAX_RULES = 50
# colour names as stored in the documents -> hex (Kibana map: build_dashboards.py, web UI: Decoders.svelte)
COLORS = {'rot': '#DC2626', 'orange': '#EA580C', 'gelb': '#CA8A04', 'gruen': '#16A34A',
          'tuerkis': '#0D9488', 'violett': '#7C3AED', 'pink': '#DB2777', 'braun': '#92400E',
          'oliv': '#6B8E23'}
MAX_TAGS = 5
MAX_TAG_LEN = 30
CACHE_SECONDS = 10.0
ICAO_RE = re.compile(r'^[0-9A-F]{6}$')
RANGE_RE = re.compile(r'^([0-9A-F]{1,6})(?:\s*[-–]\s*([0-9A-F]{6}))?$')
FIELDS = ('tags', 'tag', 'tag_color')
RETAG_TRIES = 5

_lock = threading.Lock()
_retag_lock = threading.Lock()     # one rewrite at a time in this process
_cache: tuple[float, Optional['_State']] = (0.0, None)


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
    """All tags in use (aircraft and rules) with their colour, the number of aircraft and of rules, most used first."""
    counts: dict[str, list[int]] = {}
    for item in list_tags():
        for tag in item.get('tags', []):
            counts.setdefault(tag, [0, 0])[0] += 1
    for rule in list_rules():
        for tag in rule.get('tags', []):
            key = next((k for k in counts if k.lower() == tag.lower()), tag)
            counts.setdefault(key, [0, 0])[1] += 1
    colors = _colors()
    return [{'tag': k, 'aircraft': v[0], 'rules': v[1], 'color': colors.get(k.lower()) or color_of(k)}
            for k, v in sorted(counts.items(), key=lambda kv: (-kv[1][0] - kv[1][1], kv[0].lower()))]


# --------------------------------------------------------------------------- rules (ICAO ranges)

def parse_range(value: str) -> tuple[str, str]:
    """'4B7F' (all addresses starting with it) or '4B7F00-4B7FFF' -> ('4B7F00', '4B7FFF')."""
    m = RANGE_RE.match(str(value or '').strip().upper())
    if not m:
        raise ValueError('ICAO range: a prefix such as 4B7F or a range such as 4B7F00-4B7FFF')
    first, last = m.group(1), m.group(2)
    if last is None:
        first, last = first.ljust(6, '0'), first.ljust(6, 'F')
    elif len(first) != 6:
        raise ValueError('ICAO range: both ends with 6 hex digits')
    if first > last:
        raise ValueError('ICAO range: the first address is above the last one')
    return first, last


def list_rules() -> list[dict[str, Any]]:
    rules = [json.loads(v) for v in get_redis().hgetall(RULES_KEY).values()]
    rules.sort(key=lambda r: (r['from'], r['to']))
    return rules


def _known(first: str, last: str) -> list[str]:
    """ICAO addresses of the range with stored ADS-B documents."""
    from radiomoni.storage.base import get_storage
    return get_storage().aircraft_in_range(first, last)


def save_rule(value: str, tags: list[str], note: str = '') -> dict[str, Any]:
    """Give tags to all aircraft of an ICAO range (replaces a rule with the same range) and rewrite the stored
    documents of the aircraft in it."""
    first, last = parse_range(value)
    tags = normalize_tags(tags)
    if not tags:
        raise ValueError('tags missing')
    r = get_redis()
    rule_id = f'{first}-{last}'
    if not r.hexists(RULES_KEY, rule_id) and r.hlen(RULES_KEY) >= MAX_RULES:
        raise ValueError(f'at most {MAX_RULES} rules')
    rule = {'id': rule_id, 'from': first, 'to': last, 'tags': tags, 'note': (note or '').strip()[:200],
            'updated_at': datetime.now(timezone.utc).isoformat()}
    r.hset(RULES_KEY, rule_id, json.dumps(rule))
    for tag in tags:
        color_of(tag, assign=True)
    _invalidate()
    _retag_range(first, last)
    return rule


def delete_rule(rule_id: str) -> bool:
    first, last = parse_range(rule_id)
    removed = bool(get_redis().hdel(RULES_KEY, f'{first}-{last}'))
    _invalidate()
    if removed:
        _retag_range(first, last)
    return removed


def _retag_range(first: str, last: str) -> None:
    """Rewrite the stored documents of the aircraft of a range, grouped by the tags they get now
    (overlapping rules can give different tags inside one range); aircraft with own tags stay as they are."""
    state = _load()
    groups: dict[str, list[str]] = {}
    for icao in _known(first, last):
        if icao not in state.aircraft:
            groups.setdefault(json.dumps(state.fields(icao), sort_keys=True), []).append(icao)
    for icaos in groups.values():
        _retag(icaos, functools.partial(_current_fields, icaos[0]))


def _current_fields(icao: str) -> Optional[dict[str, Any]]:
    return _load().fields(icao)


def set_color(tag: str, color: str) -> list[str]:
    """Change the colour of a tag; rewrites the aircraft whose first tag it is. Returns their ICAO addresses."""
    tag = ' '.join(str(tag).split())
    if color not in COLORS:
        raise ValueError(f"colour: one of {', '.join(COLORS)}")
    if not tag:
        raise ValueError('tag missing')
    get_redis().hset(COLORS_KEY, tag.lower(), color)
    _invalidate()
    state = _load()
    changed = [icao for icao, f in state.aircraft.items() if f['tag'].lower() == tag.lower()]
    for rule in state.rules:
        if any(t.lower() == tag.lower() for t in rule['tags']):
            changed += [icao for icao in _known(rule['from'], rule['to'])
                        if icao not in state.aircraft and icao not in changed
                        and (state.fields(icao) or {}).get('tag', '').lower() == tag.lower()]
    if changed:
        _retag(changed, lambda: {'tag_color': color_of(tag)})
    return changed


def _invalidate() -> None:
    global _cache
    with _lock:
        _cache = (0.0, None)


class _State:
    """Tags of single aircraft, the rules and the colours, read once from Redis."""

    def __init__(self, aircraft: list[dict[str, Any]], rules: list[dict[str, Any]], colors: dict[str, str]):
        self.colors = colors
        self.aircraft = {item['icao']: self._doc(item['tags']) for item in aircraft if item.get('tags')}
        # narrowest range first: its tags lead
        self.rules = sorted((r for r in rules if r.get('tags')),
                            key=lambda r: (int(r['to'], 16) - int(r['from'], 16), r['from']))

    def _doc(self, tags: list[str]) -> dict[str, Any]:
        return {'tags': list(tags), 'tag': tags[0], 'tag_color': self.colors.get(tags[0].lower(), 'rot')}

    def fields(self, icao: str) -> Optional[dict[str, Any]]:
        """The fields an ADS-B document of this aircraft gets (None: untagged)."""
        icao = str(icao or '').upper()
        if icao in self.aircraft:
            return self.aircraft[icao]
        tags = normalize_tags([t for r in self.rules if r['from'] <= icao <= r['to'] for t in r['tags']])
        return self._doc(tags) if tags else None


def _load() -> _State:
    r = get_redis()
    return _State([json.loads(v) for v in r.hgetall(KEY).values()],
                  [json.loads(v) for v in r.hgetall(RULES_KEY).values()], _colors())


def _state() -> Optional[_State]:
    """The tag state, cached for a few seconds (needed for every stored ADS-B document); None without Redis."""
    global _cache
    with _lock:
        loaded, state = _cache
        if state is not None and time.time() - loaded < CACHE_SECONDS:
            return state
    try:
        state = _load()
    except Exception as e:     # Redis away: store without tags rather than not at all
        logger.debug(f"Aircraft tags not available: {e}")
        return _cache[1]
    with _lock:
        _cache = (time.time(), state)
    return state


def fields_for(icao: str) -> Optional[dict[str, Any]]:
    """tags / tag / tag_color of an aircraft: its own tags, else those of the rules for its range."""
    state = _state()
    return state.fields(icao) if state else None


def apply(doc: dict[str, Any]) -> dict[str, Any]:
    """Set tags / tag / tag_color of an ADS-B document from the tag list (removes them for untagged aircraft)."""
    for field in FIELDS:
        doc.pop(field, None)
    fields = fields_for(str(doc.get('icao') or ''))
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
    _retag([icao], lambda: _load().fields(icao))
    return item


def delete(icao: str) -> bool:
    icao = normalize_icao(icao)
    removed = bool(get_redis().hdel(KEY, icao))
    _invalidate()
    if removed:
        _retag([icao], lambda: _load().fields(icao))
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
