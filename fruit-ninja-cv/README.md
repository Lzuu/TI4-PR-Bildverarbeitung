# Fruit Ninja CV

Ein Fruit-Ninja-Klon, gesteuert mit einem **farbigen Stift als Schwert** vor einer
Webcam — reines **OpenCV + Python**. Früchte werden von unten ins Bild geworfen und
fliegen im Bogen auf; du zerschneidest sie, indem du den Stift über sie führst
(mit einem **schnellen Wisch**, Berühren allein reicht nicht). Bomben darfst du **nicht** treffen.

Projekt im Modul **Bildverarbeitung** (TI, Semester 4 – HS Albstadt-Sigmaringen).
Entwickelt **inkrementell-iterativ** und **test-case-basiert**.

## Features
- **Comic-Outfits:** Im Startmenü rechts **„Outfit“** anklicken oder den Stift auf
  den Schalter halten. **Astronaut + Lichtschwert**, **Ritterhelm + Schwert**,
  **Kochmütze + Küchenmesser** oder **Ohne Outfit** wählen und mit **OK** schließen.
  Karten sind per Maus oder Stift-Dwell auswählbar; die Wahl wird gespeichert und
  bleibt über Runden hinweg aktiv. Oben bleibt die Live-Vorschau sichtbar.
  Ritter/Koch nutzen echte Kleidung und neue Comic-Kopfbedeckungen; der bestehende
  Astronaut bleibt erhalten; Nur-Helm/Vollanzug steht in `config.SUIT_HELMET_ONLY`.
  Grafikwahl ändert keine Punkte, Schnittgeste oder Trefferreichweite;
  weiterhin mit der erkannten Stiftspitze schneiden. Kopf im Bild halten und
  für Ritterkamm/Kochmütze etwas Platz über dem Kopf lassen.
  Die neuen PNGs werden lokal geladen, keine zusätzliche Installation/Generierung
  zur Laufzeit. Start unverändert mit `python main.py`. Vorschau ohne Kamera:
  `python tools/preview_outfits.py`. [Aktuelle Bilder, Verfahren und Grenzen](../docs/chef-outfit-worlds/README.md).
- **Koch-Extras und Comic-Kulissen:** Der Koch trägt eine hohe französische Mütze,
  einen Schnauzer und eine kleine Ratte auf der Schulter. In der Outfit-Auswahl
  schaltet **Chef-Extras** Schnauzer/Ratte ein oder aus. **Welt: passend** wählt
  Küche, Burghof oder Raumstation passend zum Outfit; **Welt: bisher** verwendet
  wieder den bisherigen Hintergrund. Beide Schalter werden gespeichert.
  Für Kulissen im Livebild muss die vorhandene Freistellung aktiv sein:
  `config.BG_MODE` auf `greenscreen` (Standard) oder `yolo` setzen, alternativ
  im Normalmodus mit Taste `b` ein leeres Referenzbild aufnehmen. Ohne Maske
  bleibt das Kamerabild erhalten. Die neu generierte Mütze ist kompakter und
  etwas breiter. Der Ritterhelm hat einen heruntergelassenen Gesichtsschutz:
  Nur die echten Augen sind durch einen transparenten Sehschlitz sichtbar.
  Größe folgt dem Gesicht, der Schlitz folgt gültigen Pose-Augenpunkten oder einer
  Schätzung aus dem Gesichtsrechteck. Oben Platz für Mütze/Helmkamm lassen.
