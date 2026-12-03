# Assets und Modelle

Zur Laufzeit gibt es **keine Bildgenerierung und keine API-Schlüssel**. Alle Grafiken sind
lokale Dateien; Modelle werden einmal geladen und per Hash geprüft.

## Eingecheckte Grafiken

| Ordner | Inhalt | Wird benutzt von |
|---|---|---|
| `fruit_assets/` | Comic-Früchte (Apfel, Orange, Limette, Blaubeere, Zitrone) und Bombe als PNG; `generation.json` hält Prompts und SHA-256-Prüfsummen | `fruit_sprites.py` |
| `suit_assets/` | acht RGBA-Teile des EVA-Anzugs (`torso`, `upper_arm`, `forearm`, `glove`, `thigh`, `shin`, `boot`, `helmet`), `anchors.json` (Ankerpunkte), `checksums.json`, `prompts.json` | `suit_rig.py` |
| `weapon_assets/` | `laser-sword.png` (nur der Metallgriff wird genutzt) und `laser-sword.json` (Prompt, Prüfsummen, Pixelanker) | `saber_art.py` |
| `textures/` | `suit.png`; im Python-Code gibt es derzeit **keinen Verweis** darauf (vermutlich Rest einer älteren Anzug-Variante) | – |

Alle Bilder wurden **einmalig während der Entwicklung** erzeugt und sind eingecheckt. Im
Anzug enthält keine Grafik ein Gesicht: `helmet.png` hat eine **echte transparente
Visieröffnung**, das Kameragesicht wird erst im Spiel eingesetzt. Details, Prompts und
Anker stehen in der README des jeweiligen Ordners.

## Modelle (nicht in Git)

Alle Modelle sind ONNX-Dateien, die mit `cv2.dnn` laufen (kein PyTorch). Sie liegen in
`fruit-ninja-cv/models/`.

| Modell | Aufgabe | Geladen von |
|---|---|---|
| YuNet (`face_detection_yunet_2023mar`) | Gesichter finden | `face_id.py` |
| SFace (`face_recognition_sface_2021dec`) | Gesichter vergleichen | `face_id.py` |
| YOLOv8-seg (320 px) | Personenmaske für den Modus „yolo“ | `yolo_seg.py` |
| BlazePose (Pose-Landmarken, Personendetektor) | 33 Körpergelenke für den Anzug | `pose_tracking.py` |

Der Download (`model_download.py`) hat ein **Timeout** und prüft den **SHA-256-Hash**.
Quellen und Lizenzen der Pose-Modelle: `docs/suit-models.md`. Vorab laden:
`python tools/prepare_suit.py --all-models`.

## Beim Spielen erzeugte Dateien (nicht in Git)

- `assets/sounds/*.wav` – synthetisierte Soundeffekte (`sound.py`).
- `assets/space.png` – Weltraumhintergrund, wird bei Bedarf erzeugt (`background.py`).
- `assets/suit.png`, `assets/suit_details.png` – ältere Anzugbilder, die der aktuelle Code nicht lädt (nicht in Git).
- `faces/<Name>/` – Referenzbilder der Spieler. **Biometrische Daten**, deshalb nie
  einchecken oder weitergeben.
- `logs/`, `settings.json`, `highscores.json` – siehe [Erste Schritte](Erste-Schritte).

## Testdaten

`fruit-ninja-cv/tests/data/` enthält gemeinfreie NASA-Fotos (Quellen in `QUELLEN.md`).
Bewusst keine Fotos von Teammitgliedern, da das Repository öffentlich ist.
