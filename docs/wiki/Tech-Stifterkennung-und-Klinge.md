# Stifterkennung und Klinge

Dateien: `marker_tracker.py`, `colors.py`, `blade.py`, `utils.py`. Tests:
`test_marker_tracker.py`, `test_colors.py`, `test_blade.py`, `test_geometry.py`.

## Stift per Farbe finden (`MarkerTracker.track`)

Der Stift wird **ohne Kalibrierung** über feste HSV-Bereiche gefunden.

1. **Verkleinern.** Das ganze Verfahren läuft auf einer um `TRACK_SCALE = 0.5` verkleinerten
   Kopie (`INTER_AREA`). Das spart Zeit; Punkt und Maske werden am Ende in
   Vollbildkoordinaten zurückgerechnet.
2. **BGR → HSV**, dann `cv2.inRange` je aktivem Farbbereich; mehrere Bereiche werden per
   ODER verbunden (so erkennt der Tracker auf dem Farbwahl-Bildschirm jeden Stift).
3. **Morphologie:** Öffnen (Rauschen weg) und Schließen (Löcher zu) mit einem elliptischen
   Kern, danach leichter Gauß-Weichzeichner. Bei verkleinertem Bild schrumpfen Kern und
   Weichzeichner mit (3×3 statt 5×5); ein fester 5×5-Kern würde Stifte unter etwa 8 px
   Breite auslöschen.
4. **Größte Kontur** (`findContours`, nur äußere). Ist ihre Fläche kleiner als
   `MIN_MARKER_AREA × scale²`, gilt der Stift als nicht gefunden.
5. **Schwerpunkt** über `cv2.moments`, oder die **Spitze** (siehe unten).

Ergebnis: Stiftpunkt `(x, y)` in Bildkoordinaten, oder `None`.

### Zwei Masken

- `last_mask`: **alle** stiftfarbenen Pixel des Bildes (Debug-Fenster mit Taste `d`).
- `pen_mask`: nur die gewählte Kontur plus stiftfarbene Teile direkt daneben (eine Faust
  teilt den Stift in zwei Stücke), ein Rechteck um die Kontur, vergrößert um die halbe
  Seitenlänge. Diese Maske schützt den Stift: der Anzug übermalt ihn nicht. Ein rosa
  Kissen weiter weg bleibt außen vor (#71). Ohne Stift ist sie leer.

### Stiftspitze (`PEN_POINT = "tip"`)

Der Stift ist ein länglicher Fleck. Die Spitze ist sein **oberes Ende**:

- Ist das Seitenverhältnis des kleinsten Rechtecks (`minAreaRect`) unter
  `TIP_MIN_ELONGATION = 1.8`, ist der Fleck rundlich (Stift von vorn, Punktmarker): es
  zählt der Schwerpunkt.
- Sonst wird per `cv2.fitLine` die **Stiftachse** bestimmt. Beim ersten Sehen zeigt sie nach
  oben; danach bleibt die Richtung des Vorbildes erhalten (Vorzeichen wird angepasst), damit
  die Spitze nicht auf das andere Ende springt, wenn der Stift über die Waagerechte kippt.
- Alle Konturpunkte werden auf die Achse projiziert. Die Spitze ist der **Mittelwert aller
  Punkte nahe dem Ende** (innerhalb von `max(3 px, 15 % der Stiftbreite)`), also die Mitte
  des Endes und keine Ecke.

## Die Klinge (`Blade`)

Die Klinge ist eine kurze Spur der letzten Stiftpositionen und trennt bewusst zwei Dinge:

| Speicher | Länge | Zweck |
|---|---|---|
| `points` | `TRAIL_LENGTH = 12` | **sichtbare** Spur, darf nach Verlust des Stifts ausblenden |
| `_live` | 2 | **aktuelle Messungen**, nur sie schneiden |

Regeln (CR-01, #41):

- Fehlt der Stift in einem Frame (`add(None)`), wird `_live` sofort geleert: **kein Schnitt
  aus alter Position**. Die sichtbare Spur verliert pro Frame den ältesten Punkt.
- Kommt der Stift zurück, beginnt eine **neue Spur**: es wird nie eine Linie über die Lücke
  gezogen und nie quer über das Spielfeld geschnitten.
- `segment()` liefert `(vorher, jetzt)` der letzten zwei Live-Punkte; `angle()` die
  Richtung (`atan2`); `current_point()` den aktuellen Punkt.

Gezeichnet wird in drei Schritten: Glühen auf einer Kopie nur im Rechteck der Spur und mit
0,35 eingeblendet, scharfer weißer Kern (Dicke wächst von 2 px zum Ende bis
`2 + BLADE_MAX_THICKNESS`, mal `SCALE`), runde Spitze.

## Kollision

Eine Frucht wird geschnitten, wenn der **Abstand ihrer Mitte zum Segment** `(vorher, jetzt)`
höchstens ihrem Radius entspricht (`utils.point_segment_distance`, Projektion auf die
Strecke, begrenzt auf die Endpunkte). Das Segment (und nicht nur der Punkt) sorgt dafür,
dass auch schnelle Bewegungen treffen, die zwischen zwei Frames über die Frucht hinwegspringen.
Mit nur einem Live-Punkt (ruhender Stift) gilt der Punkt allein: eine Berührung schneidet.
