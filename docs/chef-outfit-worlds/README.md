# Koch-Accessoires und passende Comic-Welten

Aus `fruit-ninja-cv` wie bisher `python main.py` starten. Im Startmenü **Outfit**
öffnen, Karte per Klick oder Stift-Dwell auswählen und mit **OK** schließen.

| Outfit | Accessoires / Waffe | Passende Kulisse |
|---|---|---|
| Koch | Hohe französische Kochmütze, Schnauzer, kleine Schulter-Ratte / Kochlöffel | Küche |
| Ritter | Bestehender offener Helm / Schwert | Burghof |
| Astronaut | Bestehender Helm und Anzug / Lichtschwert | Raumstation |
| Ohne Outfit | Echtbild / Stift | Bisheriger Hintergrund |

**Welt: passend / bisher** schaltet die Kulissen um. **Chef-Extras: An / Aus**
schaltet Schnauzer und Ratte gemeinsam, die Mütze bleibt. Beide Einstellungen
werden zusammen mit der Outfitwahl über Neustarts gespeichert. Die Schalter
funktionieren mit Maus und derselben Stift-Dwell-Steuerung wie die Karten.

Die Kulissen erscheinen im Livebild, sobald die bestehende Personenfreistellung
eine Maske liefert. Im Hintergrundmenü **Greenscreen** (grüne Wand) oder **YOLO**
wählen, alternativ im Normalmodus ein leeres Referenzbild aufnehmen. Ohne Maske
wird der Spieler nicht übermalt; die Auswahl erklärt die nötige Freistellung.
Das Hintergrund-Feature muss in `config.py` aktiviert sein. Die Weltwahl ändert
keine Erkennung, Trefferregel, Waffengeometrie oder Spielsteuerung.

![Auswahl](selection.png)
![Koch und Ritter mit passenden Kulissen](outfits.png)
![Drei Comic-Welten](worlds.png)

## Grafiken und Integration

Sechs neue PNGs liegen in `fruit-ninja-cv/outfit_assets/`. Sie wurden einmalig mit
dem eingebauten `image_gen.imagegen`-Werkzeug generiert. Exakte Prompts und
Transparenzeinstellungen: `chef-world-generation.json` im selben Assetordner.
Die drei Accessoires haben echtes Alpha, die Kulissen sind deckend. Die Ratte
ist ein eigenständiges Design ohne Filmfigur oder Markenlogos. Zur Laufzeit
werden nur lokale Dateien geladen, ohne neue Modell- oder Paketabhängigkeit.

Die hohe Mütze sitzt mit dem Kopfband an der Stirn und folgt dem vorhandenen
Kopf-Filter. Ihr sichtbarer Körper ist auf 1,8 Gesichtshöhen begrenzt. Der Schnauzer
liegt unter der erkannten Pose-Nase; ohne passenden Nasenpunkt wird die Position
aus dem Gesichtsrechteck geschätzt. Augen und restliches Gesicht bleiben echt.
Die Ratte sitzt an der im Bild linken Schulter. Ohne Pose ist ihre Position eine
Gesichtsschätzung; mit Pose, aber ungültigen Schulterpunkten wird sie ausgeblendet.
Ein längerer Kopfverlust/Quellenwechsel blendet alle Chef-Accessoires aus. Der
aktuelle Stift wird nach den Grafiken aus dem Originalbild wiederhergestellt.
Kulissen werden proportional zugeschnitten, nicht verzerrt. Quellen/Zielgrößen
und Accessoires sind begrenzt gecacht; kein per-Frame-Dateizugriff im Normalbetrieb.

## Reproduktion und Prüfung

```console
cd fruit-ninja-cv
python tools/preview_outfits.py
python -m pytest tests/test_chef_worlds.py tests/test_outfits.py
python -m pytest
```

Die Bilder verwenden synthetische Körper und das bereits im Projekt freigegebene
NASA-Porträt aus `tests/data`, keine Webcamaufnahmen. Visuell geprüft wurden Sitz
der Mütze, Gesicht/Schnauzer, Schulter-Ratte, Menü und alle drei Kulissen.
Tests prüfen Gesichtserhalt außerhalb des Schnauzers, Schulteranker/Kopfverlust,
gespeicherte Schalter, Menüziele sowie tatsächliche Menübedienung und
Kulissenwechsel/Spielererhalt durch die headless Spielschleife. Bestehende Tests
für Stift, Outfit-Dwell, Quellwechsel, Waffen und Spiellogik bleiben aktiv.

Warmmessung: Windows/Python 3.13, OpenCV 4.13.0, ein Thread, 960×720,
100 Iterationen einschließlich Bildkopie, Kopf-/Accessoire- und Waffenrendering.
Rohwerte: `measurements.json`. Die Messung enthält weder Kamera, Inferenz,
Kulissen-Compositing noch Anzeige und ist **keine Live-FPS-Messung**.

Keine echte Webcam wurde gestartet. Noch live prüfen: verschiedene Gesichter,
Abstände und Kopfneigungen, Schultern am Bildrand, kurze Tracking-Ausfälle,
Verdeckungen mit Händen/Stift und Maskenränder vor allen drei Kulissen.
Schnauzerposition ohne Gesichtslandmarken und Schulterposition ohne Pose bleiben
Schätzungen; extreme seitliche Ansichten und Verdeckungen werden nicht als
dreidimensionale Szene rekonstruiert. Die Mütze kann am oberen Bildrand abgeschnitten
werden; etwas Platz über dem Kopf lassen.
