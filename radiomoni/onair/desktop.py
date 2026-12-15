"""
OnAir desktop app follows RadioMoni's OnAir sessions.

The container shares its raw samples as rtl_tcp (ONAIR_SHARE_RTLTCP); the desktop
app uses that share as a network radio. When ONAIR_DESKTOP_URL is set, RadioMoni
sends the session's mode, frequency and sample rate to the app's remote-control
API (the same /api/v1 as onair-server) and starts it on that network radio, so the
app shows what the session receives. When the session ends, the app is stopped.

Best effort: an app that is closed or refuses a request only gives a log line,
the session itself runs on. The app never gets a gain: the radio is the
container's, the app only reads its samples.
"""

import logging
import re
import threading
from typing import Any, Optional

from radiomoni import config
from radiomoni.onair.client import OnAirClient, OnAirError

logger = logging.getLogger(__name__)

TIMEOUT = 4.0


def enabled() -> bool:
    return bool(config.ONAIR_DESKTOP_URL)


def find_network_radio(app_devices: list[dict[str, Any]], match: str) -> int:
    """The app's index of the rtl_tcp share (by name, else the first rtl_tcp network radio)."""
    want = match.strip().lower()
    by_name = [d for d in app_devices if want and want in str(d.get('name', '')).lower()]
    by_kind = [d for d in app_devices                # the app lists it as kind "native"
               if str(d.get('kind', '')).lower().replace('_', '') == 'rtltcp'
               or str(d.get('name', '')).lower().startswith('rtl_tcp')]
    found = by_name or by_kind
    if not found:
        names = ', '.join(str(d.get('name')) for d in app_devices) or 'none'
        raise OnAirError(f"the OnAir app has no rtl_tcp radio matching {match!r} (its radios: {names})")
    return int(found[0]['index'])


def _norm(name: str) -> str:
    return re.sub(r'mode|[^a-z0-9]', '', name.lower())


def app_mode(mode: dict[str, Any], server_modes: list[dict[str, Any]],
             app_modes: list[dict[str, Any]]) -> dict[str, Any]:
    """The /mode body for the app. Its family numbers differ from onair-server's (the server
    counts its list, the app has its own ids), so the mode is found by sub-mode or name."""
    name, sub = str(mode.get('name') or ''), mode.get('sub')

    def body(m: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {'family': int(m['family'])}
        if m.get('sub'):
            out['sub'] = m['sub']
        return out

    for m in app_modes:                                       # same name (most modes)
        if str(m.get('name', '')).lower() == name.lower() and m.get('sub') == sub:
            return body(m)
    if sub:                                                   # same sub-mode id
        for m in app_modes:
            if m.get('sub') == sub:
                return body(m)
    else:                                                     # a group (Pagers, Marine ...): by its sub-modes
        subs = {m.get('sub') for m in server_modes if m.get('family') == mode.get('family') and m.get('sub')}
        for m in app_modes:
            if m.get('sub') in subs:
                return {'family': int(m['family'])}
    want = _norm(name)
    plain = [(m, _norm(str(m.get('name', '')))) for m in app_modes if not m.get('sub')]
    shorter = [(m, n) for m, n in plain if len(n) >= 2 and want.startswith(n)]      # FM broadcast -> FM
    if shorter:
        return body(max(shorter, key=lambda x: len(x[1]))[0])
    longer = [(m, n) for m, n in plain if want and n.startswith(want)]              # dPMR -> dPMR / PMR446
    if longer:
        return body(min(longer, key=lambda x: len(x[1]))[0])
    raise OnAirError(f"the OnAir app has no mode like {name!r}")


class DesktopFollower:
    """Tunes the desktop app like one session and stops it again; every call runs in a thread."""

    def __init__(self, server: OnAirClient, client: Optional[OnAirClient] = None):
        self.server = server
        self.client = client or OnAirClient(base_url=config.ONAIR_DESKTOP_URL,
                                            token=config.ONAIR_DESKTOP_TOKEN, timeout=TIMEOUT)
        self.started = False
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

    def follow(self, mode: dict[str, Any], frequency: int, sample_rate: int) -> None:
        self._thread = threading.Thread(target=self._follow, args=(mode, frequency, sample_rate),
                                        name='onair-desktop', daemon=True)
        self._thread.start()

    def _follow(self, mode: dict[str, Any], frequency: int, sample_rate: int) -> None:
        with self._lock:
            try:
                c = self.client
                body = app_mode(mode, self.server.modes(), c.modes())
                c.post('stop')
                c.post('mode', body)
                if frequency:
                    c.post('frequency', {'hz': int(frequency)})
                if sample_rate:
                    # the share sends the container's rate; the app has to read it at that rate
                    c.post('samplerate', {'hz': int(sample_rate)})
                c.start(find_network_radio(c.devices(), config.ONAIR_DESKTOP_RADIO))
                self.started = True
                logger.info(f"OnAir app follows: {mode.get('id')} at {frequency} Hz")
            except (OnAirError, KeyError, ValueError) as e:
                logger.warning(f"OnAir app does not follow the session: {e}")

    def stop(self, wait: float = TIMEOUT) -> None:
        """Stop the app, but only when this follower started it."""
        if self._thread:
            self._thread.join(timeout=wait)
        with self._lock:
            if not self.started:
                return
            self.started = False
            try:
                self.client.stop()
            except OnAirError as e:
                logger.warning(f"OnAir app could not be stopped: {e}")
