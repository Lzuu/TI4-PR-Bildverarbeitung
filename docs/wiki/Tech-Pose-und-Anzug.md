# Pose und Raumanzug

Dateien: `pose_tracking.py`, `smoothing.py`, `suit.py`, `suit_rig.py`, `async_perception.py`.
Tests: `test_pose_tracking.py`, `test_pose_models.py`, `test_smoothing.py`, `test_suit.py`,
`test_suit_rig.py`, `test_suit_perf.py`, `test_suit_timings.py`.

## Pose-Netz (`PoseEstimator`, BlazePose)

Zwei ONNX-Modelle (OpenCV Model Zoo): ein **Personendetektor** und das **Landmarken-Netz**
mit 33 Körpergelenken.

1. `find_player(mask)` bestimmt Kontur und Box des Spielers aus der Maske.
2. Der Detektor liefert ein **orientiertes Rechteck** (`oriented_crop` aus Hüft- und
   Körperpunkt). Er läuft nur, wenn noch keine Region bekannt ist. Danach wird die Region aus den
   **Hilfs-Landmarken** (Punkte 33 und 34 der Ausgabe) für das nächste Bild abgeleitet und mit
   der Mittelpunktsbewegung der Spielerbox nachgeführt. Das spart den teuren Detektor.
3. Das Bild wird per `warpAffine` auf **256×256** gebracht, als Float-RGB in **NHWC** (nicht
   `blobFromImage`/NCHW) ins Netz gegeben.
4. Ausgaben: 195 Werte (39 Punkte × 5: x, y, z, Sichtbarkeit, Präsenz; die ersten 33 sind
   Gelenke) und ein Gesamt-Konfidenzwert. Unter `POSE_CONFIDENCE = 0,5` verwirft das Programm die Region.
   Die **Konfidenz eines Gelenks** ist das Minimum aus Sigmoid(Sichtbarkeit) und Sigmoid(Präsenz).
5. `decode_landmarks` rechnet die Punkte mit der **inversen Matrix** in Bildkoordinaten zurück.
   Gelenke außerhalb des Bildes bekommen Konfidenz 0.

Ein Fehler (`cv2.error`, `ValueError`) schaltet die Pose **einmalig ab** („limited suit
fallback“); der Anzug fällt dann auf Stoff und Helm zurück.

## Verfolgung zwischen den Inferenzen (`PoseTracker`)

Die Netzinferenz ist zu langsam für jedes Bild (30 bis 36 ms, alle `POSE_INTERVAL = 0,1 s`).
Dazwischen wird die Pose verfolgt:

