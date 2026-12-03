# Technische Dokumentation

Diese Seiten beschreiben **wie das Programm technisch funktioniert**: Algorithmen,
Datenflüsse, Zahlen und Randfälle. Wer nur wissen will, *welche Datei wofür da ist*,
findet das in der [Modul-Referenz](Modul-Referenz). Die Begründung einzelner
Entscheidungen steht in `Architektur.md`.

| Thema | Seite |
|---|---|
| Stift finden, Spitze bestimmen, Klinge, Kollision | [Stifterkennung und Klinge](Tech-Stifterkennung-und-Klinge) |
| Spielzeit, Wurfphysik, Punkte, Leben, Kombos, Power-ups | [Spiellogik](Tech-Spiellogik) |
| Schnittgeste, Challenge-Modus, Kreisgeste | [Gesten und Challenge](Tech-Gesten-und-Challenge) |
| Spieler freistellen (Greenscreen, Referenzbild, YOLO), Compositing | [Freistellung](Tech-Freistellung) |
| Pose, Verfolgung, Glättung, Raumanzug und Helm | [Pose und Anzug](Tech-Pose-und-Anzug) |
| Lichtschwert: Spitze, Griff, Handschuh, Haut-Fallback | [Lichtschwert](Tech-Lichtschwert) |
| Spieler per Gesicht erkennen und einlernen | [Gesichtserkennung](Tech-Gesichtserkennung) |
| Threads, Inferenz-Worker, Altersgrenzen, Messung, Leistung | [Nebenläufigkeit und Leistung](Tech-Nebenlaeufigkeit-und-Leistung) |
| `settings.json`, `highscores.json`, Logs, CSV | [Datenformate und Logs](Tech-Datenformate-und-Logs) |

## Der Weg eines Kamerabildes

```
Kamera ──► LatestFrameReader (Thread, nur neuestes Bild)
              │
              ▼
   zuschneiden (crop_to_aspect) · skalieren · spiegeln          = f.clean (unverändert!)
              │
              ├──► MarkerTracker.track ──► Stiftpunkt f.point + pen_mask
              │
              ├──► Spielermaske (Greenscreen | Referenzbild | YOLO)
              │         │
              │         ▼
              │    composite_space  (Spieler vor Weltraum-Bild)
              │
              ├──► Pose (Inferenz-Worker, Ergebnis des letzten fertigen Bildes)
              │         │                       + optischer Fluss + One-Euro-Filter
              │         ▼
              │    SuitRenderer.render  (Stoff, Gliedmaßen, Helm, Handschuhe)
              │
              ▼
   Bildschirm des Zustands (Menü / Spiel / …)  ──► Game.update(Blade, dt, Motion)
              │
              ▼
   Lichtschwert (SaberTracker) · HUD · Anzeige · Tasten
```

Alle Erkennungen laufen auf `f.clean`; gezeichnet wird auf `f.frame`.

## Zeitmodell (gilt überall)

- **Echte Zeit statt Bildzahl.** Das Spiel rückt um die gemessene Zeit `dt` zwischen zwei
  Frames vor (`Game.update(blade, dt)`), begrenzt auf `MAX_FRAME_DT = 0.25 s`. Es spielt
  sich bei 10 und bei 30 Bildern/s gleich schnell, nur weniger flüssig.
- **Kamerazeitstempel** (`f.now`, direkt nach dem Lesen) laufen in die Gestenerkennung,
  nicht die Rechenzeit. Zeitwerte sind Sekunden, Strecken in **Spielfeldbreiten**, damit
  die Auflösung keine Rolle spielt.
- **Zeit wird hineingereicht, nicht gemessen** (`dt`, `clock`/`time_fn`, `rng`). Alle Regeln
  sind dadurch mit künstlichen Folgen testbar.
- **Spielzeit gegen Echtzeit:** Physik, Würfe und das Kombo-Fenster laufen in Spielzeit
  (`dt × time_scale × Zeitlupe`), Kombo-Banner, Power-up-Dauer und Challenge-Uhr in Echtzeit.

## Quelle (`source`) und Verwerfen alter Ergebnisse

Zwischenstände gehören zu einer **Quelle**, meist `(Kameraindex, Modus-Sitzung)`. Wechselt
die Kamera oder der Hintergrundmodus, werden Masken, Pose, Anzug und Gesten verworfen.
Damit kann ein Ergebnis einer alten Kamera nie auf ein neues Bild gemalt werden.

## Fehlerverhalten

Ein Fehler in einem optionalen Teil (YOLO, Pose, Gesicht, Ton) **schaltet nur diesen Teil
ab** und wird einmal geloggt. Das Spiel läuft weiter, der Anzug fällt auf einfachere
Darstellungen zurück (kein Pose → kein Rig, kein Kopf → echtes Bild des Spielers).
