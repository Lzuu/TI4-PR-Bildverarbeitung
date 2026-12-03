# Werkzeuge (`tools/`)

Hilfsprogramme für Vorschauen, Messungen und Auswertungen. Alle laufen aus
`fruit-ninja-cv/` mit `python tools/<name>.py`. Die meisten brauchen **weder Kamera noch
Fenster**; die Ausnahmen sind unten markiert.

## Auswertung und Vorbereitung

| Programm | Aufgabe |
|---|---|
| `analyze_cuts.py` | Fasst die Schnittentscheidungen des Challenge-Modus aus dem Log zusammen. Damit stimmt man `CUT_*` an echten Schnitten ab. |
| `prepare_suit.py` | Lädt und prüft das Pose-Modell (`--all-models` für alle) und validiert die Anzug-Grafiken. Einmalig vor dem ersten Start mit Anzug. |

## Vorschauen (reproduzierbar, ohne Kamera)

| Programm | Erzeugt |
|---|---|
| `preview_suit.py` | öffentliche und synthetische Anzug-Vorschauen und Zeitmessungen (`scene('side')` u. a.) |
| `preview_fruits.py` | Galerie der Früchte und Messung des Renderers |
| `preview_comic_art.py` | Vorschau der Comic-Früchte und des Schwerts (Bilder unter `docs/comic-art-84/`) |
| `preview_powerups.py` | HUD-Übersicht und synthetische Auswertung der Kreisgeste (`docs/powerups-34/`) |
| `preview_saber_stability.py` | synthetische Hand-/Kontakt- und Bewegungsfolgen für das Lichtschwert (`docs/stable-saber-89/`) |

## Messungen

| Programm | Misst | Hinweis |
|---|---|---|
| `benchmark_suit_stages.py` | Aufschlüsselung des Anzugs nach Stufen (`docs/suit-timings-62/`) | ohne Kamera und Modelle |
| `benchmark_async_inference.py` | Oberflächenarbeit bei Inferenz (kein Kamera-FPS-Wert) (`docs/async-inference-56/`) | ohne Kamera |
| `benchmark_suit_threads.py` | OpenCV-Threadbudget mit demselben Porträt und den Modellen | braucht Modelle |
| `benchmark_suit_camera.py` | Durchsatz der lokalen USB-Kamera, es werden keine Bilder gespeichert | **braucht Kamera** |

## Weitere Programme im Projekt

- `enroll.py` (im Hauptordner): Spieler per Kommandozeile einlernen.
- `tools/doomscroll/`: kleines Zusatzskript außerhalb des Spiels (`doomscroll.sh`,
  `doomscroll.ps1`, eigene README). Für das Spiel ohne Belang.

## Messberichte unter `docs/`

Die Werkzeuge schreiben ihre Ergebnisse als `measurements.json` und
`test-summary.json` in Unterordner von `docs/`. Diese Berichte sind Belege für die
Performance- und Qualitätsaussagen in `Architektur.md`. Wer Messwerte nennt, nennt Datum
und Rechner dazu, denn die Zahlen hängen stark vom Gerät ab.
