# Projektregeln

Das Programm liegt in `fruit-ninja-cv/` (Basis: Noahs Projekt). Vorgaben aus `aufgabenstellung.md`, die bei jeder Änderung gelten:

- **Testgetrieben:** Für jede Änderung zuerst Testcases in `fruit-ninja-cv/tests/` ergänzen oder anpassen, dann implementieren. Logik headless testbar halten (keine Kamera/GUI in Tests).
- **Alle Tests ausführen:** Nach jeder Änderung `python -m pytest` in `fruit-ninja-cv/`. Eine Aufgabe ist erst fertig, wenn alle Tests grün sind.
- **Architekturentscheidungen** in `Architektur.md` festhalten.
- **Logging** über `logging_config.py` (`logs/fruit-ninja.log`), wichtige Abläufe loggen, nicht pro Frame.
- **Iterationen:** Arbeit läuft über Issues (ohne Milestones), ein Branch pro Issue, Pull Request gegen `main`. `main` ist geschützt: Direkte Pushes werden abgelehnt, gemergt wird per Pull Request mit grüner CI; eine Freigabe durch Dritte ist nicht nötig.
- Maßgeblich ist `aufgabenstellung.md` (kleingeschrieben); keine zweite Datei mit gleichem Namen in anderer Schreibweise anlegen (Windows).
- Kamera an diesem Windows-Laptop: ELP-USB-Kamera an Index 2; mit MSMF-Backend in 1080p MJPG 30 fps, 720p liefert nur 9 fps.

# Schnell arbeiten

Diese Übersicht ersetzt das Erkunden des Repos. Erst hier nachsehen, dann gezielt die genannte Datei öffnen.

## Befehle

Alle Befehle laufen in `fruit-ninja-cv/`.

- Tests einer Datei, während der Arbeit: `python -m pytest tests/test_game.py`
- Ein einzelner Test: `python -m pytest tests/test_game.py -k combo`
- Alle Tests, vor dem Abschluss: `python -m pytest` (416 Tests, rund 5 s)
- Zeitbudget-Tests (Markierung `perf`) laufen nur auf Abruf: `python -m pytest -m perf`
- Hat `python` kein OpenCV (`ModuleNotFoundError: cv2`), die lokale Umgebung nehmen: `.venv\Scripts\python -m pytest` (macOS/Linux: `.venv/bin/python`). Fehlt sie: `python -m venv .venv`, dann `pip install -r requirements-dev.txt`.
- GitHub: `gh issue view <nr>`, `gh pr create`. Das Spiel selbst (`python main.py`) braucht Kamera und Fenster und wird von Agenten nicht gestartet.

## Was nicht gelesen werden muss

- `Architektur.md` hat rund 570 Zeilen und ist überwiegend Verlauf. Nicht ganz lesen. Per Suche den Abschnitt zum Thema öffnen; neue Entscheidungen als weiteren Punkt unter „Architekturentscheidungen (ADR-Kurzform)“ anhängen.
- `docs/`, `suit_assets/*.png`, `tests/data/*.jpg`, `tools/doomscroll/` sind für die meisten Aufgaben ohne Belang.
- `models/`, `assets/`, `faces/`, `logs/`, `settings.json`, `highscores.json` entstehen zur Laufzeit und stehen nicht in Git.

## Module und zugehörige Tests