- **Einheitliche Sprite-Anzugteile (#109):** Bei `SUIT_STYLE="rig"` verwenden
  Ärmel, Handschuhe, Beine und Stiefel ein gemeinsames Körpermaß. Manschetten
  werden aus den tatsächlichen Materialbreiten passend zum Nachbarteil berechnet;
  transparente PNG-Ränder bestimmen nicht mehr die Größe. Das zentrale Profil
  liegt in `suit_proportions.py`. Der Standard `SUIT_STYLE="fabric"` und der
  Nur-Helm-Schalter bleiben unverändert. Zum Ansehen des Sprite-Anzugs `rig` in
  `config.py` wählen, das Spiel wie bisher starten und den Anzugkörper einschalten.
  Vorschau ohne Kamera: `python tools/preview_suit_proportions.py`.
  [Vergleiche, Maße und Grenzen](../docs/suit-proportions-109/README.md).
- **Körpergerechte Rumpfpassform (#108):** Schultern, Rumpflänge und Hüftweite
  stammen aus einem gemeinsamen 2D-Maßmodell. Mehrere Maskenquerschnitte folgen
  der Körperneigung; Arme und Bildränder werden als mögliche Störung geprüft.
  Einheitliche 8-%-Bekleidungszugabe statt unabhängiger Vergrößerung. Im Stoffmodus
  werden ungestützte Hüftschätzungen ignoriert; kurze Hüftausfälle überbrückt ein
  begrenzt gespeichertes Körperverhältnis. Der Helm bleibt unverändert.
  Keine neue Installation: wie bisher `python main.py`. Reproduzierbare
  Vorher-/Nachher-Bilder für beide Modi und Grenzen stehen in
  [docs/body-fit-108](../docs/body-fit-108/README.md).
- **Begrenzte Gesichtssuche (#115):** Beim Anzug läuft YuNet standardmäßig jedes
  dritte Kameraframe, auch wenn Augenpunkte kurz fehlen. Die Pose bewegt den Helm
  dazwischen weiter; neue Kamera/Modussitzung/Bildgröße erzwingt eine frische Suche.
  Die Spieleridentifikation auf dem Gesichtsscan bleibt unverändert. Taste `p`
  zeigt `Face/frame` (amortisierte ms und Aufrufquote). Das Perf-Log enthält
  `face_due_no_head`, `face_due_eyes_invalid`, `face_due_periodic`,
  `face_eyes_invalid`, `face_head_missing`, `face_suit_skipped` und
  `face_suit_shared` als Fensterzähler, nicht als einzelne Frame-Meldungen.
  Reproduzierbarer Offline-Vergleich: `python tools/benchmark_face_detection.py`;
  [Messwerte und ausstehende Live-Abnahme](docs/face-detection-115/README.md).
- **Power-ups im Challenge-Modus (#34, #141):** Spezialfrucht mit Uhr, x2 oder
  Schild zerschneiden; die Fähigkeit **wirkt sofort**. Uhr: **3 s halbe
  Geschwindigkeit**; x2: **5 s doppelte Schnittpunkte**; Schild: **ein
  Bombentreffer**, spätestens nach **8 s** verfallen. Oben rechts stehen Wirkung und
  Restdauer. Effekt-Timer laufen in Echtzeit, auch bei Zeitlupe. Verpasste normale
  Früchte kosten weiterhin Leben. Richtungsschnitte werden ebenfalls verdoppelt,
  Komboboni bleiben gleich. Spezialfrüchte geben selbst keine Punkte und beim
  Verpassen keine Strafe. Keine Stapelung; erst nach Ablauf erscheinen weitere
  Spezialfrüchte. Neustart/Game-over beenden die Wirkung. Konfiguration in
  `config.py`: `POWERUP_*`; Vorschau: [docs/powerups-34](docs/powerups-34/README.md).
- **Asynchrone Erkennung (#56):** YOLO und Pose laufen in einem gemeinsamen
  Hintergrund-Worker. Neue Bilder ersetzen wartende Aufträge; das Spiel wartet
  nicht auf Modellladen oder Inferenz. Taste `p` zeigt weiterhin die Stufenzeiten;
  Logs/CSV enthalten `yolo_infer`, `pose_infer`, `mask_age_ms` und `pose_age_ms`,
  sobald entsprechende Ergebnisse vorliegen. Die Zahlen der Inferenzstufen sind
  Hintergrund-Laufzeiten und dürfen nicht zur UI-Framezeit addiert werden.
  Konfiguration: `ASYNC_INFERENCE=True`, `INFERENCE_CV_THREADS=4` (globales
  OpenCV-Limit), `ASYNC_MAX_MASK_AGE=0.30` s, `POSE_MAX_AGE=0.20` s.
  Zu alte Ergebnisse werden ausgeblendet; Stift und Spiel bleiben bedienbar.
  `ASYNC_INFERENCE=False` erlaubt Vergleichsläufe mit dem synchronen Pfad.
  Reproduzierbarer Offline-Vergleich: `python tools/benchmark_async_inference.py`;
  Grenzen und Messwerte stehen in `docs/async-inference-56/README.md`.
- 🍊 **Comic-Fruchtgrafiken:** lokale PNGs mit kräftigen Konturen für Apfel, Orange,
  Limette, Blaubeere und Zitrone sowie die bewährte Spielbombe; auch die Schnittanimation
  verwendet die neuen Grafiken. Keine zusätzlichen Downloads nötig.
- **Laserschwert:** einheitliche cyanfarbene Energiebeleuchtung und generierter
  Metallgriff mit leuchtenden Akzenten, zeitlich stabilisiert an der Hand.
  Aktuelle Finger-/Handschuhpixel verdecken einen Teil des Griffs. Steuerung und
  Trefferlogik bleiben gleich. Fehlt die
  Grafik, greift die bisherige Darstellung. Vorschau ohne Kamera:
  `python tools/preview_comic_art.py` (Bilder unter `docs/comic-art-84/`).
- 🎯 **Farb-Tracking** mit festen Bereichen (keine Kalibrierung nötig).
- 🏠 **Startmenü:** Spiel per Stift (**Dwell**) starten; Quit ebenfalls per Stift.
  Stiftfarbe (Weiß), Hintergrund (Greenscreen) und Anzug (nur Helm) sind fest in
  `config.py` eingestellt, das Menü hat dafür keine Kacheln mehr (#153).
- 🖥️ **Fullscreen & responsive:** startet im Vollbild; Layout **und Physik**
  skalieren mit der Bildschirmauflösung (kein grauer Rand).
- ⌨️ **Kamera und Zoom per Taste:** `k` wechselt zur nächsten gefundenen Kamera
  (wird gespeichert), `z` schaltet den Greenscreen-Zoom an und aus (Start: an).
- ⚪ **Weiße Kugel als Spitze:** bei „Weiß“ zählt nur ein runder Fleck in Kugelgröße;
  Wand, Shirt oder Lampe werden nicht erkannt.
- 🔵 **Blaues Band am Stift (optional):** dort endet die Lichtschwertklinge, der Griff
  beginnt am Band und reicht durch die Faust.
- 🕹️ **VR-Auswahl per Dwell:** Stift 3 s in einen Kreis halten → Ladering füllt
  sich → bestätigt (Start, Schwierigkeit, Game-Over-Felder – ohne Tastatur).
- ❤️ **Herz-Icon (Sprite)** als Lebensanzeige – gerenderte Herzkurve mit Verlauf
  und Glanz.
- 🍉 **Wurf-Physik:** Früchte fliegen von unten im Bogen herein.
- ✂️ **Schnittgeste:** nur ein **schneller Wisch** schneidet; ein ruhender oder langsam bewegter Stift
  schneidet weder Frucht noch Bombe (`SLICE_MIN_SPEED`, in Spielfeldbreiten pro Sekunde).
- 🧭 **Challenge-Modus:** 60 Sekunden lang Richtungsfrüchte mit Pfeil, die nur mit einem
  **schnellen Schnitt in Pfeilrichtung** fallen — die Kamerabilder liefern Bahn,
  Richtung und Geschwindigkeit des Stifts.
- 🎚️ **Drei Schwierigkeitsgrade** – schnellere Früchte = schwerer (immer **3 Leben**).
- 🏆 **Leaderboard je Schwierigkeit** (Top-3, persistent).
- 🔥 **Kombos** à la Fruit Ninja: mehrere Früchte in einem Swipe → Bonuspunkte.
- 🔊 **Soundeffekte** (synthetisiert), inkl. realistischem Schnitt-Swoosh.
- 🧾 **Logfiles** fürs Debugging, **pytest**-Tests für die Logik.

## Bildverarbeitungs-Pipeline (das Lehrreiche daran)
1. **Capture & Preprocessing** — Frame holen, auf feste Größe skalieren, spiegeln.
2. **Farb-Segmentierung** — BGR → HSV, `cv2.inRange` mit festen Farbbereichen
   (Pink/Gelb/Grün/Weiß, siehe `colors.py`), Morphologie (Open/Close) gegen Rauschen.
3. **Tracking** — größte Kontur (`findContours`), Schwerpunkt via `cv2.moments`.
4. **Physik** — Früchte als Projektile (Wurf von unten, Schwerkraft, Parabel).
5. **Kollision** — Abstand Frucht-Mittelpunkt ↔ Klingen-Segment (Linie-Kreis).
6. **Rendering** — prozedurale Früchte, Klingen-Trail, HUD, Dwell-Ladekreise.

## Spieler per Gesicht erkennen
Der **erste Bildschirm** ist ein Kreis: Gesicht hineinhalten.
- **Bekanntes Gesicht** → „Hallo, Name!“ → Startmenü.
- **Neues Gesicht** → ein Ladering füllt sich, während ca. 2 s lang Bilder
  aufgenommen werden → Name per **Bildschirmtastatur mit dem Stift** eingeben
  (0,8 s auf eine Taste halten; `OK` bestätigt, leer = „Spieler 1“, „Spieler 2“ …;
  die echte Tastatur geht auch) → Startmenü.
- **„Als Gast“** (Stift 3 s in den Kreis) überspringt den Scan.

Der Name steht im Highscore. Im Startmenü führt **„Spieler wechseln“** zurück zum
Scan. Die Bilder landen in `faces/<Name>/` und bleiben **nur lokal** (nicht in git,
biometrische Daten). Alternativ per Kommandozeile: `python enroll.py "Noah Braun"`.
Die Modelle (YuNet + SFace, ca. 39 MB) lädt das Spiel beim ersten Start nach
`models/`.

## Kamera wählen
Hat der Rechner mehrere Kameras, erscheint im Startmenü und auf dem Gesichtsscan
unten rechts ein **„Kamera“-Button** (auf dem Scan wichtig, falls das Spiel mit der
falschen Kamera startet). Per Maus-Klick öffnet sich eine Auswahl mit Vorschaubildern;
ein Klick auf ein Bild wechselt die Kamera. Die Wahl wird in `settings.json`
gespeichert und beim nächsten Start wieder verwendet. Die Kameras werden einmal
beim Start gesucht (ca. 1 s je Kamera).

## Raumanzug mit echtem Gesicht

Der Spieler trägt einen weißen EVA-Anzug mit texturiertem Rumpf, Halsring,
Brustmodul und getrennten Arm-/Beinsegmenten, Handschuhen und Stiefeln. Lokale
Pose-Erkennung richtet die einzelnen Teile an Schultern, Ellbogen, Handgelenken,
Hüfte, Knien und Füßen aus. Das echte Kameragesicht bleibt durch ein nahezu klares,
leicht reflektierendes Visier sichtbar. Kopf, Körper und Stift werden aus dem
unveränderten aktuellen Kamerabild erkannt. Die bisherigen Hintergrundmodi,
Menüs und das Lichtschwert bleiben erhalten.

Vor dem ersten Start (einmalige Modellvorbereitung):

```bash
python -m pip install -r requirements.txt
python tools/prepare_suit.py --all-models
python main.py
```

Taste `p` zeigt die bestehenden Performance-Messwerte. Der Anzug ist jetzt in
`suit_masks`, `suit_fabric`, `suit_rig`, `suit_sprites`, `suit_helmet` und
`suit_restore` aufgeteilt. Log und optionaler CSV-Export verwenden dieselben
Median/P95-Werte. Mehrere Pässe einer Unterstufe werden je Frame summiert;
`suit` bleibt die Gesamtzeit und enthält diese Unterstufen bereits. Der frühere
wirkungslose Schalter `--suit-diagnostics` wurde entfernt. Ohne Bildschirmausgabe:
`python tools/benchmark_suit_stages.py` erzeugt eine reproduzierbare Aufschlüsselung
unter `docs/suit-timings-62/` (ohne Webcam oder Modelle).

Der Hintergrundmodus steht fest in `config.BG_MODE` (Standard `greenscreen`, #153);
`yolo` stellt ohne Greenscreen frei. `Normal` benötigt weiterhin mit Taste `b` eine leere Hintergrundreferenz;
`Greenscreen` nutzt die grüne Wand. Bei `Aus` gibt es wie bisher keinen Anzug.
Ein möglichst frontal sichtbarer Oberkörper und gute Beleuchtung helfen der Pose.

Die acht PNG-Teile werden ausschließlich lokal geladen. Zusätzlich zu YuNet/SFace
und YOLO kommen zwei OpenCV-Zoo-ONNX-Dateien (zusammen ca. 17,55 MB) hinzu;
Python braucht weiterhin nur OpenCV + NumPy. Geprüfte Laufzeit: OpenCV 4.13.
Die Assets und ihre [Generierung/Anker](suit_assets/README.md) sind eingecheckt;
keine API-Schlüssel oder Bildgenerierung beim Spielen.

Grenzen: perspektivisch bewegtes 2,5D-Rig, keine vollständige 3D-Stoffsimulation.
Verdeckte Teile werden ausgeblendet, ein längerer Trackingverlust zeigt das
Original. Live-Abnahme mit echten schnellen Bewegungen bleibt erforderlich.
[Technik, Vorschauen, Messwerte und Prüfliste](../docs/astronaut-suit.md).

**Hintergrund-Modi** (`config.BG_MODE`, keine Menüauswahl):
`Greenscreen` (Chroma-Key), `Normal` (Referenz per Taste `b`), **`YOLO`** und `Aus`.
Im **`YOLO`-Modus** erkennt eine YOLOv8-seg-Personensegmentierung (ONNX über `cv2.dnn`,
kein `torch`) den Körper – das stellt den Spieler **ohne Greenscreen und ohne Referenz**
frei und zieht ihm den Anzug an. Das Modell (`yolov8n-seg.onnx`, ~13 MB) lädt das Spiel
beim ersten Start nach `models/`; fehlt es, fällt der Modus auf „Aus" zurück.

## Lichtschwert
Am Stift erscheint ein **Lichtschwert**. Die Erkennungsfarbe des Stifts und die
Waffenfarbe sind getrennt: Klinge und Spur bleiben cyan (`SABER_COLOR`), auch wenn
Pink getrackt wird. Ein kompakter, kontinuierlicher Lichtsaum ersetzt den breiten
pinken Saum und den gestreckten Bildhintergrund der früheren Klinge.

Mit Raumanzug sitzt der Griff an der Handfläche des aktuellen Handschuhs. Kleine
Messfehler werden geglättet, einzelne große Ausreißer kurz geprüft und eine andere
Hand erst nach 100 ms deutlich besserer Zuordnung gewählt. Kurze Pose-Lücken
halten die relative Griffpose maximal 150 ms, ohne sofort zur Hautsuche zu wechseln.
Ohne Pose wird weiterhin die Hautfarbe ausgewertet; ohne Hand dreht die Waffe
nicht mehr selbständig in die Senkrechte. Bei fast zur Kamera zeigendem Stift
bleibt die letzte zuverlässige Achse erhalten. Verschwindet der Stift, verblasst
nur die Darstellung über maximal 120 ms. Dabei wird kein alter Punkt zum Schneiden
benutzt; nach Kamera-/Modus-/Farbwechsel ist diese Historie verworfen.

Die sichtbare Spitze wird gegen Zittern innerhalb von höchstens 3 Pixeln × SCALE
(plus Pixelrundung) beruhigt. Schnelle Bewegungen werden direkt übernommen.
Treffer und Challenges verwenden weiterhin ausschließlich die aktuellen,
ungefilterten Stiftmessungen. Die Handüberdeckung ist eine konservative visuelle
Annäherung aus der aktuellen Handschuh- oder Hautmaske, keine Finger-Pose-Erkennung.
Abschalten: `SABER_ENABLED = False`; Einstellungen in `config.py`:
`SABER_COLOR`, `SABER_MARKER_HOLD`, `SABER_GRIP_HOLD`,
`SABER_HAND_SWITCH_SECONDS` sowie die bisherigen Größen-/Handsuchparameter.

Reproduzierbarer Vergleich und Bewegungsprobe ohne Webcam:
`python tools/preview_saber_stability.py`; Ergebnisse und Grenzen unter
`docs/stable-saber-89/`.

## Installation & Start
```bash
cd fruit-ninja-cv
pip install -r requirements.txt
python main.py
```
Kamera: Standard `CAMERA_INDEX = 1` (MacBook FaceTime HD). Andere Kamera in
`config.py` einstellen (z. B. 0 = iPhone/Continuity).

## Ablauf & Steuerung
1. **Startmenü (Vollbild):** Gespielt wird mit der weißen Kugel. **Start** auswählen,
   indem du den Stift **3 Sekunden** in den Start-Kreis hältst (Ladering bestätigt).
2. **Schwierigkeit wählen:** Stift **3 Sekunden** in den gewünschten Kreis
   (Einfach/Mittel/Schwer) halten.
2a. **Challenge statt Spiel:** im Startmenü den **Challenge**-Kreis (links) statt „Start"
    wählen, danach ebenfalls die Schwierigkeit. Jeder Modus hat sein eigenes Leaderboard.
3. **Spielen:** Stift **schnell durch** die Früchte wischen (langsam berühren zählt nicht). Mehrere
   Früchte in einem Swipe geben einen **Kombo-Bonus**. Verpasste Früchte kosten
   ein Leben, Bomben = sofort vorbei.
4. **Game Over:** **Neustart**, **Startmenü** oder **Quit** per Stift-Dwell wählen.

### Challenge-Modus
Die Challenge dauert **60 Sekunden** oder endet, wenn alle **3 Leben** weg sind (bekannte
Regeln: verpasste Frucht = −1 Leben, Bombe = vorbei, verpasste Bombe ist frei).

- **Richtungsfrüchte** tragen einen **Doppelring und einen Pfeil** (links→rechts,
  rechts→links, oben→unten, unten→oben; die Gegenrichtung ist eine andere Aufgabe).
  Normale Früchte und Bomben gibt es weiterhin, sie gelten wie im klassischen Spiel.
- Gültig ist ein Schnitt, wenn der Stift die Frucht berührt, **schnell genug** ist
  (`CUT_MIN_SPEED`, in Spielfeldbreiten pro Sekunde) und die Richtung höchstens
  `CUT_TOLERANCE_DEG` (30°) vom Pfeil abweicht: **+3 Punkte**, grünes „+3".
- **Falsche Richtung:** die Frucht bleibt, kurz rotes „Falsche Richtung". **Zu langsam:**
  kein Schnitt, bei einem echten Versuch ein oranges „Schneller!". Stillhalten und
  langsames Berühren sind weder Schnitt noch Fehler.
- Nach einem Tracking-Aussetzer beginnt die Bahn neu: wieder auftauchen schneidet nie
  quer über das Spielfeld. Jede Frucht zählt nur einmal.
- Richtung und Pfeil gelten für das **gespiegelte Bild, das du siehst**.
- Am Ende: Punkte und Anzahl erfüllter Richtungsaufgaben.

#### Praktischer Versuch (Grenzwerte begründen)
`CUT_MIN_SPEED` und `CUT_TOLERANCE_DEG` sind **Startwerte**, noch nicht am Gerät
gemessen. Jede beurteilte Frucht schreibt eine Zeile ins Log (nicht pro Frame), zum
Beispiel `Cut ok: direction=right speed=2.10 deviation=8`.

1. Aufgaben vorher festlegen, je Beleuchtung (mindestens zwei, z. B. Tageslicht und
   Kunstlicht): jede der vier Richtungen etwa 10-mal absichtlich richtig schneiden,
   außerdem je 10 absichtlich falsche (Gegenrichtung) und 10 langsame Berührungen.
2. `logs/fruit-ninja.log` vor jedem Durchgang sichern oder leeren, danach
   `python tools/analyze_cuts.py logs/fruit-ninja.log` ausführen.
3. Protokollieren: beabsichtigte Schnitte, davon korrekt akzeptiert, und fälschlich
   akzeptierte (falsche oder langsame Schnitte, die zählten).
4. Der Abstand zwischen dem langsamsten akzeptierten Schnitt und der schnellsten
   langsamen Berührung (bzw. zwischen größter akzeptierter und kleinster abgelehnter
   Abweichung) liefert die Begründung für die Grenzwerte.

| Beleuchtung | Aufgabe | beabsichtigt | korrekt akzeptiert | fälschlich akzeptiert |
|---|---|---:|---:|---:|
| (noch nicht durchgeführt) | | | | |

> Alle In-Game-Auswahlen laufen über den Stift (Dwell), die Outfit-Kachel auch per Maus.
> Tasten: `q` Beenden, `d` Debug-Fenster, `k` nächste Kamera, `z` Greenscreen-Zoom,
> `p` Frame-Zeiten (FPS, Median/P95 je Stufe) im Bild ein-/ausblenden. Dieselben
> Werte stehen alle 10 s in `logs/fruit-ninja.log` und in `logs/perf.csv`.

## Tests (test-case-basiert)
```bash
pip install -r requirements-dev.txt
pytest
```

| Testdatei | Deckt ab |
|-----------|----------|
| `tests/test_geometry.py` | Linie-Kreis-Abstand (Kollision) |
| `tests/test_marker_tracker.py` | Farberkennung Pink/Gelb/Grün + Union, Stiftspitze als Punkt |
| `tests/test_colors.py` | Farbdefinitionen |
| `tests/test_dwell.py` | VR-Dwell-Auswahl (Zeitlogik) |
| `tests/test_fruit.py` | Wurf-Physik: Start unten, Bogen im Bild, Miss beim Fallen |
| `tests/test_blade.py` | Trail, Geschwindigkeit, aktueller Punkt |
| `tests/test_game.py` | Wisch-Schnitt, Bombe, Miss, Spawning, Reset, Kombos |
| `tests/test_swipe.py` | Schnittgeste: schnell schneidet, ruhend/langsam nicht, bei 3 bis 60 FPS gleich |
| `tests/test_difficulty.py` | 3 Leben überall, härter = schneller |
| `tests/test_motion.py` | Bewegungsanalyse der Richtungsschnitte: vier Richtungen, Gegenrichtung, Winkelgrenzen, Tempo, Stillstand, Tracking-Lücke, ungültige Zeitstempel, unterschiedliche Bildraten |
| `tests/test_challenge.py` | Challenge-Spielregeln: Richtungsfrüchte, Punkte, falsche Richtung, nur einmal werten, Timer, Leben, Rundenende |
| `tests/test_cut_log.py` | Auswertung der Schnitt-Einträge aus dem Log |
| `tests/test_perf.py`, `tests/test_perf_loop.py` | Frame-Zeit-Diagnose: Perzentile, Fenster, CSV, Overlay, Stufen in der echten Schleife |
| `tests/test_screen.py` | Bildschirmgröße (Windows/macOS), Canvas im Bildschirmformat |
| `tests/test_main_loop.py` | Die echte Spielschleife headless: Reihenfolge, Moduswechsel, YOLO nur bei Nutzung, eine Gesichtsdetektion pro Frame |
| `tests/test_cameras.py` | Kamerasuche, Auswahl/Fallback, Wechsel, Speichern, Menü-Layout (ohne echte Kamera) |
| `tests/test_highscore.py` | Top-3 je Schwierigkeit, Ranking, Spielername, alte Dateien, defekte Datei |
| `tests/test_face_id.py` | Gesichtsdetektion, Wiedererkennung auf anderem Foto, Gast, Scan im Kreis, Einlernen, Startablauf |
| `tests/test_lightsaber.py`, `tests/test_saber_stability.py` | Konstante Grifflänge, visuelle Glättung, ungefilterte Trefferpunkte, Ausreißerprüfung, zeitbegrenzte Ausfälle, Quellenwechsel, Handwahl mit Hysterese, aktuelle Handüberdeckung und konsistente Lichtfarbe |
| `tests/test_suit.py` | Spieler-Box/Schwerpunkt, Ganzkörper-Region (Kopf/Hände dabei, Stift frei), Stoff hell/rund, Helm (Schale/Visier) + animierter Glanz, Brustpanel mit blinkenden LEDs, Glättung |
| `tests/test_keyboard.py` | Bildschirmtastatur: Layout, Großschreibung, Löschen, Leerzeichen, Länge, echte Tastatur |

## Tuning
Marker/Kamera & allgemeine Konstanten in `config.py`:
- `CAMERA_INDEX` — Standard-Kamera, solange keine im Menü gewählt wurde.
- `MIN_MARKER_AREA` / `MORPH_KERNEL` — Erkennung dünner Stifte / Rauschfilter.
- `DWELL_SECONDS` / `SELECT_RADIUS` — Dauer & Größe der Dwell-Auswahl.
- `COMBO_WINDOW_SECONDS` / `COMBO_MIN` / `COMBO_BONUS_PER_FRUIT` — Kombo-Regeln.
- `CHALLENGE_SECONDS` / `CHALLENGE_DIRECTION_SHARE` / `CHALLENGE_POINTS` — Dauer,
  Anteil der Richtungsfrüchte und Punkte im Challenge-Modus.
- `CUT_MIN_SPEED` / `CUT_TOLERANCE_DEG` / `CUT_WINDOW` / `CUT_MAX_GAP` / `CUT_MAX_SPEED` —
  Mindesttempo (Spielfeldbreiten/s), Winkeltoleranz, Zeitfenster der Richtungsmessung,
  Lückengrenze und Plausibilitätsgrenze für Sprünge.
- `TRACK_SCALE` / `GREEN_SCALE` — Verarbeitungsskala von Stiftsuche und Greenscreen
  (0,5 = halbe Breite/Höhe; `1.0` stellt die volle Auflösung wieder her).
- `YOLO_EVERY_N` / `YOLO_MAX_MASK_AGE` — YOLO-Kadenz und maximales Alter der Maske.
- `PERF_LOG_INTERVAL` / `PERF_CSV` — Frame-Zeit-Diagnose.

Stiftfarben in `colors.py`; schwierigkeitsabhängiges **Tempo** in `difficulty.py`.

## Dateien
| Datei | Inhalt |
|-------|--------|
| `main.py` | Game-Loop, States (FaceScan/NameEntry/Menu/Difficulty/Play/GameOver), Dwell-Auswahl |
| `config.py` | Gemeinsame Konstanten (Kamera, Dwell, Kombos, Highscore) |
| `colors.py` | Feste Stiftfarben Pink/Gelb/Grün/Weiß (HSV + UI-Farbe) |
| `difficulty.py` | Schwierigkeitsgrade (Tempo; immer 3 Leben) |
| `dwell.py` | VR-Dwell-Auswahl (3 s Halten → bestätigt) |
| `marker_tracker.py` | Farb-Segmentierung (eine/mehrere Farben), Tracking |
| `blade.py` | Klingen-Trail + Geschwindigkeit |
| `fruit.py` | Frucht-/Bomben-Projektil-Physik + Zeichnung |
| `game.py` | Spawning, Kollision, Score, Leben, Kombos |
| `heart.py` | Herz-Sprite (parametrische Herzkurve) für die Lebensanzeige |
| `background.py` | Spieler freistellen, Weltraum-Hintergrund (Modi: greenscreen/normal/yolo/off) |
| `suit.py` | Animierter Ganzkörper-Raumanzug (Helm, Visier-Glanz, Brust-LEDs) |
| `yolo_seg.py` | Personensegmentierung (YOLOv8-seg, ONNX via `cv2.dnn`) für den `yolo`-Modus, wird erst bei Nutzung im Hintergrund geladen |
| `perf.py` | Frame-Zeit-Diagnose (Frames/s, Median/P95 je Stufe, Log + CSV) |
| `lightsaber.py` | Stift als Lichtschwert |
| `motion.py` | Bewegungsanalyse (Stiftbahn aus Position und Zeitstempel, Richtung, Tempo) und Schnittentscheidung, ohne Kamera testbar |
| `challenge.py` | Challenge-Modus: Richtungsfrüchte, Timer, Rückmeldung |
| `tools/analyze_cuts.py` | Wertet die Schnitt-Einträge des Logs für den praktischen Versuch aus |
| `cameras.py` | Kameras finden, öffnen, wechseln, Auswahl speichern |
| `highscore.py` | Top-3 je Schwierigkeit mit Spielername (JSON-Persistenz) |
| `face_id.py` | Spielererkennung (YuNet + SFace), Scan im Kreis, Einlernen |
| `keyboard.py` | Bildschirmtastatur für die Namenseingabe per Stift |
| `enroll.py` | Spieler einlernen (`faces/<Name>/`) |
| `sound.py` | Soundeffekte (synthetisiert; Windows: `winsound`, macOS: `afplay`) |
| `logging_config.py` | Logfiles (rotierend, `logs/`) |
| `utils.py` | Geometrie (Linie-Kreis) + Text-HUD |
| `tests/` | pytest-Suite |
