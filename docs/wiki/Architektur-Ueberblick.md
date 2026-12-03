# Architektur-Überblick

Dieses Kapitel erklärt, **wie ein Kamerabild zum Spielbild wird** und welche Teile
zusammenarbeiten. Die Begründungen einzelner Entscheidungen stehen in `Architektur.md`
(Abschnitt „Architekturentscheidungen“).

## Bildverarbeitungs-Pipeline (Prinzip)

1. **Erfassung:** Frame von der Kamera holen, zuschneiden, skalieren, spiegeln.
2. **Segmentierung:** BGR → HSV, `cv2.inRange` mit festen Farbbereichen, Morphologie
   gegen Rauschen.
3. **Tracking:** größte Kontur (`findContours`), Stiftspitze bestimmen, Spur der letzten
   Positionen als Klinge.
4. **Physik:** Früchte als Projektile (Wurf von unten, Schwerkraft, Parabel), unabhängig
   von der Bildrate (Bewegung nach realer Zeit zwischen zwei Frames).
5. **Kollision:** Abstand Fruchtmitte ↔ Klingensegment (Linie–Kreis).
6. **Rendering:** Hintergrund, Anzug, Früchte, Klingenspur, Lichtschwert, HUD.

## Ablauf eines Frames

Die Schleife steckt in `GameLoop.run` (`main.py`). Pro Frame, in dieser Reihenfolge:

1. **Kamera lesen** (`_next_frame`) – zuschneiden auf das Seitenverhältnis des Canvas,
   skalieren, spiegeln. Das unveränderte Bild heißt `f.clean`.
2. **Stift und Gesicht finden** (`_find_pen_and_face`) – `MarkerTracker.track`; das
   Gesicht nur bei Bedarf.
3. **Spielermaske** je nach Hintergrundmodus (`_cut_out_player` → `_player_mask`):
   Greenscreen, Referenzbild oder YOLO.
4. **Compositing** – Spieler vor den Weltraum-Hintergrund (`background.composite_space`).
5. **Pose** (BlazePose-Gelenke) und **Anzug** (`_dress_player`, `suit.dress`).
6. **Zustand** ausführen (`_run_screen`) – der Bildschirm des aktuellen Zustands
   aktualisiert die Logik und zeichnet.
7. **Lichtschwert** am Stift (`_draw_saber`).
8. **Anzeige** (`_show`) und **Tasten** (`_handle_key`).

Erkennung läuft **immer auf `f.clean`**, nie auf dem schon bemalten Bild `f.frame`.

## Threads

| Thread | Aufgabe | Dateien |
|---|---|---|
| Hauptthread | Spielschleife, Zeichnen, Stifttracking | `main.py` |
| Kamera-Lesethread | liest ständig, hält nur das **neueste** Bild bereit | `cameras.py` (`LatestFrameReader`) |
| Inferenz-Worker | YOLO-Maske und Pose-Netz; ein gemeinsamer Arbeiter, neue Aufträge ersetzen wartende | `inference_worker.py`, `async_perception.py` |

Das Spiel wartet nie auf ein Netz: Es nutzt das letzte fertige Ergebnis und blendet es
aus, wenn es zu alt ist (Altersgrenzen, `frame_pace.py` passt sie an niedrige Bildraten an).
Ein Ergebnis gilt nur für seine **Quelle** `(Kameraindex, Modus-Sitzung)`; wechselt die
Kamera oder der Hintergrundmodus, werden alte Ergebnisse verworfen.

## Wichtige Regeln im Code

- **Zeichenfunktionen verändern das Bild an Ort und Stelle.** Wer `f.clean` braucht,
  darf es nicht zeichnen.
- **Pixelgrößen mit `config.SCALE` multiplizieren** (Hilfsfunktion `_s()` in `main.py`).
  Der Canvas ist höchstens 540 Zeilen hoch (`MAX_CANVAS_HEIGHT`), die Spielkonstanten
  gelten für diese Referenzhöhe.
- **Zeit und Zufall werden hineingereicht** (`dt`, `time_fn`/`clock`, `rng`), nicht im
  Code gemessen. Dadurch sind Tests deterministisch.
- **Optionale Features (YOLO, Pose, Gesicht, Ton) schalten sich bei einem Fehler ab**
  und loggen einmal; das Spiel läuft weiter.
- **Logging nicht pro Frame**, sondern bei wichtigen Abläufen.

## Gruppen von Modulen

| Gruppe | Module |
|---|---|
| Einstieg und Schleife | `main.py`, `config.py`, `logging_config.py` |
| Spiellogik | `game.py`, `fruit.py`, `blade.py`, `challenge.py`, `motion.py`, `powerups.py`, `circle_gesture.py`, `difficulty.py`, `highscore.py` |
| Eingabe per Kamera | `cameras.py`, `marker_tracker.py`, `colors.py`, `dwell.py`, `keyboard.py` |
| Spieler erkennen | `face_id.py`, `enroll.py`, `model_download.py` |
| Hintergrund und Freistellung | `background.py`, `yolo_seg.py` |
| Pose und Anzug | `pose_tracking.py`, `smoothing.py`, `suit.py`, `suit_rig.py` |
| Waffe | `lightsaber.py`, `saber_art.py` |
| Nebenläufige Erkennung | `inference_worker.py`, `async_perception.py`, `frame_pace.py` |
| Darstellung | `fruit_sprites.py`, `heart.py`, `utils.py` |
| Ton und Messung | `sound.py`, `perf.py` |

Jede Datei einzeln: [Modul-Referenz](Modul-Referenz). Die Algorithmen im Detail:
[Technische Dokumentation](Technische-Dokumentation).
