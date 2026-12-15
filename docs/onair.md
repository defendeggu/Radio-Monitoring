# OnAir (on-air.dev)

[OnAir](https://on-air.dev/) ist ein eigenständiger SDR-Empfänger mit rund 400 Betriebsarten. RadioMoni bindet ihn als **eigenen Container** ein: `onair-server` dekodiert, RadioMoni steuert ihn, speichert die Meldungen, zeigt sie live, auf der Karte und in Kibana und prüft sie gegen die Alarmregeln.

Sinnvoll ist das für Betriebsarten, die RadioMoni selbst nicht hat: ACARS, VDL2 und HFDL (Luftfahrt), Radiosonden, Digitalfunk (DMR, P25, NXDN, dPMR, D-STAR, YSF, M17), Wettersatelliten (Meteor-M LRPT), LoRa/Meshtastic, DAB und mehr.

> Based on OnAir by Kristijonas Adomaitis - https://on-air.dev · [OnAir contributors](https://github.com/adswill/OnAir/blob/main/CONTRIBUTORS.md)

OnAir steht unter GPL-3.0 mit Zusatzbedingungen zur Namensnennung. Es ist **nicht Teil dieses Repositorys**: `onair/Dockerfile` lädt beim Build das offizielle Release-Paket in fester Version und prüft die Prüfsumme. RadioMoni bleibt MIT; die beiden Programme reden nur über HTTP miteinander.

## Einrichten

1. `./scripts/setup-env.sh` ausführen. Das Skript legt `ONAIR_TOKEN` an, falls er noch fehlt.
2. In `.env` setzen:
   ```
   COMPOSE_PROFILES=elk,onair
   ONAIR_URL=http://onair:8765
   ```
3. `docker compose up -d --build`. Vorher prüfen, dass keine SDR-Session läuft (`/api/sdr/status`).
4. Mit ELK: `./scripts/setup-elk-users.sh` (Index-Template `radio-onair`) und `./scripts/import-kibana-dashboards.sh` (Dashboard *RadioMoni · OnAir*).

Danach steht die Seite **OnAir** unter *Empfang* in der Weboberfläche.

| Variable | Standard | Bedeutung |
|---|---|---|
| `ONAIR_URL` | leer | API von `onair-server`; leer = Einbindung aus |
| `ONAIR_TOKEN` | – | Token für API und OnAir-Seite (mindestens 16 Zeichen) |
| `ONAIR_ALL_MODES` | `false` | alle OnAir-Betriebsarten anbieten, nicht nur die ausgewählten Gruppen |
| `ONAIR_STORE_INSIGHTS` | `true` | OnAirs „Insights“ speichern (z. B. „Pager still“, „APRS-Flut“) |
| `ONAIR_BIND`, `ONAIR_PORT` | `127.0.0.1`, `8765` | OnAir-Seite über nginx; `0.0.0.0` nur in einem vertrauenswürdigen Netz (der Token geht unverschlüsselt) |
| `ONAIR_PUBLIC_URL` | leer | Adresse der OnAir-Seite für den Link; leer = `http://<RadioMoni-Host>:ONAIR_PORT` |
| `ONAIR_CODEC_DIR` | `./onair/codecs` | Ordner mit Sprachcodec-Plugins (siehe unten) |
| `ONAIR_CODEC_NOTICE` | leer | Codec-Plugins, deren Hinweis du annimmst, z. B. `ambe2,ambe,imbe,ysf` oder `all`; ohne Annahme bleibt ein Plugin stumm (siehe unten) |
| `ONAIR_SHARE_RTLTCP` | `false` | Rohsamples als rtl_tcp-Server für die Desktop-App von OnAir (siehe [Desktop-App](#desktop-app-von-onair)) |
| `ONAIR_SHARE_BIND`, `ONAIR_SHARE_PORT` | `127.0.0.1`, `1234` | Adresse und Port dafür auf dem Host; rtl_tcp hat kein Passwort |
| `ONAIR_DESKTOP_URL` | leer | Fernsteuerung der Desktop-App, z. B. `http://host.docker.internal:8767`; die App folgt dann jeder OnAir-Session (siehe [App folgt den Sessions](#app-folgt-den-sessions)). Leer = aus |
| `ONAIR_DESKTOP_TOKEN` | leer | Token der Fernsteuerung der App |
| `ONAIR_DESKTOP_RADIO` | `rtl_tcp` | Name (Teil) des rtl_tcp-Radios in der App; passt keiner, das erste rtl_tcp-Radio |

## So arbeiten RadioMoni und OnAir zusammen

- **Ein SDR, eine Sperre.** OnAir öffnet das SDR nur zwischen `/start` und `/stop`. RadioMoni nimmt vorher die SDR-Sperre (Art `onair`) und gibt sie erst nach dem Stopp frei. Während OnAir läuft, bekommen alle anderen Jobs „SDR belegt“, und umgekehrt. Getestet mit dem HackRF One: Läuft OnAir, meldet das Gerät für andere Programme `Resource busy`. Nach dem Stopp ist es sofort frei.
- **Nie ohne Sperre.** Der Container setzt bei jedem Start `autostart=0`. Ein Wächter in der API stoppt OnAir, wenn keine OnAir-Session eine Sperre hält, z. B. nach einem Neustart der API.
- **Meldungen.** Der Headless-Server hat keinen Event-Stream über die API. Er schreibt die dekodierten Meldungen als JSON-Lines in sein Datenvolume (`events/onair-events.jsonl`, rotiert bei 50 MB). RadioMoni liest dieses Volume nur und speichert jede Meldung in `radio-onair-*`.
- **Kein Senden.** Die OnAir-API kann senden, der HackRF auch. RadioMoni ruft nur eine feste Liste von Empfangspfaden auf, alles andere (`tx`, RDS, Aufnahmen, Rotor) lehnt der Client ab. Der Headless-Server selbst antwortet auf `tx` mit „not supported“.
- **Netz.** Der Container hängt nur an einem internen Docker-Netz ohne Internetzugang. Nur die API und der nginx-Proxy erreichen ihn. Update-Prüfung, Web-Relay und OnAir Web sind aus, die rtl_tcp-Freigabe ebenfalls, solange `ONAIR_SHARE_RTLTCP` nicht gesetzt ist.
- **Geräte.** HackRF und RTL-SDR. SDRplay-Geräte sind im OnAir-Image nicht eingebunden.

## Betriebsarten

Die Auswahl ist nach Gruppen geordnet:

| Gruppe | Modi |
|---|---|
| Luftfahrt | ACARS, VDL2, HFDL, UAT |
| Radiosonden | Radiosonde (RS41, DFM, M10 …), Horus |
| Digitalfunk | DMR, P25 (Phase 1 und 2), NXDN, dPMR, D-STAR, YSF, M17 |
| Satelliten | Meteor-M LRPT, NOAA APT, CubeSats, ISS, Orbcomm |
| Seefunk | AIS, Seefunk-UKW, SITOR, NAVTEX |
| LoRa / Mesh | Meshtastic, LoRa, LoRaWAN, FANET, OGN, FLARM |
| Rundfunk | DAB, UKW (RDS) |
| Sensoren / Pager | ISM-Sensoren, wM-Bus, Pager |

Bewusst nicht angeboten werden Modi für Behördennetze (TETRA, TETRAPOL), Mobilfunk, WLAN, DECT, Bluetooth und militärische Kurzwelle. `ONAIR_ALL_MODES=true` bietet alle an; die Verantwortung liegt dann bei dir.

Getestet am HackRF One: ACARS (131,525–131,825 MHz, echte Meldungen mit Position) und APRS (144,800 MHz). Die übrigen Modi kommen von OnAir und sind dort zum Teil nur mit erzeugten Signalen geprüft.

**Digitalfunk mit Sprache:** OnAir enthält keine patentierten Sprachcodecs. Rufe, Talkgroups und IDs gehen ohne. Für die Sprache braucht es Plugins, die du selbst baust oder beschaffst (OnAir: `docs/CODECS.md`, `tools/codec-builder/build-codecs.sh`). Sie kommen in `ONAIR_CODEC_DIR` und nie ins Repository. Verschlüsselte Rufe dekodiert OnAir nie.

So kommen die Sprachcodecs in den Container:

| Plugin | Für |
|---|---|
| `onair-codec-ambe2.so` | DMR, NXDN, dPMR |
| `onair-codec-ambe.so` | D-STAR |
| `onair-codec-imbe.so` | P25 Phase 1 |
| `onair-codec-ysf.so` | Yaesu Fusion (nur V/D-Modus 2) |

1. Die Plugins bauen. Grundlage sind OnAirs Wrapper `tools/codec-builder/onair_codec_wrapper.c` und mbelib-neo. Gebaut wird **auf Ubuntu 24.04** (z. B. in einem Wegwerf-Container `ubuntu:24.04`), denn das OnAir-Image hat glibc 2.39. Auf einem neueren System gebaute Plugins lädt der Container nicht.
2. Die `.so`-Dateien nach `ONAIR_CODEC_DIR` kopieren (Standard `./onair/codecs`, von git ausgeschlossen).
3. In `.env` den Hinweis annehmen: `ONAIR_CODEC_NOTICE=ambe2,ambe,imbe,ysf`. Die Codecs können patentiert sein; Bauen und Nutzen ist deine Verantwortung. Der Container übergibt die Liste bei jedem Start an `onair-server --accept-codec-notice`. Was in der Liste fehlt, gilt nicht mehr als angenommen.
4. `docker compose build onair && docker compose up -d onair`. Vorher prüfen, dass keine SDR-Session läuft (`/api/sdr/status`).

Fehlt ein Plugin oder ist sein Hinweis nicht angenommen, meldet die Betriebsart „codec not installed“. Rufe, Talkgroups und IDs kommen trotzdem.

**Bilder** (Meteor, SSTV …): Ist ein Bild fertig, erscheint es in der Galerie der OnAir-Seite. Die Datei liegt im OnAir-Volume.

## OnAir-Seite

*OnAir-Seite öffnen* zeigt die eigene Seite von OnAir mit Wasserfall, Mithören und Telemetrie. Sie läuft über nginx auf Port 8765 und braucht den Token; der Link bringt ihn mit. Die Seite steuert dasselbe Gerät: Abstimmen ist dort möglich, Starten nur über RadioMoni, damit die SDR-Sperre stimmt.

## Desktop-App von OnAir

Die OnAir-Seite deckt Abstimmen, Wasserfall, Mithören und die wichtigsten Werte ab. Die grossen Ansichten pro Betriebsart (Tabellen, Karten, dekodierter Text) gibt es nur in der Desktop-App von OnAir. Die App kann den Empfänger in RadioMoni als Netzwerk-Radio nutzen: Der Container gibt die Rohsamples als rtl_tcp weiter, die App dekodiert selbst.

1. In `.env`: `ONAIR_SHARE_RTLTCP=true`. Läuft die App auf einem anderen Rechner, zusätzlich `ONAIR_SHARE_BIND=0.0.0.0` (oder die eigene LAN-Adresse des RadioMoni-Rechners).
2. `docker compose up -d onair web-interface` (vorher prüfen, dass keine SDR-Session läuft).
3. In RadioMoni eine OnAir-Session starten. Ohne laufenden Empfänger gibt es keine Samples; die Verbindung wird dann sofort geschlossen.
4. Die Desktop-App installieren ([on-air.dev](https://on-air.dev/)) und dort ein rtl_tcp-Netzwerk-Radio hinzufügen: Adresse des RadioMoni-Rechners, Port `1234` (nicht 8765). SDR++ und SDR# gehen auch.

Hinweise:

- Die App bekommt die Samples mit der Rate und Mittenfrequenz der laufenden OnAir-Session, als 8-Bit-IQ.
- Die SDR-Sperre bleibt bei RadioMoni, der HackRF wird nie direkt von der App geöffnet.
- Was nur die App dekodiert, landet nicht in RadioMoni und Kibana; dort ankommt nur, was `onair-server` in seiner Betriebsart dekodiert.
- **rtl_tcp hat kein Passwort.** Jeder, der den Port erreicht, bekommt die Samples und kann rtl_tcp-Befehle schicken (Frequenz, Verstärkung). Deshalb ist der Port standardmässig nur auf `127.0.0.1` offen; `0.0.0.0` nur in einem vertrauenswürdigen Netz, nie ins Internet weiterleiten.
- Inhalte nicht öffentlicher Funkverbindungen darfst du auch über diesen Weg nicht weitergeben (siehe [Rechtliches](#rechtliches)).

### App folgt den Sessions

Startest du in RadioMoni eine OnAir-Session, kann die Desktop-App automatisch mitgehen: RadioMoni schickt ihr dieselbe Betriebsart, die Mittenfrequenz und die Abtastrate der Session und startet sie auf dem rtl_tcp-Radio. Endet die Session, stoppt RadioMoni auch die App. Die App hat dieselbe Fernsteuerung (`/api/v1`) wie `onair-server`.

1. In der App die Fernsteuerung (Remote API) einschalten, mit Token. Port nicht 8765 (den belegt die OnAir-Seite auf dem Host), z. B. `8767`. Anfragen aus dem Docker-Netz zulassen (nicht nur von diesem Rechner); der Token schützt den Zugang.
2. In der App das rtl_tcp-Radio angelegt lassen (siehe oben).
3. In `.env`: `ONAIR_DESKTOP_URL=http://host.docker.internal:8767` und `ONAIR_DESKTOP_TOKEN=<Token der App>`. Läuft die App auf einem anderen Rechner, dessen Adresse statt `host.docker.internal`.
4. `docker compose up -d radio-api` (vorher prüfen, dass keine SDR-Session läuft).

Hinweise:

- Die App bekommt keine Verstärkung: Das Radio gehört dem Container, die App liest nur seine Samples.
- Ist die App zu oder antwortet nicht, steht nur ein Hinweis im Log; die Session läuft normal.
- RadioMoni stoppt die App nur, wenn es sie selbst gestartet hat.
- Die App nummeriert die Betriebsarten anders als `onair-server` (ACARS ist dort 16, im Server 18). RadioMoni sucht die Betriebsart darum über Namen und Untermodus in der Liste der App; findet es keine, steht ein Hinweis im Log.
- App und Container sollten dieselbe OnAir-Version haben (zurzeit 4.8), damit die Befehle passen.

## Kibana und Metriken

- Index `radio-onair-*`. Felder: `event_type` (z. B. `acars.message`, `sonde.update`, `session.call`), `family`, `mode`, `ident`, `text` (eine lesbare Zeile), `fields` (alle Felder der Meldung, flattened), `position`, `altitude` und `frequency`.
- Dashboard *RadioMoni · OnAir*: Meldungen nach Familie, Sender, Karte und Liste, dazu Last und verlorene Samples des Empfängers.
- Metricbeat liest die Prometheus-Metriken von OnAir über die API (`/metrics/onair`, Metrics-Key) nach `metricbeat-*`. Felder: `prometheus.metrics.onair_*`.

## Alarme

Quelle `onair`, Feld *OnAir-Ereignistyp* (z. B. `sonde.landed`, `session.call`) oder *Text*. Beispiele: eine Regel für Notfall-Squawks im ACARS-Text oder eine für eine bestimmte Talkgroup.

## Rechtliches

Mithören ist in der Schweiz für den Eigengebrauch erlaubt. Inhalte nicht öffentlicher Funkverbindungen (Flugfunk, Betriebsfunk, Pager, Digitalfunk) darfst du aber weder weitergeben noch veröffentlichen (Fernmeldegeheimnis, FMG). Verschlüsseltes zu entschlüsseln ist verboten. RadioMoni gibt OnAir-Meldungen nur dorthin weiter, wo du es selbst einrichtest (Alarme, Export).

---

<a id="english-version"></a>

## English Version

[OnAir](https://on-air.dev/) is a standalone SDR receiver with about 400 modes. RadioMoni runs it as **a container of its own**: `onair-server` decodes, RadioMoni drives it, stores the messages, shows them live, on the map and in Kibana, and checks them against the alert rules. Use it for modes RadioMoni does not have itself: ACARS, VDL2, HFDL, radiosondes, digital voice (DMR, P25, NXDN, dPMR, D-STAR, YSF, M17), weather satellites (Meteor-M LRPT), LoRa/Meshtastic, DAB and more.

> Based on OnAir by Kristijonas Adomaitis - https://on-air.dev · [OnAir contributors](https://github.com/adswill/OnAir/blob/main/CONTRIBUTORS.md)

OnAir is GPL-3.0 with additional attribution terms and is **not part of this repository**: `onair/Dockerfile` downloads the official release package at build time, pinned by version and checksum. RadioMoni stays MIT; the two programs only talk over HTTP.

### Setup

1. Run `./scripts/setup-env.sh` (adds `ONAIR_TOKEN` when missing).
2. In `.env`: `COMPOSE_PROFILES=elk,onair` and `ONAIR_URL=http://onair:8765`.
3. `docker compose up -d --build`. Check first that no SDR session is running.
4. With ELK: `./scripts/setup-elk-users.sh` and `./scripts/import-kibana-dashboards.sh`.

The variables are listed in the German table above.

### How it works

- **One SDR, one lock.** OnAir opens the radio only between `/start` and `/stop`. RadioMoni takes the SDR lock (kind `onair`) first and releases it after the stop. Tested with the HackRF One: while OnAir runs, the device is busy for others, and it is free right after the stop.
- **Never without a lock.** The container sets `autostart=0` at every start. A watchdog in the API stops OnAir when no OnAir session holds a lock.
- **Messages.** The headless server has no event stream on its API. It writes the decoded messages as JSON lines into its data volume, which RadioMoni reads read-only and stores in `radio-onair-*`.
- **No transmitting.** RadioMoni calls a fixed list of receive paths only; the client refuses everything else (`tx`, RDS, recordings, rotator).
- **Network.** The container is on an internal Docker network without internet access. The update check, web relay and OnAir Web are off, and so is the rtl_tcp share unless `ONAIR_SHARE_RTLTCP` is set.
- **Devices:** HackRF and RTL-SDR.

### Modes

Grouped: aviation, radiosondes, digital voice, satellites, maritime, LoRa/mesh, broadcast, sensors/pagers. Modes for public-safety networks (TETRA, TETRAPOL), mobile phone, Wi-Fi, DECT, Bluetooth and military HF are left out on purpose; `ONAIR_ALL_MODES=true` offers all of them (your responsibility). Tested on the HackRF One: ACARS and APRS. Digital voice audio needs codec plug-ins that you get yourself, in `ONAIR_CODEC_DIR`, never in the repository.

**Voice codecs in the container:** build `onair-codec-ambe2` (DMR, NXDN, dPMR), `-ambe` (D-STAR), `-imbe` (P25 phase 1) and `-ysf` (Yaesu Fusion, V/D mode 2) from OnAir's `tools/codec-builder/onair_codec_wrapper.c` and mbelib-neo **on Ubuntu 24.04**. The image has glibc 2.39 and does not load plug-ins built on a newer system. Copy the `.so` files to `ONAIR_CODEC_DIR`. Accept their notice in `.env` with `ONAIR_CODEC_NOTICE=ambe2,ambe,imbe,ysf` (or `all`): the container passes it to `onair-server --accept-codec-notice` at every start, and an id left out is no longer accepted. The codecs may be patented; building and using them is your responsibility. Then run `docker compose build onair && docker compose up -d onair`, after checking that no SDR session is running.

### OnAir desktop app

The OnAir page covers tuning, waterfall, listening and the main figures; the big per-mode screens (tables, maps, decoded text) are only in OnAir's desktop app. The app can use RadioMoni's receiver as a network radio: the container shares the raw samples as rtl_tcp and the app decodes itself.

1. In `.env`: `ONAIR_SHARE_RTLTCP=true`. If the app runs on another computer, also `ONAIR_SHARE_BIND=0.0.0.0` (or the LAN address of the RadioMoni computer).
2. `docker compose up -d onair web-interface` (check first that no SDR session is running).
3. Start an OnAir session in RadioMoni. Without a running receiver there are no samples and the connection is closed at once.
4. Install the desktop app ([on-air.dev](https://on-air.dev/)) and add an rtl_tcp network radio: address of the RadioMoni computer, port `1234` (not 8765). SDR++ and SDR# work too.

The app gets the samples at the rate and centre frequency of the running OnAir session (8-bit IQ). The SDR lock stays with RadioMoni; the app never opens the HackRF itself. What only the app decodes does not reach RadioMoni or Kibana. **rtl_tcp has no password:** whoever reaches the port gets the samples and can send rtl_tcp commands (frequency, gain). The port is therefore bound to `127.0.0.1` by default; use `0.0.0.0` only on a trusted network and never forward it to the internet.

**The app follows the sessions.** With `ONAIR_DESKTOP_URL` (e.g. `http://host.docker.internal:8767`) and `ONAIR_DESKTOP_TOKEN`, RadioMoni sends every OnAir session's mode, centre frequency and sample rate to the app's remote API (the same `/api/v1` as `onair-server`), starts it on the rtl_tcp radio (`ONAIR_DESKTOP_RADIO`, default `rtl_tcp`) and stops it when the session ends. In the app, turn on the remote API with a token, on a port other than 8765 (taken by the OnAir page on the host), and allow requests from the Docker network. No gain is sent; a closed app only gives a log line. The app numbers its modes differently from `onair-server`, so RadioMoni looks the mode up by name and sub-mode in the app's own list. Keep the app on the same OnAir version as the container (4.8 for now).

### OnAir page, Kibana, alerts

*Open OnAir page* opens OnAir's own page (waterfall, Listen) through nginx on port 8765, with the token. The index is `radio-onair-*`, the dashboard is *RadioMoni · OnAir*, and Metricbeat reads OnAir's metrics through `/metrics/onair`. Alert rules use the source `onair` and the field *OnAir event type*.

### Legal

Listening for your own use is allowed in Switzerland. You must not pass on or publish the content of non-public radio traffic (telecommunications secrecy, FMG), and you must not decrypt encrypted traffic.