| Modul | Aufgabe | Tests |
|---|---|---|
| `main.py` (rund 1150 Zeilen) | Einstieg, Layout- und Zeichenfunktionen, Klasse `GameLoop` (eine Methode je Bildschirm) | `test_main_loop.py`, `test_menu.py`, `test_screen.py`, `test_perf_loop.py` |
| `config.py` | alle Konstanten | keine eigenen |
| `game.py`, `fruit.py`, `blade.py` | Spiellogik, Wurfphysik, Klinge | `test_game.py`, `test_fruit.py`, `test_blade.py` |
| `motion.py` | Stiftbahn aus Position und Zeitstempel, Richtung und Tempo (Spielfeldbreiten/s), Schnittentscheidung | `test_motion.py` |
| `challenge.py` | Challenge-Modus: Richtungsfrüchte, Timer, Rückmeldung; `tools/analyze_cuts.py` wertet das Log aus | `test_challenge.py`, `test_cut_log.py` |
| `difficulty.py`, `colors.py`, `dwell.py`, `keyboard.py`, `highscore.py`, `heart.py` | Presets, Stiftfarben, Dwell-Auswahl, Bildschirmtastatur, Bestenliste, Herz-Sprite | gleichnamige `test_*.py` |
| `utils.py` | `point_segment_distance`, `draw_text`, `imread`/`imwrite` (Pfade mit Umlaut) | `test_geometry.py`, `test_image_io.py` |
| `marker_tracker.py` | Stift per HSV finden, Spitze bestimmen | `test_marker_tracker.py` |
| `background.py` | Spielermaske (Greenscreen, Referenzbild), Weltraum-Compositing | `test_background.py` |
| `yolo_seg.py` | Personenmaske per YOLO, lädt erst bei Bedarf | `test_yolo_seg.py` |
| `pose_tracking.py` | BlazePose-Gelenke, optischer Fluss | `test_pose_tracking.py`, `test_pose_models.py` |
| `smoothing.py` | One-Euro-Filter für die Pose-Gelenke (zeitbasiert) | `test_smoothing.py` |
| `pen_filter.py` | Stiftpunkt glätten (One-Euro), Aussetzer bis 0,1 s überbrücken (#146) | `test_pen_filter.py` |
| `frame_pace.py` | typischer Bildabstand (Median); Altersgrenzen für Pose und YOLO-Maske wachsen bei niedriger Bildrate mit | `test_frame_pace.py` |
| `suit.py`, `suit_rig.py` | Raumanzug: Stoff, Sprites, Helm | `test_suit.py`, `test_suit_rig.py` |
| `suit_proportions.py` | Zentrales Teileprofil, tatsächliche Material-/Manschettenbreiten, begrenzte Handgeometrie (#109) | `test_suit_proportions.py` |
| `lightsaber.py` | Lichtschwert am Stift, Griff am Handschuh | `test_lightsaber.py` |
| `outfits.py`, `outfit_assets/` | Outfit-/Waffenpaare, Comic-Kopfbedeckung und Auswahlvorschau | `test_outfits.py` |
| `face_id.py`, `enroll.py` | Spieler per Gesicht erkennen und einlernen, Namen prüfen | `test_face_id.py` |
| `model_download.py` | Download der ONNX-Modelle mit Timeout und Hashprüfung (face, yolo, pose) | `test_model_download.py` |
| `cameras.py` | Kameras suchen, öffnen, wechseln; `settings.json` | `test_cameras.py` |
| `perf.py` | Stufenzeiten pro Frame (Taste `p`) | `test_perf.py` |
| `sound.py` | Töne synthetisieren und abspielen (Windows: `winsound`, macOS: `afplay`) | `test_sound.py` |
| `logging_config.py` | Logging | keine |

## Ablauf eines Frames in `GameLoop.run`

Kamera lesen → zuschneiden, skalieren, spiegeln → Stift suchen (`tracker.track`) → Gesicht (nur bei Bedarf) → Spielermaske je nach Hintergrundmodus → Compositing → Pose → Anzug → Zustand (`STATE_FACE_SCAN`, `STATE_NAME_ENTRY`, `STATE_MENU`, `STATE_DIFFICULTY`, `STATE_PLAY`, `STATE_GAME_OVER`) → Lichtschwert → Anzeige → Tasten.

`GameLoop` (in `main.py`) hält den Zustand zwischen den Frames als Attribute (`self.state`, `self.game`, `self.pen_color` ...); die Daten eines Frames stehen in einem `Frame`-Objekt (`f.frame`, `f.clean`, `f.point`, `f.face_box` ...). Die Schritte heißen `_next_frame`, `_find_pen_and_face`, `_cut_out_player` (mit `_player_mask`, `_dress_player`), `_run_screen`, `_draw_status_text`, `_draw_saber`, `_show`, `_handle_key`. Jeder Zustand ist eine Methode `_<zustand>_screen` (Zuordnung in `GameLoop.SCREENS`), zum Beispiel `_menu_screen` oder `_play_screen`. Layout (`*_target`, `*_button`) und Zeichnen (`draw_*`) stehen als eigene Funktionen darüber. `_run_game_loop(...)` ist nur noch eine dünne Hülle (startet bei `ASYNC_INFERENCE` den Inferenz-Worker und lässt `GameLoop` laufen), die Tests aufrufen.

## Tests schreiben

- Test durch die echte Schleife: `tests/loop_harness.py` mit `run_loop(monkeypatch, tmp_path, FakeCamera([...]), frames, BG_MODE=..., ...)`, `green_frame()` und `with_pen(frame, x)`. Beispiele in `test_main_loop.py`.
- `config.WIDTH`, `HEIGHT` und `SCALE` werden erst in `main()` an den Bildschirm angepasst. In Tests gelten 960×540 und `SCALE = 1.0`; ändern nur mit `monkeypatch.setattr(config, ...)`.
- Zeit und Zufall werden hineingereicht, nicht gemessen: `time_fn`/`clock` bei `DwellTracker`, `FaceScanner`, `BodySegmenter`, `FrameStats`; `rng` bei `Game` und `Fruit`; `dt` bei `Game.update`.
- Netze werden durch Attrappen ersetzt (`FakeNet` in `test_yolo_seg.py`, `sample_pose()` in `test_pose_tracking.py`). Nur `test_face_id.py` lädt echte Modelle, einmal pro Datei.
- Keinen Test anlegen, der dasselbe prüft wie ein vorhandener, und keinen, der nur eine Konstante festschreibt.

## Fallstricke

- Zeichenfunktionen ändern das Bild an Ort und Stelle. `f.clean` ist das unveränderte Kamerabild; Erkennung läuft immer auf `f.clean`, nie auf `f.frame`.
- Größen in Pixeln mit `config.SCALE` multiplizieren (`_s()` in `main.py`).
- YOLO- und Anzug-Zwischenstände gehören zu einer Quelle `(Kameraindex, mode_session)`; eine neue Quelle verwirft sie.
- Ein Fehler in einem optionalen Feature (YOLO, Pose, Gesicht, Ton) schaltet das Feature ab und wird einmal geloggt; das Spiel läuft weiter.
- Offene Review-Punkte: je Arbeitspaket ein Issue, #56 bis #62 (Performance) und #72 bis #74 (Aufräumen); die Fehler #63 bis #71 sind behoben; Übersicht in #54 und #55. Was gegenüber der Aufgabenstellung fehlt, steht in `Architektur.md` unter „Abgleich mit der Aufgabenstellung“.
