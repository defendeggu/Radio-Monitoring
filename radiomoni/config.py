"""
Central configuration for the RadioMoni API.

All settings are read from environment variables once at import time.
Modules should import values from here instead of calling os.getenv directly.
"""

import os


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or value == '':
        return default
    return value.strip().lower() in ('1', 'true', 'yes', 'on')


def _int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value.strip() == '':
        return default
    return int(value)


def _float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None or value.strip() == '':
        return default
    return float(value)


def _list(name: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, '').split(',') if item.strip()]


# --- Security ---------------------------------------------------------------
API_KEYS: list[str] = _list('API_KEYS')
TRUSTED_IPS: list[str] = _list('TRUSTED_IPS')
CORS_ORIGINS: list[str] = _list('CORS_ORIGINS')
# Without API keys the API refuses to start unless this is explicitly set.
ALLOW_INSECURE: bool = _bool('ALLOW_INSECURE')
# Key that only opens /metrics/* (Metricbeat reads GPU usage with it). Empty = disabled.
METRICS_API_KEY: str = os.getenv('METRICS_API_KEY', '')
# Number of reverse proxies in front of the API (nginx = 1). Used for X-Forwarded-For.
PROXY_COUNT: int = _int('PROXY_COUNT', 1)

# --- Storage ----------------------------------------------------------------
# "elasticsearch" (full stack) or "sqlite" (light profile, no ELK)
STORAGE_BACKEND: str = os.getenv('STORAGE_BACKEND', 'elasticsearch').strip().lower()
SQLITE_PATH: str = os.getenv('SQLITE_PATH', './data/radiomoni.sqlite3')

# --- Redis ------------------------------------------------------------------
REDIS_HOST: str = os.getenv('REDIS_HOST', 'localhost')
REDIS_PORT: int = _int('REDIS_PORT', 6379)
REDIS_DB: int = _int('REDIS_DB', 0)
REDIS_PASSWORD: str | None = os.getenv('REDIS_PASSWORD') or None
# Tests use an in-process fake Redis (requires the "fakeredis" dev dependency).
REDIS_FAKE: bool = _bool('SKIP_REDIS_CHECK') or _bool('REDIS_FAKE')

# --- Recordings -------------------------------------------------------------
RECORDING_DIR: str = os.getenv('AUDIO_OUTPUT_DIR', './recordings')
RECORDING_RETENTION_DAYS: int = _int('RECORDING_RETENTION_DAYS', 30)
MIN_FREE_DISK_MB: int = _int('MIN_FREE_DISK_MB', 500)
# Secret for signed recording links (audio player in Kibana). Empty = no links.
RECORDING_LINK_SECRET: str = os.getenv('RECORDING_LINK_SECRET', '')

# --- Whisper ----------------------------------------------------------------
WHISPER_MODEL: str = os.getenv('WHISPER_MODEL', 'small')
WHISPER_DEVICE: str = os.getenv('WHISPER_DEVICE', 'cpu')
WHISPER_COMPUTE_TYPE: str = os.getenv('WHISPER_COMPUTE_TYPE', 'int8')
WHISPER_BEAM_SIZE: int = _int('WHISPER_BEAM_SIZE', 5)
WHISPER_INITIAL_PROMPT: str | None = os.getenv('WHISPER_INITIAL_PROMPT') or None

