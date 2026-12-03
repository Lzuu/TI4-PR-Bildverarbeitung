# Lichtschwert

Dateien: `lightsaber.py`, `saber_art.py`, `blade.py`. Tests: `test_lightsaber.py`,
`test_saber_art.py`, `test_saber_stability.py`. Das Lichtschwert ist die **Darstellung** des
Stifts; **geschnitten wird mit den unveränderten Live-Messungen des Stifts** (`Blade`), nicht mit
dem Lichtschwert. Ein gehaltener oder geglätteter Punkt gelangt nie in die Spiellogik.

## Aufbau

Ein `Saber` besteht aus drei Punkten: `tip` (Klingenspitze), `hilt_top` (Klingenende,
Griffanfang) und `hilt_bottom` (Griffende). Die Klinge läuft von der Spitze bis zum Griff, der
Griff liegt an der Hand.

`SaberTracker.update(tip, skin, face, hands, now, source)` berechnet pro Bild das Schwert. Es
nutzt **echte Zeitstempel** (`now`); ohne sie läuft es deterministisch mit `REF_FPS`.

## Spitze

Die gezeichnete Spitze dämpft kleines Zittern: Bewegt sich der Stiftpunkt weniger als
`12 × SCALE` px, wird er mit Zeitkonstante 55 ms nachgezogen, **aber höchstens `3 × SCALE` px**
vom gemessenen Punkt entfernt gehalten. Eine größere Bewegung wird ohne Dämpfung übernommen. So
bleibt die Spitze maximal 3 px (mal Skala) neben dem wirklichen Stift.

## Griff an der Hand

**Hand 1: Handschuh des Anzugs (bevorzugt).** `glove_grips` nimmt die Handschuhteile, die der Anzug
in **diesem** Bild gezeichnet hat, und setzt den Griffpunkt auf die **Handfläche**
(`SABER_GLOVE_GRIP = 0,45` der Strecke vom Handgelenk zu den Fingerspitzen). Das nutzt die Pose, die
der Anzug ohnehin berechnet, ohne zusätzliche Inferenz.

- **Welcher Handschuh:** der nächste innerhalb von `SABER_HAND_RADIUS = 220 × SCALE` um die
  Spitze. Die andere Hand übernimmt erst, wenn sie **deutlich näher** ist (unter
  `SABER_HAND_SWITCH = 0,7` des Abstands der aktuellen) **und** das für `SABER_HAND_SWITCH_SECONDS =
  0,1 s` anhält. Eine zweite, vorbeiziehende Hand nimmt das Schwert also nicht mit.
- **Versatz Stift→Griff:** Er wird zeitlich geglättet (Zeitkonstante 55 ms, höchstens
  `5 × SCALE` px Abstand zum Ziel). Ein **Ausreißer** (Abweichung über `70 × SCALE + 2 × Verschiebung
  der Spitze`) wird nur übernommen, wenn er mindestens 0,05 s anhält. Bis dahin bleibt das letzte
  Schwert stehen und wird mit der Spitze mitverschoben. Ein Versatz, der länger als 0,35 s nicht
  bestätigt wurde, wird verworfen.
- **Richtung und Länge:** Die Richtung wird nur aktualisiert, wenn der Griff mindestens
  `max(12 × SCALE, 0,4 × Grifflänge)` von der Spitze entfernt ist (steht der Stift auf die Kamera zu,
  liefert er keine verlässliche Achse). Die Klingenlänge ist der Abstand abzüglich der halben
  Grifflänge, begrenzt auf 60 bis 320 px (mal Skala).

**Hand 2: Hautfarbe (Rückfall).** Fehlt der Handschuh länger als `SABER_GRIP_HOLD = 0,15 s`
(Pose weg, kein Anzug):

- `skin_mask`: YCrCb-Bereich `(0, 133, 77)` bis `(255, 173, 127)` auf halber Auflösung (vier Mal
  weniger Pixel), auf dem **Originalbild**, also auch, wenn der Anzug die Hand als Handschuh zeigt.
  Kleidung in Hauttönen zählt mit (bekannte Grenze). Die Maske wird nur berechnet, wenn sie
  gebraucht wird (`skin` ist aufrufbar).
