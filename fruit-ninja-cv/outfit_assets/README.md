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

Laden maximal 512 Pixel an der langen Seite, höchstens vier gecachte Sprites.
Alle Assets werden lokal genutzt. Generierung ist kein Bestandteil des Spielstarts.