# --- ATC speech recognition profile (airband AM, 118-137 MHz) ----------------
# Off by default: every transcription behaves as before. When enabled, AM voice
# in the airband (VOX, captures, /capture/transcribe) uses the settings below;
# asr_profile=atc in a request selects them explicitly.
ASR_ATC_ENABLED: bool = _bool('ASR_ATC_ENABLED', False)
# Model for the profile: name, Hugging Face repo (CTranslate2 format) or a path such as
# /app/models/ct2/<name> (scripts/convert_model.sh). Empty = the WHISPER_MODEL instance.
ASR_ATC_MODEL: str = os.getenv('ASR_ATC_MODEL', '').strip()
ASR_ATC_DEVICE: str = os.getenv('ASR_ATC_DEVICE', '').strip() or WHISPER_DEVICE
ASR_ATC_COMPUTE_TYPE: str = os.getenv('ASR_ATC_COMPUTE_TYPE', '').strip() or WHISPER_COMPUTE_TYPE
_atc_language = os.getenv('ASR_ATC_LANGUAGE', '').strip().lower()
ASR_ATC_LANGUAGE: str | None = None if _atc_language == 'auto' else (_atc_language or 'en')   # auto = detect
ASR_ATC_BEAM_SIZE: int = _int('ASR_ATC_BEAM_SIZE', 5)
ASR_ATC_VAD: bool = _bool('ASR_ATC_VAD', True)
ASR_ATC_VAD_THRESHOLD: float = _float('ASR_ATC_VAD_THRESHOLD', 0.5)
ASR_ATC_VAD_MIN_SILENCE_MS: int = _int('ASR_ATC_VAD_MIN_SILENCE_MS', 300)
ASR_ATC_VAD_SPEECH_PAD_MS: int = _int('ASR_ATC_VAD_SPEECH_PAD_MS', 200)
# Prompt, hotwords and known hallucinations (sections [prompt], [hotwords], [hallucinations])
ASR_ATC_VOCABULARY: str = os.getenv('ASR_ATC_VOCABULARY', '').strip() or 'config/atc_vocabulary.txt'
ASR_ATC_PROMPT: bool = _bool('ASR_ATC_PROMPT', True)
ASR_ATC_HOTWORDS: bool = _bool('ASR_ATC_HOTWORDS', True)
# Hallucination guard: a segment is rejected when it is probably no speech
# (no_speech_prob above NO_SPEECH_MAX and avg_logprob below LOGPROB_MIN), when the
# model is very unsure (avg_logprob below LOGPROB_FLOOR), when it repeats itself
# (compression ratio above COMPRESSION_MAX) or when it matches a known hallucination.
ASR_ATC_NO_SPEECH_MAX: float = _float('ASR_ATC_NO_SPEECH_MAX', 0.6)
ASR_ATC_LOGPROB_MIN: float = _float('ASR_ATC_LOGPROB_MIN', -1.0)
ASR_ATC_LOGPROB_FLOOR: float = _float('ASR_ATC_LOGPROB_FLOOR', -1.5)
ASR_ATC_COMPRESSION_MAX: float = _float('ASR_ATC_COMPRESSION_MAX', 2.4)
# Audio preprocessing for the profile (only the audio given to Whisper; the WAV is kept as is)
ASR_PREPROCESS: bool = _bool('ASR_PREPROCESS', True)
ASR_PREPROCESS_BANDPASS: str = os.getenv('ASR_PREPROCESS_BANDPASS', '').strip() or '300-3400'   # off = none
ASR_PREPROCESS_NORMALIZE: str = os.getenv('ASR_PREPROCESS_NORMALIZE', '').strip().lower() or 'peak'   # peak|rms|off
ASR_PREPROCESS_TRIM: bool = _bool('ASR_PREPROCESS_TRIM', True)
ASR_PREPROCESS_TRIM_DB: float = _float('ASR_PREPROCESS_TRIM_DB', 8.0)
ASR_PREPROCESS_MIN_SECONDS: float = _float('ASR_PREPROCESS_MIN_SECONDS', 0.5)
# Dataset for later fine-tuning: every ATC transmission as 16 kHz WAV + metadata.csv
# (Hugging Face "audiofolder"). Empty = off. The oldest entries go above MAX_MB.
ASR_DATASET_DIR: str = os.getenv('ASR_DATASET_DIR', '').strip()
ASR_DATASET_MAX_MB: int = _int('ASR_DATASET_MAX_MB', 2000)

# Level of AM in VOX recordings: "peak" scales every 50 ms block to full scale (as before;
# pumps and lifts the noise between words), "carrier" divides by the carrier level, so the
# audio keeps its real modulation depth (recommended for the airband).
VOX_AM_GAIN: str = os.getenv('VOX_AM_GAIN', '').strip().lower() or 'peak'

# Decoders/transcription fall back to fake data only when this is enabled.
SIMULATION_MODE: bool = _bool('SIMULATION_MODE')

# --- Limits -----------------------------------------------------------------
MAX_CAPTURE_SECONDS: dict[str, int] = {'voice': 600, 'aprs': 300, 'pocsag': 120, 'raw': 600}
MAX_STREAM_DURATION: int = _int('MAX_STREAM_DURATION', 86400)
MAX_REPEATER_SCAN_SECONDS: int = _int('MAX_REPEATER_SCAN_SECONDS', 600)
SCAN_SESSION_MAX_AGE_HOURS: int = _int('REPEATER_SESSION_MAX_AGE_HOURS', 24)

# --- Scheduler --------------------------------------------------------------
SCHEDULER_ENABLED: bool = _bool('SCHEDULER_ENABLED', True)
TIMEZONE: str = os.getenv('TZ', 'Europe/Zurich')

