// Shapes of the API responses used by the UI (see /api/openapi.json for the full API)

export type Modulation = 'FM' | 'AM' | 'USB' | 'LSB';
export type DeviceType = 'auto' | 'hackrf' | 'rtlsdr' | 'airspyhf' | 'usrp' | 'sdrplay';

export interface SdrDetect {
  detected: boolean;
  type: string;
  message?: string;
  frequency_range?: { min_hz: number; max_hz: number; min_mhz: number; max_mhz: number };
  max_sample_rate_hz?: number;
}

export interface LockHolder {
  owner: string;
  kind: string;
  since: string;
  details: Record<string, unknown>;
  device_id?: string;
}

/** One SDR with its own lock (GET /sdr/devices, /sdr/status devices). */
export interface SdrDevice {
  id: string;
  type: string;
  label: string;
  serial?: string | null;
  /** RSPduo: tuner A or B (master/slave, up to 2 MS/s) */
  tuner?: string | null;
  busy: boolean;
  preemptible: boolean;
  holder: LockHolder | null;
  sessions: string[];
}

export interface StreamSession {
  session_id: string;
  mode: string;
  frequency: number;
  duration: number;
  gain: number;
  sample_rate: number;
  status: 'starting' | 'running' | 'stopping' | 'completed' | 'failed' | 'preempted';
  start_time: string;
  end_time: string | null;
  packet_count: number;
  last_packet_time: string | null;
  error: string | null;
  channel_configs?: { mode: string; frequency: number; label: string }[] | null;
  device_id?: string | null;
  device_label?: string | null;
}

export interface SdrStatus {
  busy: boolean;
  /** the holder (waterfall) gives way to any job that is started */
  preemptible?: boolean;
  holder: LockHolder | null;
  active_sessions: StreamSession[];
  /** every connected SDR (several can run jobs at the same time) */
  devices?: SdrDevice[];
  default_device?: string;
}

export interface CaptureJob {
  capture_id: string;
  status: 'queued' | 'capturing' | 'processing' | 'completed' | 'failed';
  mode: string;
  created_at: string;
  result: CaptureResult | null;
  error: string | null;
}

export interface Segment {
  start: number;
  end: number;
  text: string;
}

export interface CaptureResult {
  status: string;
  mode: string;
  capture: { id?: string; audio_file: string; frequency: number; modulation: string; duration: number };
  transcription?: {
    text: string;
    language: string;
    language_probability: number;
    duration: number;
    segments: Segment[];
  };
  aprs?: { packet_count: number; packets: AprsPacket[] };
  pocsag?: { message_count: number; messages: PocsagMessage[] };
  simulation_mode?: boolean;
  warning?: string;
}

export interface AprsPacket {
  uuid?: string;
  source_callsign: string;
  destination_callsign?: string;
  path?: string;
  aprs_type?: string;
  packet_type?: string;
  latitude?: number | null;
  longitude?: number | null;
  altitude?: number | null;
  speed?: number | null;
  course?: number | null;
  message_text?: string | null;
  maidenhead?: string;
  timestamp?: string;
  '@timestamp'?: string;
  frequency?: number;
  raw_packet?: string;
  /** Readable fields (radiomoni/aprs_parse.py); message_text is the summary line. */
  comment?: string;
  symbol?: string | null;
  /** Image name under /aprs-symbols/<id>.png */
  symbol_id?: string | null;
  format?: string;
  object_name?: string;
  object_killed?: boolean;
  addressee?: string;
  device?: string;
  third_party_via?: string;
  /** rf = heard over the air (also when missing: stored before 5.8.0), internet = from aprs-stats */
  reception?: 'rf' | 'internet';
  /** rf | aprs_is | import | beacon */
  reception_source?: string | null;
  igate?: string | null;
  also_rf?: boolean;
  gemeinde?: string | null;
  kanton?: string | null;
}

/** A trip from aprs-stats (GET /aprsstats/trips) */
export interface AprsTrip {
  uuid: string;
  callsign: string;
  start: string;
  end: string | null;
  km: number | null;
  seconds: number | null;
  avg_speed?: number;
  max_speed?: number | null;
  from: string | null;
  to: string | null;
  round_trip: boolean;
}

export interface AprsStatsSummary {
  km: number | null;
  points: number | null;
  devices: number | null;
  days: number | null;
  by_source: Record<string, number>;
  gemeinden: number | null;
  gemeinden_total: number | null;
  kantone: number | null;
  kantone_total: number | null;
  last: string | null;
}

export interface AprsStatsStatus {
  enabled: boolean;
  reachable: boolean;
  version?: string;
  error?: string;
  feed_rf: boolean;
  collector?: { state?: string; login?: string; last_packet_at?: string | null; last_error?: string | null };
  counts?: Record<string, number | string>;
  sync?: { time?: string; ok?: boolean; error?: string | null };
  feed?: Record<string, number>;
}

