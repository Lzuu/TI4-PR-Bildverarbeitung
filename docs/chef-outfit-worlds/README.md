# Koch-Accessoires und passende Comic-Welten

Aus `fruit-ninja-cv` wie bisher `python main.py` starten. Im Startmenü **Outfit**
öffnen, Karte per Klick oder Stift-Dwell auswählen und mit **OK** schließen.

| Outfit | Accessoires / Waffe | Passende Kulisse |
|---|---|---|
| Koch | Hohe französische Kochmütze, Schnauzer, kleine Schulter-Ratte / Küchenmesser | Küche |
| Ritter | Kompakter Helm mit geschlossenem Gesichtsschutz und Sehschlitz / Schwert | Burghof |
| Astronaut | Bestehender Helm und Anzug / Lichtschwert | Raumstation |
| Ohne Outfit | Echtbild / Stift | Bisheriger Hintergrund |

**Welt: passend / bisher** schaltet die Kulissen um. **Chef-Extras: An / Aus**
schaltet Schnauzer und Ratte gemeinsam, die Mütze bleibt. Beide Einstellungen
werden zusammen mit der Outfitwahl über Neustarts gespeichert. Die Schalter
funktionieren mit Maus und derselben Stift-Dwell-Steuerung wie die Karten.

Die Kulissen erscheinen im Livebild, sobald die bestehende Personenfreistellung
eine Maske liefert. Seit der Menüvereinfachung #153 steht der Modus in
`config.BG_MODE`: `greenscreen` (grüne Wand, Standard) oder `yolo` wählen,
alternativ im Normalmodus mit Taste `b` ein leeres Referenzbild aufnehmen. Ohne Maske
wird der Spieler nicht übermalt; die Auswahl erklärt die nötige Freistellung.
Das Hintergrund-Feature muss in `config.py` aktiviert sein. Die Weltwahl ändert
keine Erkennung, Trefferregel, Waffengeometrie oder Spielsteuerung.

![Auswahl](selection.png)
![Koch und Ritter mit passenden Kulissen](outfits.png)
![Kopfbedeckungen bei drei Gesichtsgrößen](head-fit.png)
![Drei Comic-Welten](worlds.png)

## Grafiken und Integration

Sechs neue PNGs liegen in `fruit-ninja-cv/outfit_assets/`. Sie wurden einmalig mit
dem eingebauten `image_gen.imagegen`-Werkzeug generiert. Exakte Prompts und
Transparenzeinstellungen: `chef-world-generation.json` im selben Assetordner.
Die drei Accessoires haben echtes Alpha, die Kulissen sind deckend. Die Ratte
ist ein eigenständiges Design ohne Filmfigur oder Markenlogos. Zur Laufzeit
werden nur lokale Dateien geladen, ohne neue Modell- oder Paketabhängigkeit.
Zwei weitere Imagegen-Edits korrigieren die Proportionen:
`chef-hat-balanced.png` und `knight-helmet-compact.png`. Exakte Prompts/Referenzen
und Kalibrierung stehen in `headwear-proportions-generation.json`. Frühere Grafiken
bleiben als Quellen erhalten. Die Mütze bleibt die korrigierte Variante.
Der Katalog verwendet inzwischen `knight-helmet-visor.png` und `chef-knife.png`:
neu generierter Ritterhelm mit heruntergelassenem Gesichtsschutz und neu
generiertes Küchenmesser statt Kochlöffel. Prompts einschließlich Alpha-Edit und
Ankerkalibrierung stehen in `visor-knife-generation.json`.

Die hohe Mütze sitzt mit dem Kopfband an der Stirn und folgt dem vorhandenen
Kopf-Filter. Ihr sichtbarer Körper ist auf 1,3 statt 1,8 Gesichtshöhen begrenzt,
die Breite beträgt 1,76 statt 1,65 Gesichtsbreiten (etwa 7 % mehr). Das Kopfband
hat einen expliziten Anker am unteren Rand. Beim Ritterhelm wird die Schale anhand
eines separaten Gesichtsmaßes skaliert. Der transparente Sehschlitz (Quellpixel
373/618, 534×76 in 1283×1226) ist nur der Augenanker; seine geringe Höhe wird
nicht auf eine ganze Gesichtshöhe gestreckt. Zwei gültige Pose-Augenpunkte
innerhalb des aktuellen Gesichts bestimmen die Schlitzmitte. Sonst folgt sie
einer mit dem Kopf gedrehten Schätzung bei 38 % Gesichtshöhe. Nur unter der
transformierten Schlitzmaske werden aktuelle Original-Kamerapixel restauriert;
Metallplatte und gemalte Lüftungsschlitze verdecken Nase, Mund und Kinn.
Der Schnauzer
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
Tests prüfen Gesichtserhalt beim Koch, echte Augen und verdeckten unteren
Gesichtsbereich beim Ritter, Schulteranker/Kopfverlust,
gespeicherte Schalter, Menüziele sowie tatsächliche Menübedienung und
Kulissenwechsel/Spielererhalt durch die headless Spielschleife. Bestehende Tests
für Stift, Outfit-Dwell, Quellwechsel, Waffen und Spiellogik bleiben aktiv.
18 weitere Kombinationen aus drei Gesichtsgrößen, drei Neigungen und beiden
Kopfbedeckungen prüfen Materialproportionen, Kinnunterkante und Augenanker.
Ein zusätzlicher Test prüft Pose-Augenverankerung und die auf den Sehschlitz
beschränkte Kamerarestaurierung. Küchenmesser-Griff/Spitze werden mit denselben
Transformationstests wie die bisherige Kochwaffe geprüft; Treffer bleiben an der
Stiftspitze gebunden.

Warmmessung: Windows/Python 3.13, OpenCV 4.13.0, ein Thread, 960×720,
100 Iterationen einschließlich Bildkopie, Kopf-/Accessoire- und Waffenrendering.
Rohwerte: `measurements.json`. Die Messung enthält weder Kamera, Inferenz,
Kulissen-Compositing noch Anzeige und ist **keine Live-FPS-Messung**.

Keine echte Webcam wurde gestartet. Noch live prüfen: verschiedene Gesichter,
Abstände und Kopfneigungen, Schultern am Bildrand, kurze Tracking-Ausfälle,
Verdeckungen mit Händen/Stift und Maskenränder vor allen drei Kulissen.
Schnauzerposition ohne Gesichtslandmarken und Schulterposition ohne Pose bleiben
Schätzungen. Auch die Augenhöhe im Ritterhelm wird ohne gültige Pose geschätzt;
der schmale Schlitz kann bei ungewöhnlichen Gesichtsboxen Augen anschneiden.
Extreme seitliche Ansichten und Verdeckungen werden nicht als
dreidimensionale Szene rekonstruiert. Die Mütze kann am oberen Bildrand abgeschnitten
werden; etwas Platz über dem Kopf lassen.