# --- Notifications (alerts) -------------------------------------------------
NTFY_URL: str | None = os.getenv('NTFY_URL') or None          # e.g. https://ntfy.sh/my-topic
NTFY_TOKEN: str | None = os.getenv('NTFY_TOKEN') or None
TELEGRAM_BOT_TOKEN: str | None = os.getenv('TELEGRAM_BOT_TOKEN') or None
TELEGRAM_CHAT_ID: str | None = os.getenv('TELEGRAM_CHAT_ID') or None
ALERT_WEBHOOK_URL: str | None = os.getenv('ALERT_WEBHOOK_URL') or None
SMTP_HOST: str | None = os.getenv('SMTP_HOST') or None
SMTP_PORT: int = _int('SMTP_PORT', 587)
SMTP_USER: str | None = os.getenv('SMTP_USER') or None
SMTP_PASSWORD: str | None = os.getenv('SMTP_PASSWORD') or None
SMTP_FROM: str | None = os.getenv('SMTP_FROM') or None
ALERT_EMAIL_TO: str | None = os.getenv('ALERT_EMAIL_TO') or None

# --- Reverse Beacon Network (CW spots) -------------------------------------
# One telnet connection per installation; off unless enabled and a callsign is set.
RBN_ENABLED: bool = _bool('RBN_ENABLED', False)
RBN_CALLSIGN: str = os.getenv('RBN_CALLSIGN', '').strip().upper()
RBN_HOST: str = os.getenv('RBN_HOST', 'telnet.reversebeacon.net').strip()
RBN_PORT: int = _int('RBN_PORT', 7000)
# Commands sent after the callsign, separated by ";" (DX clusters: SET/SKIMMER enables RBN spots)
RBN_LOGIN_COMMANDS: list[str] = [c.strip() for c in os.getenv('RBN_LOGIN_COMMANDS', '').split(';') if c.strip()]
# Only keep spots of skimmers whose callsign starts with one of these prefixes.
# Empty = European skimmers (what is audible in central Europe), "*" = every skimmer.
RBN_DEFAULT_PREFIXES = 'HB,DL,DK,DJ,DF,DM,DO,DA,DB,DC,DD,DG,DH,F,OE,I,ON,OO,PA,PD,G,M,OK,OM,SP,S5,9A,HA,LX,EA,CT,OZ,SM,LA,OH'
RBN_SPOTTER_PREFIXES: list[str] = [] if os.getenv('RBN_SPOTTER_PREFIXES', '').strip() == '*' else [
    p.strip().upper() for p in (os.getenv('RBN_SPOTTER_PREFIXES', '').strip() or RBN_DEFAULT_PREFIXES).split(',')
    if p.strip()]

# --- SDR devices ------------------------------------------------------------------
# USB devices are listed from sysfs (no device is opened); overridable for tests.
SYSFS_USB_ROOT: str = os.getenv('SYSFS_USB_ROOT', '/sys/bus/usb/devices')
# SDRplay RSP (image built with WITH_SDRPLAY=1): Hi-Z port of tuner 1 below 30 MHz,
# broadcast notch filters (auto = MW/FM notch below 30 MHz, on = also DAB, off), bias-T, IF AGC
SDRPLAY_HIZ: bool = _bool('SDRPLAY_HIZ', True)
SDRPLAY_NOTCH: str = (os.getenv('SDRPLAY_NOTCH', 'auto').strip().lower() or 'auto')
SDRPLAY_BIAS_T: bool = _bool('SDRPLAY_BIAS_T', False)
SDRPLAY_AGC: bool = _bool('SDRPLAY_AGC', True)

# --- Contest skimmer ----------------------------------------------------------
# cty.csv, MASTER.SCP and the Most Wanted list are cached here (works without internet).
CONTEST_DATA_DIR: str = os.getenv('CONTEST_DATA_DIR', './data/contest')
# Callsign the skimmer uses as spotter in its DX cluster lines ("HB9XYZ-#"); default RBN_CALLSIGN.
SKIMMER_CALLSIGN: str = (os.getenv('SKIMMER_CALLSIGN', '').strip().upper() or RBN_CALLSIGN or 'RADIOMONI')
# DXCC entities up to this Club Log Most Wanted rank count as rare (priority high).
SKIMMER_RARE_RANK: int = _int('SKIMMER_RARE_RANK', 100)
# N1MM+ UDP broadcasts (RadioInfo, contactinfo): worked log and TX blanking.
N1MM_ENABLED: bool = _bool('N1MM_ENABLED', False)
N1MM_PORT: int = _int('N1MM_PORT', 12060)
# Senders allowed to feed QSOs (IP addresses or networks, comma-separated); empty = any.
N1MM_ALLOWED: list[str] = [p.strip() for p in os.getenv('N1MM_ALLOWED', '').split(',') if p.strip()]
# DX cluster telnet server: spots for the N1MM+ bandmap (read-only, no login check).
CLUSTER_ENABLED: bool = _bool('CLUSTER_ENABLED', False)
CLUSTER_PORT: int = _int('CLUSTER_PORT', 7300)
CLUSTER_MAX_CLIENTS: int = _int('CLUSTER_MAX_CLIENTS', 20)

