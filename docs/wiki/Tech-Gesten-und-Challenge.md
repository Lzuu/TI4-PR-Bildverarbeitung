# Gesten und Challenge

Dateien: `motion.py`, `challenge.py`, `circle_gesture.py`. Tests: `test_motion.py`,
`test_challenge.py`, `test_powerups.py`, `test_cut_log.py`. Alles arbeitet nur mit
**Stiftpositionen und Kamerazeitstempeln**, ohne Kamera oder Fenster, und ist mit
künstlichen Bahnen testbar.

## Schnittrichtung und Tempo (`StrokeTracker`)

Der Challenge-Modus braucht neben dem Ort auch Richtung und Geschwindigkeit des Schnitts.

**Datenhaltung:** höchstens 64 gültige Messpunkte `(Zeit, (x, y))` mit streng steigender
Zeit. Koordinaten sind die des **gespiegelten Bildes**, das der Spieler sieht; ein Pfeil
und die Stiftbewegung beziehen sich also auf denselben Bildschirm.

**Wann eine Bahn endet** (Liste wird geleert, eine neue beginnt):

| Ereignis | Grund |
|---|---|
| Stift verloren (`None`) | kein Schnitt über eine Lücke hinweg (CR-01) |
| Abstand zweier Messungen über `CUT_MAX_GAP = 0,3 s` | Frames fehlten zu lange |
| Sprung schneller als `CUT_MAX_SPEED = 15` Feldbreiten/s | keine Handbewegung, vermutlich sprang der Tracker auf einen anderen Gegenstand |

**Ungültige Zeitstempel** (fehlen, nicht endlich, doppelt, rückwärts) werden verworfen und
in `rejected` gezählt. Es gibt weder eine Ausnahme noch eine Division durch null.

**Der Schnitt (`stroke()`)** wird aus der Nettobewegung innerhalb eines kurzen **Zeitfensters**
(`CUT_WINDOW = 0,12 s`, mindestens die letzten zwei Punkte) berechnet:

```
dx, dy, dt  = Ende − Start im Fenster
Geschwindigkeit = |(dx, dy)| / dt / Feldbreite          [Feldbreiten pro Sekunde]
Winkel          = atan2(dy, dx)
```

Weil alles auf **Zeit** beruht und nicht auf Bildzahl, ergibt dieselbe Bewegung bei 8 und bei
120 Bildern/s dieselbe Entscheidung.

**Entscheidung (`classify_stroke`)** pro Frucht, in dieser Reihenfolge:

1. kein Schnitt vorhanden → `none`
2. Geschwindigkeit unter `CUT_MIN_SPEED = 1,0` Feldbreiten/s → `too_slow` (ein langsames
   Berühren ist nie „falsche Richtung“)
3. Winkelabweichung zur Pfeilrichtung (`angle_deviation`, 0 bis 180°) höchstens
   `CUT_TOLERANCE_DEG = 30` → `ok`, sonst `wrong_direction`

Richtungen aus Sicht des Bildschirms (y wächst nach unten): rechts, links, unten, oben.

## Challenge-Modus (`ChallengeGame`)

Erbt von `Game` und ergänzt:

- **Richtungsfrüchte:** Jede normale (nicht Bombe, nicht Spezial-)Frucht wird mit Wahrscheinlichkeit
  `CHALLENGE_DIRECTION_SHARE = 0,7` zur `DirectionFruit`. Die Richtung kommt aus einem
  gemischten „Beutel“ aller vier Richtungen, damit alle gleich oft vorkommen.
- **Schnittregel:** Eine Richtungsfrucht wird **nicht** durch bloßes Berühren geschnitten
  (`_touch_cuttable`), sondern nur, wenn der Stift sie trifft **und** `classify_stroke` `ok`
  ergibt. Dann gibt es `CHALLENGE_POINTS = 3 × Multiplikator` Punkte.
- **Rückmeldung** (`Feedback`, 0,7 s): `good` „+3“, `wrong` „Falsche Richtung“, `slow`
  „Schneller!“. Ein zu langsamer Versuch erhält den Hinweis nur, wenn er mindestens
  `CUT_HINT_FRACTION = 0,3` des Mindesttempos erreichte (reines Ruhen ist kein Fehler). Pro
  Frucht wird höchstens alle `CHALLENGE_REPORT_COOLDOWN = 0,5 s` gemeldet.
- **Uhr:** `CHALLENGE_SECONDS = 60` in **Echtzeit** (nicht Spielzeit). Das Spiel endet auch,
  wenn alle Leben verloren sind. Der Titel ist dann „ZEIT ABGELAUFEN“ oder „GAME OVER“.
- **Protokoll:** Jede Entscheidung steht im Log (`Cut ok`, `Cut wrong_direction`,
  `Cut too_slow` mit Richtung, Tempo und Abweichung). `tools/analyze_cuts.py` wertet diese
  Zeilen aus, damit man `CUT_*` an echten Schnitten abstimmt.

## Kreisgeste (`CircleGesture`)

Erkennt einen mit dem Stift gezeichneten Kreis und aktiviert damit ein gesammeltes Power-up.

**Vorverarbeitung:** Punkte werden durch die Feldbreite geteilt (**auflösungsunabhängig**) und
zeitlich geglättet (Zeitkonstante 12 ms). Es gibt höchstens 512 Messpunkte in einem Fenster
von `CIRCLE_WINDOW = 2,5 s`.

**Bahn zurücksetzen** bei: Stift verloren, nicht endliche Werte, Zeitlücke über
`CIRCLE_MAX_GAP = 0,3 s`, Zeit rückwärts, Geschwindigkeit über `CIRCLE_MAX_SPEED = 4`
Feldbreiten/s, oder während der Sperrzeit.

**Prüfung** nach jedem neuen Punkt, auch auf **Endstücken** der Bahn (jedes zweite
Startpunkt-Suffix): ein vorangehender Schnitt darf einen sonst vollständigen Kreis nicht
verderben. Ein Endstück zählt als Kreis, wenn alle Bedingungen gelten:

| Größe | Bedingung |
|---|---|
| Dauer | mindestens `CIRCLE_MIN_SECONDS = 0,45 s` |
| Radius | `(rx + ry) / 2` zwischen `CIRCLE_MIN_RADIUS = 0,045` und `CIRCLE_MAX_RADIUS = 0,30` Feldbreiten |
| Achsenverhältnis | `min(rx, ry) / max(rx, ry)` mindestens 0,65 |
| Schließung | Abstand Start–Ende höchstens 55 % des Radius |
| Streuung | Standardabweichung der Radien zum Mittelpunkt höchstens 22 % des Radius |
| Winkeldurchlauf | Summe der Winkelschritte `sweep` zwischen 5,6 und 7,3 rad (rund ein Vollkreis) |
| Richtungskohärenz | `sweep / Summe der Beträge` mindestens 0,85 (kein Hin und Her) |

Nach einer Erkennung: Bahn leeren und **1 s Sperrzeit** (`CIRCLE_COOLDOWN`). Beide
Drehrichtungen zählen. Mit `CIRCLE_DEBUG = True` zeigt das Spiel Bahn, Radius und Winkel.

> Die Schwellen sind Ausgangswerte und nicht mit mehreren Personen validiert (siehe
> `docs/powerups-34/README.md`).
