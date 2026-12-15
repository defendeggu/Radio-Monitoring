# Changelog

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [SemVer](https://semver.org/lang/de/).

## [Unreleased]

## [5.16.0] – 2026-12-15

### Neu
- **Sprachcodecs im OnAir-Container** ([onair.md](docs/onair.md#betriebsarten)): `ONAIR_CODEC_NOTICE` (z. B. `ambe2,ambe,imbe,ysf`) nimmt den Codec-Hinweis für die Plugins in `ONAIR_CODEC_DIR` an. Der Container übergibt die Liste bei jedem Start an `onair-server --accept-codec-notice`. Damit hat DMR, NXDN, dPMR, D-STAR, P25 und Yaesu Fusion Sprache. Die Plugins selbst bleiben ausserhalb des Repositorys; sie müssen auf Ubuntu 24.04 gebaut sein. Update: `docker compose build onair && docker compose up -d onair` (erst wenn keine SDR-Session läuft).

## [5.15.0] – 2026-12-15

### Neu
- **Desktop-App von OnAir folgt den Sessions** ([onair.md](docs/onair.md#app-folgt-den-sessions)): Mit `ONAIR_DESKTOP_URL` und `ONAIR_DESKTOP_TOKEN` schickt RadioMoni Betriebsart, Frequenz und Abtastrate jeder OnAir-Session an die Fernsteuerung der Desktop-App und startet sie auf dem rtl_tcp-Radio; endet die Session, stoppt die App mit. Ist die App zu, läuft die Session normal weiter. Update: `docker compose build radio-api && docker compose up -d radio-api` (erst wenn keine SDR-Session läuft).

### Behoben
- **Metricbeat sammelte ~3 GB pro Tag statt ~100 MB**: Das Metricset `process` stand im ersten `system`-Block mit `processes: ['.*']`, aber ohne `include_top_n`. Damit schrieb es alle 30 s ein Dokument für jeden Prozess auf dem Host (~370), rund 70 % aller Dokumente. Prozesse kommen jetzt nur noch aus dem Block mit den Top 5 nach CPU und Speicher. Update: `git pull && docker restart radio-metricbeat`.

## [5.14.0] – 2026-12-14

### Neu
- **Desktop-App von OnAir am RadioMoni-Empfänger** ([onair.md](docs/onair.md#desktop-app-von-onair)): Mit `ONAIR_SHARE_RTLTCP=true` gibt der OnAir-Container die Rohsamples als rtl_tcp-Server weiter (Port 1234 über den nginx des Web-Interface, standardmässig nur `127.0.0.1`). Die Desktop-App von OnAir, SDR++ oder SDR# nutzen ihn als Netzwerk-Radio und zeigen die vollen Ansichten pro Betriebsart. Die SDR-Sperre bleibt bei RadioMoni. rtl_tcp hat kein Passwort. Update: `docker compose build web-interface onair && docker compose up -d web-interface onair`.

### Behoben
- **OnAir-Sessions mit leerer Verstärkung** schlugen fehl („OnAir 400: not supported“): OnAir 4.8 hat beim HackRF keine automatische Verstärkung. Die Session läuft jetzt mit der Standardverstärkung des Geräts weiter, statt abzubrechen. Update: `docker compose build radio-api && docker compose up -d radio-api` (erst wenn keine SDR-Session läuft).

## [5.13.1] – 2026-12-11

### Geändert
- **Emmen Tower im ATC-Prompt** (`config/atc_vocabulary.txt`): Whisper hatte auf einem echten Funkspruch „Emma Tower“ verstanden. Eine Beispielzeile mit Emmen Tower (Piste 04) lenkt die Schreibweise. Die Datei wird ohne Neustart neu gelesen; Update: `git pull`.

## [5.13.0] – 2026-12-10

### Neu
- **ATC-Profil für Flugfunk** (standardmässig aus, `ASR_ATC_ENABLED=true`): Für AM von 118 bis 137 MHz (VOX, Aufnahmen, `/capture/transcribe`, oder ausdrücklich mit `asr_profile=atc`) transkribiert RadioMoni mit eigenen Einstellungen ([README](README.md#atc-modelle--benchmark), [configuration.md](docs/configuration.md#atc-profil-flugfunk)).
  - Vorverarbeitung nur für Whisper: Bandpass 300–3400 Hz, Squelch-Rauschen am Anfang und Ende abschneiden, Pegel angleichen, Mindestlänge.
  - Decoding: Englisch, `condition_on_previous_text` aus, kurze VAD-Pausen, Beam 5.
  - `config/atc_vocabulary.txt`: Prompt, Hotwords (Schweizer Flugplätze, Airlines, ICAO-Alphabet) und bekannte Halluzinationen; Änderungen gelten ohne Neustart.
  - Halluzinationsfilter pro Segment (`no_speech_prob`, `avg_logprob`, Wiederholungen, Floskeln, zurückgelesener Prompt). Verworfenes steht mit Grund in `rejected_segments`.
  - Eigenes Modell möglich (`ASR_ATC_MODEL`, z. B. `jacktol/whisper-medium.en-fine-tuned-for-ATC-faster-whisper`).
  - Neue Felder in `radio-captures-*`: `asr_profile`, `asr_model`, `avg_logprob`, `no_speech_prob`, `rejected_segments` (Index-Template Version 6).
- **`scripts/convert_model.sh`**: konvertiert Whisper-Modelle von Hugging Face nach CTranslate2, in einem Wegwerf-Container ins Volume `whisper-models`. Ergänzt fehlende Tokenizer- und Preprocessor-Dateien und prüft die Mel-Bins.
- **`scripts/benchmark_asr.sh`**: Benchmark mit eigenen Aufnahmen und Referenztexten. Vergleicht Modelle × Vorverarbeitung × Prompt; misst WER, CER, Fehler bei Zahlen und Rufzeichen, Echtzeitfaktor, RAM/VRAM. Ergebnis als Markdown und CSV ([benchmark/README.md](benchmark/README.md)).
- **Datensatz für Finetuning** (`ASR_DATASET_DIR`): jeder ATC-Funkspruch als 16-kHz-WAV mit `metadata.csv` im Format `audiofolder` von Hugging Face `datasets`; Grösse begrenzt mit `ASR_DATASET_MAX_MB`.
- **`VOX_AM_GAIN=carrier`**: AM-Pegel in VOX-Aufnahmen aus dem Trägerpegel statt pro 50-ms-Block. Der echte Modulationsgrad bleibt erhalten, das Rauschen zwischen den Worten wird nicht mehr hochgezogen. Standard bleibt `peak`.

### Abhängigkeiten
- `jiwer` 4.0.0 (Fehlerraten im Benchmark).

### Update
- `docker compose build radio-api && docker compose up -d radio-api` (vorher prüfen, dass keine SDR-Session läuft). Das neue Index-Template wird mit `scripts/setup-elk-users.sh` geladen und gilt ab dem nächsten Tagesindex.

## [5.12.1] – 2026-12-10

### Sicherheit
- **minimatch 11.0.10** statt 11.0.4 im Frontend (npm-`override` in `package.json`, weil ESLint noch Version 10 verlangt). Die Version schliesst eine quadratische Laufzeit bei langen Wildcard-Mustern (Dependabot #6, hoch) und GHSA-3924-r96c-gp9w (Cache-Schlüssel, niedrig). `minimatch` gehört nur zu den Build-Werkzeugen und ist nicht im Web-Image; RadioMoni ist nicht betroffen.

## [5.12.0] – 2026-12-10

### Neu
- **Kibana-Filter für Tags und POCSAG-Töne**: Die Dashboards ADS-B und POCSAG haben oben Steuerelemente ([usage.md](docs/usage.md#flugzeuge-taggen)).
  - ADS-B: *Tag* (alle Tags des Zeitraums, mehrere wählbar, auch ausschliessen; neue Tags erscheinen ohne neuen Import) und *Empfänger*.
  - POCSAG: *Inhalt* (*Text* / *Nur Ton*) blendet die Meldungen ohne Text aus, *Meldungsart* filtert nach `message_type`. Neues Laufzeitfeld `inhalt` in der Data View `radio-pocsag-*`; es zählt auch die älteren Meldungen, die als `unknown` ohne Text gespeichert sind. Neue Kacheln *Nur Ton* und *Mit Text* (bisher nur Alpha), das Diagramm *Meldungsarten* trennt *Nur Ton* von Alpha, Numerisch und Andere.
  - Update: `./scripts/import-kibana-dashboards.sh`.

## [5.11.0] – 2026-12-01

### Neu
- **Tag-Regeln für ICAO-Bereiche** (ADS-B): Ein ganzer Adressbereich bekommt Tags, z. B. `4B7F` (`4B7F00-4B7FFF`, der Block der Schweizer Luftwaffe) mit `Swiss Air Force` ([usage.md](docs/usage.md#flugzeuge-taggen)).
  - Die Regel gilt für jedes Flugzeug des Bereichs, auch für noch nie empfangene, und rückwirkend für die gespeicherten Meldungen und Tracks. Eigene Tags eines Flugzeugs gehen vor; mehrere Regeln zählen zusammen, der engste Bereich zuerst.
  - Reiter ADS-B: Abschnitt *Regeln (ICAO-Bereich)*; der Tag-Filter und die Karte berücksichtigen die Regeln.
  - API: `PUT /decoders/adsb/tag-rules`, `DELETE /decoders/adsb/tag-rules/<von>-<bis>`; `GET /decoders/adsb/tags` liefert zusätzlich `rules`.

## [5.10.2] – 2026-12-01

### Sicherheit
- **cross-spawn 7.1.2** statt 7.0.6 im Frontend (`package-lock.json`). Die Version schliesst eine Lücke mit Befehlsausführung beim Start von Batch-Dateien unter Windows (Dependabot, kritisch). `cross-spawn` gehört nur zu den Build-Werkzeugen (ESLint) und ist nicht im Web-Image; RadioMoni ist nicht betroffen.

## [5.10.1] – 2026-12-01

### Neu
- **Tag-Farbe oliv** (`#6B8E23`) als neunte Farbe für Flugzeug-Tags, z. B. für die Swiss Air Force. Update: API neu bauen, `./scripts/import-kibana-dashboards.sh`.

### Behoben
- **Tags in gespeicherten Meldungen** (5.10.0): Wurden Tags oder Farben kurz nacheinander geändert, überschnitten sich die Updates in Elasticsearch. Dabei blieben bei einem Teil der Meldungen und Tracks die alten Tags oder Farben stehen. Die Updates laufen jetzt nacheinander und warten auf ihr Ergebnis. Übersprungene Dokumente werden mit dem aktuellen Stand nochmals geschrieben. Ein Farbwechsel braucht nur noch ein Update für alle Flugzeuge des Tags statt einem pro Flugzeug. Betroffene Dokumente korrigiert ein erneutes Setzen der Farbe.

## [5.10.0] – 2026-12-01

### Neu
- **Flugzeuge taggen** (ADS-B): einzelne Flugzeuge mit bis zu 5 Tags markieren, z. B. `REGA`, `Swiss Air Force`, `German Air Force` ([usage.md](docs/usage.md#flugzeuge-taggen)).
  - Reiter ADS-B: Spalte *Tags* mit Stift, Dialog *Flugzeug taggen*, Filter *Alle / nur getaggte / <Tag>*, Liste *Getaggte Flugzeuge* mit der Farbe jedes Tags.
  - *Anhalten / Fortsetzen*: Liste und Karte bleiben stehen, um in Ruhe zu taggen; die Aufzeichnung läuft im Hintergrund weiter.
  - Farbe: jedes Tag hat eine feste, änderbare Farbe; ein Flugzeug erscheint in der Farbe seines ersten Tags, auf der Karte von RadioMoni und in Kibana (eigene Ebenen für getaggte Punkte und Tracks über den anderen).
  - Kibana, Dashboard ADS-B: Diagramm *Tags* (Klick filtert), Tabelle *Getaggte Flugzeuge*, Spalte `tags` in der Liste. Die ICAO-Adresse ist in `radio-adsb-*` und `radio-tracks-*` ein Link auf den Dialog in RadioMoni.
  - Neue Felder `tags`, `tag`, `tag_color` in `radio-adsb-*` und `radio-tracks-*` (Templates, Version 7 bzw. 3). Tags gelten rückwirkend: Speichern oder Entfernen schreibt die gespeicherten Meldungen und Tracks des Flugzeugs neu.
  - API: `GET /decoders/adsb/tags`, `PUT`/`DELETE /decoders/adsb/tags/<icao>`, `PUT /decoders/adsb/tag-colors/<tag>`, Parameter `tag` bei `/decoders/adsb/latest` und `/search`.
  - Update: Images neu bauen, dann `./scripts/setup-elk-users.sh` und `./scripts/import-kibana-dashboards.sh`.

## [5.9.5] – 2026-11-30

### Geändert
- **nginx 1.30.8** statt 1.30.7 im Web-Image (`frontend/Dockerfile`). Die Patch-Version behebt eine Lücke mit zu hoher CPU-Last bei `ssl_early_data` ([CVE-2026-132779](https://nginx.org/en/security_advisories.html)); RadioMoni nutzt kein TLS in nginx und ist nicht betroffen. Update: `docker compose build web-interface && docker compose up -d web-interface`.

## [5.9.4] – 2026-11-30

### Geändert
- **Redis 8.10.3** statt 8.10.2 (`redis:8.10.3-alpine`). Die Patch-Version schliesst eine Lücke, die nur den Cluster-Modus betrifft ([Release](https://github.com/redis/redis/releases/tag/8.10.3)); RadioMoni nutzt einen einzelnen Redis. Update: `docker compose up -d redis` (erst wenn keine SDR-Session läuft).

## [5.9.3] – 2026-11-30

### Geändert
- **Elastic Stack 9.5.7** statt 9.5.5 (Elasticsearch, Logstash, Kibana, Metricbeat, Filebeat). Patch-Versionen mit Sicherheitskorrekturen ([Elasticsearch](https://www.elastic.co/docs/release-notes/elasticsearch), [Kibana](https://www.elastic.co/docs/release-notes/kibana)), ohne Breaking Changes; behoben sind u. a. Fehler bei ILM und Data Streams, bei `geo_shape` in Vektor-Kacheln und bei Laufzeitfeldern in Data Views.
  - Update: `ELK_VERSION` in `.env` entfernen oder auf `9.5.7` setzen, dann `docker compose up -d` (erst wenn keine SDR-Session läuft).

### Behoben
- **Cluster gelb auf einem Knoten:** `radio-repeaters` hatte kein Template und bekam deshalb ein Replikat, das sich auf einem einzigen Knoten nie zuteilen lässt. Ebenso Indizes, die vor ihrem Template entstanden waren (aprs-stats-Fahrten und -Orte vom 25.11.).
  - Neues Template `radio-repeaters` mit 1 Shard und 0 Replikas. Es legt nur die Einstellungen fest; die Felder bleiben dynamisch, weil die Relais-Suche die `.keyword`-Felder nutzt.
  - `setup-elk-users.sh` setzt die Replikas aller `radio-*`-Indizes auf 0.
  - Update: `./scripts/setup-elk-users.sh`.

## [5.9.2] – 2026-11-30

### Geändert
- **OnAir 4.8** statt 4.6.0 (`onair/Dockerfile`, Image `radiomoni-onair:4.8`; [4.7.0](https://github.com/adswill/OnAir/releases/tag/v4.7.0), [4.8](https://github.com/adswill/OnAir/releases/tag/v4.8)).
  - Die Schnittstelle ist unverändert: dieselben Endpunkte, Status- und Metrikfelder. Alle Modi, die RadioMoni anbietet, gibt es weiter mit gleicher ID und Frequenz; OnAir kennt 12 neue (412 statt 400), die mit `ONAIR_ALL_MODES=true` erscheinen.
  - OnAir listet jetzt auch Soundkarten als Eingänge; RadioMoni wählt das Funkgerät weiter nach Art und Seriennummer.
  - Update: `docker compose --profile onair build onair && docker compose up -d onair` (erst wenn keine SDR-Session läuft).

### Behoben
- **Metricbeat-Daten werden gelöscht:** Die täglichen Data Streams `metricbeat-JJJJ.MM.TT` hatten keine Aufbewahrung und wuchsen ohne Grenze (auf einem Host ~4 GB pro Tag vor 5.9.1, bis die Disk voll war). In der Doku stand, `logs-ilm-policy` lösche sie nach 7 Tagen; das stimmte nicht.
  - Metricbeat schreibt in den Data Stream `metricbeat-radiomoni` (Template gleichen Namens, Priorität 200). Neue ILM-Policy `metricbeat-ilm-policy`: jeden Tag ein neuer Backing-Index, nach 7 Tagen löschen.
  - `setup-elk-users.sh` löscht die alten Tages-Streams, sobald sie älter als 7 Tage sind, danach ihr Template `metricbeat`. Die Datenansicht `metricbeat-*` und das Dashboard *System – Zustand* bleiben gleich.
- **90 Tage ab dem Datum der Daten:** Das Alter für ILM zählte ab dem Anlegen des Index. Was der aprs-stats-Abgleich, ein aprs.fi-Import oder `python -m radiomoni.tracks --days N` für ältere Tage schreibt, blieb so noch 90 Tage ab dem Abgleich in Kibana. Alle Templates mit ILM setzen jetzt `index.lifecycle.parse_origination_date`; `setup-elk-users.sh` setzt `index.lifecycle.origination_date` auf den bestehenden Indizes.
- **Tagesindizes bleiben beschreibbar:** Die Warm-Phase von `radio-retention-policy` (nach 7 Tagen) setzt Indizes nicht mehr auf read-only und legt sie nicht mehr zusammen (forcemerge), sie senkt nur die Priorität. Vorher scheiterte, was später für einen älteren Tag nachkam: Der aprs-stats-Abgleich versuchte nach einem aprs.fi-Import jede Minute dasselbe Paket und stellte alles danach zurück, `aprs_reparse` brauchte das Aufheben des Schutzes von Hand. `setup-elk-users.sh` hebt den Schutz auf bestehenden Indizes auf.
- Update: `./scripts/setup-elk-users.sh`, dann `docker compose up -d` (Metricbeat). Indizes, deren Datum mehr als 90 Tage zurückliegt, löscht ILM danach innerhalb von 10 Minuten.

## [5.9.1] – 2026-11-27

### Geändert
- **Metricbeat sammelt rund 90 % weniger** (vorher ~1,4 Mio. Dokumente und ~1 GB pro Tag, jetzt ~140 000 und ~100 MB):
  - Container-Metriken alle 30 statt 15 s.
  - Keine Werte mehr pro Elasticsearch-Index (`elasticsearch.index`, ein Dokument je Index und Messung); Cluster- und Knotenwerte bleiben.
  - Im Dateisystem nur echte Disks statt aller ~90 Mounts (Snap-Images, Namespaces).
  - Das eingebaute `modules.d/system.yml` des Images ist ausgeschaltet; es sammelte CPU, Last, Speicher und Netz zusätzlich alle 10 s.
  - Das Dashboard *System – Zustand* ist unverändert.

## [5.9.0] – 2026-11-27

### Neu
- **Tracks auf den Kibana-Karten:** Die Karten der Dashboards ADS-B, AIS und APRS verbinden die Positionen eines Flugzeugs, Schiffs oder einer APRS-Station zu einer Linie.
  - RadioMoni baut die Linien selbst (`radiomoni/tracks.py`), jede Minute für die Objekte mit neuen Positionen, in `radio-tracks-*` (geo_shape `track`). Die Track-Ebene von Kibana braucht die Gold-Lizenz, der Stack hat Basic.
  - Ein Abschnitt endet nach einer Lücke (ADS-B 10 min, AIS und APRS 30 min) und um Mitternacht UTC; Positionen mit unmöglicher Geschwindigkeit fallen weg.
  - Die Tracks tragen die Felder des Objekts (`icao`, `flight`, `mmsi`, `source_callsign` …), eine Suche im Dashboard filtert Punkte und Linien.
  - Einstellungen `TRACKS_ENABLED`, `TRACKS_SECONDS`; ältere Tage mit `python -m radiomoni.tracks --days N`.
  - Update: `./scripts/setup-elk-users.sh` (Template, Rolle `radio_api` darf in `radio-tracks-*` löschen), Dashboards neu importieren.

## [5.8.0] – 2026-11-26

### Neu
- **APRS über Funk oder Internet:** Jedes APRS-Paket trägt `reception` (`rf` / `internet`) und `reception_source` (`rf`, `aprs_is`, `import`, `beacon`).
  - APRS-Seite: Spalte *Empfang* mit iGate und dem Hinweis „auch über Funk gehört“, Filter *Alle / Funk / Internet*, Internet-Stationen auf der Karte gestrichelt umrandet.
  - Kibana: Laufzeitfeld `empfang`, Anteil und Zeitlinie im APRS-Dashboard.
  - Pakete von vor 5.8.0 gelten als Funk; `python -m radiomoni.aprs_reparse --set-reception` setzt das Feld.
- **aprs-stats im Stack** (Compose-Profil `aprsstats`, `docs/aprs-stats.md`): PostGIS, Web und Collector aus [aprs-stats](https://github.com/defendeggu/aprs-stats) v0.6.0.
  - RadioMoni schickt die über Funk dekodierten APRS-Pakete an aprs-stats.
  - Ein Abgleich holt Internet-Pakete (APRS-IS, eigene Bake), aprs.fi-Importe, Fahrten und Orte nach Elasticsearch und ergänzt Funk-Pakete um Gemeinde und Kanton.
  - Neue Seite *APRS-Statistik* (Kilometer, Funk/Internet, Gemeinden, Kantone, Fahrten) und Link zur Seite von aprs-stats über nginx auf Port 8092.
  - Kibana-Dashboard *RadioMoni · APRS-Statistik*, Indizes `radio-aprstrips-*` und `radio-aprsplaces-current`.
- API: `/aprs/search` und `/aprs/map` nehmen `reception`; neu `/aprsstats/status`, `summary`, `trips`, `sync`, `link`, `counts`.
- **Jetvision AirSquitter / Radarcape** als ADS-B-Quelle im Netz (`AIRSQUITTER_URL`), ohne SDR. RadioMoni liest die Flugzeugliste des Geräts im Hintergrund.
  - Erfasst werden ADS-B, MLAT und FLARM, mit Kennzeichen, Typ, Betreiber, Route und Distanz.
  - Reiter ADS-B: Statuszeile, Filter nach Empfänger, Ortung als Farbe auf der Karte, Notfall-Squawks rot.
  - ADS-B-Dokumente tragen `receiver` (Gerät oder `radiomoni`) und `position_source` (`adsb`, `mlat`, `flarm`, `tisb`). `/decoders/adsb/latest` und `search` nehmen `receiver`; neu ist `/decoders/airsquitter/status`.
  - Kibana: ADS-B-Dashboard mit Ortung, Empfänger, Typen, Betreibern und Distanz; Laufzeitfeld `empfaenger`.
- Alarmregeln: neues Feld *Squawk* (z. B. 7700), *ICAO* prüft auch das Kennzeichen.

### Geändert
- Die Rolle `radio_api` darf in `radio-aprsplaces-*` löschen (die Orte werden bei jedem Abgleich ersetzt); `./scripts/setup-elk-users.sh` erneut ausführen.

## [5.7.0] – 2026-11-25

### Neu
- OnAir ([on-air.dev](https://on-air.dev/)) als optionaler zusätzlicher Empfänger, im eigenen Container (Compose-Profil `onair`, `docs/onair.md`).
  - Betriebsarten, die RadioMoni fehlen: ACARS, VDL2, HFDL, Radiosonden, Digitalfunk (DMR, P25, NXDN, dPMR, D-STAR, YSF, M17), Meteor-M LRPT, LoRa/Meshtastic, DAB.
  - RadioMoni hält die SDR-Sperre, solange OnAir das Gerät offen hat. Ein Wächter stoppt OnAir, wenn keine OnAir-Session eine Sperre hält.
  - Meldungen in `radio-onair-*`, live, auf der Karte (Sonden mit Bahn), mit Alarmregeln (Quelle `onair`, Feld Ereignistyp) und als CSV-Export; Bilder von Wettersatelliten in einer Galerie.
  - Neue Seite *OnAir* mit Link zur eigenen OnAir-Seite (Wasserfall, Mithören) über nginx auf Port 8765.
  - Kibana-Dashboard *RadioMoni · OnAir*; Metricbeat liest OnAirs Metriken über `/metrics/onair`.
  - Kein Senden: Der Client ruft nur Empfangspfade auf, der Container hat keinen Internetzugang. OnAir (GPL-3.0) wird beim Build in fester Version geladen und ist nicht im Repo.

### Geändert
- Die API bekommt `METRICS_API_KEY` jetzt auch ohne GPU-Setup (für `/metrics/onair`).
- Die CI baut auch das OnAir-Image und prüft es mit Trivy (HIGH und CRITICAL, Ubuntu-Pakete).

## [5.6.1] – 2026-11-23

### Sicherheit
- Web-Image auf nginx 1.30.7: behebt CVE-2026-113425, -121810, -123007, -123633 (kritisch) sowie CVE-2026-118899 und -123634 (hoch).

## [5.6.0] – 2026-11-23

### Neu
- APRS: Ein Parser für alle gängigen Formate (`radiomoni/aprs_parse.py`) statt nur unkomprimierter Positionen.
  - Mic-E (Breite im Zielrufzeichen), komprimierte Positionen, Positionen mit Zeitstempel, Objekte und Items, Nachrichten mit Bestätigung, Bulletins, Status, Wetter, Telemetrie und Third-Party-Pakete (das innere Paket mit „via iGate“).
  - Neue Felder: Symbol, Kommentar, Geschwindigkeit (km/h), Kurs, Höhe (m), Objektname, Empfänger, Gerät, Wetterwerte.
  - `message_text` ist jetzt eine lesbare Zeile statt der kodierten Nutzdaten; die Rohdaten bleiben in `raw_packet`.
  - `python -m radiomoni.aprs_reparse` liest gespeicherte Pakete mit dem neuen Parser neu aus.
- APRS-Symbole als Bilder in der Tabelle, auf der Karte und in den Kibana-Listen (aprs.fi-Satz, beim Build des Web-Images in fester Version geladen, nicht im Repo). Die Kibana-Karte zeigt Icons nach Symbol.
- APRS-Karte: Objekte (Relais, Treffpunkte) sind eigene Punkte unter ihrem Namen; gelöschte Objekte verschwinden.
- POCSAG: Knopf *„Nur Ton“ ausblenden*; die Suche nimmt `text_only=true`.

### Behoben
- POCSAG-Streaming speicherte Meldungen ohne Text als Typ `unknown`; jetzt `tone` wie der Datei-Decoder.
- Redis startete nach einem harten Abschalten nicht mehr, wenn das Ende der AOF-Datei nur halb geschrieben war (und damit auch die API nicht). Ein kaputtes Ende bis 4 KB wird jetzt beim Start abgeschnitten (`aof-load-corrupt-tail-max-size`).

### Geändert
- Redis fasst die AOF-Datei schon ab 8 MB zusammen statt ab 64 MB; sie wuchs durch die laufend erneuerten Sperren und Session-Stände auf über 50 MB bei rund zehn Schlüsseln.

## [5.5.0] – 2026-11-06

### Neu
- RBN über einen DX-Cluster: `RBN_LOGIN_COMMANDS` schickt nach dem Login Befehle wie `SET/SKIMMER`; das Spot-Format von CC Cluster (z. B. GB7DXG) wird verstanden.

## [5.4.0] – 2026-11-06

### Neu
- SDRplay RSP (RSPduo, RSP1A, RSPdx …) über SoapySDR, wenn das Image mit `WITH_SDRPLAY=1` gebaut ist.
  - Die proprietäre API lädt der Build von sdrplay.com, mit fester Prüfsumme, ohne das Installer-Skript auszuführen. Sie steht nicht im Repo.
  - Eigener Streamer `sdrplay_rx` (int16-IQ nach stdout); der API-Dienst startet mit dem Container.
  - Antenne (Hi-Z auf Tuner A unter 30 MHz), Notch gegen Rundfunk, Bias-T und LNA-Stufe aus der Verstärkung; einstellbar mit `SDRPLAY_*`.
- RSPduo mit zwei Tunern gleichzeitig: Tuner A und B sind zwei Geräte mit eigener Sperre.
  - Der erste Job öffnet als Master, der zweite als Slave, beide mit bis zu 2 MS/s.
  - Einen Master mit laufendem Slave stoppt die API nur mit `?force=1`; die Oberfläche fragt nach. Ein Wasserfall auf dem Master weicht dann nicht.

## [5.3.0] – 2026-11-05

### Neu
- Mehrere SDRs gleichzeitig: Jedes Gerät hat seine eigene Sperre (`sdr:lock:<device_id>`), Jobs auf verschiedenen Geräten laufen parallel.
  - Die Geräteliste kommt aus sysfs, ohne ein Gerät zu öffnen.
  - `GET /sdr/devices` liefert die Liste; `/sdr/status` enthält jetzt `devices`.
  - Alle Starts nehmen `device_id`. ADS-B, AIS und ISM nehmen ohne Angabe ein freies passendes Gerät.
  - Notstopp pro Gerät mit `?device_id=`. Zeitpläne warten auf ihr eigenes Gerät.
  - Mehrere Skimmer laufen nebeneinander, ihre Spots werden zusammengeführt.
  - Oberfläche: Geräteauswahl auf den Startseiten und in den Einstellungen, Status pro Gerät in der Seitenleiste, Skimmer-Reiter auf der Contest-Seite.
  - Ohne Geräteangabe gilt das Standardgerät; mit einem SDR ändert sich nichts.

### Geändert
- Streaming ohne angeschlossenes SDR antwortet mit HTTP 503 wie die Einzelaufnahme (bisher 400).

### Behoben
- Ein Job verdrängte jeden Wasserfall des API-Prozesses, jetzt nur den Wasserfall auf seinem Gerät.
- Die Seitenleiste zeigte fest „v4.0“ statt der aktuellen Version.

## [5.2.0] – 2026-11-05

### Neu
- Contest-Skimmer in SSB (experimentell): Signalerkennung für Sprachsignale (2,4 kHz geglättet), ein USB/LSB-Empfänger pro Station mit geschätztem Träger, Sprachabschnitte in einer gemeinsamen Whisper-Warteschlange (Contest-Prompt, Buchstabieralphabet als `hotwords`, Sprache wählbar), Rufzeichen über den Phonetik-Parser und dieselbe Bestätigung wie bei CW. Jeder neue SSB-Spot speichert seinen Ausschnitt zum Nachhören; die Seite zeigt den gehörten Text und die Whisper-Auslastung. API: `mode: SSB`, `language`. Auswertung einer SSB-IQ-Aufnahme: `python -m radiomoni.skimmer.evaluate ssb-iq`.
- Phonetik-Parser: „HB9XYZ contest“ und „… QRZ“ gelten als Eigenidentifikation.

### Behoben
- Sicherheit: minimatch vor 11.0.1 erlaubte einen Denial of Service über Glob-Muster (GHSA-g3hv-75wg-m249, Dependabot). ESLint und typescript-eslint verlangen noch Version 10, ein npm-`override` setzt 11.0.4.
- Wasserfall, CW und Skimmer meldeten sich als „running“, bevor ihr Zustand veröffentlicht war; wer gleich danach umstimmte, bekam 409. Das liess die CI bei 5.0.0 und den Commits danach zeitweise scheitern.

## [5.1.0] – 2026-11-05

### Neu
- Contest-Skimmer: Regeln für die KW-, UKW- und Spezial-Contests der USKA (Weihnachtswettbewerb SSB und CW, NMD, Swiss Emergency Contest, SwAC, VHF/UHF März und Mai, H26 VHF, Mini Contest August) und die IARU-Region-1-UKW-Contests (50 MHz, VHF September, UHF/Microwaves Oktober, Marconi Memorial). Jede Regel nennt den üblichen Termin (`when`).
- Contest-Skimmer auf 6 m, 2 m, 70 cm und 23 cm (CW-Segmente nach IARU Region 1); das Log erkennt diese Bänder auch in ADIF, Cabrillo und N1MM+.

### Geändert
- README und `docs/security.md`: veröffentlichte Ports des Contest-Skimmers (DX-Cluster TCP 7300, N1MM+ UDP 12060), Architektur mit RBN, N1MM+ und Cluster, der Wasserfall als Ausnahme der SDR-Sperre, Bandpläne für KW und UKW, alle Contest-Seiten der USKA als Quelle.

## [5.0.0] – 2026-11-05

Neue Empfangsarten für Kurzwelle: Spektrum/Wasserfall mit Mithören, CW-Decoder, Reverse Beacon Network und Contest-Skimmer mit Anbindung an N1MM+.

### Neu
- Seite *Spektrum*: Wasserfall mit gemitteltem Spektrum, Zoom, Band-Schnellwahl und Lesezeichen-Marken; Mithören im Browser (FM, AM, USB, LSB, CW, Squelch). API: `POST /spectrum`, `GET /spectrum/{id}/stream` (binärer Live-Strom), `POST /spectrum/{id}/tune`.
- Laufende VOX-Sessions liefern ihr Spektrum mit; es lässt sich auf der Seite *Spektrum* ansehen.
- Seite *CW*: Morse live dekodieren (automatische Tempo- und Frequenzanpassung, Filter 100–500 Hz, Mithören), Durchgänge mit Text, Rufzeichen, Tempo und optional WAV in `radio-cw-*`, Kibana-Dashboard *RadioMoni · CW*, Alarmquelle `cw`. API: `POST /cw/start`, `POST /cw/{id}/tune`, `GET /cw/transmissions`.
- RBN-Fenster auf der CW-Seite: Ein Klick auf einen Spot stellt den Empfänger auf dessen Frequenz (innerhalb der Bandbreite ohne Neustart) oder startet die CW-Session.
- RTL-SDR auf Kurzwelle: unter 24 MHz automatisch Direct Sampling (`rtl_sdr -D`).
- Seite *Contest-Skimmer*: dekodiert alle CW-Signale eines Bandsegments gleichzeitig (Signalerkennung per FFT, ein Decoder pro Signal), bestätigt Rufzeichen mehrfach und stuft sie nach Contest-Regeln ein (neuer Multiplikator, selten nach Club Log Most Wanted, doppelt). Regeln für IARU-R1-Fieldday, IARU HF Championship, CQ WW, CQ WPX und den USKA Helvetia Contest. Spots in `radio-skimmer-*` (Kibana: *RadioMoni · Contest-Skimmer*), Alarmquelle `skimmer`, Zeitplan-Aktionen `skimmer` und `cw`. Anleitung: [docs/contest.md](docs/contest.md).
- DX-Cluster-Server (`CLUSTER_ENABLED`, TCP 7300) für die Bandmap von N1MM+; UDP-Empfänger für N1MM+ (`N1MM_ENABLED`, UDP 12060): gearbeitete QSOs live ins Log, Auswertung ausgeblendet, solange N1MM+ sendet. Log-Import aus ADIF und Cabrillo.
- Referenzdaten cty.csv, MASTER.SCP und Club Log Most Wanted, offline zwischengespeichert (`POST /contest/refdata/update`).
- Phase-0-Messung: IQ-Aufnahme des Segments mit RBN-Referenzspots und `python -m radiomoni.skimmer.evaluate` (Präzision und Ausbeute für CW und für SSB mit Whisper und Phonetik-Parser). Die Transkription nimmt `hotwords` an.
- Reverse Beacon Network: CW-Spots auf Kurzwelle der letzten 30 Minuten (`GET /rbn/spots`, `/rbn/status`), als Marken im Wasserfall und als Alarmquelle `rbn`. Optional, mit eigenem Rufzeichen (`RBN_ENABLED`, `RBN_CALLSIGN`).

### Geändert
- Der Wasserfall belegt das SDR nur, solange es niemand anders braucht: Jeder Job (auch per Zeitplan) beendet ihn und übernimmt das SDR. `/sdr/status` meldet dafür `preemptible`.
- Gemeinsame Signalverarbeitung mit Zustand über die Datenblöcke hinweg (`radiomoni/dsp.py`).
- Das Compose-File veröffentlicht zwei weitere Ports des API-Containers: TCP 7300 (DX-Cluster) und UDP 12060 (N1MM+), standardmässig nur auf `127.0.0.1` (`CONTEST_BIND`, `CLUSTER_PORT`, `N1MM_PORT`). Belegt ein anderer Dienst diese Ports, startet der Container nicht; dann die Ports in `.env` ändern.
- Zeitpläne kennen die Aktionen `cw` und `skimmer`.
- Neue Abhängigkeit PyYAML (Contest-Regeln); das API-Image muss neu gebaut werden.

### Behoben
- RBN: Spots von Skimmern mit Buchstaben-Zusatz im Rufzeichen (z. B. `DF4UE-RP`) wurden verworfen.

### Update von 4.x
1. `git pull`, dann `./scripts/setup-env.sh` (ergänzt die neuen Einstellungen in `.env`) und `docker compose build radio-api web-interface && docker compose up -d`.
2. `./scripts/setup-elk-users.sh` (Index-Template `radio-skimmer`) und `./scripts/import-kibana-dashboards.sh` (Dashboards *CW* und *Contest-Skimmer*).
3. Für den Contest-Skimmer einmal die Referenzdaten laden: Seite *Contest-Skimmer* → *Referenzdaten aktualisieren*.

## [4.1.0] – 2026-11-01

### Neu
- Die Versionsnummer wird mit `scripts/version.py` überall gesetzt (README-Badge, Frontend); die CI prüft, dass alle Stellen zu `radiomoni/version.py` passen.
- Sprachauswahl für Whisper (VOX-Aufnahme und Sprache) als Dropdown: automatisch, Englisch, Deutsch, Italienisch, Französisch oder „Andere…“ mit freiem ISO-Code.
- GPU-Auslastung, -Speicher und -Temperatur im Kibana-Dashboard *System – Zustand* (GPU-Setup): API-Endpunkt `/metrics/gpu`, den Metricbeat mit dem eigenen, nur dafür gültigen `METRICS_API_KEY` liest.
- Play-Button in Kibana: Sprach- und VOX-Aufnahmen lassen sich direkt aus den Dashboard-Listen abspielen (Feld `audio_url`, signierte Links mit `RECORDING_LINK_SECRET`).
- Repeater-Scan nach Kanton (voreingestellt LU) mit Auswahl einzelner Relais, Gesamtdauer (ein Durchgang, 30 min bis 24 h oder bis Stopp) und Sekunden pro Relais; Ergebnisse pro Relais über alle Runden zusammengefasst. API: `total_duration`, `until_stopped` und `POST /scan-repeaters/{id}/stop`.
- Schweizer Repeater-Liste aus der USKA HB Voice Repeater List (`scripts/update_repeaters_from_uska.py`).
- ADS-B auch mit dem HackRF.
- Kibana-Dashboards pro Modul der Weboberfläche, neu auch für ADS-B, AIS, ISM und Alarme.
- Weboberfläche auf Deutsch und Englisch umschaltbar; README und Dokumentation zusätzlich auf Englisch.

### Behoben
- Whisper auf einer nicht unterstützten oder zu kleinen GPU: Jede Transkription scheiterte (z. B. `cudaErrorInvalidDevice` auf Maxwell-Karten). Nach dem Laden prüft die API die GPU jetzt mit einer kurzen Probe und weicht sonst mit Warnung auf die CPU aus; `/health/ready` zeigt das genutzte Gerät. Die Installationsanleitung nennt die nötige Kartengeneration (ab Pascal).
- Aufnahmen schlugen fehl, wenn Docker `./recordings` und `./captures` beim ersten Start als root anlegte; `setup-env.sh` legt die Ordner jetzt selbst an und warnt bei falschem Besitzer.
- SSB (USB/LSB) hörte beide Seitenbänder und Nachbarn bis ±8 kHz; jetzt nur noch 300–2700 Hz des gewählten Seitenbands (#7, danke HB9FLD).
- SDR nach einem Reboot des Hosts oder erneutem Einstecken im API-Container nicht mehr sichtbar: `/dev/bus/usb` wird jetzt als Bind-Mount eingebunden.
- Aufnahmen dauerten doppelt so lange wie verlangt.
- APRS: Kanal wird vor der FM-Demodulation gefiltert, damit Pakete dekodiert werden.
- Streaming-Sessions werden als fehlgeschlagen markiert, wenn der SDR-Prozess abbricht.
- VOX meldet fehlgeschlagene Transkriptionen statt endlos „transkribiere…“ anzuzeigen; PyAV auf 18 fixiert, weil 19 faster-whisper bricht.
- Gunicorn-Steuersocket abgeschaltet (Fehlermeldung im schreibgeschützten Container).
- Sicherheitsupdates von Alpine im nginx-Image.

### Geändert
- Python-Code im Paket `radiomoni/` mit Unterpaketen für Decoder und Speicher; Konfigurationsdateien unter `config/`, Tool-Einstellungen in `pyproject.toml`.
- Abhängigkeiten von Frontend und Tests aktualisiert; Dependabot entfernt.

### Entfernt
- Veraltete Endpunkte `POST /stream/aprs/start`, `POST /stream/pocsag/start` (ersetzt durch `POST /stream-decode`) und `GET /list-recordings` (ersetzt durch `/recordings`).
- RepeaterBook-Import und -Daten.
- Alte manuelle Hardware-Testskripte (`scripts/tests/`), der Verbesserungsbericht unter `docs/reports/` und ungenutzter Code.

## [4.0.0] – 2026-10-16

### Sicherheit
- API ist nur noch über nginx (`/api`) erreichbar; Elasticsearch, Logstash, Redis und die API haben keinen Host-Port mehr, Kibana bindet an `127.0.0.1`.
- Kein Auth-Bypass mehr über das Docker-Netz; die API startet nicht ohne `API_KEYS` (fail-closed), Key-Vergleich in konstanter Zeit.
- Path-Traversal in `/aprs/decode` und `/pocsag/decode` behoben; Symlinks werden aufgelöst.
- Validierung aller Eingaben mit pydantic (Frequenz, Gain, Dauer, USRP-IP, …), Body-Limit 1 MB.
- XSS-Schutz für Over-the-Air-Daten, CSP und Security-Header, keine Wildcard-CORS.
- Logstash-HTTP-Eingänge mit Basic-Auth, eigene Elasticsearch-Rollen für API, Logstash und Beats.
- Container-Härtung (`no-new-privileges`, Read-only-Root, `cap_drop`), `umask 027`.
- Klartext-Passwort aus `kibana.yml` entfernt und aus der Git-Historie getilgt; gitleaks, pip-audit, npm audit und Trivy in der CI.

### Neu
- Svelte-5-Weboberfläche mit Dashboard, Live-Events (SSE), APRS-Karte, Audio-Player, Dark/Light-Mode.
- VOX-Aufnahme (Squelch-gesteuert, mit Transkription).
- ADS-B (readsb), AIS (rtl_ais) und ISM-Sensoren (rtl_433).
- Alarmregeln mit ntfy, Telegram, Webhook und E-Mail.
- Zeitpläne (Cron), Frequenz-Lesezeichen, Export als CSV/GeoJSON/KML/ZIP.
- OpenAPI-3.1-Dokument und API-Seite in der Oberfläche.
- Whisper-Optionen (Sprache, Beam size, Vokabular-Hinweis, Übersetzen), GPU-Profil.
- Light-Profil ohne ELK (SQLite).
- Maidenhead-Locator für APRS-Positionen, Aufbewahrungsdauer für Aufnahmen, Speicherplatz-Prüfung.

### Geändert
- SDR-Sperre, Sessions und Steuerbefehle über Redis (mehrere Prozesse möglich), Gunicorn mit gthread.
- Fehler beim Dekodieren und Transkribieren werden gemeldet statt durch Fake-Daten ersetzt.
- Index-Templates und ILM korrigiert (keyword-Mappings, keine Rollover-Konflikte).
- Repeater-Metriken werden flach gespeichert, damit die Zusammenfassung funktioniert.
- Python 3.13, Elastic Stack 9.5.5, Redis 8.10, nginx 1.30, gunicorn 26, Flask 3.1, numpy 2.5, Vite 8, Tailwind 4.
- README neu gegliedert, Dokumentation unter `docs/`.

### Entfernt
- Alte Oberfläche (`web_interface.html`, `help.html`), Prometheus/pgAdmin-Reste, `archive/`, veraltete Skripte, `.env.elk`, Docker-Secrets.

## [3.1.0] – 2026-05

- Oberfläche mit Vite und Tailwind, Multi-Channel DDC für USRP N200, Airspy HF+.