# --- Logstash ingestion -----------------------------------------------------
LOGSTASH_HTTP_USER: str = os.getenv('LOGSTASH_HTTP_USER', 'radio')
LOGSTASH_HTTP_PASSWORD: str | None = os.getenv('LOGSTASH_HTTP_PASSWORD') or None

# --- OnAir (on-air.dev, separate container, compose profile "onair") ----------
# Base URL of onair-server's remote-control API; empty = the integration is off.
ONAIR_URL: str = os.getenv('ONAIR_URL', '').rstrip('/')
ONAIR_TOKEN: str = os.getenv('ONAIR_TOKEN', '')
# onair-server's data volume, mounted read-only (decoded messages as JSON lines, pictures).
ONAIR_DATA_DIR: str = os.getenv('ONAIR_DATA_DIR', '/onair-data')
# Path of that volume inside the OnAir container (paths in its events start with it).
ONAIR_CONTAINER_DATA_DIR: str = os.getenv('ONAIR_CONTAINER_DATA_DIR', '/data')
# Offer every OnAir mode, not only the chosen families (aviation, sondes, digital voice, ...).
ONAIR_ALL_MODES: bool = _bool('ONAIR_ALL_MODES', False)
# Store OnAir's "insight" events (receiver observations such as "pager silent").
ONAIR_STORE_INSIGHTS: bool = _bool('ONAIR_STORE_INSIGHTS', True)
# Address of the OnAir page (waterfall, Listen) behind the nginx proxy, for the link in the UI;
# empty = http://<host of the RadioMoni page>:8765
ONAIR_PUBLIC_URL: str = os.getenv('ONAIR_PUBLIC_URL', '').rstrip('/')
# OnAir desktop app that follows the OnAir sessions (mode, frequency) on the rtl_tcp share:
# address of its remote-control API, e.g. http://host.docker.internal:8767; empty = off.
ONAIR_DESKTOP_URL: str = os.getenv('ONAIR_DESKTOP_URL', '').rstrip('/')
ONAIR_DESKTOP_TOKEN: str = os.getenv('ONAIR_DESKTOP_TOKEN', '')
# Name (part) of the rtl_tcp network radio in the app; the first rtl_tcp radio when none matches.
ONAIR_DESKTOP_RADIO: str = os.getenv('ONAIR_DESKTOP_RADIO', '') or 'rtl_tcp'

# --- aprs-stats (APRS statistics: trips, places, municipalities; compose profile "aprsstats") ----
# Base URL of aprs-stats' API inside Docker; empty = the integration is off.
APRSSTATS_URL: str = os.getenv('APRSSTATS_URL', '').rstrip('/')
APRSSTATS_TOKEN: str = os.getenv('APRSSTATS_API_TOKEN', '')
# Address of aprs-stats' own page for the link in the UI; empty = http://<host of the RadioMoni page>:8092
APRSSTATS_PUBLIC_URL: str = os.getenv('APRSSTATS_PUBLIC_URL', '').rstrip('/')
# Send APRS packets heard over the air to aprs-stats (it keeps those of its stations).
APRSSTATS_FEED_RF: bool = _bool('APRSSTATS_FEED_RF', True)
# Copy aprs-stats' data (internet packets, imports, trips, places) into Elasticsearch / SQLite.
APRSSTATS_SYNC: bool = _bool('APRSSTATS_SYNC', True)
APRSSTATS_SYNC_SECONDS: int = _int('APRSSTATS_SYNC_SECONDS', 60)

# --- AirSquitter / Radarcape (Jetvision) as a network ADS-B source -------------------
# Base URL of the device (its aircraftlist.json is polled); empty = off.
AIRSQUITTER_URL: str = os.getenv('AIRSQUITTER_URL', '').rstrip('/')
# Name stored in `receiver` for its aircraft (own ADS-B sessions: radiomoni)
AIRSQUITTER_NAME: str = (os.getenv('AIRSQUITTER_NAME', '').strip() or 'airsquitter')
AIRSQUITTER_POLL_SECONDS: int = max(2, _int('AIRSQUITTER_POLL_SECONDS', 5))
# Store a position per aircraft at most this often (the live view gets every poll)
AIRSQUITTER_STORE_SECONDS: int = max(5, _int('AIRSQUITTER_STORE_SECONDS', 60))

# --- Tracks for the Kibana maps (radio-tracks-*, only with Elasticsearch) -----------
TRACKS_ENABLED: bool = _bool('TRACKS_ENABLED', True)
TRACKS_SECONDS: int = max(15, _int('TRACKS_SECONDS', 60))