- **Frisches Ergebnis:** Im Spiel liefert der Inferenz-Worker das Ergebnis eines früheren Bildes.
  Es wird nur übernommen, wenn es höchstens eine **Altersgrenze** alt ist
  (`FramePace.budget(POSE_MAX_AGE = 0,2 s, 3 Bilder, Deckel 1 s)`; bei niedriger Bildrate wächst
  die Grenze mit, damit nicht jede Pose verworfen wird, #88). Nur ein **verifiziertes**
  Netzergebnis erneuert das Alter.
- **Optischer Fluss** (`calcOpticalFlowPyrLK`, Fenster 21×21, 3 Pyramidenebenen) folgt den
  Gelenken von Bild zu Bild. Gelenke, die der Fluss verliert (Fehler ≥ 35), bleiben höchstens
  `POSE_JOINT_HOLD = 0,15 s` an ihrem letzten Ort und verschwinden dann.
- **Sichtbarkeit mit Hysterese (#101):** Die Konfidenz wird zeitlich tiefpassgefiltert
  (Zeitkonstante `POSE_VISIBILITY_TAU = 0,1 s`). Ein Gelenk erscheint ab `POSE_SHOW_ABOVE = 0,5`
  und verschwindet erst unter `POSE_HIDE_BELOW = 0,3`, damit ein Wert an der Schwelle nicht flackert.
- **Zurücksetzen:** bei neuer Quelle, geänderter Bildgröße, verschwundenem Spieler oder einem
  Sprung des Spielermittelpunkts um mehr als das 0,65-Fache der größeren Seite der Box.
- **One-Euro-Filter (#100, `smoothing.py`):** Die ausgegebene Pose wird gefiltert, `current` (die
  Basis des optischen Flusses) bleibt ungefiltert. Der Filter ist ein Tiefpass, dessen
  Grenzfrequenz mit der Geschwindigkeit steigt: ein ruhendes Gelenk wird stark geglättet, ein
  schneller Armschwung kaum verzögert. Die Geschwindigkeit wird in **Körpergrößen pro Sekunde**
  gemessen (nicht in Pixeln), die Parameter hängen also nicht vom Abstand zur Kamera ab:
  `POSE_FILTER_MIN_CUTOFF = 0,3 Hz`, `POSE_FILTER_BETA = 10`, `POSE_FILTER_D_CUTOFF = 1 Hz`.
  Die Glättung nutzt die echte Zeit zwischen den Proben. Ein Gelenk, das gerade nicht gezeigt
  wurde, beginnt neu und gleitet nicht vom Verlustort herein.

## Raumanzug (`SuitRenderer.render`)

Der Anzug ist ein **gegliedertes 2,5D-Rig** aus acht PNG-Teilen, keine Stoffsimulation. Die
Reihenfolge je Bild:

1. **Komponente und Maske** (`_component`): die größte Spielerkontur, wirkliche Löcher bleiben.
2. **Kopf** (`_head`): Gesichtsbox aus der Erkennung, oder aus den Augenpunkten der Pose, kalibriert
   am Verhältnis zur letzten Erkennung. Kleine Größenänderungen (unter 18 %) werden mit 0,6/0,4
   geglättet. Ein Kopf, der nicht mehr gemessen wird, verschwindet nach 0,12 s. **Ohne Pose und ohne
   Kopf** wird das echte Bild des Spielers wiederhergestellt: nie ein geratener Helm oder ein
   weiß übermaltes Gesicht.
3. **Stoffbereich:** Spielerrechteck (plus `PLAYER_PAD = 50 px`) ohne Gesichtsellipse (oder
   ohne alles über den Schultern, wenn kein Gesicht bekannt ist) und ohne den Stift (`keep`).
4. **Stoff-Unterbau** (`suit.paint_fabric`): halbe Auflösung; Helligkeit nach Abstand zum Rand
   (Rand dunkel, Mitte hell, Nachschlagetabelle über `distanceTransform`), dazu ein wenig der
   echten Falten (`gray − Gauß(σ 6)`, auf ±30 begrenzt, Stärke 0,3), leicht kühles Weiß
   (B×0,94, G×0,97) und eine dünne dunkle Kontur.
5. **Körpermaß** (`body_scale`): eine gemeinsame Anzugsbreite aus Schultern und Querschnitten des
   Rumpfes, zeitlich stabil (`SUIT_SIZE_TAU = 0,15 s`, #102). Links und rechts werden nie
   unabhängig skaliert.
6. **Teile als Befehle mit Schicht:** Oberschenkel (0), Schienbein (1), Stiefel (2), Rumpf (10),
   Oberarm (8), Unterarm (40), Handschuh (45); die Breiten sind Faktoren der Körperbreite (z. B.
   Oberarm 0,504, Unterarm 0,486, Handschuh 0,495). Jeder Teil wird per
   **Affintransformation** entlang des Knochens ausgerichtet (`segment_transform`), der Rumpf per
   **Perspektivtransformation** aus vier Punkten (Schultern und Taille, die Taille wird an den
   Körper angepasst und zeitlich geglättet). Ein **fernerer Arm** geht mit Hysterese
   (`SUIT_ARM_BEHIND_ABOVE`/`SUIT_ARM_FRONT_BELOW`) hinter den Rumpf, damit ein verrauschtes
   Tiefensignal die Schicht nicht flippt.
7. **Zuschneiden** (`clip_masks`): Teile werden nur innerhalb des Spielers **plus einem Rand nach
   außen** gezeichnet (Rumpf bis 18 px, Ärmel und Handschuhe bis 48 px, abhängig von der
   Körperbreite), damit die gepolsterten Ärmel etwas über die Silhouette hinausragen. In
   **eingeschlossene Hintergrundlöcher** (z. B. zwischen verschränkten Armen) reicht der Rand
   nie. Ohne Körpermaß genügt eine weiche Innenkante (`_soft_inner_clip`).
8. **Zeichnen in zwei Durchgängen:** Schichten unter 40, dann der **Helm**, dann Schichten ab 40
   (Unterarme und Handschuhe dürfen den Helm verdecken).
9. **Stift wiederherstellen:** die Stiftpixel werden aus dem Original zurückkopiert.

### `alpha_over`

Sprites sind **vormultipliziert** (uint8), das vermeidet schwarze Säume beim Interpolieren. Pro Teil
wird nur die benötigte Region (`_warp_roi`: Rechteck des verzerrten Teils) mit `warpAffine` bzw.
`warpPerspective` erzeugt, mit der Zuschneidemaske multipliziert und mit `cv2.multiply`/`cv2.add`
über das Bild gelegt. So bleibt der Aufwand klein und rein ganzzahlig.

### Helm (`_helmet`)

Die Helm-Grafik hat eine **echte transparente Visieröffnung**. Das Kameragesicht wird erst im
Spiel eingesetzt:

1. Eine Matrix (Drehung, Skalierung nach Gesichtsbreite 0,66 und -höhe 0,48 geteilt durch die
   Öffnungsachsen, Verschiebung auf die Gesichtsmitte) bildet die Öffnung auf das Gesicht ab.
2. Öffnung (0/255) und Glasstärke werden gemeinsam, nur im Rechteck der Öffnung, in das Bild
   verzerrt.
3. In der Öffnung erscheint das **Originalbild** dort, wo der Spieler laut Maske ist (plus eine
   Ellipse um das erkannte Gesicht, falls die Maske ein Loch hat); sonst ein dunkles
   Helminneres (BGR 31, 34, 38) statt der Wand.
4. Die Schale wird darübergelegt, danach eine leichte **Glastönung** (Randreflex und Glanzlicht,
   das mit der Zeit leicht wandert).

Seit #97 wird alles in **uint8** gerechnet (Öffnung 0/255, Glasstärke in 0,1-Schritten). Vorher
wuchs die Zeit stark mit der Gesichtsgröße (238 ms bei 300 px Gesichtsbreite, jetzt 12 ms); das
Bild weicht höchstens 4 Graustufen vom Float-Stand ab.

## Zeitstufen im Log

Die Gesamtzeit heißt `suit`; Unterstufen: `suit_masks`, `suit_fabric`, `suit_rig`,
`suit_sprites`, `suit_helmet`, `suit_restore`. Sie sind **in `suit` enthalten** und dürfen nicht
dazu addiert werden. Mehrere Durchgänge einer Stufe werden je Bild summiert.
