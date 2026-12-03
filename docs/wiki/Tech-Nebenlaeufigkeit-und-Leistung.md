# Nebenläufigkeit und Leistung

Dateien: `cameras.py` (`LatestFrameReader`), `inference_worker.py`, `async_perception.py`,
`frame_pace.py`, `perf.py`, `main.py`. Tests: `test_cameras.py`, `test_inference_worker.py`,
`test_async_perception.py`, `test_frame_pace.py`, `test_perf.py`, `test_perf_loop.py`.

## Drei Threads

| Thread | Rolle |
|---|---|
| Hauptthread | Schleife, Stifttracking, Zeichnen, Anzeige |
| `camera-reader` | liest die Kamera, hält nur das **neueste** Bild bereit |
| `cv-inference` | Netzinferenz für YOLO-Maske und Pose |

OpenCV gibt beim Lesen (`cap.read`) und bei `net.forward` die GIL frei, deshalb arbeiten die
Threads wirklich parallel. Damit sich Hauptthread und Netze nicht gegenseitig ausbremsen, wird
beim asynchronen Betrieb die Zahl der OpenCV-Threads **prozessweit** auf
`INFERENCE_CV_THREADS = 4` begrenzt (`cv2.setNumThreads`, vor dem Start des Workers).

### Kamera lesen (`LatestFrameReader`)

`cap.read()` blockiert bis zum nächsten Bild und enthält die MJPG-Dekodierung (1080p). Der Lesethread
liest in einer Schleife. `read()` liefert das neueste noch nicht abgeholte Bild und wirft ältere weg:
eine langsame Schleife zeigt so immer das aktuelle Kamerabild und keine Warteschlange alter Bilder.
Kommt innerhalb von `timeout = 1 s` kein neues Bild, zählt das als fehlgeschlagenes Lesen. Eine
ausfallende Kamera dreht den Thread nicht heiß (10 ms Pause). `stop()` beendet den Thread, bevor die
Kamera freigegeben wird. Umschaltbar mit `CAMERA_THREAD`.

### Inferenz-Worker (`LatestWorker`)

Ein **einziger** Arbeiter für alle Netze, mit „Briefkästen, die nur das Neueste halten“:

- Pro Art (`kind`: `yolo`, `pose`) gibt es **höchstens einen wartenden Auftrag**. Ein neuer Auftrag
  ersetzt den alten. Das Spiel wartet nie auf die Inferenz.
- `submit` **kopiert das Bild**, damit der Hauptthread es weiter bemalen darf.
- Jeder Auftrag trägt einen **Schlüssel** (Quelle, Bildform, Generation) und eine **Epoche**.
  `activate(kind, key)` mit einem neuen Schlüssel verwirft wartende Aufträge und Ergebnisse
  („Zaun“ um die Quelle, *source fencing*). Ein Ergebnis wird nur ausgeliefert, wenn Schlüssel und
  Epoche noch stimmen. So landet nie ein Ergebnis einer alten Kamera oder eines alten Modus im Spiel.
- Ein **Fehler** in `infer` schaltet diese Art einmalig ab (`failed`, ein Logeintrag). `retry(kind)`
  schaltet sie wieder frei (z. B. wenn der Modus YOLO erneut gewählt wird).
- `close()` wartet **nicht** auf eine laufende Netzberechnung (sie lässt sich nicht sicher
  abbrechen); der Thread ist ein Daemon.

Modelle werden **im Worker** geladen (beim ersten Auftrag), nicht im Hauptthread.

### Adapter (`AsyncSegmenter`, `AsyncPoseInfer`)

Sie passen die Schnittstellen des Spiels an den Worker an: `segment(...)` bzw. `poll(...)` reichen
bei jedem Bild einen Auftrag ein (YOLO nur im Takt, Pose alle `POSE_INTERVAL = 0,1 s`) und geben das
**letzte fertige Ergebnis** zurück, oder `None`, wenn es zu alt ist.

- Ergebnis-Alter: `now − captured_at` (der Zeitpunkt der Bildaufnahme, nicht der Berechnung).
- `last_inference_seconds` wird nur gesetzt, wenn ein **neues** Ergebnis ankam. Diese Zahlen sind
  **Hintergrund-Laufzeiten** und werden nicht zur Bildzeit addiert.
- Das YOLO-Intervall folgt der Bildrate: Bei sehr langer Bilddauer wird häufiger gerechnet, höchstens
  die Hälfte der Altersgrenze darf zwischen zwei Inferenzen vergehen.

## Altersgrenzen und Bildrate (`FramePace`, #88)

