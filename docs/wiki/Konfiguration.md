# Konfiguration

Alle einstellbaren Werte stehen in **`fruit-ninja-cv/config.py`**, nach Themen gegliedert
und mit Kommentaren. Eingebaute Regel: Größen in Pixeln beziehen sich auf die
**Referenzhöhe `REF_HEIGHT = 540`** und werden im Code mit `config.SCALE` multipliziert.
`WIDTH`, `HEIGHT` und `SCALE` werden erst beim Start an den Bildschirm angepasst; in
Tests gelten 960×540 und `SCALE = 1.0`.

Zeitwerte sind **Sekunden**, Geschwindigkeiten in **Spielfeldbreiten pro Sekunde**, wo es
um Gesten geht. Das Spiel läuft nach echter Zeit (`dt`), nicht nach Frames.

## Abschnitte in `config.py`

| Abschnitt | Wichtige Werte | Wirkung |
|---|---|---|
| Kamera und Fenster | `CAMERA_INDEX`, `CAMERA_MAX_INDEX`, `CAMERA_THREAD`, `MAX_CANVAS_HEIGHT`, `FULLSCREEN`, `MIRROR` | welche Kamera, eigener Lesethread, Obergrenze der Renderhöhe (540), Vollbild, Spiegelung |
| Stifttracking | `MIN_MARKER_AREA`, `MORPH_KERNEL`, `TRACK_SCALE`, `PEN_POINT` | Mindestgröße, Rauschfilter, Tracking auf halber Auflösung, Spitze oder Schwerpunkt |
| Hintergrund | `BG_MODE`, `BG_DIFF_THRESHOLD`, `BG_COUNTDOWN_SECONDS`, `GREEN_*` | Standardmodus, Schwelle der Differenz, Countdown, Greenscreen-Bereiche |
| Anzug und Pose | `SUIT_ENABLED`, `SUIT_SIZE_TAU`, `POSE_*`, `FACE_DETECT_EVERY` | Anzug an/aus, Glättung der Größe, Pose-Takt und -Filter, Gesichtserkennung nur jedes N-te Frame |
| Inferenz | `ASYNC_INFERENCE`, `INFERENCE_CV_THREADS`, `ASYNC_MAX_MASK_AGE`, `AGE_BUDGET_*` | Hintergrund-Worker, OpenCV-Threads, Altersgrenzen der Ergebnisse |
| YOLO | `YOLO_ENABLED`, `YOLO_INPUT`, `YOLO_EVERY_N`, `YOLO_CONF`, `YOLO_MAX_MASK_AGE` | Modus „yolo“, Eingabegröße, Takt, Schwellen |
| Auswahl (Dwell) | `DWELL_SECONDS`, `SELECT_RADIUS`, `CONFIRM_RADIUS` | 3 s Haltezeit, Kreisgrößen |
| Klinge und Lichtschwert | `TRAIL_LENGTH`, `BLADE_*`, `SABER_*` | Länge der Spur, Farben, Klingen- und Griffgröße, Haltezeiten |
| Spielphysik | `REF_FPS`, `MAX_FRAME_DT`, `FRUIT_RADIUS`, `SLICE_ANIM_SECONDS` | Referenzbildrate, größter Zeitschritt, Fruchtgrößen |
| Kombos | `COMBO_WINDOW_SECONDS`, `COMBO_MIN`, `COMBO_BONUS_PER_FRUIT` | ab wie vielen Früchten in welchem Fenster es Bonus gibt |
| Challenge | `CHALLENGE_SECONDS`, `CHALLENGE_DIRECTION_SHARE`, `CUT_*` | Dauer, Anteil der Richtungsfrüchte, Mindesttempo und Winkeltoleranz |
| Power-ups | `POWERUP_*`, `CIRCLE_*` | Dauer der Effekte, Grenzen der Kreisgeste (`CIRCLE_DEBUG` zeigt Bahn und Radius) |
| Highscore | `HIGHSCORE_FILE` | Speicherort der Bestenliste |
| Gesichtserkennung | `FACE_*`, `FACES_DIR`, `KEYBOARD_DWELL_SECONDS`, `NAME_MAX_LENGTH` | Schwellen, Scan-Ablauf, Tastatur |
| Früchte und HUD | `FRUIT_TYPES`, `BOMB_COLOR`, `HUD_*` | Farben und Anzeige |

## Was an anderer Stelle liegt

| Wert | Datei |
|---|---|
| Stiftfarben (HSV-Bereiche) | `colors.py` |
| Schwierigkeitsstufen (Gravitation, Wurftempo, Spawnrate, Bomben, Leben) | `difficulty.py` |
| Hintergrundmodi (Reihenfolge beim Durchschalten: greenscreen, normal, yolo, off) | `background.py` (`MODES`) |
| Spielmodi (`classic`, `challenge`) | `main.py` |

## Typische Anpassungen

- **Spiel zu schwer oder zu leicht:** `difficulty.py` (Tempo, Spawnabstände).
- **Challenge-Schnitte werden zu oft abgelehnt:** `CUT_MIN_SPEED` senken oder
  `CUT_TOLERANCE_DEG` erhöhen. `tools/analyze_cuts.py` wertet das Log aus, damit man
  die Werte an echten Schnitten abstimmen kann.
- **Bildrate zu niedrig:** `MAX_CANVAS_HEIGHT` senken, `ASYNC_INFERENCE` prüfen, `POSE_INTERVAL`
  erhöhen. Mit Taste `p` die Stufenzeiten ansehen.
- **Anzug aus:** `SUIT_ENABLED = False` (oder Hintergrundmodus „off“ im Menü).
- **Kreisgeste einstellen:** `CIRCLE_*` und `CIRCLE_DEBUG = True`.

> Konstanten werden nicht in Tests festgeschrieben (kein Test, der nur eine Konstante
> prüft). Tests prüfen Verhalten.
