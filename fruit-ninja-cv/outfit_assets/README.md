# Comic-Outfit-Grafiken

Einmalig am 17.12.2026 mit dem eingebauten `image_gen.imagegen`-Werkzeug erzeugt.
Stilvorlage war die visuell geprüfte bestehende Comic-Frucht `fruit_assets/apple.png`:
dicke dunkle Konturen, kräftige flächige Farben, einfache Glanzlichter.

- `knight-helmet.png`: offener Ritterhelm mit echter transparenter Gesichtsöffnung.
- `knight-sword.png`: vollständiges Comic-Schwert.
- `chef-hat.png`: weiße Kochmütze ohne eingebauten Kopf.
- `chef-spoon.png`: hölzerner Comic-Kochlöffel.

Keine Gesichter oder Personen sind Bestandteil dieser Grafiken. Die Bilder haben
echtes RGBA-Alpha; keine chromakey-farbigen Hintergründe werden entfernt. Originale
werden hier unverändert eingebunden. Die Waffen erhielten zusätzlich einen
Imagegen-Edit gegen äußeren Farbschein. Unsichtbare RGB-Werte bei Alpha=0 werden
bei der vormultiplizierten Laufzeit-Skalierung vollständig ignoriert.

Die genaue Promptfolge einschließlich dieser Edits steht in `generation.json`.
`anchors.json` speichert normierte Gesicht-/Griff-/Spitzenanker, beim Ritterhelm
an der tatsächlich erzeugten Öffnung geprüft. Grafikherkunft: für dieses Projekt
KI-generiert; keine externen Marken, Logos oder heruntergeladenen Charaktere.
Keine neue Freigabe fremder Bildrechte oder exklusive Urheberschaft wird behauptet.

## Koch- und Welten-Erweiterung

Weitere einmalige Generierung am 17.12.2026 im gleichen Comicstil:

- `chef-hat-tall.png`: erste hohe französische Kochmütze, als Edit-Quelle erhalten.
- `chef-moustache.png`: geschwungener brauner Schnauzer, transparent.
- `shoulder-rat.png`: eigenständige kleine Comic-Ratte, transparent; kein Filmcharakter.
- `world-kitchen.png`, `world-castle.png`, `world-space.png`: vollständig deckende
  Kulissen für Koch, Ritter und Astronaut, mit freier Spielfeldmitte.

Die exakten sechs Prompts und Transparenzeinstellungen stehen in
`chef-world-generation.json`. Die drei Accessoires sind separate RGBA-Dateien
ohne eingebautes Gesicht. Die ursprüngliche Mütze bleibt als Quelldatei erhalten.

Proportionskorrektur: `chef-hat-balanced.png` ist die neu generierte, kürzere und
leicht breitere Variante; `knight-helmet-compact.png` hat eine größere Öffnung,
kleineren Kamm und kürzeren Kinnschutz. Beide ersetzen die vorherigen Grafiken
im Katalog. Sie wurden als separate transparente Imagegen-Edits erzeugt, ohne
nachträgliche Retusche der Quelldateien. Prompts: `headwear-proportions-generation.json`.
Normierte Öffnungsmaße bzw. Kopfbandanker liegen in `anchors.json`.

Aktuelle Ritter-/Kochwaffen-Variante: `knight-helmet-visor.png` ersetzt den offenen
Helm, `chef-knife.png` ersetzt den Kochlöffel im Katalog. Beide wurden neu im
gleichen Comicstil generiert und erhielten einen Imagegen-Edit für das Alpha-Matte.
Der Helm enthält genau einen transparenten Sehschlitz, keine eingebauten Augen;
Metallplatte und Lüftungsdetails sind deckend. `anchors.json` trennt Augenanker
und Schlitzgröße vom Gesichtsmaß für die Skalierung. Beim Messer sind Spitze,
Griffzentrum und Griffbreite kalibriert. Die genaue Promptfolge steht in
`visor-knife-generation.json`. Alte Varianten bleiben als Quellen erhalten.

Laden maximal 512 Pixel an der langen Seite, höchstens acht gecachte Sprites.
Kulissen werden separat einmal geladen und proportional auf die Zielgröße
zugeschnitten; bis zu sechs Zielbilder werden gecacht.
Alle Assets werden lokal genutzt. Generierung ist kein Bestandteil des Spielstarts.
