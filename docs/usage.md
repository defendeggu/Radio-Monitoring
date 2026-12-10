# Bedienung der Weboberfläche

🇬🇧 **[English Version](#english-version)** below

Öffne `http://<host>:8080`. Beim ersten Aufruf erscheint der Einstellungsdialog. Trage dort den **API-Key** ein (`API_KEYS` in `.env`) und wähle das **SDR-Gerät**. *Automatisch* genügt meist, für einen USRP N200 die IP-Adresse eintragen. Die Einstellungen bleiben nur in diesem Browser gespeichert.

Unten links in der Seitenleiste siehst du den SDR-Status:
- grün: Gerät frei
- gelb, pulsierend: belegt, mit Angabe des Jobs
- rot: API nicht erreichbar oder Key fehlt

Daneben steht der Zustand der Live-Verbindung (● live).

Mit mehreren SDRs zeigt die Seitenleiste jedes Gerät mit seinem Zustand, und jede Startseite bekommt die Auswahl *SDR*. Jobs auf verschiedenen Geräten laufen gleichzeitig. Auf der Seite *Contest-Skimmer* stehen laufende Skimmer als Reiter, *Weiteren Skimmer starten* öffnet das Formular für das nächste Gerät (siehe [hardware.md](hardware.md#mehrere-sdrs-gleichzeitig)).

## Dashboard

Kennzahlen pro Betriebsart, Aktivität pro Stunde, SDR-Status, die letzten Alarme und APRS-Pakete sowie ein Live-Feed aller Ereignisse. Den Zeitraum stellst du oben rechts ein (6 h bis 7 Tage).

## Spektrum

Wasserfall eines Frequenzbereichs mit Mithören. Der Wasserfall belegt das SDR nur, solange es niemand anders braucht: Startest du einen Job (Aufnahme, VOX, APRS, Zeitplan …), wird er automatisch beendet. In der Seitenleiste steht dann „Wasserfall — frei für Jobs“.

1. Mittenfrequenz, Bandbreite (HackRF 2–10 MHz, RTL-SDR bis 2,4 MHz, Airspy HF+ 768 kHz), Verstärkung und FFT-Grösse wählen oder ein Band antippen, dann *Wasserfall starten*.
2. Oben das Spektrum (gemittelt, grau die Spitzenwerte), darunter der Wasserfall. *Auto-Pegel* passt den Farbbereich laufend an.
3. **Bedienung:** Klick stimmt den Mithör-Kanal ab, Ziehen verschiebt die Mittenfrequenz, das Mausrad zoomt. Mit der Tastatur: Pfeiltasten stimmen ab (Umschalt = 10×), `+`/`-` zoomen. Lesezeichen erscheinen als violette Marken, auf Kurzwelle die CW-Spots des Reverse Beacon Network als orange Marken mit Rufzeichen (siehe [configuration.md](configuration.md#reverse-beacon-network-cw-spots)). Ein Klick auf eine Marke stimmt genau auf deren Frequenz ab.
4. **Mithören:** *Hören* startet den Ton im Browser (FM, AM, USB, LSB oder CW mit 250/500/1000 Hz Filter, optional Squelch). Die Verzögerung liegt bei etwa einer halben Sekunde.
5. *Aufnehmen*, *VOX starten* und *CW dekodieren* öffnen die jeweilige Seite mit der Frequenz des Kanals.

Ist niemand mehr verbunden, endet der Wasserfall nach einer Minute und gibt das SDR frei. Läuft eine VOX- oder CW-Session, kannst du ihr Spektrum ansehen (*Laufende Session ansehen*), ohne sie zu stören.

## CW

Morse live dekodieren, gedacht für Kurzwelle (passendes SDR und Antenne siehe [hardware.md](hardware.md#kurzwelle-cw-ssb)).

1. Band antippen (CW-Segmente nach IARU Region 1) oder Frequenz eingeben, dazu Verstärkung, erwartetes Tempo (der Decoder passt sich an), Decoder-Filter (100–500 Hz) und Tonhöhe beim Mithören. *Durchgänge als WAV speichern* legt jeden Durchgang als Aufnahme ab.
2. *CW-Decoder starten.* Der Text erscheint live, darüber Tempo (WPM), Signal-Rausch-Abstand und die automatische Nachführung (AFC, ±300 Hz). *Mithören* spielt den Ton im Browser.
3. Ein Durchgang endet nach 3 s Funkstille. Er landet mit Text, Rufzeichen, Tempo und Frequenz in der Liste, in `radio-cw-*` (Kibana: *RadioMoni · CW*) und bei den Alarmregeln (Quelle *CW*).
4. **RBN-Spots:** Rechts zeigt das Fenster die CW-Stationen, die das [Reverse Beacon Network](https://www.reversebeacon.net/) in den letzten 15 Minuten auf dem Band gehört hat (Rufzeichen, SNR, Tempo, Anzahl Skimmer). **Ein Klick auf einen Spot stellt den Empfänger sofort auf dessen Frequenz** – läuft noch keine CW-Session, startet sie. Belegt ein anderer Job das SDR, fragt die Seite, ob er gestoppt werden soll. Spots auf der aktuellen Frequenz sind grün hervorgehoben. Einrichten: [configuration.md](configuration.md#reverse-beacon-network-cw-spots).
5. Im kleinen Wasserfall stimmt ein Klick ebenfalls um; die NCDXF-Baken sind als Testsignale markiert.

Zuverlässig dekodiert wird ab etwa 10 dB Signal-Rausch-Abstand im Decoder-Filter und bis etwa 30 WPM. Schwächere Signale ergeben einzelne falsche Zeichen, im reinen Rauschen erscheinen gelegentlich `E` und `T`.

## Contest-Skimmer

Alle CW-Signale eines Bandsegments gleichzeitig dekodieren. Die Rufzeichen werden gegen das Contest-Reglement und das eigene Log eingestuft und als Spots gemeldet: in der Liste, im Wasserfall, als Alarm und über einen DX-Cluster in die Bandmap von N1MM+. Contest wählen, Band antippen, *Skimmer starten*. Rote Spots sind neue Multiplikatoren oder seltene Stationen, graue Doppelte. Ein Klick öffnet die CW-Seite auf der Frequenz. In der Betriebsart *SSB* (experimentell) hört Whisper die Sprachkanäle ab; ein Klick auf einen SSB-Spot zeigt den gehörten Text und den Ausschnitt zum Nachhören. Einrichtung, Reglement und Schutz des SDR vor dem eigenen Sender: [contest.md](contest.md).

## Sprache

Einzelaufnahme mit anschliessender Whisper-Transkription.

1. Frequenz eingeben, z. B. `145.5`, `433.92M` oder `118000000`, oder ein Lesezeichen anklicken.
2. Modulation (FM/AM/USB/LSB), Dauer (1–600 s) und Verstärkung wählen.
3. Optional unter *Whisper-Optionen*: Sprache, Beam size und ein Vokabular-Hinweis (z. B. „HB9“ und lokale Ortsnamen).
4. *Aufnahme starten*: Der Fortschrittsbalken zeigt Warten, Aufnahme und Transkription.

Das Ergebnis zeigt den Text, die Segmente mit Zeitstempeln und einen Audio-Player mit Wellenform. Über *Als ZIP exportieren* bekommst du WAV, Transkript und Metadaten.

## VOX-Aufnahme

Für die Dauerüberwachung eines Sprachkanals. Aufgezeichnet wird nur, solange ein Signal über der Rauschschwelle liegt. Jeder Durchgang wird eine eigene Datei und wird optional transkribiert.

- **Squelch:** Abstand zum gemessenen Rauschpegel in dB. Niedriger ist empfindlicher, löst aber häufiger fehl aus.
- **Nachlaufzeit:** So lange bleibt die Aufnahme nach dem Signalende offen, damit kurze Pausen einen Durchgang nicht zerteilen.
- Durchgänge über 60 s werden in mehrere Dateien aufgeteilt.
- **Flugfunk** (AM, 118–137 MHz): Mit `ASR_ATC_ENABLED=true` transkribiert das ATC-Profil (Vorverarbeitung, Englisch, Vokabular, Halluzinationsfilter; [README](../README.md#atc-modelle--benchmark)). In der API wählt `asr_profile` (`auto`, `atc`, `default`) das Profil pro Session. Mit `VOX_AM_GAIN=carrier` klingen die Aufnahmen ruhiger, weil das Rauschen zwischen den Worten nicht mehr hochgezogen wird.

Die Liste der Durchgänge aktualisiert sich live. Ein Klick auf einen Eintrag spielt ihn ab.

## APRS und POCSAG

- **Dauerbetrieb (Streaming):** läuft bis zu 24 h und speichert jedes Paket sofort.
- **Einzelaufnahme:** zeichnet auf und dekodiert anschliessend (APRS bis 300 s, POCSAG bis 120 s).

Bei APRS zeigt die Karte die letzte Position jeder Station mit ihrem APRS-Symbol (Auto, Haus, Relais, iGate …). Objekte wie Relais-Einträge oder Treffpunkte erscheinen unter ihrem eigenen Namen; ein gelöschtes Objekt verschwindet von der Karte. Die Tabelle zeigt Symbol, Typ, Position, Maidenhead-Locator und eine lesbare Zeile statt der kodierten Nutzdaten, z. B. „Car · En route · 47.0233 N 8.2983 E · 15 km/h 139° · 457 m“. Die Rohdaten klappst du unter *Rohdaten* auf.

RadioMoni liest alle gängigen APRS-Formate: Positionen mit und ohne Zeitstempel (unkomprimiert und komprimiert), **Mic-E** (die Breite steckt im Zielrufzeichen, z. B. `TWPQT0`), Objekte und Items, Nachrichten mit Bestätigung, Bulletins, Status, Wetter, Telemetrie und Third-Party-Pakete (ein iGate sendet ein Internet-Paket über Funk weiter; gezeigt wird das innere Paket mit „via iGate“). Zeichen wie `<0x1c>` in den Rohdaten sind Bytes, die direwolf so ausschreibt; sie gehören zur Mic-E-Kodierung. Ältere gespeicherte Pakete liest `docker exec radio-transcription-api python -m radiomoni.aprs_reparse` mit dem aktuellen Parser neu aus (schreibgeschützte ältere Indizes: siehe [elk.md](elk.md)).

Die Symbolbilder stammen aus dem [aprs.fi-Satz](https://github.com/hessu/aprs-symbols) von OH7LZB. Der Satz hat gemischte Lizenzen (teils unbekannte Urheber, teils Markenlogos); das Web-Image lädt ihn deshalb beim Build in fester Version und das Repo enthält ihn nicht.

Bei POCSAG sind viele Meldungen reine Töne ohne Text (*Nur Ton*). Der Knopf *„Nur Ton“ ausblenden* filtert sie aus; die Einstellung merkt sich der Browser. In Kibana (*RadioMoni · POCSAG*) blendet das Steuerelement *Inhalt* oben sie aus: *Text* wählen (oder *Nur Ton* mit *Exclude*). Das Laufzeitfeld `inhalt` (*Text* / *Nur Ton*) erfasst auch ältere Meldungen, die als `unknown` ohne Text gespeichert sind; *Meldungsart* filtert nach `message_type`.

Über die Suche filterst du nach Rufzeichen (APRS) bzw. RIC-Adresse (POCSAG). Exportieren kannst du als CSV, bei APRS zusätzlich als GeoJSON und KML für Google Earth.

## ADS-B · AIS · ISM

Diese Decoder steuern das SDR direkt: ADS-B einen **RTL-SDR oder HackRF**, AIS und ISM einen **RTL-SDR**. Steckt neben dem HackRF ein RTL-SDR, nehmen AIS und ISM den RTL-SDR.

| Reiter | Werkzeug | Anzeige |
|---|---|---|
| ADS-B | readsb (1090 MHz) | Flugzeuge mit Kennung, Höhe und Geschwindigkeit, live auf der Karte |
| AIS | rtl_ais (161.975/162.025 MHz) | Schiffe mit Name und Position |
| ISM | rtl_433 (433.92/868 MHz) | Wetterstationen, Thermometer, Zähler (letzter Wert pro Sensor) |

Die Verstärkung leer lassen heisst automatische Regelung. Die PPM-Korrektur ist beschrieben in [hardware.md](hardware.md#frequenzkorrektur-ppm).

### AirSquitter / Radarcape im Netz

Ein ADS-B-Empfänger von Jetvision ([Air!Squitter, Radarcape](https://wiki.jetvision.de/wiki/Radarcape:User_Services_and_Interfaces)) im Netz lässt sich als zweite Quelle einbinden, ohne SDR: `AIRSQUITTER_URL=http://<Adresse des Geräts>` in `.env`, dann radio-api neu starten. RadioMoni liest im Hintergrund die dekodierte Flugzeugliste des Geräts (`aircraftlist.json`), alle 5 s.

- Der Reiter ADS-B zeigt eine Statuszeile mit der Zahl der Flugzeuge nach Ortung und einen Filter *Alle / AirSquitter / eigener Empfänger*. Die Flugzeuge erscheinen auch ohne eigene ADS-B-Session.
- Spalten: Kennzeichen, Typ und Route (sofern das Gerät sie kennt), **Ortung** (ADS-B, MLAT, FLARM, TIS-B), Empfänger und Distanz. Auf der Karte ist die Farbe die Ortung. Notfall-Squawks (7500, 7600, 7700) sind rot.
- Gespeichert wird pro Flugzeug höchstens alle `AIRSQUITTER_STORE_SECONDS` (Vorgabe 60 s) eine Position, nach `radio-adsb-*`, mit `receiver` und `position_source`. Bei rund 45 Flugzeugen sind das etwa 65 000 Dokumente pro Tag. Positionen, die das Gerät seit über 60 s nicht erneuert hat, werden angezeigt, aber nicht gespeichert.
- Alarmregeln gelten auch für diese Flugzeuge, z. B. Feld *Squawk* gleich `7700` oder ein Kennzeichen unter *ICAO / Kennzeichen*.
- In Kibana zeigt das ADS-B-Dashboard die Aufteilung nach Ortung und Empfänger, Typen, Betreiber und Distanzen. Das Laufzeitfeld `empfaenger` zählt ältere Dokumente ohne `receiver` als `radiomoni`.
- Die Karten der Kibana-Dashboards ADS-B, AIS und APRS zeigen die **Tracks**: Die Positionen eines Flugzeugs, Schiffs oder einer Station sind zu einer Linie verbunden ([configuration.md](configuration.md#tracks-auf-den-kibana-karten)). Eine Suche wie `icao : "4b1a2c"` oder `source_callsign : "HB9XYZ-9"` zeigt einen einzelnen Track.

### Flugzeuge taggen

Einzelne Flugzeuge lassen sich mit Tags markieren, z. B. `REGA`, `Swiss Air Force` oder `German Air Force`, um sie danach zu filtern und auf den Karten hervorzuheben.

- **Taggen:** im Reiter ADS-B mit dem Stift in der Spalte *Tags* oder mit *Flugzeug taggen* (ICAO-Adresse von Hand, auch für Flugzeuge, die gerade nicht in der Luft sind). Bis zu 5 Tags pro Flugzeug, dazu Kennzeichen und Notiz. In Kibana ist die **ICAO-Adresse ein Link**; er öffnet diesen Dialog in RadioMoni (Kibana selbst kann keine Daten schreiben).
- **Regeln (ICAO-Bereich):** Im Abschnitt *Regeln (ICAO-Bereich)* bekommt ein ganzer Adressbereich Tags, z. B. `4B7F` (= `4B7F00-4B7FFF`, der Block der Schweizer Luftwaffe) mit `Swiss Air Force`.
  - Die Regel gilt für jedes Flugzeug des Bereichs, auch für eines, das noch nie empfangen wurde. Sie gilt rückwirkend wie ein einzelnes Tag.
  - Eigene Tags eines Flugzeugs gehen vor. Liegen mehrere Regeln über einem Flugzeug, zählen alle, die Tags des engsten Bereichs zuerst.
  - API: `PUT /decoders/adsb/tag-rules` mit `{"range": "4B7F", "tags": ["Swiss Air Force"]}`, `DELETE /decoders/adsb/tag-rules/4B7F00-4B7FFF`.
- **Farbe:** Jedes Tag bekommt beim ersten Gebrauch eine feste Farbe (rot, orange, gelb, grün, türkis, violett, pink, braun, oliv), änderbar in der Liste *Getaggte Flugzeuge* unten auf der Seite. Ein Flugzeug hat die Farbe seines **ersten** Tags: auf der Karte von RadioMoni und in Kibana, dort für Punkte und Tracks.
- **Filtern:** in RadioMoni mit den Chips *Alle / nur getaggte / <Tag>*, über die API mit `?tag=REGA` (`/decoders/adsb/latest`, `/decoders/adsb/search`). In Kibana mit dem Steuerelement *Tag* oben im ADS-B-Dashboard (Liste aller Tags im Zeitraum mit Anzahl Meldungen, mehrere wählbar, mit *Exclude* ausschliessen; neue Tags erscheinen von selbst), mit einem Klick im Diagramm *Tags* oder mit einer Suche wie `tags : "REGA"`; die Tabelle *Getaggte Flugzeuge* listet alle getaggten Flugzeuge des Zeitraums.
- **Anhalten:** Mit *Anhalten* bleiben Liste und Karte stehen, damit du in Ruhe schauen und taggen kannst. Die Aufzeichnung läuft im Hintergrund weiter (Kibana, Alarme); die Seite zeigt, wie viele Aktualisierungen sie zurückhält. *Fortsetzen* zeigt wieder den aktuellen Stand.
- **Gespeichert** werden die Tags in Redis. Jede neue ADS-B-Meldung bekommt die Felder `tags`, `tag` (erstes Tag) und `tag_color`. Beim Speichern oder Entfernen schreibt RadioMoni die Felder auch in die schon gespeicherten Meldungen und Tracks dieses Flugzeugs; ein Tag gilt also rückwirkend.
- Nach dem Update auf diese Version einmal `./scripts/setup-elk-users.sh` (Felder in den bestehenden Indizes) und `./scripts/import-kibana-dashboards.sh` ausführen.

## Repeater-Scan

Hört die importierten FM-Relais nacheinander ab und misst Träger, Anzahl Durchgänge, Aktivität in % und Signalstärke.

1. **Kanton** wählen (voreingestellt LU, oder *Alle Kantone*). Darunter erscheinen die aktiven FM-Relais des Kantons; mit den Häkchen wählst du einzelne ab.
2. **Dauer des Scans:** *Ein Durchgang*, 30 Minuten bis 24 Stunden, oder *Bis Stopp*. Bei einer Dauer werden die Relais in Runden immer wieder abgehört; ein Relais wird nur noch begonnen, wenn seine Messung vor Ablauf der Dauer endet.
3. **Sekunden pro Repeater** einstellen (5–600). Die Zeile über der Liste zeigt, wie lange eine Runde dauert.
4. **Scan starten.** *Stopp* beendet den Scan sofort, auch mitten in einer Messung.

Die Ergebnistabelle fasst alle Runden pro Relais zusammen (Messungen, davon mit Träger, Durchgänge, Ø Aktivität). Jede einzelne Messung landet in `radio-repeater-activity-*` (Kibana: *RadioMoni · Repeater-Scan*). Die Tabelle *Aktivste Repeater* zeigt die Relais, bei denen in den letzten 7 Tagen ein Träger gemessen wurde. Die Repeater-Liste importierst du mit `./scripts/run_import.sh`.

## Multi-Channel (nur USRP N200)

Erscheint erst, wenn in den Einstellungen *USRP N200* gewählt ist. Gib Mittenfrequenz, Bandbreite und 2 bis 8 Kanäle (APRS/POCSAG) an. Kanäle ausserhalb der Bandbreite werden rot markiert.

## Aufnahmen

Alle WAV-Dateien mit Grösse und Datum. Ein Klick öffnet den Player und, falls vorhanden, das Transkript. Hier kannst du auch herunterladen und löschen. Oben stehen Speicherbedarf, freier Platz und die Aufbewahrungsdauer.

## Lesezeichen

Eigene Frequenzen mit Betriebsart, Modulation, Tags und Notiz. Ein Klick auf den Namen öffnet die passende Seite mit vorausgefüllter Frequenz. Import und Export erfolgen als JSON. Solange keine eigenen Lesezeichen existieren, werden Standard-Frequenzen angeboten.

## Alarme

Eine Regel besteht aus Quelle (z. B. POCSAG), Feld (z. B. Text), Vergleich (enthält, ist gleich oder regulärer Ausdruck) und Muster. Dazu kommen die Kanäle und eine Pause, damit dieselbe Regel nicht im Sekundentakt meldet. Ausgelöste Alarme erscheinen als Hinweis in der Oberfläche, in der Liste und im Dashboard. Mit *Test senden* prüfst du die konfigurierten Kanäle.

Beispiele:
- Ein bestimmtes Rufzeichen auf APRS: Quelle APRS, Feld Rufzeichen, *enthält* `HB9XYZ`
- Stichwort im Funkverkehr: Quelle Sprache, Feld Text, *regulärer Ausdruck* `\b(mayday|notfall)\b`

## Zeitpläne

Startet Aktionen per Cron-Ausdruck (`Minute Stunde Tag Monat Wochentag`, Zeitzone `TZ`). Die Parameter sind dieselben wie in der API, beim Wechsel der Aktion wird eine Vorlage eingefügt. Ist das SDR zum Startzeitpunkt belegt, wartet der Zeitplan bis zu 60 s und wird sonst übersprungen. Den Grund zeigt die Spalte *Letzter Lauf*. Mit ▶ führst du einen Zeitplan sofort aus.

## API

Listet alle Endpunkte mit Parametern und Body-Feldern auf, inklusive kopierbarem `curl`-Befehl. Die Liste wird aus `/api/openapi.json` erzeugt.

## Sprache und Darstellung

Die Oberfläche gibt es auf Deutsch und Englisch. Sie richtet sich nach der Sprache des Browsers; umschalten kannst du mit dem Knopf **EN/DE** unten in der Seitenleiste oder unter *Einstellungen → Sprache / Language*. Die Wahl bleibt im Browser gespeichert.

In den Einstellungen wählst du ausserdem zwischen System, Dunkel und Hell. Die Seitenleiste lässt sich einklappen. Auf dem Handy öffnet das ☰-Symbol die Navigation.

---

<a id="english-version"></a>

## English Version

The web interface is available in German and English. It follows the browser language; switch it with the **EN/DE** button at the bottom of the sidebar or under *Settings → Sprache / Language*. The choice is stored in the browser.

Open `http://<host>:8080`. On the first visit the settings dialog appears. Enter the **API key** there (`API_KEYS` in `.env`) and choose the **SDR device**. *Detect automatically* is usually enough; for a USRP N200 enter its IP address. The settings are only stored in this browser.

At the bottom left of the sidebar you see the SDR status:
- green: device free
- yellow, pulsing: busy, with the name of the job
- red: API not reachable or key missing

Next to it is the state of the live connection (● live).

With several SDRs the sidebar shows every device with its state, and every start page gets a *SDR* selection. Jobs on different devices run at the same time. On the *Contest skimmer* page running skimmers appear as tabs; *Start another skimmer* opens the form for the next device (see [hardware.md](hardware.md#several-sdrs-at-the-same-time)).

### Dashboard

Figures per mode, activity per hour, SDR status, the latest alerts and APRS packets, and a live feed of all events. Set the time range at the top right (6 h to 7 days).

### Spectrum

Waterfall of a frequency range with live listening. The waterfall only uses the SDR while nobody else needs it: when you start a job (recording, VOX, APRS, schedule …) it is stopped automatically. The sidebar then shows "Waterfall — free for jobs".

1. Choose the centre frequency, bandwidth (HackRF 2–10 MHz, RTL-SDR up to 2.4 MHz, Airspy HF+ 768 kHz), gain and FFT size or tap a band, then *Start waterfall*.
2. The spectrum (averaged, peaks in grey) is on top, the waterfall below. *Auto level* keeps adjusting the colour range.
3. **Controls:** click tunes the listening channel, drag moves the centre frequency, the mouse wheel zooms. Keyboard: arrow keys tune (Shift = 10×), `+`/`-` zoom. Bookmarks appear as purple markers; on shortwave the CW spots of the Reverse Beacon Network appear as orange markers with callsign (see [configuration.md](configuration.md#reverse-beacon-network-cw-spots-1)). A click on a marker tunes exactly to its frequency.
4. **Listening:** *Listen* plays the audio in the browser (FM, AM, USB, LSB or CW with a 250/500/1000 Hz filter, optional squelch). The delay is about half a second.
5. *Record*, *Start VOX* and *Decode CW* open the respective page with the channel frequency.

When nobody is connected anymore, the waterfall stops after one minute and frees the SDR. While a VOX or CW session runs you can watch its spectrum (*Watch a running session*) without disturbing it.

### CW

Decode Morse live, meant for shortwave (suitable SDR and antenna see [hardware.md](hardware.md#shortwave-cw-ssb)).

1. Tap a band (CW segments of the IARU Region 1 band plan) or enter a frequency, plus gain, expected speed (the decoder adapts), decoder filter (100–500 Hz) and the pitch for listening. *Save transmissions as WAV* stores every transmission as a recording.
2. *Start CW decoder.* The text appears live, above it the speed (WPM), signal-to-noise ratio and the automatic frequency control (AFC, ±300 Hz). *Listen* plays the tone in the browser.
3. A transmission ends after 3 s of silence. It goes into the list with text, callsigns, speed and frequency, into `radio-cw-*` (Kibana: *RadioMoni · CW*) and to the alert rules (source *CW*).
4. **RBN spots:** the window on the right shows the CW stations the [Reverse Beacon Network](https://www.reversebeacon.net/) heard on the band in the last 15 minutes (callsign, SNR, speed, number of skimmers). **A click on a spot tunes the receiver to its frequency right away** – if no CW session runs yet, it starts one. If another job holds the SDR, the page asks whether to stop it. Spots on the current frequency are highlighted in green. Setup: [configuration.md](configuration.md#reverse-beacon-network-cw-spots-1).
5. A click in the small waterfall also retunes; the NCDXF beacons are marked as test signals.

Decoding is reliable from about 10 dB signal-to-noise ratio in the decoder filter and up to about 30 WPM. Weaker signals give single wrong characters; pure noise occasionally shows `E` and `T`.

### Contest skimmer

Decode every CW signal of a band segment at once. The callsigns are classified against the contest rules and your log and reported as spots: in the list, in the waterfall, as an alert and through a DX cluster to the N1MM+ bandmap. Select the contest, pick the band, *Start skimmer*. Red spots are new multipliers or rare stations, grey ones dupes. A click opens the CW page on the frequency. In *SSB* mode (experimental) Whisper listens to the voice channels; a click on an SSB spot shows the heard text and the clip to listen back. Setup, contest rules and protecting the SDR from your own transmitter: [contest.md](contest.md#english-version).

### Voice

Single recording followed by Whisper transcription.

1. Enter a frequency, e.g. `145.5`, `433.92M` or `118000000`, or click a bookmark.
2. Choose the modulation (FM/AM/USB/LSB), duration (1–600 s) and gain.
3. Optionally under *Show Whisper options*: language, beam size and a vocabulary hint (e.g. "HB9" and local place names).
4. *Start recording*: the progress bar shows waiting, recording and transcription.

The result shows the text, the segments with timestamps and an audio player with a waveform. *Export as ZIP* gives you the WAV, the transcript and the metadata.

### VOX recording

For continuously monitoring a voice channel. Recording only happens while a signal is above the noise threshold. Each transmission becomes its own file and is optionally transcribed.

- **Squelch:** distance to the measured noise level in dB. Lower is more sensitive, but triggers falsely more often.
- **Hang time:** the recording stays open this long after the signal ends, so that short pauses do not split a transmission.
- Transmissions longer than 60 s are split into several files.
- **Airband** (AM, 118–137 MHz): with `ASR_ATC_ENABLED=true` the ATC profile transcribes (preprocessing, English, vocabulary, hallucination guard; [README](../README.md#atc-models--benchmark)). In the API, `asr_profile` (`auto`, `atc`, `default`) selects the profile per session. With `VOX_AM_GAIN=carrier` the recordings sound calmer because the noise between words is no longer raised.

The list of transmissions updates live. Clicking an entry plays it.

### APRS and POCSAG

- **Continuous operation (streaming):** runs for up to 24 h and stores every packet immediately.
- **Single capture:** records first and decodes afterwards (APRS up to 300 s, POCSAG up to 120 s).

For APRS the map shows the last position of every station with its APRS symbol (car, house, repeater, iGate …). Objects such as repeater entries or meeting points appear under their own name; a deleted object disappears from the map. The table shows symbol, type, position, Maidenhead locator and a readable line instead of the encoded payload, e.g. "Car · En route · 47.0233 N 8.2983 E · 15 km/h 139° · 457 m". Open *Raw data* to see the packet as received.

RadioMoni reads all common APRS formats: positions with and without timestamp (uncompressed and compressed), **Mic-E** (the latitude is in the destination field, e.g. `TWPQT0`), objects and items, messages with acks, bulletins, status, weather, telemetry and third-party packets (an iGate forwards an internet packet on RF; the inner packet is shown with "via iGate"). Characters like `<0x1c>` in the raw data are bytes that direwolf writes this way; they are part of the Mic-E encoding. `docker exec radio-transcription-api python -m radiomoni.aprs_reparse` reads older stored packets again with the current parser (read-only older indices: see [elk.md](elk.md)).

The symbol images come from the [aprs.fi set](https://github.com/hessu/aprs-symbols) by OH7LZB. The set has mixed licences (partly unknown authors, partly brand logos), so the web image downloads a pinned version during the build and the repository does not contain it.

For POCSAG many messages are tones without text (*Tone only*). The button *Hide "tone only"* filters them out; the browser remembers the setting. In Kibana (*RadioMoni · POCSAG*) the control *Inhalt* at the top hides them: choose *Text* (or *Nur Ton* with *Exclude*). The runtime field `inhalt` (*Text* / *Nur Ton*) also covers older messages stored as `unknown` without text; *Meldungsart* filters by `message_type`.

Use the search to filter by callsign (APRS) or RIC address (POCSAG). You can export as CSV, for APRS also as GeoJSON and as KML for Google Earth.

### ADS-B · AIS · ISM

These decoders control the SDR directly: ADS-B an **RTL-SDR or HackRF**, AIS and ISM an **RTL-SDR**. If an RTL-SDR is plugged in next to the HackRF, AIS and ISM use the RTL-SDR.

| Tab | Tool | Display |
|---|---|---|
| ADS-B | readsb (1090 MHz) | aircraft with identifier, altitude and speed, live on the map |
| AIS | rtl_ais (161.975/162.025 MHz) | ships with name and position |
| ISM | rtl_433 (433.92/868 MHz) | weather stations, thermometers, meters (last value per sensor) |

Leaving the gain empty means automatic gain control. The PPM correction is described in [hardware.md](hardware.md#frequency-correction-ppm).

#### AirSquitter / Radarcape on the network

A Jetvision ADS-B receiver ([Air!Squitter, Radarcape](https://wiki.jetvision.de/wiki/Radarcape:User_Services_and_Interfaces)) on the network can be a second source, without an SDR: set `AIRSQUITTER_URL=http://<device address>` in `.env` and restart radio-api. RadioMoni reads the device's decoded aircraft list (`aircraftlist.json`) every 5 s in the background.
- The ADS-B tab shows a status line and an *All / AirSquitter / own receiver* filter.
- It adds the columns registration, type, route, **position source** (ADS-B, MLAT, FLARM, TIS-B), receiver and distance. The map is coloured by position source.
- One position per aircraft is stored at most every `AIRSQUITTER_STORE_SECONDS` (default 60 s) into `radio-adsb-*`, with `receiver` and `position_source`.
- Alert rules apply, e.g. field *Squawk* equals `7700`.

#### Tagging aircraft

Single aircraft can be tagged, e.g. `REGA`, `Swiss Air Force` or `German Air Force`, to filter them and to highlight them on the maps.
- **Tag:** in the ADS-B tab with the pencil in the *Tags* column or with *Tag aircraft* (ICAO address by hand, also for aircraft not in the air right now). Up to 5 tags per aircraft, plus registration and note. In Kibana the **ICAO address is a link** that opens this dialog in RadioMoni (Kibana itself cannot write data).
- **Rules (ICAO range):** in *Rules (ICAO range)* a whole address range gets tags, e.g. `4B7F` (= `4B7F00-4B7FFF`, the block of the Swiss Air Force) with `Swiss Air Force`. The rule applies to every aircraft of the range, also one never received before, and retroactively. Tags of a single aircraft take precedence; several rules add up, the narrowest range first. API: `PUT /decoders/adsb/tag-rules`, `DELETE /decoders/adsb/tag-rules/<from>-<to>`.
- **Colour:** every tag gets a fixed colour on first use, changeable in the *Tagged aircraft* list at the bottom of the page. An aircraft has the colour of its **first** tag, on the RadioMoni map and in Kibana (points and tracks).
- **Filter:** in RadioMoni with the chips *All / tagged only / <tag>*, in the API with `?tag=REGA`. In Kibana with the *Tag* control at the top of the ADS-B dashboard (all tags of the time range with their message counts, several selectable, *Exclude* to leave them out; new tags appear by themselves), with a click in the *Tags* chart or a query such as `tags : "REGA"`.
- **Pause:** *Pause* freezes the list and the map so you can look and tag at leisure. Recording goes on in the background (Kibana, alerts); the page shows how many updates it holds back. *Resume* shows the current state again.
- Tags are kept in Redis. New ADS-B documents get `tags`, `tag` (first tag) and `tag_color`; saving or removing tags also rewrites the stored documents and tracks of that aircraft.
- After updating, run `./scripts/setup-elk-users.sh` and `./scripts/import-kibana-dashboards.sh` once.

### Repeater scan

Listens to the imported FM repeaters one after another and measures carrier, number of transmissions, activity in % and signal strength.

1. Choose the **canton** (LU by default, or *All cantons*). The active FM repeaters of the canton appear below; untick the ones you want to skip.
2. **Scan duration:** *One round*, 30 minutes to 24 hours, or *Until stopped*. With a duration, the repeaters are scanned again and again in rounds; a repeater is only started if its measurement ends before the duration is over.
3. Set the **seconds per repeater** (5–600). The line above the list shows how long one round takes.
4. *Start scan*. *Stop* ends the scan immediately, even in the middle of a measurement.

The result table summarizes all rounds per repeater (measurements, those with a carrier, transmissions, average activity). Every single measurement is stored in `radio-repeater-activity-*` (Kibana: *RadioMoni · Repeater-Scan*). The table *Most active repeaters* shows the repeaters where a carrier was measured in the last 7 days. Import the repeater list with `./scripts/run_import.sh`.

### Multi-channel (USRP N200 only)

Only appears when *USRP N200* is selected in the settings. Enter the center frequency, the bandwidth and 2 to 8 channels (APRS/POCSAG). Channels outside the bandwidth are marked red.

### Recordings

All WAV files with size and date. A click opens the player and, if available, the transcript. You can also download and delete files here. At the top you see the disk usage, the free space and the retention period.

### Bookmarks

Your own frequencies with mode, modulation, tags and a note. Clicking the name opens the matching page with the frequency filled in. Import and export use JSON. As long as there are no bookmarks of your own, default frequencies are offered.

### Alerts

A rule consists of a source (e.g. POCSAG), a field (e.g. text), a comparison (contains, equals or regular expression) and a pattern. In addition there are the channels and a pause, so that the same rule does not fire every second. Triggered alerts appear as a notification in the interface, in the list and on the dashboard. *Send test* checks the configured channels.

Examples:
- A specific callsign on APRS: source APRS, field callsign, *contains* `HB9XYZ`
- A keyword in radio traffic: source voice, field text, *regular expression* `\b(mayday|notfall)\b`

### Schedules

Starts actions with a cron expression (`minute hour day month weekday`, time zone `TZ`). The parameters are the same as in the API; when you change the action, a template is inserted. If the SDR is busy at the start time, the schedule waits up to 60 s and is skipped otherwise. The column *Last run* shows the reason. ▶ runs a schedule immediately.

### API

Lists all endpoints with parameters and body fields, including a `curl` command you can copy. The list is generated from `/api/openapi.json`.

### Language and appearance

In the settings you also choose between system, dark and light. The sidebar can be collapsed. On a phone the ☰ icon opens the navigation.