export interface PocsagMessage {
  uuid?: string;
  address: number;
  function_code?: number;
  message_type: string;
  baud_rate: number;
  message_text?: string | null;
  timestamp?: string;
  '@timestamp'?: string;
  frequency?: number;
}

export interface Aircraft {
  icao: string;
  flight?: string | null;
  altitude_ft?: number | null;
  ground_speed_kt?: number | null;
  track?: number | null;
  squawk?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  rssi?: number | null;
  seen?: number;
  /** radiomoni (own SDR; also when missing) or a network receiver such as airsquitter */
  receiver?: string;
  /** adsb | mlat | flarm | tisb */
  position_source?: string | null;
  registration?: string | null;
  aircraft_type?: string | null;
  operator?: string | null;
  origin?: string | null;
  destination?: string | null;
  distance_km?: number | null;
  /** aircraft tags (stored documents only; the live list gets them from /decoders/adsb/tags) */
  tags?: string[];
  tag_color?: string;
  timestamp?: string;
  '@timestamp'?: string;
}

/** One tagged aircraft (GET /decoders/adsb/tags) */
export interface AircraftTag {
  icao: string;
  tags: string[];
  note?: string;
  registration?: string | null;
  updated_at?: string;
}

/** Tags for all aircraft of an ICAO range (e.g. 4B7F00-4B7FFF); tags of single aircraft take precedence */
export interface AircraftTagRule {
  id: string;
  from: string;
  to: string;
  tags: string[];
  note?: string;
  updated_at?: string;
}

export interface AircraftTagList {
  aircraft: AircraftTag[];
  rules: AircraftTagRule[];
  /** tags in use: colour name, number of aircraft and of rules */
  tags: { tag: string; aircraft: number; rules?: number; color: string }[];
  /** colour name -> hex */
  colors: Record<string, string>;
}

export interface AirSquitterStatus {
  enabled: boolean;
  name: string;
  ok?: boolean;
  time?: string;
  error?: string | null;
  aircraft?: number;
  with_position?: number;
  by_source?: Record<string, number>;
}

export interface Bookmark {
  id: string;
  name: string;
  frequency: number;
  modulation: Modulation;
  mode: 'voice' | 'aprs' | 'pocsag' | 'vox' | 'adsb' | 'ais' | 'ism';
  notes: string;
  tags: string[];
}

export interface RbnSpot {
  callsign: string;
  frequency: number;
  khz: number;
  band: string | null;
  mode: string;
  snr_db: number;
  wpm: number | null;
  type: string;
  skimmers: string[];
  skimmer_count: number;
  best_skimmer: string;
  first_seen: number;
  last_seen: number;
  age_seconds: number;
}

export interface AlertRule {
  id: string;
  name: string;
  enabled: boolean;
  source: string;
  field: string;
  match_type: 'contains' | 'equals' | 'regex';
  pattern: string;
  case_sensitive: boolean;
  channels: string[];
  cooldown_seconds: number;
}

export interface AlertEvent {
  uuid: string;
  timestamp: string;
  rule_id: string;
  rule_name: string;
  source: string;
  summary: string;
}

export interface Schedule {
  id: string;
  name: string;
  enabled: boolean;
  cron: string;
  action: 'stream' | 'capture' | 'vox' | 'decoder' | 'cw' | 'skimmer';
  params: Record<string, unknown>;
  next_run: string | null;
  last_run?: string;
  last_status?: string;
  last_detail?: Record<string, unknown> | null;
}

export interface Recording {
  filename: string;
  size: number;
  created: string;
  has_transcript: boolean;
}

export interface DashboardStats {
  hours: number;
  counts: Record<string, number>;
  timeline: ({ time: string } & Record<string, number | string>)[];
  latest: { aprs: AprsPacket[]; pocsag: PocsagMessage[]; captures: Record<string, unknown>[] };
}

export interface LiveEvent<T = Record<string, unknown>> {
  type: string;
  time: string;
  data: T;
}

/** An OnAir mode offered by RadioMoni (GET /onair/modes) */
export interface OnAirMode {
  id: string;
  family: number;
  sub: string | null;
  name: string;
  default_frequency: number;
  group: string;
}

/** A message decoded by OnAir (index radio-onair-*) */
export interface OnAirMessage {
  uuid: string;
  timestamp?: string;
  '@timestamp'?: string;
  event_type: string;
  family: string;
  mode: string;
  ident: string | null;
  text: string;
  fields: Record<string, unknown>;
  frequency?: number;
  latitude?: number;
  longitude?: number;
  altitude?: number;
  session_id?: string;
}

export interface OnAirStatus {
  enabled: boolean;
  reachable: boolean;
  version?: string | null;
  error?: string;
  receiver?: Record<string, unknown>;
  attribution: string;
  contributors: string;
  sessions: (StreamSession & { onair_mode?: string; onair_mode_name?: string; group?: string })[];
}
