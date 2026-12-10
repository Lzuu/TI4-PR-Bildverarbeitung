# Modul-Referenz

Hier steht **für jede Datei, wofür sie zuständig ist**. Wie die Algorithmen im Einzelnen
funktionieren, steht in der [Technischen Dokumentation](Technische-Dokumentation). Alle
Python-Module liegen in `fruit-ninja-cv/`. Die Spalte „Tests“ nennt die Testdatei in `fruit-ninja-cv/tests/`.

Inhalt: [Einstieg](#einstieg-und-schleife) · [Spiellogik](#spiellogik) ·
[Kamera und Stift](#kamera-und-stifteingabe) · [Spieler erkennen](#spieler-erkennen) ·
[Hintergrund](#hintergrund-und-freistellung) · [Pose und Anzug](#pose-und-anzug) ·
[Lichtschwert](#lichtschwert) · [Nebenläufigkeit](#nebenläufige-erkennung) ·
[Darstellung](#darstellung) · [Ton, Messung, Logging](#ton-messung-und-logging) ·
[Sonstige Dateien](#sonstige-dateien)

---

## Einstieg und Schleife

### `main.py`
**Einstieg und Spielschleife** (rund 1250 Zeilen, das größte Modul).
- `main()` richtet Bildschirm, Logging, Kamera, Sounds und Gesichtserkennung ein und
  startet die Schleife.
- Klasse **`GameLoop`** hält den Zustand zwischen den Frames als Attribute
  (`self.state`, `self.game`, `self.pen_color`, `self.bg_mode` …). Die Daten eines Frames
  stehen in einem `Frame`-Objekt (`f.frame`, `f.clean`, `f.point`, `f.face_box` …).
  - Frame-Schritte: `_next_frame`, `_find_pen_and_face`, `_cut_out_player`
    (mit `_player_mask`, `_dress_player`), `_run_screen`, `_draw_status_text`,
    `_draw_saber`, `_show`, `_handle_key`.
  - Je Zustand eine Methode `_<zustand>_screen`; die Zuordnung steht in `GameLoop.SCREENS`
    (`face_scan`, `name_entry`, `menu`, `difficulty`, `play`, `game_over`).
- **Layoutfunktionen** (`*_target`, `*_button`, `color_swatches`, `camera_tiles` …) legen
  fest, wo Kreise und Buttons liegen; **Zeichenfunktionen** (`draw_*`) malen sie.
- `canvas_size`, `detect_screen_size`, `crop_to_aspect`: Canvas-Größe und Zuschnitt.
- `_run_game_loop(...)` ist eine dünne Hülle (startet den Inferenz-Worker und die
  `GameLoop`), die Tests aufrufen.
- Tests: `test_main_loop.py`, `test_menu.py`, `test_screen.py`, `test_perf_loop.py`.

### `config.py`
**Alle Konstanten an einer Stelle** (Kamera, Fenster, Tracking, Hintergrund, Dwell,
Klinge, Physik, Kombos, Challenge, Power-ups, Highscore, Anzug, Lichtschwert, Threads).
Siehe [Konfiguration](Konfiguration). Keine eigenen Tests.

### `logging_config.py`
`setup_logging()` richtet das Logging ein (Datei `logs/fruit-ninja.log`). Keine eigenen
Tests.

---

## Spiellogik

Reine Logik ohne Kamera und Fenster, deshalb gut testbar.

### `game.py`
Klasse **`Game`**: Spielzustand mit Spawnen von Früchten und Bomben, Physik-Update
(`Game.update(dt)`), Kollision mit der Klinge, Punkte, Leben und Kombos. Zeit kommt als
`dt` hinein, Zufall als `rng`. Tests: `test_game.py`.

### `fruit.py`
Klasse **`Fruit`** (auch für Bomben): Wurfphysik (Start unter dem unteren Bildrand,
Schwerkraft, Drift) und Zeichnen mit lokalen Sprites. Tests: `test_fruit.py`.

### `fruit_sprites.py`
Lädt die Frucht-PNGs (`fruit_assets/`), hält einen **begrenzten Cache** und zeichnet
Sprites mit Alpha nur im kleinen Bildausschnitt (`get_sprite`, `draw`).
Tests: `test_fruit_sprites.py`.

### `blade.py`
Klasse **`Blade`**: die Klinge, also die Spur der letzten Stiftpositionen. Daraus
entstehen die Segmente, mit denen Früchte getroffen werden. Zeichnet die Schnittspur.
Tests: `test_blade.py`.

### `challenge.py`
**Challenge-Modus**: `ChallengeGame` (60 Sekunden), `DirectionFruit` (Frucht mit Pfeil)
und `Feedback` (Rückmeldung wie „zu langsam“ oder „falsche Richtung“). Eine
Richtungsfrucht zählt nur bei einem schnellen Schnitt in Pfeilrichtung.
Tests: `test_challenge.py`, `test_cut_log.py`.

### `motion.py`
**Stiftbewegung auswerten:** `StrokeTracker` berechnet aus Position und Zeitstempel die
Bahn, Richtung und das Tempo (in Spielfeldbreiten pro Sekunde, also unabhängig von der
Auflösung). `classify_stroke` und `angle_deviation` entscheiden, ob ein Schnitt zählt.
Tests: `test_motion.py`.

### `powerups.py`
**Power-ups:** `PowerUps` (genau ein Vorratsplatz, Zeitverlauf in Echtzeit, auch bei
Zeitlupe), `PowerFruit` (Spezialfrucht) und `draw_icon` (Symbole ohne Bilddateien).
Tests: `test_powerups.py`.

### `circle_gesture.py`
**`CircleGesture`:** erkennt einen mit dem Stift gezeichneten Kreis aus den
Messpunkten und Kamerazeitstempeln (Radius, Dauer, Richtungskohärenz, Sperrzeit),
auflösungsunabhängig. Aktiviert Power-ups. Tests: `test_powerups.py`.

### `difficulty.py`
**Schwierigkeitsstufen** (`Difficulty`, unveränderliche Datenklasse): Gravitation,
Wurfgeschwindigkeit, seitliche Drift, Abstand zwischen Würfen, Wahrscheinlichkeit für
1/2/3 Früchte je Wurf, Bombenwahrscheinlichkeit und Leben (immer 3). Tests: `test_difficulty.py`.

### `highscore.py`
**Bestenliste** je Schwierigkeit, persistent in `highscores.json` (`load`, `add_entry`,
`add`). Tests: `test_highscore.py`.

### `heart.py`
Herz-Sprite für die Lebensanzeige (`get_heart_sprite`, `draw_heart`).
Tests: `test_heart.py`.

---

## Kamera und Stifteingabe

### `cameras.py`
**Kameras:** `probe` sucht Kameras, `choose_index` wählt eine, `Camera` öffnet und
wechselt (`switch`), `LatestFrameReader` liest in **eigenem Thread** und hält nur das
neueste Bild. Außerdem `settings.json`: gewählte Kamera und Hintergrundmodus merken
(`load_camera_index`, `save_camera_index`, `load_background_mode`, `save_background_mode`).
Tests: `test_cameras.py`.

### `marker_tracker.py`
**Stifterkennung:** Klasse `MarkerTracker` findet den Stift über **feste HSV-Bereiche**
(`cv2.inRange`), säubert die Maske mit Morphologie, nimmt die größte Kontur und bestimmt
die **Spitze** (`PEN_POINT = "tip"`) oder den Schwerpunkt. Tests: `test_marker_tracker.py`.

### `colors.py`
**Stiftfarben** `PINK`, `GELB`, `GRUEN`, `WEISS` als HSV-Bereich plus Anzeigefarbe (BGR).
Tests: `test_colors.py`.

### `dwell.py`
**Dwell-Auswahl:** `DwellTracker` füllt einen Ladering, solange der Stift in einem
Kreis bleibt, und bestätigt nach der Haltezeit. Tests: `test_dwell.py`.

### `keyboard.py`
**Bildschirmtastatur** für die Namenseingabe: `layout`, `from_keycode`, `NameEntry`
(jede Taste per Dwell). Tests: `test_keyboard.py`.

---

## Spieler erkennen

### `face_id.py`
**Spieler per Gesicht:** `FaceIdentifier` (YuNet erkennt, SFace vergleicht),
`FaceScanner` (Ablauf des ersten Bildschirms), `largest_face_box` (größtes Gesicht für
den Helm), Namensprüfung (`name_problem`, `display_name`). Referenzbilder in
`faces/<Name>/` (nur lokal). Tests: `test_face_id.py` (lädt als einziger echte Modelle).

### `enroll.py`
Spieler **per Kommandozeile einlernen:** `python enroll.py "Vorname Nachname"`.

### `model_download.py`
**Download der ONNX-Modelle** mit Timeout und Hashprüfung (`download_verified`,
`ensure_file`); genutzt von `face_id`, `yolo_seg`, `pose_tracking`.
Tests: `test_model_download.py`.

---

## Hintergrund und Freistellung

### `background.py`
**Spieler freistellen und in den Weltraum setzen:** `greenscreen_mask` (Chroma-Key),
`foreground_mask` (Differenz zum Referenzbild), `composite_space` (Spieler vor den
Hintergrund, mit weichem Rand nur im Rechteck der Maske), `load_space` (Weltraumbild,
wird bei Bedarf erzeugt), `next_mode` (Modi durchschalten: off, normal, greenscreen, yolo).
Tests: `test_background.py`.

### `yolo_seg.py`
**Personenmaske per YOLOv8-seg** über `cv2.dnn` (ohne PyTorch). `BodySegmenter`,
`LazySegmenter` lädt das Modell erst bei Bedarf im Hintergrund. Tests: `test_yolo_seg.py`.

---

## Pose und Anzug

### `pose_tracking.py`
**Körper-Pose:** BlazePose (33 Gelenke) per ONNX. `PersonDetector` und `PoseEstimator`
(Netze), `PoseTracker` (verfolgt zeitlich, optischer Fluss zwischen den Inferenzen, mit
Haltezeit und Sichtbarkeits-Hysterese), `Pose`, `find_player` (Kontur des Spielers aus
der Maske). Tests: `test_pose_tracking.py`, `test_pose_models.py`.

### `smoothing.py`
**One-Euro-Filter** (`OneEuroFilter`) für verrauschte Positionen bei ungleichmäßiger
Abtastung; glättet die Gelenke. Tests: `test_smoothing.py`.

### `suit.py`
**Einstieg für den Raumanzug:** `dress(...)` ruft den Renderer auf; `paint_fabric` malt
den Stoff-Unterbau (Helligkeit nach Abstand zum Rand, Kontur). Tests: `test_suit.py`.

### `suit_rig.py`
**Gegliedertes Anzug-Rig** (rund 730 Zeilen): `SuitRenderer` setzt Rumpf, Arme, Beine,
Handschuhe, Stiefel und **Helm** aus PNG-Teilen an die Gelenke (`segment_transform`,
`alpha_over` mit vormultiplizierten uint8-Sprites). Das echte Gesicht bleibt durch das
klare Visier sichtbar. Wichtige Teile: `clip_masks` (Ärmel gegen den Körper), `_helmet`,
`face_from_pose` (schätzt die Gesichtsbox aus Augen und Nase der Pose), zeitlich stabile Größe.
Tests: `test_suit_rig.py`, `test_suit_perf.py`, `test_suit_timings.py`.

---

## Lichtschwert

### `lightsaber.py`
**Lichtschwert am Stift:** `SaberTracker` bestimmt Richtung und Länge, **zeitlich
stabilisiert** (Glättung, Ausreißerfilter, Halten bei kurzem Verlust, Ausblenden bei
langem). Der Griff sitzt am Handschuh des Anzugs (`glove_grips`) oder an der per
Hautfarbe gefundenen Hand (`skin_mask`, `find_hand`). `draw_saber` zeichnet die cyanfarbene
Klinge mit Glühen; `glove_occlusion` lässt Finger über den Griff. Die gezeichnete Spitze
dämpft Zittern, liegt aber höchstens 3 px (mal Skala) neben dem gemessenen Stiftpunkt;
**geschnitten wird immer mit den unveränderten Live-Messungen** des Stifts, nie mit dem
Schwert. Tests: `test_lightsaber.py`, `test_saber_stability.py`.

### `saber_art.py`
Lädt das **Griff-Material** aus `weapon_assets/laser-sword.png` (nur der Metallgriff,
das Licht rendert `lightsaber.py`). Fehlt die Grafik, greift die einfache Darstellung.
Tests: `test_saber_art.py`.

---

## Nebenläufige Erkennung

### `inference_worker.py`
**Ein gemeinsamer Inferenz-Arbeiter** (`LatestWorker`): Briefkästen mit „nur das
neueste“, Ergebnisse tragen ihre **Quelle** und werden bei Wechsel verworfen.
Tests: `test_inference_worker.py`.

### `async_perception.py`
**Nichtblockierende Adapter** (`AsyncSegmenter`, `AsyncPoseInfer`), die dem Spiel das
letzte fertige Ergebnis geben. Tests: `test_async_perception.py`.

### `frame_pace.py`
**`FramePace`:** typischer Bildabstand (Median). Die Altersgrenzen für Pose und
YOLO-Maske wachsen bei niedriger Bildrate mit. Tests: `test_frame_pace.py`.

---

## Darstellung

### `utils.py`
Kleine Helfer: `point_segment_distance` (Kollision), `draw_text`, und `imread`/`imwrite`
für **Pfade mit Umlauten** unter Windows. Tests: `test_geometry.py`, `test_image_io.py`.

---

## Ton, Messung und Logging

### `sound.py`
**Soundeffekte**, selbst synthetisiert (`ensure_sounds`, `SoundPlayer`, `NullSound`).
Abspielen unter Windows mit `winsound`, unter macOS mit `afplay`. Tests: `test_sound.py`.

### `perf.py`
**Zeitmessung:** `FrameStats` misst die Stufenzeiten je Frame (Median/P95), zeigt sie mit
Taste `p` und schreibt sie ins Log. `StageAccumulator` summiert Unterstufen (z. B.
`suit_masks`, `suit_fabric`). Tests: `test_perf.py`.

---

## Sonstige Dateien

| Datei | Zweck |
|---|---|
| `requirements.txt` | Laufzeit: `opencv-python` (4.x ab 4.13) und `numpy` |
| `requirements-dev.txt` | zusätzlich `pytest` für die Tests |
| `pytest.ini` | pytest-Einstellungen; die Markierung `perf` (Zeitbudget-Tests) läuft nur auf Abruf |
| `.gitignore` | nimmt Laufzeitdateien, Modelle und Gesichtsbilder aus Git aus |
| `tests/conftest.py` | macht die Module aus den Tests importierbar |
| `tests/loop_harness.py` | Hilfsmittel, um die echte Spielschleife ohne Kamera zu fahren |
| `tests/data/` | Testbilder (öffentliche Porträts) mit Quellenangabe in `QUELLEN.md` |
