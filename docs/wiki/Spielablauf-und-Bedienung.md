# Spielablauf und Bedienung

Das Spiel wird **ohne Maus und Tastatur** mit dem Stift bedient. Auswahlen laufen
VR-artig per **Dwell**: den Stift **3 Sekunden** in einen Kreis halten, ein Ladering
füllt sich und bestätigt.

## Die Bildschirme

Das Spiel ist ein Zustandsautomat. Jeder Zustand ist eine Methode `_<zustand>_screen`
in der Klasse `GameLoop` (`main.py`).

| Zustand | Was man sieht und tut |
|---|---|
| `face_scan` | Erster Bildschirm: Gesicht in den Kreis halten. Bekanntes Gesicht → „Hallo, Name!“. Neues Gesicht → Bilder werden ca. 2 s lang aufgenommen. „Als Gast“ (Stift 3 s in den Kreis) überspringt den Scan. Läuft nur, wenn die Gesichtserkennung verfügbar ist. |
| `name_entry` | Name des neuen Spielers per **Bildschirmtastatur** mit dem Stift (0,8 s auf eine Taste halten, `OK` bestätigt). Die echte Tastatur geht auch. Leer = „Spieler 1“, „Spieler 2“ … |
| `menu` | Startmenü mit vier Dwell-Kreisen: **Start** (Klassik), **Challenge** (links vom Start), **Spieler wechseln** (rechts, nur mit Gesichtserkennung) und **Quit**. Über Buttons per Mausklick: **Stiftfarbe**, **Hintergrund**, **Kamera**. |
| `difficulty` | Schwierigkeit wählen: drei Stufen (schnellere Früchte = schwerer, immer 3 Leben). |
| `play` | Das eigentliche Spiel. |
| `game_over` | Ergebnis, Spielername, Hinweis auf einen neuen Highscore und die Bestenliste. Drei Dwell-Kreise: **Neustart**, **Startmenü**, **Quit**. |

## Spielmodi

- **Klassik** (Kreis „Start“): Früchte fliegen im Bogen ins Bild, Berührung mit der Stiftspur schneidet
  sie. Mehrere Früchte in einem Zug ergeben einen **Kombo-Bonus**. Bomben nicht treffen;
  verpasste Früchte kosten ein Leben.
- **Challenge** (Kreis „Challenge“, 60 s): Zusätzlich gibt es **Richtungsfrüchte** mit Pfeil. Sie fallen
  nur bei einem **schnellen Schnitt in Pfeilrichtung** (Geschwindigkeit in Spielfeldbreiten
  pro Sekunde, `motion.py` und `challenge.py`).
- **Power-ups (in beiden Modi):** Spezialfrüchte mit Uhr, x2 oder Schild. Nach dem
  Schneiden liegt die Fähigkeit im Vorratsplatz oben rechts; ein mit dem Stift gezeichneter
  **Kreis** aktiviert sie (`circle_gesture.py`, `powerups.py`). Uhr: 3 s halbe
  Geschwindigkeit, x2: 5 s doppelte Punkte, Schild: fängt einen Bombentreffer ab
  (spätestens nach 8 s verbraucht).

## Hintergrundmodi

Im Menü wählbar (Button „Hintergrund“, ein Klick schaltet zum nächsten Modus):

| Modus | Bedeutung |
|---|---|
| `off` | Das normale Kamerabild, kein Anzug. |
| `normal` | Spieler wird gegen ein **Referenzbild der leeren Wand** freigestellt. Das Referenzbild entsteht mit Taste `b` (Countdown), Spieler dabei aus dem Bild. |
| `greenscreen` | Freistellung über eine **grüne Wand** (Chroma-Key). Der Grünstift ist dabei gesperrt. |
| `yolo` | Freistellung **ohne Wand** per Personenmaske (YOLOv8-seg). Lädt beim ersten Mal ein Modell. |

Außer `off` stellt das Spiel den Spieler vor einen Weltraum-Hintergrund und zieht ihm
den Raumanzug an (siehe [Architektur-Überblick](Architektur-Ueberblick)).

## Tasten

| Taste | Wirkung |
|---|---|
| `q` | Spiel beenden |
| `p` | Performance-Anzeige ein/aus (Bildrate und Zeit je Stufe, geht auch ins Log) |
| `d` | Debug-Fenster mit der Farbmaske des Stifts ein/aus |
| `b` | Hintergrundreferenz neu aufnehmen (Modus `normal`) |
| Buchstaben | in der Namenseingabe: tippen |

## Stiftfarben

`colors.py` kennt vier feste HSV-Bereiche: **Pink** (Standard), **Gelb**, **Grün** und
**Weiß**. Weiß ist für eine weiße Kugel als Stiftspitze gedacht: Es zählt nur ein runder
Fleck in Kugelgröße. Ein blaues Band am Stift (optional) trennt beim Lichtschwert Klinge
und Griff.
Es gibt keine Kalibrierung. Die Farbe wird im Menü hinter dem Button „Stiftfarbe“
geändert (Mausklick öffnet die Auswahl). Bei Greenscreen ist Grün nicht erlaubt; das
Spiel schaltet dann automatisch auf eine andere Farbe um.

## Bestenliste

Je Schwierigkeit die besten Ergebnisse (Top-3, persistent in `highscores.json`), mit
dem Spielernamen aus dem Gesichtsscan.
