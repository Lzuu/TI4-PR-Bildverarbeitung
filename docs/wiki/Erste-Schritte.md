# Erste Schritte

## Voraussetzungen

- **Python 3.14** (die CI nutzt 3.14), **OpenCV 4.13 oder neuer (4.x)** und **NumPy**
  (`requirements.txt`). Das Spiel braucht keine weiteren Pakete und kein PyTorch.
- Eine **USB-Webcam**. Auf dem Entwicklungs-Laptop (Windows) ist es eine ELP-USB-Kamera
  an Index 2; mit dem MSMF-Backend läuft sie in 1080p MJPG mit 30 fps (720p liefert nur
  9 fps).
- Ein **farbiger Stift** (Pink ist Standard, Gelb, Grün und eine weiße Kugel gehen auch), am besten vor
  einer hellen Wand.

## Installation

Alle Befehle laufen im Ordner `fruit-ninja-cv/`.

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate      macOS/Linux:  source .venv/bin/activate
python -m pip install -r requirements.txt        # Spiel
python -m pip install -r requirements-dev.txt    # zusätzlich pytest für die Tests
```

Für den Raumanzug einmalig die Pose-Modelle laden und die Anzug-Grafiken prüfen:

```bash
python tools/prepare_suit.py --all-models
```

Die Gesichts- und Personenmodelle (YuNet, SFace, YOLOv8-seg) lädt das Spiel beim
ersten Bedarf selbst nach `models/` herunter und prüft sie per Hash
(`model_download.py`).

## Starten

```bash
python main.py
```

Das Spiel startet im Vollbild. Beenden mit der Taste **`q`** oder per Stift auf dem
„Quit“-Feld im Menü.

## Was beim Spielen auf der Platte entsteht

Diese Dateien liegen im Programmordner und stehen **nicht in Git**:

| Pfad | Inhalt | Erzeugt von |
|---|---|---|
| `logs/fruit-ninja.log` | Logfile (wichtige Abläufe, Stufenzeiten, Fehler) | `logging_config.py` |
| `settings.json` | gewählte Kamera und Hintergrundmodus | `cameras.py` |
| `highscores.json` | Bestenliste je Schwierigkeit | `highscore.py` |
| `models/` | heruntergeladene ONNX-Modelle | `model_download.py` |
| `faces/<Name>/` | Gesichtsbilder der Spieler (biometrisch, nur lokal!) | `enroll.py` |
| `assets/` | beim ersten Start erzeugte Sounds und Weltraumhintergrund | `sound.py`, `background.py` |

## Wenn die Kamera nicht startet

- Hat der Rechner mehrere Kameras, erscheint im Menü und auf dem Gesichtsscan ein
  **„Kamera“-Button**; per Mausklick lässt sich die Kamera wechseln (wird in
  `settings.json` gemerkt).
- Auf Windows die Meldung `backend is generally available but can't be used to capture
  by index` ist eine harmlose OpenCV-Warnung beim Probieren der Backends.
- Das Log (`logs/fruit-ninja.log`) nennt, welche Kamera mit welcher Auflösung geöffnet
  wurde.
