# Datenformate und Logs

Alle Dateien liegen im Programmordner `fruit-ninja-cv/` und sind **nicht in Git**
(`.gitignore`). Pfade kommen aus `config.py` (`BASE_DIR`).

## `settings.json`

Von `cameras.py` gelesen und geschrieben (`SETTINGS_FILE`). Ein JSON-Objekt:

```json
{"camera_index": 0, "background_mode": "off"}
```

| Schlüssel | Typ | Bedeutung |
|---|---|---|
| `camera_index` | Zahl | zuletzt gewählte Kamera; sie gewinnt gegen `config.CAMERA_INDEX` |
| `background_mode` | Text | zuletzt gewählter Hintergrundmodus (`greenscreen`, `normal`, `yolo`, `off`) |

Falsche Typen werden ignoriert (dann gilt der Standard). Jede Änderung liest die Datei, setzt den
einen Schlüssel und schreibt sie zurück, die anderen Schlüssel bleiben erhalten; ein Schreibfehler
wird nur geloggt.

## `highscores.json`

Von `highscore.py` gelesen und geschrieben (`HIGHSCORE_FILE`). Ein Objekt, dessen Schlüssel die
**Bestenlisten** sind: der Name der Schwierigkeit (Klassik) oder `Challenge <Schwierigkeit>`.

```json
{"Mittel": [{"name": "Gast", "score": 12}, {"name": "Leon", "score": 11}],
 "Einfach": [{"name": "Gast", "score": 8}]}
```

- Je Liste die besten `TOP_N = 3` Einträge, absteigend nach Punkten; bei Gleichstand bleibt der ältere
  vorn.
- Ältere Dateien mit reinen Zahlen werden gelesen (Name `Gast`).
- **Atomisch geschrieben:** erst in `highscores.json.tmp`, dann `os.replace`; eine abgestürzte
  Schreibung zerstört die Datei nicht.
- **Defekte Datei:** der Inhalt wird als `highscores.json.corrupt` gesichert, dann beginnt eine neue
  Liste. **Nicht lesbare Datei** (Rechte): sie bleibt unverändert, das Ergebnis wird angezeigt, aber
  nicht gespeichert (Hinweis im Game-Over-Bildschirm).
- `add_entry` liefert `(board, rank, saved, reason)`, `add` nur `(entries, rank)`.

## `faces/<Name>/`

Referenzbilder je Spieler: ausgerichtete **112×112-PNG** (`<Zeitstempel>_<Nr>.png`), erzeugt beim
Einlernen (`face_id.enroll`). Beim Start lädt `load_gallery` alle Ordner. Namen werden geprüft; Pfade mit
Umlauten funktionieren über `utils.imread`/`imwrite`. **Biometrische Daten, nie einchecken.**

## `models/`

Heruntergeladene ONNX-Modelle (YuNet, SFace, YOLOv8n-seg, Pose-Landmarken, Personendetektor). Download
mit Timeout (`MODEL_DOWNLOAD_TIMEOUT = 20 s`) und **SHA-256-Prüfung** (`model_download.py`).

## `assets/`

Beim ersten Bedarf erzeugte Dateien: `sounds/*.wav` (synthetisiert, `sound.py`) und `space.png`
(Weltraumhintergrund, `background.py`).

## `logs/fruit-ninja.log`

Von `logging_config.py`: **rotierende** Datei (1 MB, drei Sicherungen), Ebene INFO. Die Konsole zeigt nur
Warnungen und Fehler. Zeilenformat:

```
2026-12-03 12:04:20 [INFO] perf: Perf 11.5 fps (116 frames), frame 84.9/114.9 ms median/P95 | ...
```

`Zeit [Ebene] Modulname: Nachricht`. Geloggt werden **wichtige Abläufe, nicht einzelne Bilder**:
Start und Auflösung, Kameras, Spielerwechsel, Hintergrundmodus, Modellstatus, Spielende mit Punkten,
Kombos, Verpasstes, Power-ups, Challenge-Entscheidungen (`Cut ok`, `Cut wrong_direction`, `Cut
too_slow`) und alle zehn Sekunden die Leistungszeile.

## Leistungs-CSV

Optional (`FrameStats(csv_path=…)`), angehängt je Fenster. Spalten:
`time, frames, fps, stage, count, median_ms, p95_ms, max_ms`; die Zeile `stage = frame` ist die
Gesamtbildzeit. Bei einem Schreibfehler wird die CSV einmal geloggt und abgeschaltet.

## Messberichte unter `docs/`

Die Werkzeuge in `tools/` schreiben `measurements.json` und `test-summary.json` in Unterordner von
`docs/` (z. B. `docs/suit-timings-62/`, `docs/async-inference-56/`). Das sind die Belege für die
Messaussagen in `Architektur.md`.
