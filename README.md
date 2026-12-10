# RadioMoni

🇬🇧 **[English Version](#english-version)** below

Funküberwachung mit Software Defined Radio: aufnehmen, dekodieren, transkribieren, durchsuchen und alarmieren. Das Ganze läuft als Docker-Stack mit Weboberfläche, REST-API und optional mit Elasticsearch/Kibana (Elastic Stack 9.5.7).

[![CI](https://github.com/defendeggu/Radio-Monitoring/actions/workflows/ci.yml/badge.svg)](https://github.com/defendeggu/Radio-Monitoring/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-5.12.1-06b6d4)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## Funktionen

- **Sprache:** FM/AM/SSB aufnehmen und mit [faster-whisper](https://github.com/SYSTRAN/faster-whisper) transkribieren, auf CPU oder NVIDIA-GPU
- **VOX-Aufnahme:** einen Kanal dauerhaft überwachen. Aufgenommen und transkribiert wird nur, wenn jemand sendet. Für Flugfunk gibt es ein eigenes ATC-Profil mit Vorverarbeitung, Vokabular und Halluzinationsfilter ([ATC-Modelle & Benchmark](#atc-modelle--benchmark)).
- **Spektrum / Wasserfall:** Frequenzbereich live ansehen und im Browser mithören (FM, AM, SSB, CW). Gibt das SDR automatisch frei, sobald ein anderer Job startet.
- **CW-Decoder:** Morse auf Kurzwelle live dekodieren, mit automatischer Tempo- und Frequenzanpassung. Daneben die aktuellen Spots des Reverse Beacon Network; ein Klick stellt den Empfänger auf die Station.
- **Contest-Skimmer:** alle CW-Signale eines Bandsegments gleichzeitig dekodieren (SSB experimentell mit Whisper und Phonetik-Parser, mit Ausschnitt zum Nachhören) und die Rufzeichen nach Contest-Reglement einstufen (neuer Multiplikator, selten, doppelt). Meldet in die Bandmap von N1MM+ (eingebauter DX-Cluster), liest das Log live aus N1MM+ und blendet beim eigenen Senden aus. CQ WW, CQ WPX, IARU-Fieldday, IARU HF Championship, die KW- und UKW-Contests der USKA und die IARU-UKW-Contests.
- **APRS und POCSAG:** als Einzelaufnahme oder im 24/7-Streaming, APRS-Stationen auf einer Karte, Maidenhead-Locator. Jedes APRS-Paket ist gekennzeichnet: über **Funk** oder über **Internet** empfangen
- **Tracks in Kibana:** Auf den Karten für ADS-B, AIS und APRS sind die Positionen eines Flugzeugs, Schiffs oder einer Station zu einer Linie verbunden
- **Flugzeuge taggen:** einzelne Flugzeuge mit Tags wie `REGA` oder `Swiss Air Force` markieren, danach filtern; auf den Karten (RadioMoni und Kibana, Punkte und Tracks) in der Farbe des Tags
- **APRS-Statistik (optional):** [aprs-stats](https://github.com/defendeggu/aprs-stats) als eigene Container: Kilometer, Fahrten, Orte, besuchte Gemeinden und Kantone aus Funk und APRS-IS, Import von aprs.fi; alles auch in Kibana ([docs/aprs-stats.md](docs/aprs-stats.md))
- **ADS-B, AIS, ISM-Sensoren:** Flugzeuge (readsb, RTL-SDR oder HackRF), Schiffe (rtl_ais) und Funksensoren (rtl_433) mit einem RTL-SDR. Dazu optional ein **Jetvision AirSquitter/Radarcape** im Netz als zweite ADS-B-Quelle mit MLAT und FLARM, ohne SDR
- **Repeater-Scan:** Aktivität der Schweizer FM-Relais messen
- **OnAir (optional):** der Empfänger [OnAir](https://on-air.dev/) als eigener Container für ACARS, VDL2, Radiosonden, Digitalfunk (DMR, P25 …), Wettersatelliten, LoRa und mehr; RadioMoni steuert ihn über die SDR-Sperre und speichert, zeigt und alarmiert ([docs/onair.md](docs/onair.md))
- **Mehrere SDRs gleichzeitig:** jedes Gerät mit eigener Sperre, z. B. APRS am HackRF und AIS am RTL-SDR parallel
- **Multi-Channel (USRP N200):** bis zu 8 Kanäle aus einem Breitband-Strom gleichzeitig dekodieren
- **Alarme:** Rufzeichen, Pager-Adressen oder Stichworte melden, per ntfy, Telegram, Webhook oder E-Mail
- **Zeitpläne, Lesezeichen, Export:** Cron-Jobs, Frequenz-Presets, CSV/GeoJSON/KML/ZIP
- **Live-Weboberfläche** (Svelte, Deutsch/Englisch) mit Dashboard, Server-Sent Events und dokumentierter REST-API (OpenAPI 3.1)

## Unterstützte Hardware

| Gerät | Frequenzbereich | Hinweise |
|---|---|---|
| RTL-SDR (v3/v4) | 24 MHz – 1.766 GHz, Kurzwelle per Direct Sampling | einziges Gerät für AIS und ISM-Sensoren |
| HackRF One | 1 MHz – 6 GHz | min. 2 MS/s; auch ADS-B; lange Aufnahmen besser mit RTL-SDR |
| Airspy HF+ | 0.5 kHz – 31 MHz, 60 – 260 MHz | Kurzwelle, empfohlen für CW und den Contest-Skimmer |
| Ettus USRP N200 (WBX) | 50 MHz – 2.2 GHz | über Gigabit-Ethernet; Image mit `WITH_USRP=1` bauen |
| SDRplay RSPduo (und andere RSPs) | 1 kHz – 2 GHz, Kurzwelle über Hi-Z | zwei Tuner gleichzeitig (je bis 2 MS/s); Image mit `WITH_SDRPLAY=1` bauen (proprietäre API, beim Build von sdrplay.com geladen) |

Details, udev-Regeln, PPM-Korrektur und Fehlerbehebung: [docs/hardware.md](docs/hardware.md).

## Schnellstart (Docker)

Voraussetzungen: Docker mit Compose v2, etwa 6 GB RAM für den Vollausbau (Light-Profil: etwa 2 GB).

```bash
git clone https://github.com/defendeggu/Radio-Monitoring.git && cd Radio-Monitoring
./scripts/setup-env.sh              # erzeugt .env mit zufälligen Secrets und zeigt den API-Key
docker compose up -d --build        # Stack bauen und starten
./scripts/post-docker-setup.sh      # Elasticsearch-Benutzer, Templates, Kibana-Dashboards
./scripts/run_import.sh             # optional: Schweizer Repeater-Liste importieren
```

Danach im Browser **http://localhost:8080** öffnen und unter *Einstellungen* den API-Key eintragen.

**Light-Profil** (ohne ELK, Daten in SQLite, z. B. für einen Raspberry Pi):

```bash
./scripts/setup-env.sh --light && docker compose up -d --build
```

**GPU** für Whisper (NVIDIA mit Container Toolkit):

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

**OnAir** als zusätzlicher Empfänger (ACARS, Radiosonden, Digitalfunk, Wettersatelliten …): in `.env` `COMPOSE_PROFILES=elk,onair` und `ONAIR_URL=http://onair:8765` setzen, dann `docker compose up -d --build`. Details in [docs/onair.md](docs/onair.md).

**APRS-Statistik** mit aprs-stats: `COMPOSE_PROFILES=elk,aprsstats` und `APRSSTATS_URL=http://aprsstats-web:8000`, Details in [docs/aprs-stats.md](docs/aprs-stats.md). Die Profile lassen sich kombinieren, z. B. `elk,onair,aprsstats`.

## Architektur

```mermaid
flowchart LR
  Browser -- "HTTP :8080" --> Web["web-interface<br/>nginx + Svelte"]
  Web -- "/api (intern)" --> API["radio-api<br/>Flask/Gunicorn"]
  API -- USB --> SDR[(SDR)]
  API --> Redis[("Redis<br/>Sessions, SDR-Lock,<br/>Events, Regeln")]
  API -- "HTTP + Auth" --> Logstash --> ES[(Elasticsearch)]
  API -. "Light-Profil" .-> SQLite[(SQLite)]
  Kibana["Kibana<br/>127.0.0.1:5601"] --> ES
  Beats["Filebeat / Metricbeat"] --> ES
  API -- "Telnet (optional)" --> RBN["Reverse Beacon<br/>Network"]
  N1MM["N1MM+"] -- "UDP :12060 (optional)" --> API
  API -- "DX-Cluster TCP :7300 (optional)" --> N1MM
  API -- "API + Token (optional)" --> OnAir["onair<br/>OnAir-Empfänger"]
  OnAir -. "USB, nur unter SDR-Lock" .-> SDR
  Web -- ":8765 OnAir-Seite" --> OnAir
  API -- "Funk-Pakete, Abgleich (optional)" --> AS["aprs-stats<br/>web, collector, PostGIS"]
  AS -- "APRS-IS" --> Internet((Internet))
  Web -- ":8092 aprs-stats-Seite" --> AS
```

- Veröffentlicht ist die Weboberfläche. Für den Contest-Skimmer kommen DX-Cluster (TCP 7300) und N1MM+-Empfang (UDP 12060) dazu, standardmässig nur auf `127.0.0.1` und nur aktiv, wenn eingeschaltet. API, Redis, Elasticsearch und Logstash sind ausschliesslich im Docker-Netz erreichbar, Kibana nur auf `localhost`.
- Eine SDR-Sperre in Redis verhindert, dass zwei Jobs gleichzeitig auf das Gerät zugreifen. Ein zweiter Job bekommt sofort *HTTP 409*. Ausnahme ist der Wasserfall: Er gibt das SDR frei, sobald ein anderer Job startet.
- Jedes dekodierte Paket wird gespeichert, live an die Oberfläche geschickt und gegen die Alarmregeln geprüft.
- OnAir (optional, Profil `onair`) läuft in einem eigenen Container ohne Internetzugang. Es öffnet das SDR nur, solange RadioMoni die SDR-Sperre dafür hält; seine Meldungen landen wie alle anderen in Elasticsearch ([docs/onair.md](docs/onair.md)).

## ATC-Modelle & Benchmark

Flugfunk ist für Whisper schwierig: AM mit Rauschen, schnelle Sprache, Zahlen und Rufzeichen. Dazu kommt das Squelch-Rauschen am Ende jeder VOX-Aufnahme. Die Standardmodelle erkennen oft eine falsche Sprache oder erfinden Sätze wie „Thanks for watching“. Das **ATC-Profil** setzt dort an. Es ist standardmässig aus; eingeschaltet gilt es für AM von 118 bis 137 MHz (VOX, Aufnahmen, `/capture/transcribe`):

- **Vorverarbeitung** (nur für Whisper, die WAV bleibt): 16 kHz mono, Bandpass 300–3400 Hz, Squelch-Rauschen am Anfang und Ende abschneiden, Pegel angleichen, zu kurze Segmente verwerfen.
- **Decoding**: Englisch fest, `condition_on_previous_text` aus, Sprachaktivitäts-Erkennung mit kurzen Pausen, Beam 5.
- **Vokabular** in [`config/atc_vocabulary.txt`](config/atc_vocabulary.txt): Prompt und Hotwords mit Schweizer Kontext (Zurich/Bern/Geneva Tower, Swiss, Edelweiss, Rega, QNH, LSZH …) und eine Liste bekannter Halluzinationen. Änderungen gelten ohne Neustart.
- **Halluzinationsfilter**: Segmente mit hoher `no_speech_prob`, tiefer `avg_logprob`, Wiederholungen, bekannten Floskeln oder zurückgelesenem Prompt landen nicht im Text, sondern in `rejected_segments` mit Grund.
- **Eigenes Modell** möglich (`ASR_ATC_MODEL`), sonst gilt das Hauptmodell.
- **Datensatz** (`ASR_DATASET_DIR`): jeder Funkspruch als WAV mit automatischem Transkript in `metadata.csv`, ladbar mit Hugging Face `datasets` (`audiofolder`). Damit lässt sich später ein Modell auf die eigenen Frequenzen nachtrainieren.

```bash
# .env
ASR_ATC_ENABLED=true
ASR_ATC_MODEL=jacktol/whisper-medium.en-fine-tuned-for-ATC-faster-whisper   # optional
VOX_AM_GAIN=carrier          # AM-Pegel aus dem Träger statt pro 50-ms-Block (empfohlen)
```

Danach `docker compose up -d radio-api` (vorher prüfen, dass keine SDR-Session läuft). Alle Einstellungen: [docs/configuration.md](docs/configuration.md#atc-profil-flugfunk).

**Modelle**

| Modell | Format | Hinweis |
|---|---|---|
| `jacktol/whisper-medium.en-fine-tuned-for-ATC-faster-whisper` | CTranslate2 | direkt nutzbar, auf ATC trainiert, läuft auf der CPU |
| `jacktol/whisper-large-v3-finetuned-for-ATC` | Transformers | konvertieren, GPU empfohlen |
| `jlvdoorn/whisper-large-v3-atco2-asr-atcosim` | Transformers | konvertieren, GPU empfohlen |
| `SingularityUS/ATC-whisper-turbo-v1` | Transformers | konvertieren; Lizenz „other“, vor Gebrauch lesen |
| `large-v3`, `large-v3-turbo`, `medium.en` | CTranslate2 | Vergleichsbasis |

Modelle im Transformers-Format werden mit [`scripts/convert_model.sh`](scripts/convert_model.sh) in einem Wegwerf-Container nach CTranslate2 konvertiert und landen im Volume `whisper-models`:

```bash
scripts/convert_model.sh jacktol/whisper-large-v3-finetuned-for-ATC atc-large-v3
# danach ASR_ATC_MODEL=atc-large-v3
```

Das Skript ergänzt fehlende `tokenizer.json` und `preprocessor_config.json` aus dem Basismodell und prüft die Mel-Bins (large-v3: 128). Ein large-v3-Modell braucht zum Konvertieren etwa 8 GB freien RAM. Auf der CPU ist es für den Dauerbetrieb zu langsam (Echtzeitfaktor über 1): Dort ist `medium.en` die obere Grenze, large-v3 und turbo gehören auf eine GPU (`docker-compose.gpu.yml`).

**Benchmark mit eigenen Aufnahmen**

```bash
scripts/benchmark_asr.sh sample --count 50 --frequency 118.1   # Aufnahmen holen, leere .txt dazu
# … jede benchmark/data/*.txt von Hand mit dem Gesagten füllen …
scripts/benchmark_asr.sh run --threads 4 \
  --models small,medium.en,jacktol/whisper-medium.en-fine-tuned-for-ATC-faster-whisper
```

Der Benchmark vergleicht Modelle mit und ohne Vorverarbeitung und Prompt. Er misst WER, CER, Fehler bei Zahlen und Rufzeichen, Echtzeitfaktor und RAM bzw. VRAM. Das Ergebnis landet als Markdown-Tabelle und CSV in `benchmark/results/`. Der laufende API-Container wird dafür nicht neu gestartet. Anleitung: [benchmark/README.md](benchmark/README.md).

## Dokumentation

| Thema | Datei |
|---|---|
| Installation, Profile, GPU, Update | [docs/installation.md](docs/installation.md) |
| Alle Einstellungen (`.env`) | [docs/configuration.md](docs/configuration.md) |
| Hardware, Treiber, Fehlerbehebung | [docs/hardware.md](docs/hardware.md) |
| Bedienung der Weboberfläche | [docs/usage.md](docs/usage.md) |
| Contest-Skimmer, N1MM+, Reglement | [docs/contest.md](docs/contest.md) |
| OnAir als zusätzlicher Empfänger | [docs/onair.md](docs/onair.md) |
| APRS-Statistik (aprs-stats), Funk und Internet | [docs/aprs-stats.md](docs/aprs-stats.md) |
| REST-API, Beispiele, Live-Events | [docs/api.md](docs/api.md) |
| Sicherheit | [docs/security.md](docs/security.md) |
| Elasticsearch, Kibana, Backup | [docs/elk.md](docs/elk.md) |
| Entwicklung und Tests | [docs/development.md](docs/development.md) |
| Upgrade von 3.x auf 4.0 | [docs/upgrade-4.0.md](docs/upgrade-4.0.md) |
| Update von 4.x auf 5.0 | [CHANGELOG.md](CHANGELOG.md) (Abschnitt 5.0.0, *Update von 4.x*) |
| Änderungen | [CHANGELOG.md](CHANGELOG.md) · [ROADMAP.md](ROADMAP.md) |

## Quellen und Daten Dritter

| Quelle | Wofür |
|---|---|
| [USKA HB Voice Repeater List](https://uska.ch/de/funkamateure/repeater-liste-und-bandplaene/hb-voice-repeater-list/) | Schweizer Relais für den Repeater-Scan (`scripts/repeaters_ch.csv`) |
| [IARU-Region-1-Bandpläne](https://www.iaru-r1.org/on-the-air/band-plans/) (KW und UKW) | CW-Segmente der KW-Bänder (Band-Schnellwahl im Wasserfall und auf der CW-Seite) und von 6 m bis 23 cm (Contest-Skimmer) |
| [NCDXF/IARU International Beacon Project](https://www.ncdxf.org/beacon/) | Baken-Frequenzen als Testsignale auf Kurzwelle |
| [ITU-R M.1677-1 International Morse code](https://www.itu.int/rec/R-REC-M.1677-1-200910-I/) | Morse-Tabelle und Zeitverhältnisse des CW-Decoders (Punkt : Strich = 1 : 3, Pausen 1 / 3 / 7) |
| [Reverse Beacon Network](https://www.reversebeacon.net/) | Live-CW-Spots über Telnet (`telnet.reversebeacon.net:7000`, Login mit Rufzeichen). RBN wünscht, dass Endnutzer einen DX-Cluster mit RBN-Spots nutzen; Server einstellbar mit `RBN_HOST`/`RBN_PORT`. |
| [Country Files / Big CTY](https://www.country-files.com/) (AD1C) | `cty.csv`: DXCC-Gebiet, Kontinent, CQ- und ITU-Zone pro Präfix für den Contest-Skimmer |
| [Super Check Partial](https://www.supercheckpartial.com/) | `MASTER.SCP`: Rufzeichen, die in Contests aktiv sind; Plausibilitätsprüfung der Skimmer-Spots |
| [Club Log DXCC Most Wanted](https://clublog.org/mostwanted.php) | Rangliste der gesuchtesten DXCC-Gebiete (Hinweis *RARE*) |
| [SDRplay API](https://www.sdrplay.com/api/) (proprietär, Lizenz von SDRplay) | Treiber und Dienst für die RSPs; nur im Image mit `WITH_SDRPLAY=1`, beim Build von sdrplay.com geladen, nicht weitergegeben |
| [SoapySDR](https://github.com/pothosware/SoapySDR) (Boost) und [SoapySDRPlay3](https://github.com/pothosware/SoapySDRPlay3) (MIT) | Zugriff auf die RSPs, Modi des RSPduo (Master/Slave) |
| [APRS Protocol Reference 1.0.1](http://www.aprs.org/doc/APRS101.PDF) und [APRS 1.2 / Mic-E-Typen](http://www.aprs.org/aprs12.html) | Formate der APRS-Pakete (Position, Mic-E, Objekte, Nachrichten, Wetter, Telemetrie) in `radiomoni/aprs_parse.py` |
| [aprs.fi-Symbolsatz](https://github.com/hessu/aprs-symbols) (OH7LZB, gemischte Lizenzen, siehe dortige COPYRIGHT.md) | Bilder der APRS-Symbole in Tabelle, Karte und Kibana; beim Build des Web-Images in fester Version geladen, nicht im Repo |
| [OnAir](https://on-air.dev/) von Kristijonas Adomaitis ([GPL-3.0 mit Zusatzbedingungen](https://github.com/adswill/OnAir/blob/main/ADDITIONAL-TERMS.md), [Mitwirkende](https://github.com/adswill/OnAir/blob/main/CONTRIBUTORS.md)) | Zusätzlicher Empfänger im optionalen Container `onair`. Based on OnAir by Kristijonas Adomaitis - https://on-air.dev. Das offizielle Release wird beim Build geladen, nicht im Repo; RadioMoni nutzt nur die API |
| [aprs-stats](https://github.com/defendeggu/aprs-stats) (MIT) | APRS-Statistik im optionalen Profil `aprsstats`, beim Build in fester Version aus GitHub gebaut |
| [APRS-IS](https://www.aprs-is.net/) (aprs2.net) | APRS über Internet für aprs-stats (Collector, Filter auf die eingetragenen Stationen) |
| [aprs.fi-Export](https://aprs.fi/export) | Import älterer Positionen in aprs-stats |
| [swissBOUNDARIES3D](https://www.swisstopo.admin.ch/de/landschaftsmodell-swissboundaries3d) (swisstopo, frei nutzbar mit Quellenangabe) | Gemeinde- und Kantonsgrenzen in aprs-stats, beim ersten Start geladen |
| [Jetvision: Radarcape/Air!Squitter User Services and Interfaces](https://wiki.jetvision.de/wiki/Radarcape:User_Services_and_Interfaces) | Felder der Flugzeugliste `aircraftlist.json` für die AirSquitter-Anbindung |
| [N1MM Logger+ External UDP Broadcasts](https://n1mmwp.hamdocs.com/appendices/external-udp-broadcasts/) | Format der Pakete `RadioInfo`, `contactinfo`, `contactdelete` |
| Ausschreibungen: [IARU-R1-Fieldday](https://www.darc.de/der-club/referate/conteste/iaru-region-1-fieldday/rules), USKA-Contests [KW](https://uska.ch/de/funkamateure/wettbewerbe/contests-kw/), [UKW](https://uska.ch/de/funkamateure/wettbewerbe/uska-contests-ukw/) und [Spezial](https://uska.ch/de/funkamateure/wettbewerbe/special-contests/), [IARU HF Championship](https://www.arrl.org/iaru-hf-championship), [CQ WW](https://cqww.com/rules.htm), [CQ WPX](https://cqwpx.com/rules.htm) | Termine, Bänder, Multiplikatoren und Doppelte der Contest-Regeln (`radiomoni/contest/rules/`) |

## Rechtlicher Hinweis

Die Software empfängt nur, sie sendet nicht (auch nicht über OnAir: RadioMoni ruft dessen Sende-API nie auf). Beachte die Gesetze deines Landes. In der Schweiz gilt das Fernmeldegesetz: Nicht für dich bestimmte Inhalte (z. B. Pager-Meldungen von Blaulicht-Organisationen) darfst du nicht weitergeben oder verwerten. Verschlüsselte Kommunikation darfst du nicht entschlüsseln. Für Aufbewahrung und Export der Daten bist du selbst verantwortlich.

## Lizenz und Credits

Code: MIT – created by Adrian S. and Anthropic Claude

---

<a id="english-version"></a>

## English Version

Radio monitoring with software defined radio: record, decode, transcribe, search and alert. Everything runs as a Docker stack with a web interface, a REST API and optionally Elasticsearch/Kibana (Elastic Stack 9.5.7).

### Features

- **Voice:** record FM/AM/SSB and transcribe it with [faster-whisper](https://github.com/SYSTRAN/faster-whisper), on CPU or NVIDIA GPU
- **VOX recording:** monitor a channel continuously. Recording and transcription only happen while someone is transmitting. An ATC profile with preprocessing, vocabulary and hallucination guard handles the airband ([ATC models & benchmark](#atc-models--benchmark)).
- **Spectrum / waterfall:** watch a frequency range live and listen in the browser (FM, AM, SSB, CW). Frees the SDR automatically as soon as another job starts.
- **CW decoder:** decode Morse on shortwave live, with automatic speed and frequency tracking. Next to it the current spots of the Reverse Beacon Network; a click tunes the receiver to the station.
- **Contest skimmer:** decode every CW signal of a band segment at once (SSB experimental with Whisper and a phonetic parser, with a clip to listen back) and classify the callsigns by the contest rules (new multiplier, rare, dupe). Reports to the N1MM+ bandmap (built-in DX cluster), reads the log live from N1MM+ and blanks while you transmit. CQ WW, CQ WPX, IARU Fieldday, IARU HF Championship, the USKA HF and VHF contests and the IARU VHF contests.
- **APRS and POCSAG:** as a single capture or 24/7 streaming, APRS stations on a map, Maidenhead locator. Every APRS packet is marked: received **over the air** or over the **internet**
- **Tracks in Kibana:** on the ADS-B, AIS and APRS maps the positions of an aircraft, ship or station are joined into a line
- **Tagging aircraft:** mark single aircraft with tags such as `REGA` or `Swiss Air Force` and filter by them; on the maps (RadioMoni and Kibana, points and tracks) in the colour of the tag
- **APRS statistics (optional):** [aprs-stats](https://github.com/defendeggu/aprs-stats) as containers of its own: kilometres, trips, places, municipalities and cantons visited, from radio and APRS-IS, aprs.fi import; all of it in Kibana too ([docs/aprs-stats.md](docs/aprs-stats.md#english-version))
- **ADS-B, AIS, ISM sensors:** aircraft (readsb, RTL-SDR or HackRF), ships (rtl_ais) and wireless sensors (rtl_433) with an RTL-SDR. Optionally a **Jetvision AirSquitter/Radarcape** on the network as a second ADS-B source with MLAT and FLARM, no SDR needed
- **Repeater scan:** measure the activity of Swiss FM repeaters
- **OnAir (optional):** the receiver [OnAir](https://on-air.dev/) as a container of its own for ACARS, VDL2, radiosondes, digital voice (DMR, P25 …), weather satellites, LoRa and more; RadioMoni drives it through the SDR lock and stores, shows and alerts ([docs/onair.md](docs/onair.md#english-version))
- **Several SDRs at once:** every device has its own lock, e.g. APRS on the HackRF and AIS on the RTL-SDR in parallel
- **Multi-channel (USRP N200):** decode up to 8 channels simultaneously from one wideband stream
- **Alerts:** report callsigns, pager addresses or keywords via ntfy, Telegram, webhook or e-mail
- **Schedules, bookmarks, export:** cron jobs, frequency presets, CSV/GeoJSON/KML/ZIP
- **Live web interface** (Svelte, German/English) with dashboard, server-sent events and a documented REST API (OpenAPI 3.1)

### Supported hardware

| Device | Frequency range | Notes |
|---|---|---|
| RTL-SDR (v3/v4) | 24 MHz – 1.766 GHz, shortwave via direct sampling | the only device for AIS and ISM sensors |
| HackRF One | 1 MHz – 6 GHz | min. 2 MS/s; also ADS-B; long recordings work better with an RTL-SDR |
| Airspy HF+ | 0.5 kHz – 31 MHz, 60 – 260 MHz | shortwave, recommended for CW and the contest skimmer |
| Ettus USRP N200 (WBX) | 50 MHz – 2.2 GHz | via Gigabit Ethernet; build the image with `WITH_USRP=1` |
| SDRplay RSPduo (and other RSPs) | 1 kHz – 2 GHz, shortwave via Hi-Z | two tuners at once (up to 2 MS/s each); build the image with `WITH_SDRPLAY=1` (proprietary API, downloaded from sdrplay.com during the build) |

Details, udev rules, PPM correction and troubleshooting: [docs/hardware.md](docs/hardware.md#english-version).

### Quick start (Docker)

Requirements: Docker with Compose v2, about 6 GB RAM for the full stack (light profile: about 2 GB).

```bash
git clone https://github.com/defendeggu/Radio-Monitoring.git && cd Radio-Monitoring
./scripts/setup-env.sh              # creates .env with random secrets and prints the API key
docker compose up -d --build        # build and start the stack
./scripts/post-docker-setup.sh      # Elasticsearch users, templates, Kibana dashboards
./scripts/run_import.sh             # optional: import the Swiss repeater list
```

Then open **http://localhost:8080** in your browser and enter the API key under *Settings*. The web interface is available in German and English (button **EN/DE** in the sidebar).

**Light profile** (no ELK, data in SQLite, e.g. for a Raspberry Pi):

```bash
./scripts/setup-env.sh --light && docker compose up -d --build
```

**GPU** for Whisper (NVIDIA with Container Toolkit):

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

**OnAir** as an additional receiver (ACARS, radiosondes, digital voice, weather satellites …): set `COMPOSE_PROFILES=elk,onair` and `ONAIR_URL=http://onair:8765` in `.env`, then `docker compose up -d --build`. See [docs/onair.md](docs/onair.md#english-version).

**APRS statistics** with aprs-stats: `COMPOSE_PROFILES=elk,aprsstats` and `APRSSTATS_URL=http://aprsstats-web:8000`, see [docs/aprs-stats.md](docs/aprs-stats.md#english-version). Profiles combine, e.g. `elk,onair,aprsstats`.

### Architecture

```mermaid
flowchart LR
  Browser -- "HTTP :8080" --> Web["web-interface<br/>nginx + Svelte"]
  Web -- "/api (internal)" --> API["radio-api<br/>Flask/Gunicorn"]
  API -- USB --> SDR[(SDR)]
  API --> Redis[("Redis<br/>sessions, SDR lock,<br/>events, rules")]
  API -- "HTTP + auth" --> Logstash --> ES[(Elasticsearch)]
  API -. "light profile" .-> SQLite[(SQLite)]
  Kibana["Kibana<br/>127.0.0.1:5601"] --> ES
  Beats["Filebeat / Metricbeat"] --> ES
  API -- "telnet (optional)" --> RBN["Reverse Beacon<br/>Network"]
  N1MM["N1MM+"] -- "UDP :12060 (optional)" --> API
  API -- "DX cluster TCP :7300 (optional)" --> N1MM
  API -- "API + token (optional)" --> OnAir["onair<br/>OnAir receiver"]
  OnAir -. "USB, only under the SDR lock" .-> SDR
  Web -- ":8765 OnAir page" --> OnAir
  API -- "radio packets, sync (optional)" --> AS["aprs-stats<br/>web, collector, PostGIS"]
  AS -- "APRS-IS" --> Internet((Internet))
  Web -- ":8092 aprs-stats page" --> AS
```

- The web interface is published. For the contest skimmer, the DX cluster (TCP 7300) and the N1MM+ receiver (UDP 12060) are added, by default only on `127.0.0.1` and only active when enabled. API, Redis, Elasticsearch and Logstash are reachable only inside the Docker network, Kibana only on `localhost`.
- An SDR lock in Redis prevents two jobs from accessing the device at the same time. A second job immediately gets *HTTP 409*. The waterfall is the exception: it frees the SDR as soon as another job starts.
- Every decoded packet is stored, sent live to the interface and checked against the alert rules.
- OnAir (optional, profile `onair`) runs in a container of its own without internet access. It opens the SDR only while RadioMoni holds the SDR lock for it; its messages go to Elasticsearch like all others ([docs/onair.md](docs/onair.md#english-version)).

### ATC models & benchmark

Air traffic control is hard for Whisper: noisy AM, fast speech, numbers and call signs, and the squelch noise at the end of every VOX segment. The stock models often detect the wrong language or invent sentences such as "Thanks for watching". The **ATC profile** addresses this. It is off by default; when enabled it applies to AM from 118 to 137 MHz (VOX, captures, `/capture/transcribe`):

- **Preprocessing** (only for Whisper, the WAV is kept): 16 kHz mono, band-pass 300–3400 Hz, squelch noise cut at start and end, level normalisation, segments that are too short are skipped.
- **Decoding**: English fixed, `condition_on_previous_text` off, voice activity detection with short pauses, beam 5.
- **Vocabulary** in [`config/atc_vocabulary.txt`](config/atc_vocabulary.txt): prompt and hotwords with Swiss context (Zurich/Bern/Geneva Tower, Swiss, Edelweiss, Rega, QNH, LSZH …) and a list of known hallucinations. Changes apply without a restart.
- **Hallucination guard**: segments with a high `no_speech_prob`, a low `avg_logprob`, repetitions, known phrases or the prompt read back are moved from the text to `rejected_segments`, with the reason.
- **Model of its own** (`ASR_ATC_MODEL`), otherwise the main model is used.
- **Dataset** (`ASR_DATASET_DIR`): every transmission as WAV with its automatic transcript in `metadata.csv`, loadable with Hugging Face `datasets` (`audiofolder`), for fine-tuning a model on your own frequencies later.

Enable it with `ASR_ATC_ENABLED=true` (optionally `ASR_ATC_MODEL=…` and `VOX_AM_GAIN=carrier`), then `docker compose up -d radio-api` (check that no SDR session is running). All settings: [docs/configuration.md](docs/configuration.md#atc-profile-airband).

Models in transformers format (`jacktol/whisper-large-v3-finetuned-for-ATC`, `jlvdoorn/whisper-large-v3-atco2-asr-atcosim`, `SingularityUS/ATC-whisper-turbo-v1`) are converted to CTranslate2 with [`scripts/convert_model.sh`](scripts/convert_model.sh) (`scripts/convert_model.sh <repo> <name>`, then `ASR_ATC_MODEL=<name>`). `jacktol/whisper-medium.en-fine-tuned-for-ATC-faster-whisper` is already in CTranslate2 format and runs on the CPU; large-v3 models need a GPU for continuous use.

Benchmark with your own recordings: `scripts/benchmark_asr.sh sample --count 50 --frequency 118.1`, write what was said into each `benchmark/data/*.txt`, then `scripts/benchmark_asr.sh run --models small,…`. It reports WER, CER, number and call sign errors, real-time factor and RAM/VRAM as a Markdown table and CSV in `benchmark/results/` ([benchmark/README.md](benchmark/README.md), German).

### Documentation

Each file is written in German first, followed by an English version.

| Topic | File |
|---|---|
| Installation, profiles, GPU, updates | [docs/installation.md](docs/installation.md#english-version) |
| All settings (`.env`) | [docs/configuration.md](docs/configuration.md#english-version) |
| Hardware, drivers, troubleshooting | [docs/hardware.md](docs/hardware.md#english-version) |
| Using the web interface | [docs/usage.md](docs/usage.md#english-version) |
| Contest skimmer, N1MM+, contest rules | [docs/contest.md](docs/contest.md#english-version) |
| OnAir as an additional receiver | [docs/onair.md](docs/onair.md#english-version) |
| APRS statistics (aprs-stats), radio and internet | [docs/aprs-stats.md](docs/aprs-stats.md#english-version) |
| REST API, examples, live events | [docs/api.md](docs/api.md#english-version) |
| Security | [docs/security.md](docs/security.md#english-version) |
| Elasticsearch, Kibana, backup | [docs/elk.md](docs/elk.md#english-version) |
| Development and tests | [docs/development.md](docs/development.md#english-version) |
| Upgrading from 3.x to 4.0 | [docs/upgrade-4.0.md](docs/upgrade-4.0.md#english-version) |
| Updating from 4.x to 5.0 | [CHANGELOG.md](CHANGELOG.md) (section 5.0.0, *Update von 4.x*, German) |
| Changes | [CHANGELOG.md](CHANGELOG.md) · [ROADMAP.md](ROADMAP.md) |

### Third-party sources and data

| Source | Used for |
|---|---|
| [USKA HB Voice Repeater List](https://uska.ch/de/funkamateure/repeater-liste-und-bandplaene/hb-voice-repeater-list/) | Swiss repeaters for the repeater scan (`scripts/repeaters_ch.csv`) |
| [IARU Region 1 band plans](https://www.iaru-r1.org/on-the-air/band-plans/) (HF and VHF) | CW segments of the HF bands (band shortcuts in the waterfall and on the CW page) and from 6 m to 23 cm (contest skimmer) |
| [NCDXF/IARU International Beacon Project](https://www.ncdxf.org/beacon/) | beacon frequencies as test signals on shortwave |
| [ITU-R M.1677-1 International Morse code](https://www.itu.int/rec/R-REC-M.1677-1-200910-I/) | Morse table and timing ratios of the CW decoder (dit : dah = 1 : 3, gaps 1 / 3 / 7) |
| [Reverse Beacon Network](https://www.reversebeacon.net/) | live CW spots via telnet (`telnet.reversebeacon.net:7000`, login with a callsign). RBN asks end users to use a DX cluster that carries RBN spots; the server is configurable with `RBN_HOST`/`RBN_PORT`. |
| [Country Files / Big CTY](https://www.country-files.com/) (AD1C) | `cty.csv`: DXCC entity, continent, CQ and ITU zone per prefix for the contest skimmer |
| [Super Check Partial](https://www.supercheckpartial.com/) | `MASTER.SCP`: callsigns active in contests; plausibility check of the skimmer spots |
| [Club Log DXCC Most Wanted](https://clublog.org/mostwanted.php) | ranking of the most wanted DXCC entities (note *RARE*) |
| [SDRplay API](https://www.sdrplay.com/api/) (proprietary, SDRplay licence) | driver and service for the RSPs; only in an image built with `WITH_SDRPLAY=1`, downloaded from sdrplay.com during the build, not redistributed |
| [SoapySDR](https://github.com/pothosware/SoapySDR) (Boost) and [SoapySDRPlay3](https://github.com/pothosware/SoapySDRPlay3) (MIT) | access to the RSPs, RSPduo modes (master/slave) |
| [APRS Protocol Reference 1.0.1](http://www.aprs.org/doc/APRS101.PDF) and [APRS 1.2 / Mic-E types](http://www.aprs.org/aprs12.html) | formats of the APRS packets (position, Mic-E, objects, messages, weather, telemetry) in `radiomoni/aprs_parse.py` |
| [aprs.fi symbol set](https://github.com/hessu/aprs-symbols) (OH7LZB, mixed licences, see its COPYRIGHT.md) | images of the APRS symbols in the table, the map and Kibana; downloaded in a pinned version while building the web image, not in the repository |
| [N1MM Logger+ External UDP Broadcasts](https://n1mmwp.hamdocs.com/appendices/external-udp-broadcasts/) | format of the `RadioInfo`, `contactinfo`, `contactdelete` packets |
| Contest rules: [IARU R1 Fieldday](https://www.darc.de/der-club/referate/conteste/iaru-region-1-fieldday/rules), USKA contests [HF](https://uska.ch/de/funkamateure/wettbewerbe/contests-kw/), [VHF](https://uska.ch/de/funkamateure/wettbewerbe/uska-contests-ukw/) and [special](https://uska.ch/de/funkamateure/wettbewerbe/special-contests/), [IARU HF Championship](https://www.arrl.org/iaru-hf-championship), [CQ WW](https://cqww.com/rules.htm), [CQ WPX](https://cqwpx.com/rules.htm) | dates, bands, multipliers and dupes of the contest rules (`radiomoni/contest/rules/`) |

### Legal notice

The software only receives, it does not transmit. Observe the laws of your country. In Switzerland the Telecommunications Act applies: you may not pass on or make use of content not intended for you (e.g. pager messages of emergency services). You may not decrypt encrypted communication. You are responsible for the retention and export of the data yourself.

### License and credits

Code: MIT – created by Adrian S. and Anthropic Claude
