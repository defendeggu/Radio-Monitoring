# ASR-Benchmark

Vergleicht Whisper-Modelle und Einstellungen an **eigenen** Flugfunk-Aufnahmen. Gemessen werden Wort- und Zeichenfehlerrate (WER/CER), Fehler bei Zahlen und Rufzeichen, Geschwindigkeit und Speicherbedarf.

## Ordner

```
benchmark/
  data/       Aufnahmen + Referenztexte (nicht im Repository)
    vox_20261210_102334_148434.wav
    vox_20261210_102334_148434.txt     ← was wirklich gesagt wurde
  results/    Ergebnisse (nicht im Repository)
```

Zu jeder Audiodatei (`.wav`, `.mp3`, `.flac`, `.ogg`, `.m4a`) gehört eine `.txt` mit demselben Namen. Dateien ohne Referenztext oder mit leerem Text werden übersprungen.

## Referenzen schreiben

Schreib auf, was gesprochen wurde, so wie du es hörst. Die Schreibweise ist egal, weil Referenz und Erkennung vor dem Vergleich gleich normalisiert werden (Kleinschreibung, keine Satzzeichen, Zahlen als einzelne Ziffern):

| Du schreibst | wird zu |
|---|---|
| `Swiss 123, contact Zurich Approach 118.1` | `swiss 1 2 3 contact zurich approach 1 1 8 decimal 1` |
| `swiss one two three … one one eight decimal one` | gleich |
| `climb FL120, QNH 1013` | `climb flight level 1 2 0 qnh 1 0 1 3` |
| `niner`, `tree`, `fife` | `9`, `3`, `5` |

- Unverständliches weglassen und nicht raten. Eine leere Aufnahme (nur Rauschen) ist als Test für Halluzinationen nützlich: schreib dann `-` in die Datei. Die Erkennung sollte nichts liefern.
- Mindestens 30 Funksprüche, besser 100, gemischt aus Tower, Ground und Piloten, starken und schwachen Signalen.
- Die Erkennung des bisherigen Modells **nicht** als Vorlage nehmen, sonst gewinnt dieses Modell den Vergleich.

## Aufnahmen holen

```bash
# 30 zufällige VOX-Aufnahmen von 118.1 MHz nach benchmark/data/, mit leerer .txt pro Datei
scripts/benchmark_asr.sh sample --count 30 --frequency 118.1
```

Ohne `--frequency` wählt der Befehl aus allen VOX-Aufnahmen in `recordings/`.

## Benchmark starten

```bash
# aktuelles Modell, alle Varianten
scripts/benchmark_asr.sh run

# mehrere Modelle, CPU auf 4 Threads begrenzt (die Live-Transkription läuft weiter)
scripts/benchmark_asr.sh run --threads 4 \
  --models small,medium.en,jacktol/whisper-medium.en-fine-tuned-for-ATC-faster-whisper

# konvertiertes Modell (scripts/convert_model.sh) auf der GPU
scripts/benchmark_asr.sh run --models atc-large-v3,large-v3-turbo --device cuda --compute-type float16
```

Das Skript läuft in einem einmaligen Container des API-Images. Der laufende `radio-api` wird nicht neu gestartet, eine SDR-Session läuft weiter. Modelle, die noch nicht im Volume `whisper-models` liegen, lädt es beim ersten Lauf herunter.

| Variante | Bedeutung |
|---|---|
| `legacy` | wie bisher: Sprache automatisch, keine Vorverarbeitung, kein Filter |
| `atc` | ATC-Profil: Vorverarbeitung, Prompt und Hotwords, Filter |
| `atc-noprompt` | ATC-Profil ohne Prompt und Hotwords |
| `atc-raw` | ATC-Profil ohne Vorverarbeitung |
| `atc-raw-noprompt` | ohne Vorverarbeitung, ohne Prompt |

Weitere Optionen: `--variants legacy,atc`, `--limit 20`, `--vocabulary config/atc_vocabulary.txt`.

## Ergebnis lesen

`benchmark/results/<Zeitpunkt>.md` (Tabelle, nach WER sortiert), `.csv` (dieselben Zahlen) und `_files.csv` (jede Erkennung neben der Referenz, für die Fehlersuche).

| Spalte | Bedeutung |
|---|---|
| WER / CER | Wort- bzw. Zeichenfehlerrate (tiefer ist besser) |
| Zahlen | Anteil der Ziffern (und „decimal“) der Referenz, die falsch sind oder fehlen: Pistenrichtungen, Frequenzen, QNH, Squawk |
| Rufzeichen | dasselbe für ICAO-Alphabet und Airline-Rufnamen (Swiss, Edelweiss …) |
| RTF | Rechenzeit ÷ Audiodauer: unter 1 ist schneller als Echtzeit. Für den Dauerbetrieb sollte er deutlich unter 1 liegen. |
| RAM / VRAM | Speicherspitze des Modells in MB |
| leer | Funksprüche, zu denen kein Text erkannt wurde |
| Stille→Text | Aufnahmen ohne Sprache (Referenz `-`), zu denen das Modell trotzdem Text erfand, z. B. `2/5` |
| verworfen | Segmente, die der Halluzinationsfilter entfernt hat |

Bei wenigen Dateien schwanken die Werte stark. Unterschiede von wenigen Prozentpunkten sind erst ab etwa 100 Funksprüchen aussagekräftig.
