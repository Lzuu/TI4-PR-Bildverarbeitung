# Freistellung und Compositing

Dateien: `background.py`, `yolo_seg.py`, `async_perception.py`. Tests: `test_background.py`,
`test_yolo_seg.py`. Ziel: eine **Maske** (uint8, Spieler = 255, Hintergrund = 0) und das Bild
des Spielers vor einem Weltraum-Hintergrund.

Hintergrundmodi (Reihenfolge beim Durchschalten): `greenscreen`, `normal`, `yolo`, `off`.

## Modus `greenscreen` (Chroma-Key)

`greenscreen_mask` erkennt **die grüne Wand** und nimmt alles andere als Spieler:

1. Zwei billige Detektoren werden per ODER verbunden (`_green_backdrop`):
   - **HSV-Bereich** `GREEN_LOWER_HSV (30, 35, 25)` bis `GREEN_UPPER_HSV (95, 255, 255)`;
   - **Grün-Dominanz:** `G − max(B, R) ≥ GREEN_DOMINANCE = 18` (gesättigte Subtraktion).
     Sie ist unabhängig von der Helligkeit und fängt dunkles oder ausgewaschenes Grün, das aus
     dem HSV-Kasten fällt.
2. **Schließen** der Hintergrundmaske (vereinzelte Nicht-Grün-Punkte im Feld werden
   verschluckt).
3. **Invertieren:** Spieler = nicht Hintergrund.
4. **Öffnen** (verstreute Fremdpixel weg) und kleine Komponenten verwerfen
   (`BG_MIN_BLOB_FRAC = 0,3 %` der Fläche, `_drop_small_blobs`).

Die Silhouette wird **nicht gefüllt**: grüne Flächen, die der Spieler einschließt (verschränkte
Arme), bleiben Hintergrund. Auf verkleinertem Bild (`GREEN_SCALE = 0,5`) wird mit `INTER_LINEAR`
hochskaliert und neu geschwellt, damit die Kanten nicht blockig werden.

## Modus `normal` (Referenzbild)

`foreground_mask` vergleicht das Bild mit einem **Bild der leeren Wand**:

1. Referenz entsteht mit Taste `b` (Countdown `BG_COUNTDOWN_SECONDS = 3 s`, Spieler aus dem Bild).
2. `absdiff(Bild, Referenz)` → Graustufen → Schwelle `BG_DIFF_THRESHOLD = 30`.
3. Morphologie (Öffnen, Schließen) und **`_fill_silhouette`**: äußere Konturen werden gefüllt
   gezeichnet, damit innere Löcher (ein Gesicht, das mit der Wand verschmilzt) zugehen, und kleine
   Flecken fallen weg. Das ist der Unterschied zum Greenscreen.

## Modus `yolo` (Personenmaske)

`yolo_seg.py` nutzt **YOLOv8n-seg** über `cv2.dnn` (ONNX, kein PyTorch). Das Modell wird beim
ersten Bedarf geladen (`LazySegmenter`, Hintergrund-Thread) und per SHA-256 geprüft.

**Vorverarbeitung:** `_letterbox` skaliert das Bild in ein Quadrat von `YOLO_INPUT = 320` px
(grauer Rand 114, Seitenverhältnis bleibt), `blobFromImage` mit Faktor 1/255 und RGB-Tausch.

**Ausgaben:**

- `output0` `(1, 116, A)`: je Ankerpunkt 4 Boxwerte (Mitte, Breite, Höhe), 80 Klassenwerte
  (Person = Klasse 0) und 32 Maskenkoeffizienten.
- `output1` `(1, 32, gh, gw)`: 32 Masken-Prototypen.

**Decodieren (reine Funktionen, ohne Modell testbar):**

1. `person_detections`: Ankerpunkte mit Personenwert ≥ `YOLO_CONF = 0,4`; Mitte-Box → Ecke-Box.
2. `nms`: Nicht-Maximum-Unterdrückung (`cv2.dnn.NMSBoxes`, IoU 0,5).
3. `person_mask` je Treffer: `sigmoid(Koeffizienten @ Prototypen)`, auf Eingabegröße skaliert,
   auf die Box begrenzt, mit `YOLO_MASK_THRESH = 0,5` geschwellt.
4. `assemble_mask`: Vereinigung aller Personen. Danach den Letterbox-Rand abschneiden und mit
   `INTER_NEAREST` auf die Bildgröße bringen.

**Takt (`BodySegmenter`):** Inferenz nur jedes `YOLO_EVERY_N = 3`-te Bild, dazwischen wird die
letzte Maske wiederverwendet. Die Maske ist aber höchstens `YOLO_MAX_MASK_AGE = 0,1 s` alt;
darüber wird früher neu gerechnet, **aber nur wenn eine Inferenz billig ist** (höchstens die
Hälfte der Altersgrenze), sonst würde jede zusätzliche Inferenz das Bild weiter verlangsamen
(Rückkopplung). Eine neue **Quelle** erzwingt eine frische Inferenz. Ein Fehler schaltet YOLO
dauerhaft ab (`failed`), einmal geloggt (CR-09).

Im Spiel läuft die Inferenz im Arbeitsthread; `AsyncSegmenter` gibt dem Hauptthread das letzte
fertige Ergebnis und blendet es aus, wenn es zu alt ist
([Nebenläufigkeit](Tech-Nebenlaeufigkeit-und-Leistung)).

## Compositing (`composite_space`)

Der Weltraum-Hintergrund steht dort, wo die Maske 0 ist; der Spieler bleibt, wo sie gesetzt ist.

- Ohne Weichzeichnung: `cv2.copyTo(space, nicht(maske), frame)`, direkt im Bild und viel
  billiger als `np.where` über das ganze Bild.
- Mit `feather > 0` (im Spiel 1,5 px bei Anzug): zuerst wie oben, dann nur im **Rechteck der
  Maske** (plus 1 px Nullrand) eine `distanceTransform` und ein `blendLinear` mit Gewicht
  `min(Abstand / feather, 1)`. Das ergibt nach innen weich auslaufende Kanten, ohne den Spieler
  ins Hintergrundbild hinein zu vergrößern. Außerhalb des Rechtecks ist das Gewicht 0, das Bild ist
  dasselbe wie bei einer Mischung über das ganze Bild (PERF-11, #58).