Altersgrenzen für Ergebnisse (`POSE_MAX_AGE = 0,2 s`, `ASYNC_MAX_MASK_AGE = 0,3 s`) sind für etwa
30 Bilder/s gedacht. Läuft das Spiel mit 3 Bildern/s, ist das Ergebnis des Vorbildes schon 0,3 s alt,
und eine feste Grenze verwirft jedes Ergebnis: der Anzug flackert. `FramePace` merkt sich den **Median**
der letzten 8 Bildabstände (ein einzelner Aussetzer verschiebt ihn nicht, eine dauerhaft niedrige Rate
schon). Die Grenze ist dann `AGE_BUDGET_FRAMES = 3` Bilder lang, **nie unter der Grundgrenze und nie über
`AGE_BUDGET_CAP = 1 s`**. Wirklich alte Ergebnisse werden also weiter verworfen.

## Zeitmessung (`perf.py`)

- `FrameStats` misst pro Bild die Zeit der **Stufen** (`read`, `track`, `segment`, `composite`, `pose`,
  `face`, `suit`, `saber`, `screen`, `show` …). Alle 10 s entsteht eine **Zusammenfassung**: Bilder/s,
  Median und P95 des Bildes und jeder Stufe, Zähler (z. B. fehlgeschlagene Lesevorgänge) und
  Höchstwerte (z. B. Alter der Maske in ms).
- Eine Stufe zählt **nur in den Bildern, in denen sie lief** (`n=…` zeigt die Anzahl). Eine teure Stufe,
  die nur jedes dritte Bild läuft, geht so nicht in den billigen Bildern unter.
- Ausgabe: **eine Logzeile pro Fenster** (nie pro Bild), optional eine **CSV** (Spalten `time, frames,
  fps, stage, count, median_ms, p95_ms, max_ms`) und das Overlay mit Taste `p` (die Anzugstufen stehen
  vorn, höchstens zwölf Zeilen).
- `StageAccumulator` summiert mehrere Durchgänge einer Unterstufe je Bild (`suit_masks` läuft mehrmals).
  Die Anzug-Unterstufen sind **in `suit` enthalten**.
- Gemessen wird Rechenzeit **und Warten in der Schleife**. Die echte Zeit von der Kamera bis zum
  Bildschirm enthält zusätzlich Belichtung, USB und Anzeige und ist so nicht messbar.

Beispiel einer Zeile (Auszug):

```
Perf 12.6 fps (127 frames), frame 68.4/124.6 ms median/P95 | composite 9.2/15.6, face 22.3/64.4 (n=68),
pose 3.3/6.1, pose_infer 31.5/61.6 (n=67), suit 23.8/40.1, suit_helmet 5.4/21.6, ... max pose_age_ms=444
```

## Leistungsmodell und Messwerte

Die Stufen laufen im Hauptthread **nacheinander**, die Bildzeit ist daher ungefähr ihre **Summe**. Die
Netzinferenz (`pose_infer`, `yolo_infer`) läuft parallel im Worker und steht nur zur Information da.

**Kosten wachsen mit der Fläche des Spielers.** Offline nachgestellt (Szene `down`): Der Anzug braucht bei
Skala 1,0 etwa 19 ms und bei Skala 1,6 etwa 33 ms, das Compositing 3 bzw. 12 ms. Größte Posten im Anzug:
`alpha_over` (rund 13 von 33 ms), `clip_masks`, Helm und Stoff.

**Messungen am Demo-Laptop (Windows, 03.12.2026, Kamera 1080p MJPG, Greenscreen mit Anzug):**

| Zustand | Bildrate | Bild (Median) | Bemerkung |
|---|---:|---:|---|
| Menü, kein Hintergrund (1080×720) | 30 | 32 ms | Kamera ist die Grenze |
| Greenscreen mit Anzug, Canvas 1080×720 | 8 bis 11 | 85 bis 92 ms | `suit` 36 bis 42 ms |
| Greenscreen mit Anzug, Canvas 810×540 | 12,6 | 68 ms | nur 13 s Stichprobe; `suit` 24 ms |

Entscheidungen dazu (Begründung in `Architektur.md`):

- **Helm in uint8 (#97):** Der Helm rechnete alle Mischungen in float32 über das ganze Helmrechteck; die
  Zeit wuchs mit der Gesichtsgröße (12,5 / 46 / 238 ms bei 100 / 180 / 300 px Gesichtsbreite). Jetzt 1,8 /
  6,3 / 11,9 ms. Live sank der Helm von 49 auf 6 bis 9 ms im Median (P95 stellenweise noch 36 bis 63 ms).
- **Canvas auf 540 Zeilen begrenzt (#97):** `MAX_CANVAS_HEIGHT = 540` (vorher 720). Das Ziel von
  24 Bildern/s mit Anzug ist damit **nicht erreicht**.
- **Offen:** Die Gesichtserkennung läuft in über der Hälfte der Bilder mit rund 22 ms (#115); weitere
  Posten sind `suit_fabric`, `suit_masks` und `composite`.

Vorgehen bei Leistungsarbeit: erst messen (Taste `p`, `tools/benchmark_*.py`), Bild vorher/nachher
vergleichen, Zeitbudget-Test (`-m perf`), dann in `Architektur.md` festhalten.