- `find_hand`: nächster Hautfleck zur Spitze (nach dem nächsten Pixel), mindestens
  `400 × SCALE²` px groß, innerhalb des Suchradius. Flecken, deren Mitte im **Gesichtskasten**
  liegt (leicht vergrößert), werden ignoriert. Das Ergebnis ist der Mittelpunkt des Teils, der
  höchstens `80 × SCALE` px hinter dem nächsten Pixel liegt, damit eine Hand an einem nackten Arm
  nicht in die Mitte des Arms wandert.
- Die Hand muss **unter** der Spitze liegen; die Neigung ist auf **75°** zur Senkrechten begrenzt
  (Haut über der Spitze, z. B. das Gesicht, ist nie die Hand).
- **Richtung:** Exponentielle Glättung. Eine große Änderung (über 45°) wird nur übernommen, wenn sie
  mindestens `confirm_frames = 4` Bildzeiten anhält (Ausreißer-Filter). Fehlt die Hand, **dreht sich
  das Schwert nicht von selbst**.

Jedes Mal, wenn sich die Handquelle (Handschuh/Haut) dauerhaft ändert, steht **einmal** eine
Logzeile (nie pro Bild).

## Kurze Ausfälle und Wechsel

- **Stift kurz weg:** Das letzte Schwert wird bis `SABER_MARKER_HOLD = 0,12 s` weitergezeichnet und
  blendet über `visibility` aus (rein visuell; ohne Stift wird nie geschnitten). Danach wird alles
  zurückgesetzt.
- **Quellenwechsel** (Kamera, Modus) oder rückwärts laufende Zeit setzen das Schwert zurück.

## Zeichnen (`draw_saber`)

Aufgerufen mit dem Schwert, optional einer Handüberlagerung (`occlusion`) und einer Deckkraft
(`opacity`, unter 1 beim Ausblenden nach kurzem Stiftverlust).

- **Klinge** (`_draw_weapon`): ein einziger kontrollierter **Halo**. `_add_glow` addiert eine
  weichgezeichnete Linie (additives Licht, Dicke 18, Unschärfe 5, jeweils mal `SCALE`) in der Farbe
  `SABER_COLOR` (**Cyan**, unabhängig von der Stiftfarbe), darüber eine cyanfarbene Linie (Dicke 14)
  und ein **weißer Kern** (Dicke 8). Das Glühen wird auf halber Auflösung gerechnet (ab Unschärfe 20 auf
  einem Viertel, #61). Zeigt der Stift auf die Kamera und liegt die Spitze im Griff, wird die Klinge
  nicht gezeichnet (Skalarprodukt der Achsen).
- **Griff:** das Metallmaterial aus `weapon_assets/laser-sword.png` (`saber_art.py`), entlang der
  aktuellen Achse gestreckt. Das eingebrannte Licht des Bildes wird bewusst nicht benutzt, weil es
  beim Strecken eine rechteckige Farbfläche ergab (#89). Fehlt das Bild, greift eine einfache
  gezeichnete Darstellung (dunkler Griff mit Rillen, Ring am Klingenende, Kappe am Griffende).
- **Hand über dem Griff:** Damit das Schwert „in der Hand“ liegt, sichert `_grip_patch` vor dem Zeichnen
  ein **schmales, leicht gekrümmtes Fingerband** quer zur Griffachse aus dem bereits gerenderten Bild
  (drei Streifen im Abstand von 4 px entlang des Griffs, höchstens ±12 px zur Seite). Nach dem Zeichnen
  des Schwerts werden diese Pixel wieder darübergelegt, **aber nur dort, wo der aktuelle Handschuh
  (`glove_occlusion`) ist**: Hintergrundpixel verdecken den Griff nie. Der Handschuh zählt nur, wenn die
  Griffmitte höchstens `12 × SCALE` px von seinem Griffpunkt entfernt ist. Zusätzlich fällt ein sehr
  schwacher Kontaktschatten (10 %) auf die Handpixel. Das ist eine bewusst vorsichtige
  Überlagerung und keine Rekonstruktion der Fingerhaltung.
- **Ausblenden:** Bei `opacity < 1` wird der Bereich um das Schwert vorher gesichert und danach mit
  dieser Deckkraft zurückgemischt.
