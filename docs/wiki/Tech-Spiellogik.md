# Spiellogik

Dateien: `game.py`, `fruit.py`, `difficulty.py`, `powerups.py`, `highscore.py`. Tests:
`test_game.py`, `test_fruit.py`, `test_powerups.py`, `test_difficulty.py`,
`test_highscore.py`. Die Logik braucht weder Kamera noch Fenster.

## Ablauf von `Game.update(blade, dt, motion)`

Pro Kamerabild, in dieser Reihenfolge:

1. **Zeit.** `real_dt = clamp(dt, 0, MAX_FRAME_DT)`; `game_dt = real_dt × time_scale ×
   Zeitlupe` (0,5 bei aktivem Power-up „Zeitlupe“).
2. **Schneiden** mit der Klinge, **bevor** sich etwas bewegt: Geschnitten wird mit den
   Positionen, die der Spieler gesehen hat. Endet ein Bombentreffer das Spiel, bewegt sich
   nichts mehr (#64).
3. **Kombo** aktualisieren (Spielzeit).
4. **Physik:** jede Frucht um `game_dt` vorrücken; fertig geschnittene entfernen; verpasste
   zählen.
5. **Würfe** erzeugen (`_handle_spawn`).
6. Kombo-Banner herunterzählen (Echtzeit); bei `lives <= 0` Spiel beenden.

## Wurfphysik (`Fruit`)

Früchte werden **von unten** geworfen und fliegen im Bogen.

- **Start:** `y = Höhe + Radius` (knapp unter dem unteren Rand), `x` zufällig zwischen 12 %
  und 88 % der Breite. Die Querbewegung `vx` zeigt zur **Bildmitte**, damit Früchte im Bild
  bleiben. `vy` ist negativ (aufwärts).
- **Bewegung:** exakte Wurfparabel, unabhängig von der Schrittweite:
  `x += vx·dt`, `y += vy·dt + ½·g·dt²`, `vy += g·dt`.
- **Skalierung:** Radius, Geschwindigkeit und Schwerkraft werden mit `SCALE` multipliziert,
  die Flugzeit in Sekunden bleibt gleich.
- **Verpasst:** nicht geschnitten **und** `vy > 0` (fällt schon) **und**
  `y − Radius > Höhe`. Die Bedingung `vy > 0` verhindert, dass eine noch steigende Frucht
  direkt nach dem Start als verpasst gilt.
- **Geschnitten:** `slice(winkel)` merkt den Schnittwinkel; die Hälften fliegen
  senkrecht dazu auseinander (`slice_time × 90 px/s`) und verschwinden nach
  `SLICE_ANIM_SECONDS` (25/30 s).

## Würfe und Schwierigkeit

`Difficulty` (unveränderlich) legt fest: Schwerkraft, Bereich der Starthöhe, Bereich der
Querdrift, Abstand zwischen Würfen, Gewichte für 1/2/3 Früchte je Wurf, Bombenwahrscheinlichkeit
und Leben (3).

`_handle_spawn` zählt einen Timer hoch. Wird der nächste Abstand erreicht, entsteht ein Wurf
mit 1 bis 3 Früchten („Burst“). Jede neue Frucht wird sofort um die **Zeit seit dem
Wurfzeitpunkt** vorgerückt (`fruit.update(age)`). So hängt das Ergebnis nicht von der
Bildrate ab, auch wenn mehrere Würfe in ein langes Bild fallen.

## Punkte, Leben, Bomben

- Normale Frucht: `+1 × Multiplikator` (Multiplikator 2 bei „Doppelpunkte“).
- **Verpasste Frucht:** ein Leben weniger. Verpasste **Bomben** und **Spezialfrüchte** kosten
  nichts. Bei 0 Leben endet das Spiel.
- **Bombe geschnitten:** Hat der Spieler das Schutzschild, wird es verbraucht und der Lauf
  geht weiter. Sonst ist das Spiel vorbei. Früchte, die im selben Zug **vor** der Bombe
  geschnitten wurden, zählen noch für den Kombo.

## Kombos

Ein Kombo sammelt Schnitte in einem Fenster von `COMBO_WINDOW_SECONDS = 0,4 s`
(Spielzeit); jeder weitere Schnitt öffnet es neu. Läuft es ab (oder endet das Spiel) und
waren es mindestens `COMBO_MIN = 3` Früchte, gibt es `Anzahl × COMBO_BONUS_PER_FRUIT`
Bonuspunkte und ein Banner `COMBO xN! +B` für `COMBO_BANNER_SECONDS` (Echtzeit).

## Power-ups (`PowerUps`)

Genau **ein Vorratsplatz**, keine Stapelung.

| Zustand | Bedeutung |
|---|---|
| `slot` | eingesammelt, wartet auf die Kreisgeste |
| `active` | wirkt gerade |
| `available` | weder Slot belegt noch aktiv: nur dann entstehen neue Spezialfrüchte |

- **Entstehen:** In `_new_fruit` mit Wahrscheinlichkeit `POWERUP_SPAWN_SHARE = 0,12`, nur wenn
  `available` und noch keine ungeschnittene Spezialfrucht fliegt.
- **Einsammeln:** Schneiden einer `PowerFruit` füllt den Slot. Sie gibt selbst keine Punkte
  und keine Strafe beim Verpassen.
- **Aktivieren:** Die Kreisgeste ([Gesten](Tech-Gesten-und-Challenge)) verschiebt
  `slot → active` und setzt das Ablaufdatum `now + Dauer`: Zeitlupe 3 s (Spielzeit × 0,5),
  Doppelpunkte 5 s, Schild 8 s (oder bis zum ersten abgefangenen Bombentreffer).
- **Echtzeit:** `tick(now)` bekommt **explizite, monotone** Zeitstempel. Abläufe werden nie
  aus dem begrenzten Simulationsschritt abgeleitet, sonst würde die Zeitlupe ihre eigene
  Dauer dehnen. Rückwärtslaufende oder nicht endliche Zeiten werden ignoriert.
- `observe_pen(point, now, source)` wird **vor** dem Update aufgerufen, auch wenn der Stift
  verloren ist; es werden **keine** gehaltenen oder erfundenen Positionen verwendet. Ein
  Quellenwechsel verwirft angefangene Gesten. Neustart und Game-Over leeren Slot und Effekt.

## Bestenliste

Siehe [Datenformate und Logs](Tech-Datenformate-und-Logs): Top-3 je Schwierigkeit (bei der
Challenge je „Challenge <Schwierigkeit>“), atomisches Schreiben, Sicherung bei defekter Datei.
