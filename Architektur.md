# Architektur

Architekturentscheidungen und Aufbau des Fruit-Ninja-CV-Spiels
(`fruit-ninja-cv/`).

## Überblick
Das Spiel ist in **kleine, fokussierte Module** aufgeteilt (eine Verantwortung je
Datei). `main.py` ist der Einstieg und hält die **Game-Loop** sowie die
**State-Machine** (Gesichtsscan → Namenseingabe → Menü → Schwierigkeit → Spiel →
Game Over). Die Bildverarbeitung, die
Spiel-Physik und das Rendering sind davon getrennt.

```
Kamera ─► main (Loop, States, Input)
             │
             ├─► MarkerTracker   : Bild → HSV-Segmentierung → Stift-Position
             ├─► Blade           : letzte Positionen = Klinge (Trail, Segment)
             ├─► Game            : Spawning, Physik-Update, Kollision, Score/Leben
             │      └─► Fruit     : Projektil-Physik + prozedurale Zeichnung
             ├─► utils           : Geometrie (Linie-Kreis), Text-HUD
             └─► logging_config  : Logfiles (logs/)
```

## Module & Verantwortlichkeiten
| Modul | Verantwortung |
|-------|---------------|
| `main.py` | Game-Loop, State-Machine (FaceScan/NameEntry/Menu/Difficulty/Play/GameOver), Kamera-Capture, Dwell-Auswahl, Maus-Farbeinstellung, Rendering, Logging-Setup, Fehlerbehandlung |
| `config.py` | Gemeinsame Konstanten (Kamera, Marker, Dwell, Kombos, Highscore, HUD) |
| `colors.py` | Feste Stiftfarben Pink/Gelb/Grün (HSV-Bereich + UI-Farbe) |
| `difficulty.py` | Schwierigkeitsgrade (Tempo; immer 3 Leben) als Presets |
| `dwell.py` | VR-Dwell-Auswahl (Stift n Sekunden auf einem Ziel = Bestätigung) |
| `marker_tracker.py` | HSV-Farb-Segmentierung (eine oder mehrere Farben) + Positionsbestimmung |
| `blade.py` | Kurzer Trail der letzten Marker-Punkte; aktuelles Segment & Geschwindigkeit |
| `fruit.py` | Frucht-/Bomben-Entität: Projektil-Physik + prozedurale Darstellung |
| `game.py` | Spielzustand: Spawning (Bursts), Kollision, Punkte, Leben, Kombos |
| `heart.py` | Herz-Sprite (parametrische Herzkurve, Verlauf+Glanz) für die Leben |
| `background.py` | Spieler freistellen (Referenz-Differenz) und vor das Weltall setzen |
| `lightsaber.py` | Lichtschwert: Spitze am Stiftpunkt, Griff am Handschuh des Anzugs (Pose), sonst Richtung zur per Hautfarbe erkannten Hand |
| `suit.py` / `suit_rig.py` | EVA-Körperteile, maskiertes Alpha-Compositing, Kameragesicht im klaren Visier |
| `pose_tracking.py` | Lokale BlazePose-ONNX-Modelle, Gelenke, Flow, begrenzte Überbrückung |
| `cameras.py` | Kameras finden (Indizes durchprobieren), öffnen (1080p MJPG, unter Windows MSMF), wechseln, Auswahl in `settings.json` merken |
| `highscore.py` | Top-3-Highscore **je Schwierigkeit** mit Spielername (JSON-Persistenz) |
| `face_id.py` | Spielererkennung per Gesicht: YuNet-Detektion, SFace-Merkmale, Abgleich mit `faces/`, Scan im Kreis (`FaceScanner`), Einlernen, Namensprüfung |
| `model_download.py` | Geprüfter Modell-Download (Timeout, Hash vor dem Installieren) für Gesicht, YOLO und Pose |
| `keyboard.py` | Bildschirmtastatur (Dwell pro Taste) für den Namen neuer Spieler |
| `enroll.py` | Spieler einlernen: speichert ausgerichtete Gesichtsausschnitte nach `faces/<Name>/` |
| `sound.py` | Soundeffekte (synthetisiert, non-blocking: `winsound` unter Windows, `afplay` auf macOS) |
| `utils.py` | Wiederverwendbare Helfer: Linie-Kreis-Abstand, Text mit Schatten, Bilddateien mit Umlaut im Pfad |
| `logging_config.py` | Zentrales Logging (rotierendes Logfile + Konsole) |

## Datenfluss (pro Frame)
1. `main` liest Frame, skaliert auf feste Größe, spiegelt (Mirror).
2. `MarkerTracker.track(frame)` → HSV → `inRange` → Morphologie → größte Kontur →
   oberes Ende des Stifts = Stiftposition (`PEN_POINT = "tip"`; bei rundem Marker
   der Schwerpunkt; ohne Stift `None`).
3. `Blade.add(point)` hält die letzten N Punkte (die Klinge).
4. `Game.update(blade, dt)` wirft Früchte ein, bewegt sie (Schwerkraft), prüft
   **Kollision** (Abstand Frucht-Mittelpunkt ↔ Klingen-Segment ≤ Radius).
5. `Game.draw` + `Blade.draw` + HUD zeichnen ins Frame; `main` zeigt es an.

## Architekturentscheidungen (ADR-Kurzform)
- **Ritter-Sehschlitz und Comic-Küchenmesser.** Der Outfit-Katalog nutzt neu
  generierte lokale PNGs für einen Helm mit geschlossenem Gesichtsschutz und
  ein Küchenmesser statt Kochlöffel. Helm-Skalierung und Augenöffnung haben
  getrennte kalibrierte Maße; der schmale Sehschlitz bestimmt nur den Anker.
  Zwei gültige Pose-Augen innerhalb der aktuellen Gesichtsbox liefern die Mitte,
  sonst wird die mit dem Kopf gedrehte Position relativ zur Gesichtshöhe geschätzt.
  Eine gecachte, aus Asset-Alpha und Schlitzmaßen gebildete Maske restauriert nur
  die aktuellen Augenpixel aus `f.clean`. Unteres Gesicht bleibt verdeckt, die
  bisherige großflächige Gesichtsrestaurierung entfällt beim Ritter. Kopf-Filter,
  Ausfall-/Quellbehandlung und Stiftüberdeckung bleiben aktiv. Das Messer nutzt
  neue Griff-/Spitzenanker und die bestehende Waffenpose; Spielregeln bleiben
  stiftbasiert. Tests/Vorschauen dokumentieren Augen-/Griffverankerung und Grenzen
  ohne Live-Webcam; Prompts liegen in `outfit_assets/visor-knife-generation.json`.
- **Kompakte Comic-Kopfbedeckungen.** Zwei neue lokale Imagegen-Edits ersetzen
  die zu lange Toque und den langen Ritterhelm im Katalog. Die Mütze ist auf
  1,3 Gesichtshöhen begrenzt und 7 % breiter; ein expliziter Kopfbandanker
  verhindert Abhängigkeit vom transparenten Canvasrand. Der Ritterhelm wird
  anhand seiner neu vermessenen transparenten Öffnung auf Gesichtsmitte und
  Gesichtsmaße abgebildet; der kurze Kinnschutz bleibt direkt am Kinn.
  Die bestehenden Kopf-Filter/Quellenzustände bleiben aktiv. Materialgrenzen
  und Öffnungsanker sind für drei Größen und drei Neigungen geprüft; das
  Vorschauwerkzeug liefert zusätzlich `head-fit.png`. Abgleich mit #153
  erhält dessen feste Kamera-/Hintergrundeinstellungen; Optionen für Welt
  und Chef-Extras bleiben erhalten, Hinweise verweisen jetzt auf `config.py`.
- **Koch-Accessoires und Outfit-Kulissen.** Einmalig generierte lokale Comic-PNGs
  ergänzen hohe Toque, Schnauzer, eigenständige Schulter-Ratte und drei Kulissen.
  Die Mütze folgt dem bestehenden gefilterten Kopf; der Schnauzer nutzt Nase bzw.
  Gesichtsschätzung, die Ratte gültige Schulterpunkte. Ohne Pose wird die Schulter
  relativ zum Gesicht geschätzt; bei vorhandener Pose ohne gültige Schultern
  wird die Ratte ausgelassen. Kopfverlust/Quellenwechsel entfernen Accessoires
  gemeinsam mit der Kopfbedeckung. Aktuelle Stiftpixel werden zuletzt restauriert.
  Die Weltwahl nutzt die bestehende Personenmaske in `_cut_out_player`; Erkennung
  bleibt auf `f.clean`. Ohne aktive Freistellung bleibt das Kamerabild erhalten,
  mit einem Hinweis in der Auswahl. Die Auswahlkarten zeigen passende Kulissen;
  zwei zusätzliche Maus-/Dwell-Ziele schalten Welten und Chef-Extras persistent.
  Acht Sprite- und sechs Zielbild-Cacheplätze vermeiden erneutes Laden/Skalieren
  im normalen Betrieb. Keine neue Modellabhängigkeit oder Laufzeitgenerierung.
  Reproduktion, Messwerte und Webcam-Grenzen: `docs/chef-outfit-worlds/`.
- **Comic-Outfit-Auswahl (Ritter/Koch).** `outfits.py` hält einen zentralen Katalog
  aus Outfit-ID, Kopfbedeckung und zugehöriger Waffe. Astronaut bleibt Vorgabe;
  Ritter trägt generierten offenen Helm/Schwert, Koch Mütze/Löffel, `none` zeigt
  den echten Spieler/Stift. Die Auswahl ist im Menü per Maus oder Stift-Dwell
  erreichbar, bietet Live-Vorschau und wird in den bestehenden Einstellungen
  gespeichert. Wechsel setzen Kopf-/Anzug-/Waffen-Zustände zurück; alle Teile
  eines angezeigten Frames verwenden dieselbe Auswahl. Der Anzugkörper-Schalter
  betrifft weiterhin nur Astronauten. Für Ritter/Koch wird keine EVA-Kleidung
  über den echten Körper gelegt.
  Vier einmalig mit dem eingebauten Imagegen-Werkzeug erzeugte PNGs werden lokal
  aus `outfit_assets/` geladen (Alpha, Prompts und Anker mitgeliefert). Bilder
  werden einmalig vormultipliziert skaliert und begrenzt gecacht, damit versteckte
  RGB-Werte transparenter Bereiche keine Säume erzeugen. Der offene Ritterhelm
  nimmt das aktuelle unveränderte Kameragesicht auf; die Mütze sitzt darüber.
  Vorhandene Pose-/Gesichtserkennung und der getestete Kopf-Filter liefern die
  Transformation. Bei niedriger Bildrate überbrückt die Comic-Kopfbedeckung die
  ausgelassenen Gesichtssuchframes zeitbezogen, maximal 0,4 s; Quellenwechsel
  verwirft den Zustand. Das bisherige Astronauten-Halteverhalten bleibt Standard.
  Erkennung läuft nur auf `f.clean`. Köpfe funktionieren auch ohne ausgetauschten
  Hintergrund oder sichtbaren Stift. Waffenspitze und Griffzentrum werden aus
  dem vorhandenen SaberTracker abgebildet; dessen Hand-/Band-/Hautzuordnung,
  Fingerüberdeckung und Ausblendung werden wiederverwendet. Punkt-/Schnittregeln
  bleiben stiftbasiert. Keine neue Handerkennung, Rüstung oder Vollklingenkollision
  aus den umfassenderen Issues #36/#37 wird damit als erledigt erklärt.
  Fehlende Assets/Anker werden einmal geloggt und mit Hinweis bzw. einfacher
  Controllerlinie behandelt. Vorschau, Offline-Zeiten und Live-Grenzen stehen in
  `docs/comic-outfits/`; keine Laufzeitgenerierung oder neuen Modellabhängigkeiten.
- **Gemeinsames Teileprofil und Materialkalibrierung (#109).**
  `suit_proportions.py` bündelt die relativen Breiten, Manschettenbeziehungen,
  Hand-Längengrenzen und die bestehenden Überlappungs-/Ärmelprofile. Alle Maße
  verwenden die gemeinsame zeitgefilterte Bekleidungsreferenz aus #108. Die
  Materialbreite wird einmal beim Laden mit Alpha >32 gemessen; schwache
  PNG-Randschatten zählen nicht zur Maßreferenz. Manschetten nutzen den Median
  von drei Zeilen an ihrem Anker. Handschuhe erben die sichtbare distale Weite
  des Unterarms, Stiefel die des Unterschenkels, statt unabhängiger Skalierungen.
  Breite und Längsrichtung bleiben getrennt: kurze projizierte Knochen ändern
  nicht die Körperreferenz; Handlänge ist körperbezogen begrenzt, ihre Richtung
  folgt vorhandenen Fingerpunkten bzw. dem aktuellen Unterarm. Ohne gültigen
  Hand-/Unterarmvektor wird kein Teil erfunden. Links/rechts verwenden dasselbe
  Profil und vorhandene Spiegelungsanker. Original-PNGs, Helm, Rumpfpassform,
  Trackingfilter und Ebenen bleiben erhalten. Die Standarddarstellung `fabric`
  zeichnet weiterhin keine Gliedmaßensprites; Verbesserungen sind im `rig`-Modus
  sichtbar. Neue Modellabhängigkeiten/Inferenz entfallen. Kontaktbögen, Audit
  und Offline-Zeiten in `docs/suit-proportions-109/`; Gelenkverbindungen/Ebenen
  bleiben #110/#111, die Prüfung mit echter Kamera steht noch aus.
- **Gemeinsame Körperreferenz und Rumpfpassform (#108).** `body_fit.py` liefert
  ein testbares 2D-Maßmodell aus Schulter-/Hüftlandmarken und sechs Querschnitten
  der aktuellen Personenmaske. Die Schnitte stehen quer zur Rumpfachse, statt bei
  Neigung horizontale Zeilen mit wechselnder Breite zu vergleichen. Nur die
  zentrale zusammenhängende Region zählt; Bildrand, gesättigte Suchbereiche,
  extreme Verhältnisse und armnahe Konturen verwerfen Messungen. Brust-/Hüftweite
  nutzen dieselbe 8-%-Bekleidungszugabe. `quality` unterscheidet maskengestützte,
  posebasierte und geschätzte Geometrie; keine physische Umfangs-/Tiefenmessung.
  Stoffmodus (#121) nutzt Hüften nur mit plausibler Silhouettenstütze, damit
  geschätzte oder abgeschnittene Hüften den Rumpf nicht ziehen. Bei fehlenden
  Hüften gilt eine begrenzte Schulterreferenz (1,35 Spannweiten); ein zuvor
  zuverlässiges Längenverhältnis überbrückt höchstens 0,3 s und skaliert dabei
  mit dem aktuellen Körpermaß. Größe/Taille behalten die Zeitfilter aus #102,
  Rumpflänge wird mit derselben Zeitkonstante überführt. Quellwechsel, fehlende
  Person und fehlende Messgeometrie verwerfen die zugehörigen Zustände.
  Beide Anzugmodi verwenden das Modell, der Stoffmodus bleibt Standard. Helm,
  Gesichtserhalt, Stift und Spielregeln bleiben unverändert; relative Assetmaße,
  Gelenkübergänge und Ebenen bleiben #109–111. Vergleiche, aktualisierte visuell
  geprüfte Bildreferenzen und Messwerte: `docs/body-fit-108/`. Keine neue
  Abhängigkeit; echte Webcam-Abnahme der Passform steht noch aus.
- **Gesichtserkennung begrenzen und sichtbar messen (#115).** Die bisherige
  PERF-12-Abkürzung erkannte bei fehlenden Augenpunkten oder fehlendem Kopf in
  jedem Frame statt jedem dritten. Der Anzug taktet YuNet nun unabhängig von
  diesen Qualitätsmerkmalen; Quellwechsel (Kamera, Modussitzung, Bildgröße) lösen
  sofort eine neue Erkennung aus. Gesichtsscans für die Spieleridentifikation
  behalten ihre eigene Frequenz und werden weiterhin mit Anzug/Schwert geteilt.
  Auf ausgelassenen Frames bleibt die Messung leer: der Renderer folgt aktuellen
  Posepunkten oder seiner begrenzten Haltephase, keine alte Box wird als neue
  Messung eingespeist. Zähler unterscheiden fehlende Augen, fehlenden Kopf,
  periodische Suche und ausgelassene/geteilte Erkennungen. Perf-Log und Overlay
  zeigen zusätzlich die tatsächliche Quote und gesamte face-Zeit pro Spielframe.
  Offline-Vergleich mit echtem YuNet und konkurrierender BlazePose-Inferenz:
  vier Threads 7,40 ms mittlere Suchzeit, bei jedem dritten Frame 2,47 ms/Frame;
  ein/zwei Threads waren hier nicht schneller. Deshalb bleibt das bestehende
  globale OpenCV-Limit 4, statt ohne Beleg die Pose zu verlangsamen. Zahlen und
  Reproduktion in `fruit-ninja-cv/docs/face-detection-115/`; kein Nachweis der
  Live-Ziele am Demo-Laptop. Bei fehlender Pose ist die Neuverankerung um bis zu
  zwei Kameraframes verzögert; längere Verluste werden nicht durch endloses Halten
  versteckt. Live-Prüfung bei schneller Kopfbewegung und niedriger Bildrate nötig.
- **Power-ups durch Kreisgesten (#34).** `circle_gesture.py` analysiert ausschließlich
  aktuelle kamerabasierte Stiftmessungen mit Aufnahmezeitstempeln. Ein begrenzter
  Puffer, zeitabhängige Glättung (12 ms), Größen-/Zeitgrenzen, Kreisschluss,
  Radiusstreuung und kohärenter Winkeldurchlauf verwerfen offene Bögen und Zittern.
  Tracking-Lücken, Sprünge sowie Kamera-/Farbwechsel unterbrechen die Bahn; die
  visuelle Haltefunktion des Laserschwerts liefert niemals Gestenpositionen.
  `powerups.py` trennt Ein-Platz-Inventar, explizite monotone Echtzeit und lokale
  Symbolgrafik von der Spiellogik. `Game.observe_pen` aktualisiert Effekte vor den
  Kollisionen, auch bei fehlendem Stift; `Game.update` verlangsamt nur Simulation,
  Würfe und Kombofenster. Die vorhandene maximale Physik-Schrittweite verlängert
  keine Effektlaufzeit. Zeitlupe, Doppelpunkte und Einmal-Schild gelten auch für
  Challenges, deren Countdown und Richtungs-/Tempoauswertung unverändert bleiben.
  Doppelpunkte multiplizieren normale und Richtungsschnitte, nicht Komboboni.
  Schild verhindert einmal das bisherige Bomben-Game-over, nicht verpasste Früchte.
  Spezialfrüchte geben keine Punkte/Kombos und verursachen beim Verpassen keinen
  Lebensverlust. Höchstens eine ungeschnittene Spezialfrucht ist unterwegs;
  voller Vorrat/aktiver Effekt blockieren weitere Würfe. Neustart/Game-over räumen
  alle Feature-Zustände ab. Keine neuen Modelle oder Abhängigkeiten. Synthetische
  Auswertung und Vorschau: `fruit-ninja-cv/docs/powerups-34/`; menschliche Live-Tests
  sind noch erforderlich, synthetische Quoten sind keine Webcam-Erkennungsquote.
- **Integriertes, stabiles Laserschwert (#89).** Die Ursache des pinken Saums war
  die Kombination aus cyanfarbener Bildklinge und zusätzlichem Halo/Trail in
  Erkennungsfarbe. Waffe und Spur nutzen jetzt ein eigenes `SABER_COLOR`. Die
  gestreckte Bitmap-Energie mit breitem Hintergrund entfällt; ein analytischer
  Halo und scharfer Kern folgen der Klingenachse. Der generierte Griff bleibt
  lokal gecacht, mit bereinigter Material-Alpha-Kontur. Aktuelle Handschuh-Alpha
  beziehungsweise die bereits benötigte Hautmaske liefern eine begrenzte,
  abgerundete Fingerüberdeckung und einen Kontaktschatten. Keine alten Handmasken
  oder erfundenen Hintergrundpixel; keine zusätzliche Netz-Inferenz.
  `SaberTracker` nutzt Aufnahme-/UI-Zeit und Quellkennung, dämpft kleines Zittern
  mit begrenztem Positionsfehler, prüft große einzelne Griffausreißer und hält
  die gewählte Hand mit zeitlicher Hysterese. Schnelle kohärente Bewegungen
  passieren direkt. Kurze Pose-Lücken behalten nur die relative Waffenform
  (150 ms); Marker-Lücken verblassen rein visuell (120 ms). Treffer-/Challenge-
  Bahnen erhalten unverändert echte aktuelle Messungen und werden bei Verlust
  weiterhin unterbrochen. Die Hautsuche springt nicht nach einem einzigen
  fehlenden Handschuh-Frame an. Ein fehlender Handanker erzeugt keine automatische
  Drehung mehr. Die bisherigen Tests mit sofortigem Handsprung/Handwechsel und
  Rückkehr in die Senkrechte wurden an dieses beabsichtigte Verhalten angepasst.
  Grenzen, Vorher/Nachher, Replay und Messungen: `docs/stable-saber-89/`.
- **Anzug-Unterstufen in der gemeinsamen Performance-Diagnose (#62).**
  `GameLoop` reicht seinen `FrameStats` über `suit.dress` optional an den Renderer
  weiter. `StageAccumulator` sammelt die disjunkten Abschnitte Masken, Stoff,
  Rig/Transformationen, Sprites, Helm und Originalpixel-Wiederherstellung lokal
  pro Aufruf. Wiederholte Pässe werden vor `FrameStats.add` summiert: ein Sample
  pro ausgeführter Unterstufe/Frame statt separater Medianwerte für Vorder- und
  Hintergrund-Sprites. Die äußere Stufe `suit` bleibt die inklusive Gesamtzeit;
  Unterstufen dürfen nicht zusätzlich zu ihr addiert werden. Bei fehlender
  Geometrie werden nur tatsächlich ausgeführte Abschnitte erfasst. Die HUD-Zeilen
  gruppieren Anzug und Unterstufen vorn, damit die auf zwölf Zeilen begrenzte
  Anzeige sie nicht abschneidet. Log und CSV nutzen unverändert `FrameStats`.
  Ohne übergebenen Empfänger erfolgen keine zusätzlichen Timer-Lesezugriffe.
  Der wirkungslose CLI-Schalter samt Konstante ist entfernt. `last_ms` war bereits
  durch #72 entfernt und wird nicht wieder eingeführt. Rendering und Reihenfolge
  der Operationen bleiben unverändert; Bildvergleich und AST-Vergleich bestätigen
  dies. Headless-Messung und Dokumentation: `docs/suit-timings-62/`.
- **Comic-Grafiken und Laserschwert (#84, 26.11.2026).** Die fünf Frucht-PNGs
  wurden mit dem eingebauten Bildgenerator durch Comic-Sprites mit Konturen und
  Cel-Shading ersetzt. Körperanker, Größen-Cache und Schnittdarstellung bleiben
  erhalten. Die freigegebene Bombe bleibt bytegenau unverändert. Prompts und
  SHA-256-Werte stehen in `fruit_assets/generation.json`. Das separat generierte
  Schwert liegt in `weapon_assets/laser-sword.png` mit Pixelankern/Prompt in JSON.
  `saber_art.py` bereitet zwei Alpha-Teile einmalig vor und nutzt die vorhandenen
  Affin-/ROI-Hilfen aus `suit_rig.py`: Klinge folgt Spitze→Emitter, Griff folgt
  Emitter→Knauf. Dadurch passen auch wechselnde Klingen-/Grifflängen. Ein weich
  begrenzter generierter Lichtsaum vermeidet große Glow-Flächen; der bestehende
  dynamische Halo und weiße Kern bleiben. Erkennung und Kollisionsmodell ändern
  sich nicht. Bei fehlenden Assets bleibt die prozedurale Waffe verfügbar, mit
  einmaligem Logeintrag. Reproduzierbare Posen-, Spiel- und Laufzeitvorschauen:
  `python tools/preview_comic_art.py`; keine Kamera/Anzeige erforderlich.
- **Asynchrone Inferenz (#56).** YOLO und Pose teilen sich einen einzigen
  Hintergrund-Worker mit höchstens einem wartenden Auftrag je Typ. Neue Bilder
  ersetzen wartende Bilder; es gibt keine FIFO-Bildschlange. Nur der Worker
  verwendet die Netze zur Inferenz. Ergebnisse tragen Quellkennung, Bildform,
  Generation und Aufnahmezeit; Quellenwechsel und Reset verwerfen alte Resultate
  einschließlich noch laufender Aufträge. Ergebnisalter zählt ab Aufnahme, nicht
  ab Fertigstellung. Der Hauptthread wartet weder auf Modellladen noch Inferenz.
  Optischer Fluss überträgt eine neue Pose vom tatsächlich ausgewerteten Bild
  auf das aktuelle Bild; seine Ergebnisse verlängern das Inferenzalter nicht.
  Ein Worker serialisiert die beiden Netze statt gleichzeitiger Inferenzspitzen.
  OpenCV wird vor Workerstart prozessweit auf eine konfigurierbare Threadzahl
  begrenzt. Shutdown stoppt neue Aufträge ohne unbeschränkt auf native Inferenz
  zu warten. Die bisherige Entscheidung gegen asynchrone Inferenz ist damit
  durch expliziten Netzbesitz und Bild-/Quellenidentität ersetzt.
- **Lokale Frucht-Sprites statt einfacher Kreise (#77, 26.11.2026).** Fünf
  realistische Fruchtsorten und eine stilisierte 3D-Spielbombe wurden einmalig mit
  dem integrierten Bildgenerator erzeugt. Transparente PNGs liegen versioniert in
  `fruit-ninja-cv/fruit_assets/`; Prompts, Prüfsummen und Körperanker stehen in
  `generation.json`. `fruit_sprites.py` lädt sechs Originale einmalig und hält
  höchstens 128 skalierte Varianten vor. Größenänderung erfolgt mit vormultipliziertem
  Alpha gegen dunkle Ränder, Compositing nur im sichtbaren Bildausschnitt. Körper
  bleiben am bisherigen Kollisionskreis verankert, Stiele und Lunte sind Dekoration.
  Die Schnittlinie teilt die echte Textur in komplementäre Hälften, die senkrecht
  zum Schnitt auseinanderfliegen. Eigene Fruchtfleisch-Schnittflächen sind nicht
  simuliert. Physik, Trefferlogik und Punkte bleiben unverändert. Fehlende Assets
  werden einmal geloggt und durch die vorhandene prozedurale Darstellung ersetzt.
  Tests und `tools/preview_fruits.py` prüfen Alpha, Bildränder, Schnittrichtungen,
  Größen-Cache und Fallback. Vorschauen/Messwerte: `docs/fruit-previews/`.
- **Klassische Bildverarbeitung statt ML.** Farb-Segmentierung (HSV) + Konturen
  statt MediaPipe o. Ä. → passt zur Kursintention, transparente Pipeline, kein
  Modell-Overhead.
- **Feste Farbbereiche statt Selbst-Kalibrierung.** Pink/Gelb/Grün sind in
  `colors.py` als feste HSV-Bereiche hinterlegt (Hue als Hauptkriterium, S/V mit
  Mindestwert gegen Haut/heller Wand). Kein fehleranfälliges Live-Kalibrieren mehr.
  **Standard ist Pink, und es wird immer nur die EINE aktive Farbe getrackt**
  (keine Union) → keine Fehldetektion durch andere farbige Objekte.
- **Stiftfarbe als versteckte Einstellung (Maus).** Die Farbe wechselt man nur, wenn
  man will: Sie liegt hinter einem **„Stiftfarbe"-Button** im Menü; erst ein
  **Maus-Klick** öffnet die Farb-Kacheln. Das hält das Menü aufgeräumt und umgeht
  das Henne-Ei-Problem (einen andersfarbigen Stift könnte man nicht per Dwell
  wählen, solange er nicht getrackt wird) — Tracking bleibt einfarbig und robust.
- **Fullscreen & auflösungs-responsive.** Beim Start wird die Bildschirmgröße
  crash-frei über `system_profiler` ermittelt (nicht `tkinter` — das bricht mit
  OpenCVs Cocoa-Fenster ab). Gerendert wird auf ein festes **16:10**-Format
  (`config.ASPECT`), das der nutzbaren MacBook-Vollbildfläche entspricht → **kein
  grauer Rand**. Die 16:9-Webcam wird auf 16:10 **zugeschnitten** (nicht gestaucht)
  → keine Verzerrung. Ein globaler Faktor `config.SCALE = HEIGHT / REF_HEIGHT`
  skaliert UI (`utils.draw_text`, Kreise) **und Physik** (Radius, Wurf, Gravitation
  in `fruit.py`); Radius und Geschwindigkeit/Gravitation werden gemeinsam skaliert,
  sodass die Flugbahn proportional bleibt und die Airtime (in Frames) gleich.
- **Herz als Sprite statt Primitive.** Das Herz wird aus der parametrischen
  Herzkurve mit Farbverlauf, Glanz und Kontur in ein gecachtes BGRA-Sprite gerendert
  (`heart.py`) und per Alpha-Blending gezeichnet → sieht wie ein echtes Spiel-Asset
  aus, ohne externe Bilddatei.
- **VR-Dwell-Auswahl.** Start, Schwierigkeit und die Game-Over-Felder (Neustart/
  Startmenü/Quit) werden ausgewählt, indem der Stift einige Sekunden in einem Kreis
  gehalten wird (Ladering). Entkoppelt in `dwell.py` (zeitbasiert, framerate-
  unabhängig, mit injizierbarer Uhr → gut testbar).
- **Farbige Marker statt Hautfarbe.** Gesättigte Pen-Farben liegen weit vom Hautton
  entfernt → keine Verwechslung mit der Hand.
- **Projektil-Physik.** Früchte starten unter dem unteren Rand mit Aufwärts-
  Geschwindigkeit; Schwerkraft erzeugt die Parabel. Launch-Parameter sind so
  gewählt, dass der Scheitel **im Bild** bleibt (nicht oben abgeschnitten).
- **Kollision per Berührung.** Schneiden erfordert keine Mindestgeschwindigkeit;
  es zählt der Abstand zur Klinge (Punkt bei Ruhe, Segment bei Bewegung).
- **Prozedurale Grafik.** Früchte werden gezeichnet (Kreis + Highlight + Stiel) →
  keine Asset-Abhängigkeiten, läuft überall sofort.
- **State-Machine.** Klar getrennte Zustände (FaceScan/NameEntry/Menu/Difficulty/
  Play/GameOver) halten die Loop übersichtlich.
- **Zentrale Konfiguration.** Alle Stellschrauben in `config.py` → einfaches Tuning,
  keine Magic Numbers im Code.
- **Schwierigkeitsgrade als Presets.** `difficulty.py` bündelt die variierenden
  Werte je Stufe. Die Schwierigkeit steckt bewusst im **Tempo** der Früchte
  (höhere Gravitation + Wurfgeschwindigkeit + schnelleres Spawnen); **Leben bleiben
  immer 3**. `Game`/`Fruit` bekommen die gewählte Stufe injiziert → keine global
  verstreuten Magic Numbers. Jede Stufe hat ein **eigenes Leaderboard**.
- **Kombos über ein Zeitfenster.** Mehrere Treffer innerhalb `COMBO_WINDOW_SECONDS`
  zählen als ein Swipe; ab `COMBO_MIN` Früchten gibt es Bonuspunkte.
- **Spielererkennung per Gesicht mit vortrainierten Netzen (Issue #28).** Vor der
  Schwierigkeitsauswahl erkennt das Spiel den Spieler und ordnet ihm den Highscore
  zu. Klassische Verfahren (Haar-Cascade + LBPH) gibt es in OpenCV 5 nicht mehr
  (Haar nur noch in OpenCV 4, LBPH nur in opencv-contrib). Das Team hat sich deshalb
  für die in OpenCV 5 enthaltenen DNN-Verfahren entschieden: **YuNet** findet
  Gesichter, **SFace** berechnet aus dem ausgerichteten 112x112-Ausschnitt einen
  Merkmalsvektor; gleiche Person ab Kosinus-Ähnlichkeit 0,363. Genauer und
  lichtrobuster als LBPH, aber eine bewusste Ausnahme von „kein ML“ – nur für die
  Spielererkennung, nicht für die Stifterkennung. Die Modelle (OpenCV Model Zoo,
  ca. 39 MB) werden beim ersten Start nach `models/` geladen und per SHA256 geprüft,
  nicht ins Repo eingecheckt. Ohne Modelle (offline) startet das Spiel direkt im
  Menü und jeder spielt als Gast.
- **Gesichtsscan als erster Bildschirm, Einlernen im Spiel.** Statt eines separaten
  Einlern-Programms hält man das Gesicht in einen Kreis: Ein bekannter Spieler gilt
  nach 5 übereinstimmenden Frames als erkannt (nicht nach einem Einzelbild); bei
  einem unbekannten Gesicht werden 8 ausgerichtete Ausschnitte im Abstand von 0,3 s
  aufgenommen (leichte Kopfbewegungen → robustere Referenz), danach wird der Name
  abgefragt. Gescannt wird beim Start und über „Spieler wechseln“, nicht vor jeder
  Runde. Die Namenseingabe läuft per Stift über eine Bildschirmtastatur (Dwell
  0,8 s statt 3 s pro Taste, sonst zu langsam); die echte Tastatur geht zusätzlich.
  Logik (`FaceScanner`, `NameEntry`) ist von der Darstellung getrennt und mit
  injizierbarer Uhr testbar.
- **Referenzbilder sind biometrische Daten.** `faces/` liegt nur lokal (in
  `.gitignore`); die Tests nutzen gemeinfreie NASA-Fotos (`tests/data/QUELLEN.md`).
- **Kameraauswahl: Suche einmal beim Start, vor dem Öffnen (Issue #31).** OpenCV
  kennt keine Kameraliste, also werden die Indizes 0–4 durchprobiert (ca. 1 s je
  Kamera, auf dem Test-Laptop 2,1 s). Eine Suche im Hintergrund während des
  Spiels wurde verworfen: Front- und Rückkamera eines Laptops hängen oft am selben
  Controller, der nur einen Datenstrom liefert – die laufende Kamera lieferte
  während der Suche keine Bilder mehr. Beim Wechsel wird die alte Kamera vor dem
  Öffnen der neuen freigegeben; scheitert die neue, bleibt die alte. Die Wahl steht
  in `settings.json` (lokal, nicht in git); fehlt die Kamera beim nächsten Start,
  wird `CAMERA_INDEX` bzw. irgendeine gefundene genommen. Unter Windows wird MSMF
  mit MJPG verwendet (DirectShow: nur 5 fps bei 1080p). Der Kamera-Button steht
  auch auf dem Gesichtsscan, dem ersten Bildschirm – sonst käme man mit der
  falschen Kamera weder durch den Scan noch ins Menü.
- **Highscore als JSON.** `highscore.py` kapselt Laden/Schreiben der Top-3 und ist
  so unabhängig testbar (defekte/fehlende Datei → leere Liste).
- **Sound entkoppelt & non-blocking.** `Game` ruft nur `sounds.play(name)`; in Tests
  wird ein `NullSound` injiziert. WAVs werden synthetisiert (keine Asset-Dateien),
  Wiedergabe ohne die Game-Loop zu blockieren: `winsound` unter Windows, `afplay` auf macOS
  (siehe CR-24, #74).
- **Logging statt Prints.** Rotierendes Logfile unter `logs/`; unbehandelte Fehler
  werden mit Traceback geloggt → nachvollziehbares Debugging nach einem Problem.
- **Test-case-basiert.** Die gesamte Logik (Geometrie, Tracking, Physik, Spiel) ist
  headless über `pytest` abgesichert und unabhängig von Kamera/GUI testbar.
- **Weltraum-Hintergrund per Referenz-Differenz (`background.py`).** Der Spieler wird
  freigestellt und vor einen Weltraum-Hintergrund gesetzt. Verfahren: einmalig ein
  **Referenzbild** des leeren Hintergrunds aufnehmen (Countdown beim Start, Taste `b`
  zum Neuaufnehmen), dann pro Frame `cv2.absdiff` → Graustufen → `threshold` →
  Morphologie (Open/Close) → Vordergrund-Maske; Hintergrund-Pixel werden durch das
  Weltall ersetzt (`composite_space`). Bewusst das **einfache, deterministische**
  Verfahren statt MOG2: reine Funktionen → headless testbar, keine adaptive Drift
  (ein stillstehender Spieler verschwindet nicht). Grenze: setzt eine **statische
  Kamera + gleichbleibendes Licht** voraus. Das **Tracking bleibt unberührt** – es
  arbeitet weiter auf dem rohen `clean`-Frame, nicht auf dem komponierten Bild. Das
  Weltall ist ein **statisches Asset** (`assets/space.png`), das – wie die Sounds –
  beim ersten Start generiert wird, falls es fehlt, und durch ein echtes Foto
  ersetzbar ist.
  - **Performance:** Gemessen ist der teuerste Schritt **nicht** die Morphologie
    (~1 ms full-res), sondern das **Compositing**: `np.where` über das ganze Frame
    kostet ~5,7 ms. Lösung: Compositing per **`cv2.copyTo`** (optimierte maskierte
    Kopie, in-place, ~0,7 ms); Segmentierung bleibt in **voller Auflösung**
    (Downscaling lohnt nicht – die Resizes kosten mehr, als die kleinere Morphologie
    spart). Gesamt-Pipeline **~2,5 ms/Frame** statt ~8,5 ms (~3,4×).
  - **Gesicht sauber freistellen (gefüllte Silhouette).** Wo der Hautton der Wand
    ähnelt, fällt die Differenz unter den Schwellwert → Löcher im Gesicht. Daher wird
    die Maske nach der Morphologie zu einer **gefüllten Silhouette** gemacht: externe
    Konturen oberhalb `config.BG_MIN_BLOB_FRAC` werden **ausgefüllt** gezeichnet →
    Innenlöcher verschwinden, Mini-Blobs (Rauschen) fallen raus.
  - **Referenz nur bewusst (Taste `b`), kein Auto-Capture.** Der Spieler muss zur
    Menübedienung im Bild stehen – ein automatisches Aufnehmen beim Start würde seine
    Silhouette ins Referenzbild „einbrennen". Daher wird die Referenz erst per `b`
    (mit Countdown zum Aus-dem-Bild-Gehen) aufgenommen; bis dahin zeigt das Spiel das
    rohe Kamerabild mit einem dezenten Hinweis.
  - **Vier Hintergrund-Modi (wählbar im Menü).** Über einen „Hintergrund"-Button
    (Maus-Klick, links unten über „Stiftfarbe") schaltet man zyklisch zwischen
    `greenscreen` / `normal` / `yolo` / `off` (`background.MODES`, `next_mode`):
    - `greenscreen` – **Chroma-Key**, robust gegen ungleichmäßiges Licht, damit nie
      Grün durchscheint (nicht nur die Ränder weggeschnitten): zwei billige C-Detektoren
      werden **ver-odert** – `cv2.inRange` über einen großzügigen HSV-Bereich
      (`config.GREEN_LOWER_HSV`/`GREEN_UPPER_HSV`) **und** eine helligkeitsunabhängige
      **Grün-Dominanz** `G − max(B,R) ≥ GREEN_DOMINANCE` (sättigende `cv2.subtract`),
      die auch dunkles/verwaschenes Grün außerhalb der HSV-Box erfasst. Der Backdrop
      wird per **`MORPH_CLOSE`** zuerst verdichtet (vereinzelte Nicht-Grün-Pixel im
      Grünfeld werden absorbiert → ganzes Feld keyt aus, nicht nur die Kante), dann
      `bitwise_not` → `MORPH_OPEN`. Die Silhouette wird **bewusst nicht gefüllt**
      (anders als beim absdiff-Verfahren): Grün *innerhalb* der Körperkontur – etwa
      im Kreis der Arme – ist echter Hintergrund und muss ausgekeyt bleiben. Rausch-
      Blobs entfernt stattdessen `_drop_small_blobs` per `connectedComponentsWithStats`
      + LUT-Relabeling, **ohne Löcher zu schließen**. Braucht **keine** Referenz-
      aufnahme und kommt mit bewegtem Spieler klar. Kosten **~5 ms/Frame** (volle
      Auflösung); Downscaling hilft kaum und macht die Kanten blockig → bewusst volle
      Auflösung (wie beim absdiff-Verfahren).
    - `normal` – das oben beschriebene **absdiff-Referenz**-Verfahren (Taste `b`).
    - `yolo` – **YOLOv8-seg Personensegmentierung** (`yolo_seg.py`, Issue #38): schneidet
      den Spieler aus **jedem** Hintergrund frei, **ohne Greenscreen und ohne Referenz**.
      Läuft als **ONNX über `cv2.dnn`** – wie die Gesichtserkennung (YuNet/SFace) und
      bewusst **ohne `torch`/`ultralytics`** zur Laufzeit; das Modell (`yolov8n-seg.onnx`,
      ~13 MB) wird beim ersten Start nach `models/` geladen (SHA256-geprüft), fehlt es,
      fällt der Modus sauber auf „aus" zurück. Der Decode der rohen YOLO-Ausgaben
      (Boxen + 32 Masken-Koeffizienten × 32 Prototyp-Masken, Person-Klasse, NMS) liegt in
      **reinen, headless getesteten** Funktionen. Inferenz (~15 ms) läuft nur jeden
      `YOLO_EVERY_N`-ten Frame auf 320px-Letterbox, die Maske wird dazwischen gehalten →
      **~5 ms/Frame** im Schnitt. Diese Maske speist Freistellung **und** den
      Ganzkörper-Anzug (`suit.py`). (Modell exportiert aus Ultralytics
      YOLOv8n-seg, AGPL-3.0, als Release-Asset gehostet.)
    - `off` – kein Compositing, rohes Kamerabild.
    Alle Modi nutzen dasselbe `composite_space`; nur die Maskenquelle unterscheidet
    sich (greenscreen und absdiff teilen zusätzlich die Nachbearbeitung `_refine_mask`).
    Die Wahl wird in `settings.json`
    (`background_mode`, via `cameras.load/save_background_mode`) **persistiert** –
    analog zur Kamerawahl. Default ist `normal` (unverändertes Verhalten).
- **Artikulierter EVA-Raumanzug mit durchsichtigem Visier (Weiterentwicklung #37/#38).**
  `suit_rig.py` setzt acht lokal mitgelieferte RGBA-Teile zusammen: Rumpf mit
  Halsring/Brustmodul, Oberarm, Unterarm, Handschuh, Oberschenkel, Unterschenkel,
  Stiefel und starre weiße Helmschale. Materialdetails sind einmalig generierte
  PNGs, keine API-/Bildgenerierung zur Laufzeit. Transparente Ränder und die echte
  Visieröffnung werden validiert; Anker liegen in `suit_assets/anchors.json`.
  - `pose_tracking.py`: BlazePose-Personeninitialisierung (224px, Hüfte/Skala/Drehung)
    und 33 Landmarks (256px) aus OpenCV Zoo, ausschließlich `cv2.dnn` + NumPy.
    Die zwei zusätzlichen Apache-2.0-ONNX-Modelle sind zusammen 17,55 MB, SHA256-geprüft
    und lokal gecacht; keine zusätzlichen ML-Pythonpakete. Die vorhandene
    Personenmaske wählt den Spieler aus. Initialisierung wird pro fünf
    Landmark-Inferenzen erneuert; Pose-Inferenzen standardmäßig alle 0,10 s.
  - Landmark-Koordinaten werden über die inverse affine ROI-Transformation korrekt
    ins aktuelle Kamerabild zurückgeführt. Ein One-Euro-Filter (`smoothing.py`, #100)
    bremst kleine Messfehler; große Bewegungen werden weitgehend sofort übernommen. Zwischen
    Inferenzen folgt pyramidal Lucas-Kanade-Flow den sichtbaren Gelenken.
    Ohne gültige Präsenz/Visibility keine Gliedmaße; außerhalb des Bilds liegende
    Gelenke werden verworfen. Nach höchstens 0,20 s ohne verifizierte Pose endet
    die Überbrückung. Quellenwechsel oder fehlender Körper setzen alle Puffer zurück.
  - Rumpf per perspektivischer Vierpunktabbildung, Gliedmaßen separat entlang der
    jeweiligen Knochenachse mit unabhängiger Breite; diese wird an der lokalen
    Silhouette angepasst. Z-Tiefe bestimmt grob die Ebenenfolge. Das ist ein
    **2,5D-Overlay**, kein physikalisch simulierter 3D-Anzug. Starkes Drehen aus
    der Frontalansicht und verdeckte Gliedmaßen bleiben Grenzen.
  - Aktuelles `clean` bleibt unverändert. YuNet-Box, beim kurzen Face-Ausfall
    kalibrierte Pose-Augenabstände und begrenzte Historie verankern den Helm.
    Das echte Gesicht wird unverzerrt aus `clean` in die tatsächliche Alphaöffnung
    übernommen; Glas ist zentral nahezu klar, Reflexe liegen weich an der Seite.
    Nach dem Verlust aller Kopfhinweise verschwindet der Helm. Bei komplett
    fehlender Geometrie erscheint das Original statt eines weiß übermalten Gesichts.
  - Premultipliziertes Alpha wird nur in geclippten Ziel-ROIs transformiert;
    kein schwarzer Saum und keine wachsende Sammlung skalierter Sprites. Einmal
    geladener, auf 384px begrenzter Asset-Satz benötigt rund 23 MiB Pixelpuffer.
    Echte Löcher zwischen Armen bleiben erhalten. Inward-Feathering glättet
    Segmentierungskanten, ohne die Personenmaske in den Hintergrund zu vergrößern.
  - Reihenfolge: `clean` → aktueller Stift → Segmentierung/Gesicht/Pose → Hintergrund
    → Stoffunterlage → Beine/ferne Arme → Rumpf/Schultern → Helm/Kameragesicht/Glas
    → vordere Unterarme/Handschuhe → Original-Stiftpixel → Spiel/UI/Lichtschwert.
    Der Stift bleibt auch dann sichtbar, wenn YOLO ihn aus der Personenmaske entfernt.
    Ein Face-Scan wird mit dem Anzug geteilt, statt YuNet doppelt auszuführen.
  - Stufenzeiten misst `perf.FrameStats` (Taste `p`); das frühere `frame_metrics.py`
    war nie angeschlossen und wurde entfernt. Echte Live-FPS werden erst mit
    angeschlossener Kamera/Anzeige bestätigt. Reproduzierbare Vorschauen und Messungen:
    [EVA-Implementierung und Prüfung](docs/astronaut-suit.md).
- **Stift als Lichtschwert, Griff auf der Hand (`lightsaber.py`).** Am Stift wird auf
  jedem Bildschirm ein Lichtschwert gezeichnet. Die Klingenspitze ist der Punkt, der
  schneidet (die Stiftspitze); der **Griff sitzt auf der Hand**, die Klinge läuft von
  der Spitze zur Hand und kippt mit ihr. Verlauf der Entscheidungen:
  1. Erste Fassung: Richtung aus der Form der Farbmaske (`fitLine`), Griff über dem
     Stift → im Live-Test unruhig, verworfen.
  2. Statisch senkrecht nach unten → ruhig, aber unrealistisch.
  3. Klinge von der Spitze bis zur erkannten Hand → Länge und Richtung sprangen mit
     jeder Ungenauigkeit der Handerkennung, im Live-Test verworfen.
  4. Jetzt: **Spitze am Stift**; die Hand bestimmt die **Richtung**, und die
     Klingenlänge pendelt sich langsam (5 % pro Frame, nur in übernommenen Frames,
     begrenzt) so ein, dass der Griff auf der Hand sitzt – danach praktisch konstant,
     Zittern der Handerkennung mittelt sich heraus.
     Hand = die zur Spitze nächste ausreichend große Hautfläche (YCrCb,
     `lightsaber.skin_mask`) innerhalb `SABER_HAND_RADIUS`, Gesicht ausgeschlossen, davon nur
     der Teil in Handgröße direkt am Stift. Gegen Zappeln: Richtung stark geglättet;
     ein Sprung > 45° wird erst übernommen, wenn er 4 Frames anhält; Neigung höchstens
     75° aus der Senkrechten (Haut oberhalb der Spitze zählt nie); ohne Hand erst kurz
     halten, dann langsam in die Senkrechte zurückschwenken.
  5. **Griff am Handschuh (#46).** Mit EVA-Anzug hängt der Griff am Handschuh, den der
     Anzug pro Frame ohnehin aus BlazePose zeichnet (Handgelenk 15/16 → Zeigefinger
     19/20; `SuitRenderer.last_parts`, Teile `glove_l`/`glove_r`) – wie eine Waffe am
     Befestigungspunkt (Socket) des Hand-Knochens in einer Game-Engine. Die Griffmitte
     liegt in jedem Frame auf der Handflächenmitte (`SABER_GLOVE_GRIP` = 45 % vom
     Handgelenk zu den Fingerspitzen, passend zu `suit_assets/glove.png`); die Klinge
     läuft von der Stiftspitze dorthin. Kein langsames Einpendeln, keine
     4-Frame-Bestätigung und keine Neigungsgrenze: Die Pose ist schon geglättet
     (`PoseTracker` mit LK-Flow und One-Euro-Filter, #100), eine zweite Glättung würde nur verzögern – bei live
     ~7,5 FPS brauchte das Einpendeln Sekunden. Es zählt der Handschuh, der dem Stift am
     nächsten ist (innerhalb `SABER_HAND_RADIUS`); die andere Hand übernimmt nur, wenn
     sie deutlich näher ist (`SABER_HAND_SWITCH` = 0,7). Handschuhdaten gelten nur für den
     Frame, in dem der Anzug sie gezeichnet hat (`main` setzt sie pro Frame neu).
     **Kosten:** keine zusätzliche Inferenz. Gemessen bei 1491×932 (MacBook Air M3)
     entfallen Hautmaske (2,3 ms) und Handsuche (1,9 ms), zusammen ≈ 4,2 ms pro Frame; der
     Griffpunkt kostet ~0,001 ms. Die Hauterkennung bleibt Fallback (Anzug aus, Modus
     „Aus“, Pose verloren) und wird nur noch berechnet, wenn kein Handschuh in Reichweite
     ist (`skin` als Callable). Verworfen: ein eigenes Handmodell (MediaPipe Hand
     Landmarker, OpenCV-Zoo-Handpose) – zusätzliche Netzinferenz pro Frame und trotzdem
     nicht deckungsgleich mit dem gezeichneten Handschuh. Die Kosten zeigt die Stufe `saber`
     der Frame-Statistik (`perf.py`: Log, `logs/perf.csv`, Taste `p`); ein Wechsel der
     Quelle (Handschuh ↔ Hautfarbe) wird erst geloggt, wenn er einige Frames anhält.
  Kosten: Handsuche ~5 ms (Abstände nur für Hautpixel statt für das ganze Fenster);
  die Gesichtserkennung wird pro Frame nur einmal berechnet und mit dem Raumanzug
  geteilt. Die Hauterkennung (YCrCb, halbe Auflösung) liegt in `lightsaber.py`, seit
  der Ganzkörper-Anzug keine Haut-Ausnahme mehr braucht; sie läuft auf dem rohen
  Kamerabild, findet die Hand also auch, wenn der Anzug sie als Handschuh zeigt. Dicker Strahl (weißer Kern + zwei additive Leucht-Schichten).
  Der Marker-Tracker liefert im Modus `point_mode="tip"` (`config.PEN_POINT`) das
  obere Stiftende; sein Standardmodus bleibt `centroid`. Die Schnitt-Logik selbst ist
  unverändert.

- **Code-Review #41 (CR-01 bis CR-10).** Jeder Befund wurde zuerst auf dem aktuellen
  Stand reproduziert, dann per Regressionstest festgehalten und behoben. Für die
  Übergänge zwischen Modulen gibt es jetzt `tests/loop_harness.py`: Er lässt die
  echte Hauptschleife `main._run_game_loop` mit einer Fake-Kamera und
  ausgeschalteten OpenCV-Fenstern headless laufen.
  - **CR-01 Klinge: Messung getrennt vom sichtbaren Schweif.** `Blade` führt zwei Puffer.
    `points` ist der sichtbare Schweif, der beim Trackingverlust ausläuft. `_live`
    enthält die letzten zwei echten Messungen. Kollision (`segment`,
    `current_point`) nutzt nur `_live`. `None` leert `_live` sofort, und die erste
    Messung danach beginnt einen neuen Schweif. So schneidet die Klinge weder
    an der alten Position weiter noch quer über die Lücke.
  - **CR-05/06 Wahrnehmung zuerst, einmal pro Frame.** Der Stift wird direkt nach
    dem Kopieren des Kamerabilds getrackt, und zwar einmal für alle Zustände. Seine
    Maske (`tracker.last_mask`) geht an den Anzug. `suit.dress` sichert die
    Stiftpixel vor dem Zeichnen und setzt sie nach Brustpanel und Helm wieder ein.
    Der Stift bleibt dadurch in jeder Render-Stufe sichtbar.
  - **CR-02 Kamera gilt erst mit Bild als offen.** `cameras._open` verlangt
    innerhalb von `FIRST_FRAME_TRIES` Versuchen ein Bild. Ein Wechsel gibt die alte
    Kamera nur frei, wenn sie existiert. Scheitert auch die Rückkehr zur alten
    Kamera, wird das als Fehler geloggt und `index=None` gesetzt. `read()` liefert
    dann `(False, None)` statt abzustürzen.
  - **CR-09/10 YOLO ist optional und an die Quelle gebunden.** Inferenzfehler
    (`cv2.error`, `ValueError`, `IndexError`) und I/O-Fehler beim Laden werden einmal
    geloggt. Danach setzt der Segmentierer `failed`, und die Schleife schaltet ihn
    ab, statt pro Frame Fehler zu werfen. Der Maskencache hängt an
    `source=(Kameraindex, Modus-Session)` und wird nach einem Kamera- oder
    Moduswechsel neu berechnet. Eine alte Maske landet so nie auf einem neuen Bild.
  - **CR-03 Gesichtseinlernen = eine zusammenhängende Session.** `FaceScanner` duldet
    kurze Aussetzer bis `FACE_SCAN_GAP` (0,5 s). Ist das Gesicht länger aus dem Kreis,
    werden die gesammelten Bilder und Stimmen verworfen. So werden nie Gesichter
    zweier Personen zu einem Profil gemischt.
  - **CR-04 Grüner Stift ist mit Greenscreen unvereinbar.** Die Regel steht in
    `pen_allowed` / `pen_for_mode`. Im Menü ist das grüne Farbfeld im
    Greenscreen-Modus durchgestrichen. Ein Klick darauf zeigt einen Hinweis statt
    die Farbe zu wählen. Wird auf Greenscreen umgeschaltet, während Grün aktiv
    ist, fällt der Stift auf Pink zurück, mit Hinweis.
  - **CR-07 Highscore: Fehler unterscheiden, nichts verlieren.** `_read` meldet
    `missing`, `corrupt` oder `unreadable`. Eine nicht lesbare Datei (z. B. gesperrt)
    wird nie überschrieben. Eine kaputte Datei wird als `.corrupt` gesichert. Geschrieben
    wird über eine `.tmp`-Datei mit `os.replace`, also atomar. `add_entry` liefert
    `saved`, und der Game-Over-Bildschirm meldet „Highscore konnte nicht gespeichert
    werden“.
  - **CR-08 Bildschirm unter Windows.** Messung am Demo-Laptop (Windows 11, 200 %
    Skalierung):

    | | Wert |
    |---|---|
    | Logische Auflösung | 1440×960 (3:2) |
    | Physische Auflösung | 2880×1920 |
    | Vorher erkannt | Fallback 1280×720 (`system_profiler` fehlt unter Windows) |
    | Vorher Canvas | 1152×720 (16:10), im Vollbild auf 3:2 gestreckt, also ca. 6 % horizontale Verzerrung |

    Die Mauszuordnung ist korrekt. Versuch: Ein 800×450-Fenster zeigt ein
    400×300-Bild. Ein Klick bei (600, 225) wird als (300, 150) gemeldet.
    OpenCV rechnet Mausklicks also selbst in Bildkoordinaten um, und Klick
    und Dwell treffen trotz Streckung.
    Lösung: `detect_screen_size` liest unter Windows `GetSystemMetrics`. Das liefert
    logische Pixel, also dieselben Einheiten wie das Fenster, ohne DPI-Awareness.
    `canvas_size` übernimmt außerhalb von macOS das Seitenverhältnis des Bildschirms,
    deshalb gibt es keine Verzerrung mehr.
    Die Höhe ist auf `MAX_CANVAS_HEIGHT = 720` begrenzt. Gemessen mit der echten
    Schleife (Greenscreen, Anzug, Lichtschwert):

    | Canvas | Zeit pro Frame (Median) |
    |---|---|
    | 1152×720 | 45 ms |
    | 1080×720 | 45 ms |
    | 1440×960 | 88 ms |

    Auf dem Demo-Laptop gilt also: Canvas 1080×720 (3:2), Vollbild unverzerrt.
    macOS behält 16:10 bei voller Bildschirmhöhe (unverändert).
- **Performance-Review #42 (PERF-01 bis PERF-08).** Reihenfolge wie im Issue:
  erst messen, dann Zeitmodell, dann Initialisierung, dann Kosten senken.
  - **PERF-06 Diagnose (`perf.py`).** `FrameStats` misst pro Frame die Stufen `read`,
    `prep`, `track`, `segment`, `composite`, `face`, `suit`, `screen`, `saber`, `show`
    und fasst alle 10 s zusammen: echte Frames/s, Median/P95 der Frame-Zeit und jeder
    Stufe, Fehlreads, Maxima. Ausgabe als **eine** Logzeile pro Fenster, als CSV
    (`logs/perf.csv`) und per Taste `p` im Bild. Eine Stufe zählt nur in den Frames,
    in denen sie lief; die teure YOLO-Inferenz (alle N Frames) wird so nicht von den
    billigen Cache-Frames verdeckt (`yolo_infer`, getrennt von `segment`).
    Grenze: Gemessen wird Rechenzeit und Wartezeit *in der Schleife*. `read` zeigt,
    wie lange auf die Kamera gewartet wurde. Die echte Latenz Kamera → Bildschirm
    (Belichtung, USB, Anzeige) lässt sich nur von außen messen und bleibt eine
    Zielgeräte-Abnahme.
  - **PERF-01 Spielzeit in Sekunden.** `Game.update(blade, dt)` bekommt die echte Zeit
    seit dem letzten Frame. Wurfparabel exakt (`y += v·dt + ½·g·dt²`), Spawn-Timer mit
    Restzeit, Kombofenster und Schnittanimation in Sekunden, Kombo-Banner in Echtzeit.
    `Game.time_scale` skaliert nur die Simulation (für die Zeitlupe aus #34), nicht
    die Kameraauswertung und nicht UI-Timer. Pausen werden auf `MAX_FRAME_DT` (0,25 s)
    gekappt. Der Schnitt wird vor der Bewegung ausgewertet (die Positionen, die der
    Spieler sah), damit CR-01 erhalten bleibt. Die alten Werte (auf 30 FPS abgestimmt)
    wurden 1:1 umgerechnet (Gravitation ·900, Geschwindigkeiten ·30, Intervalle /30).
    Zufall ist per `rng` injizierbar, deshalb sind die Bahnen bei 15/30/60 FPS
    deterministisch vergleichbar testbar.
  - **PERF-07 YOLO bei Bedarf.** `LazySegmenter` lädt Download, Hashprüfung und Netz
    erst beim ersten Wechsel auf den Modus `yolo`, in einem Hintergrundthread (das Menü
    bleibt bedienbar, Hinweis „wird geladen“). Der Thread baut den Segmentierer nur;
    die Inferenz läuft weiter im Spiel-Thread. Ein Fehler bleibt bestehen und löst
    keinen Neuversuch pro Frame aus; erst die erneute Auswahl des Modus startet einen
    neuen Versuch (abgestimmt mit CR-09). Der Download hat ein Timeout
    (`YOLO_DOWNLOAD_TIMEOUT`).
  - **PERF-05 Eine Gesichtsdetektion pro Frame.** Im Zustand FACE_SCAN liefert der Scan
    (Detektion + Erkennung) die Box für Helm und Lichtschwert mit. Sonst läuft höchstens
    eine günstige Detektion pro Frame, auch wenn sie kein Gesicht findet. Volle
    Wiedererkennung gibt es nur in FACE_SCAN.
  - **PERF-08 Maskenalter.** `BodySegmenter` meldet pro Aufruf `inferred`, `mask_age`
    und `last_inference_seconds`. Budget `YOLO_MAX_MASK_AGE` (0,1 s): Eine
    zu alte Maske wird früher aufgefrischt, aber nur, wenn eine Inferenz selbst günstig
    ist (höchstens das halbe Budget). Sonst würde bei langsamer Hardware jede Inferenz
    die Frames weiter verlangsamen (Rückkopplung, im Messlauf aufgetreten). Eine
    asynchrone Inferenz war damals bewusst nicht gebaut. **Durch #56 ersetzt:**
    Netzbesitz, Quellen-/Bildidentität und Ergebnisalter sind jetzt im Worker
    festgelegt; siehe die aktuelle ADR zur asynchronen Inferenz oben.
  - **PERF-04 Verarbeitungsskala.** `TRACK_SCALE = 0.5` und `GREEN_SCALE = 0.5`. Der Tracker
    skaliert Morphologie- und Weichzeichner-Kernel und die Flächenschwelle mit
    (ein fester 5×5-Kernel löschte Stifte unter 8 px komplett); Punkt und `last_mask`
    liegen wieder in Frame-Koordinaten. Greenscreen skaliert die Maske mit linearem
    Hochskalieren und Schwellwert zurück (glatte Kanten statt Blöcke). Gemessen auf
    1080×720 (synthetisch: Körper, Haare, Arm, Stift): Greenscreen 12,5 → 4,3 ms bei
    IoU 0,995 (0,1 % der Pixel am Rand weichen ab); Tracker 9,5 → 1,6 ms. Stifte von
    3 bis 12 px Breite werden bei 0,5 weiterhin in 15/15 Frames gefunden, die Spitze
    liegt etwa 2 bis 3 px ungenauer (bei Fruchtradien ab 34 px ohne Wirkung).
    Die Skalen sind in `config.py` einstellbar, `1.0` stellt den alten Zustand her.
    Offen als Zielgeräte-Abnahme: Vergleich mit realen Szenen (Hände, Haare, schnelle
    Bewegung).

  Vorher/Nachher-Messung am Demo-Laptop: identische aufgezeichnete Kamerabilder (1080p)
  bzw. dieselbe synthetische Szene laufen durch die echte `_run_game_loop` des Stands vor
  #42 (Canvas 1152×720) und des neuen Stands (1080×720), ohne Kamera-Wartezeit
  und ohne Fenster; das Ergebnis ist reine Rechenzeit pro Schleifendurchlauf:

  | Szene / Modus | vorher Median | nachher Median | vorher FPS (Mittel) | nachher FPS (Mittel) |
  |---|---:|---:|---:|---:|
  | Greenscreen + Anzug (synthetisch) | 119,1 ms | 50,9 ms | 8,7 | 15,0 |
  | YOLO + Anzug (reale Bilder) | 131,3 ms | 119,1 ms | 7,8 | 8,4 |
  | Aus, ohne Anzug (reale Bilder) | 35,3 ms | 39,1 ms | 24,0 | 22,5 |

  Einordnung: Der Greenscreen-Pfad profitiert deutlich. Bei YOLO bleibt der Gewinn klein,
  weil hier die Inferenz (auf diesem Laptop ca. 70 ms statt der im Review gemessenen
  21 ms) und der Anzug (30 bis 58 ms in der Live-Schleife) dominieren. Der Unterschied
  bei „Aus“ liegt im Rauschen (Läufe schwanken um ±10 %). Systemlast und Takt waren
  nicht fixiert; es wird kein kausaler Speedup über einzelne Läufe hinaus behauptet.
  Die Live-Messung mit der ELP-Kamera (Index 2) war nicht möglich, weil sie nicht
  angeschlossen war (Kamera 0, 1920×1080, wurde stattdessen verwendet).
  Offen: Der prozedurale Anzug ist auf diesem Gerät der größte Einzelposten.

- **Fehlerbehebung aus dem Code-Review #55 (CR-11 bis CR-19, 12.11.2026).** Jeder Fehler
  wurde zuerst als Test nachgestellt (rot) und dann behoben; 36 neue Tests. Ein Review des
  Pull Requests #76 ergab drei Nachbesserungen, die unten mit „Nachtrag“ markiert sind.
  - **CR-11 (#63) Bildschirmwechsel.** `DwellTracker.reset(require_exit=True)`: Nach einem
    Wechsel zählt ein Ziel erst, wenn der Stift alle Ziele einmal verlassen hat (oder
    verloren ging). „Startmenue“ und „Quit“ liegen an derselben Stelle, „Start“ im Kreis
    „Mittel“; das Layout zu verschieben hätte das Problem bei der nächsten Änderung wieder
    erzeugt. Die Tastenwiederholung der Namenseingabe (`key_dwell.reset()` nach einer Taste)
    bleibt bewusst ohne Sperre, sonst ginge kein Doppelbuchstabe mehr. Nachtrag: Ein
    verlorener Stift hebt die Sperre erst nach 0,5 s auf (`lost_unlock_seconds`); ein
    einzelner Aussetzer der Erkennung würde sie sonst lösen, während der Stift auf dem Ziel
    ruht.
  - **CR-12 (#64) Bombe im selben Schwung.** `_handle_slicing` zählt die vor der Bombe
    geschnittenen Früchte zur Kombo, bevor das Spiel endet; danach läuft in diesem Frame
    keine Physik mehr (kein Leben, kein „miss“-Ton nach Game Over).
  - **CR-13 (#65) Umlaute in Spielernamen.** `cv2.imread/imwrite` scheitern unter Windows an
    Pfaden wie `faces/Jürgen`. `utils.imread/imwrite` gehen über `imencode/imdecode` und
    normale Dateizugriffe. `FaceIdentifier.enroll` liefert `Enrolled(added, saved)`; der
    Spieler bleibt in der Sitzung nutzbar, schlägt das Speichern fehl, wird das geloggt und
    im Menü angezeigt. Nachtrag: Auch `enroll.py` speichert über `utils.imwrite` und zählt
    nur tatsächlich geschriebene Bilder. Offen: `cv2.dnn.readNetFromONNX` und die Sprite-/Hintergrundbilder
    lesen Pfade mit Umlaut weiterhin über OpenCV direkt (Repo unter einem Benutzerpfad mit
    Umlaut).
  - **CR-14 (#66) Lichtschwert.** Beim Wechsel vom Handschuh zur Hautsuche wird die Klingenlänge
    auf `min_blade` bis `max_blade` begrenzt statt auf 0 zu fallen.
  - **CR-15 (#67) Modell-Download.** Ein Pfad für alle drei Modelle: `model_download.py`
    (Timeout, Hash beim Schreiben der `.part`-Datei, erst bei passendem Hash an den Endnamen
    verschoben, Größenlimit). Eine beschädigte Datei aus einem früheren Lauf wird bei erlaubtem
    Download ersetzt; ohne Download bleibt sie unangetastet und wird gemeldet. Auch ein
    Verbindungsabbruch (`http.client.HTTPException`) endet als `RuntimeError`.
    `MODEL_DOWNLOAD_TIMEOUT = 20` gilt auch für Gesichts- und Posemodelle. Damit ist auch
    CR-21 erledigt.
  - **CR-16 (#68) Dateipfade.** `config.BASE_DIR` (Programmordner); `settings.json`,
    `highscores.json`, `logs/perf.csv` und `logs/fruit-ninja.log` liegen dort, egal von wo
    gestartet wird. Wer bisher aus dem Repo-Wurzelordner gestartet hat, hat dort eigene
    Dateien, die nicht mehr gelesen werden.
  - **CR-17 (#69) Kamera verloren.** `Camera.reopen()` probiert die zuletzt funktionierende,
    dann die konfigurierte und dann alle übrigen Kameras. Ohne Kamera zeigt die Schleife einen
    Hinweis und versucht es alle `CAMERA_REOPEN_INTERVAL` (1 s); erst nach
    `CAMERA_LOST_TIMEOUT` (30 s) endet das Spiel, Taste `q` beendet jederzeit. Liefert eine
    geöffnete Kamera nur keine Bilder, gilt weiter `MAX_FRAME_FAILURES`.
  - **CR-18 (#70) Namen.** `face_id.name_problem`: „Gast“ und vergebene Namen (ohne
    Beachtung der Groß-/Kleinschreibung, die Ordner sind unter Windows nicht
    unterscheidend) werden abgelehnt, mit Hinweis in der Namenseingabe. Ein leerer Name
    bleibt erlaubt („Spieler N“).
  - **CR-19 (#71) Stiftmaske.** `MarkerTracker.pen_mask` enthält nur die Kontur, die als Stift
    gewählt wurde; der Anzug schont nur sie. `last_mask` bleibt die Maske aller
    stiftfarbenen Pixel für die Debug-Ansicht (Taste `d`). Ein pinkes Kissen im Raum scheint
    damit nicht mehr durch den Weltraum. Nachtrag: Stiftfarbene Flächen direkt neben der
    gewählten Kontur (halbe Stiftlänge Abstand) gehören mit zur Maske, sonst würde der Anzug
    den Teil des Stifts überdecken, den die Faust vom Rest trennt.
- **Agent-Wartezeit: Short-Video-Fenster per Hook (#48, `fruit-ninja-cv/tools/doomscroll/`).**
  Kein Teil des Spiels. Claude-Code-Hooks (`UserPromptSubmit` öffnet, `Stop`,
  `StopFailure`, `SessionEnd` schließen) rufen ein Skript je System auf: `doomscroll.ps1`
  (Windows) und `doomscroll.sh` (macOS). Entscheidung zum gezielten Schließen: Das
  Fenster läuft in einem eigenen Browserprofil, und `close` beendet nur Prozesse mit
  diesem Profilpfad. Ein pauschales Beenden des Browsers würde die normalen Tabs
  schließen. Safari kann kein eigenes Profil starten, dort wird das Fenster per
  AppleScript über seine ID geöffnet und geschlossen. Die Hooks stehen in der
  Benutzer-Konfiguration jeder Person (`~/.claude/settings.json`), nicht im Repo, weil
  sie personen- und rechnerabhängig sind. Die Seite wird zufällig gewählt; ist Firefox
  der Standardbrowser, ist es immer YouTube Shorts. `.gitattributes` erzwingt LF für `*.sh`
  (ein Skript mit CRLF läuft auf dem Mac nicht). Die macOS-Version ist headless nur
  zum Teil testbar (Browsererkennung, Zuordnung, Zeilenenden); Öffnen und Schließen
  sind noch nicht auf einem echten Mac geprüft.
- **Challenge-Modus mit Richtungsfrüchten (#33; `motion.py`, `challenge.py`).**
  Eine Richtungsfrucht zählt nur bei räumlichem Treffer, ausreichender Geschwindigkeit und
  passender Richtung. Bewegungsanalyse und Spielentscheidung sind getrennt und ohne Kamera
  testbar: `StrokeTracker` (Stiftbahn aus Position + Zeitstempel) und `classify_stroke`
  (gültig / zu langsam / falsche Richtung) in `motion.py`, die Spielregeln in
  `ChallengeGame`.
  - **Zeit statt Bilder.** Richtung und Tempo stammen aus der Nettobewegung innerhalb eines
    kurzen Zeitfensters (`CUT_WINDOW`, 0,12 s; mindestens die letzten zwei Messpunkte). Bei
    8 oder 120 Bildern pro Sekunde führt dieselbe Bewegung zur selben Entscheidung
    (getestet für 8 bis 120 FPS). Das Tempo wird in **Spielfeldbreiten pro Sekunde**
    gemessen und hängt damit nicht von der Auflösung ab. Zeitstempel ist die Zeit direkt
    nach dem Kamerabild (`time.monotonic()`); USB-Latenz und Belichtung stecken nicht darin
    und bleiben eine Zielgeräte-Messung.
  - **Trefferprüfung mit der Strecke** zwischen den letzten zwei gültigen Positionen
    (`point_segment_distance`), damit schnelle Bewegungen nicht zwischen zwei Bildern durch
    eine Frucht springen.
  - **Spiegelung.** Das Kamerabild wird *vor* dem Tracking gespiegelt, alle Koordinaten
    (Stift, Früchte, Pfeile) sind die des angezeigten Bildes. „Links nach rechts“ ist also
    immer das, was die Spielerin auf dem Bildschirm sieht (Test mit gespiegelter Kamera
    durch die echte Schleife).
  - **Tracking-Aussetzer, Sprünge, Zeitstempel.** Ein verlorener Stift beendet die Bahn, ein
    wieder auftauchender Stift beginnt eine neue, also nie ein Schnitt quer über das Feld
    (wie CR-01 aus #41). Dasselbe gilt für eine Lücke größer als `CUT_MAX_GAP` (0,3 s) und
    für eine unmöglich schnelle Bewegung über `CUT_MAX_SPEED` (15 Spielfeldbreiten/s,
    z. B. Tracker springt kurz auf ein anderes pinkes Objekt). Diese Grenze entstand aus
    einem Testfall: Ein Sprung im Zeitfenster kippte die gemessene Richtung. Fehlende,
    nicht endliche, wiederholte oder rückwärts laufende Zeitstempel werden verworfen und
    gezählt (`rejected`), ohne Fehler und ohne Division durch null.
  - **Entscheidung.** Zuerst das Tempo, dann die Richtung: Eine langsame Berührung ist nie
    eine *falsche* Richtung. Falsche Richtung lässt die Frucht bestehen (kurzes rotes
    Feedback, kein Lebensverlust); ein echter, aber zu langsamer Versuch (ab
    `CUT_HINT_FRACTION` des Mindesttempos) bekommt „Schneller!“, Stillhalten bleibt still.
    Rückmeldungen werden je Frucht höchstens alle 0,5 s gemeldet und geloggt, nicht pro
    Frame. Jede Frucht zählt nur einmal (`sliced`).
  - **Kennzeichnung.** Doppelring und Pfeil (nicht nur die Farbe). Vier Richtungen werden
    in gemischten Runden gleichmäßig geworfen (ein gemischter „Beutel“ aus allen vier).
    Normale Früchte und Bomben bleiben, mit den bekannten Regeln.
  - **Modus und Bestenliste.** Im Startmenü gibt es einen eigenen Auswahlkreis
    „Challenge“; danach folgt die Schwierigkeit (sie bestimmt das Tempo der Früchte). Die
    Bestenliste heißt „Challenge <Stufe>“ und ist von den klassischen getrennt. Der Timer
    läuft in echten Sekunden und ist von `time_scale` unabhängig.
  - **Grenzwerte.** `CUT_MIN_SPEED = 1,0` und `CUT_TOLERANCE_DEG = 30` sind Startwerte. Sie
    sind **noch nicht am Gerät belegt**: Jeder beurteilte Schnitt steht mit Tempo und
    Winkel im Log, `tools/analyze_cuts.py` fasst das zusammen; das Vorgehen und die
    Protokolltabelle stehen im README. Der praktische Versuch bei mindestens zwei
    Beleuchtungsbedingungen ist offen.
- **Spielschleife als Klasse (CR-23, #73).** Die rund 480 Zeilen lange Funktion
  `_run_game_loop` mit über 30 lokalen Variablen ist jetzt die Klasse `GameLoop` in `main.py`.
  Der Zustand zwischen den Frames liegt in Attributen, die Daten eines Frames in einem
  `Frame`-Objekt (`frame`, `clean`, `point`, `face_box` ...). `run()` ruft je Frame die
  Schritte `_next_frame`, `_find_pen_and_face`, `_cut_out_player`, `_run_screen`,
  `_draw_status_text`, `_draw_saber`, `_show` und `_handle_key` auf; jeder der sechs Zustände ist
  eine eigene Methode `_<zustand>_screen` (Zuordnung `GameLoop.SCREENS`, ein Test sichert ab,
  dass jeder `STATE_*` einen Bildschirm hat). Die längste Methode hat rund 35 Zeilen.
  - **Reine Umstrukturierung.** Reihenfolge der Schritte, Zeitmessung je Stufe und alle
    Verzweigungen blieben gleich. `_run_game_loop(...)` bleibt als dünne Hülle, damit die
    Integrationstests (`test_main_loop.py`, `test_perf_loop.py`) unverändert laufen.
  - **Prüfung über die Tests hinaus.** Ein deterministischer Durchlauf der echten Schleife (feste
    Uhr, feste Zufallszahlen, Skript-Kamera, die Stiftbewegung folgt dem Log des Spiels) führt durch
    alle sechs Bildschirme: Gesichtsscan zweimal, Namenseingabe mit abgelehntem Namen,
    Einlernen, Menü-Klicks (Stiftfarbe, Hintergrundmodus), Start, Schwierigkeit, Spiel, zweimal
    Game Over, Neustart, Startmenü, Spielerwechsel, Quit; dazu Greenscreen-Compositing und eine
    Phase ohne Kamera. Alte und neue Schleife zeigen in 1688 Bildern (je 550 bis 576 pro
    Szenario) und allen Log-Meldungen **Byte für Byte dasselbe**.
  - **Bewusst nicht gemacht:** Die Klasse bleibt in `main.py`, statt in eigene Module zu wandern.
    Tests tauschen Namen wie `main.draw_text` oder `main.suit` aus, ein Umzug würde sie
    verfehlen. Layout- und Zeichenfunktionen in `main.py` auszulagern wäre ein eigener, späterer
    Schritt.
- **Ungenutzten Code entfernen (CR-22, #72).** Entfernt wurden `MarkerTracker.set_colors`,
  `FaceIdentifier.identify` (die Tests prüfen jetzt `scan`, die einzige Stelle, die die
  Skalierung der Gesichtsbox absichert), `Blade.speed`, `lightsaber.saber_at` (die
  Zeichentests bauen die gerade Klinge selbst), `last_ms` in `SuitRenderer` und
  `PoseEstimator` (wurde nirgends gelesen; Zeiten je Stufe misst `perf.FrameStats`) und der
  unerreichbare Zweig `person_mask is None` in `SuitRenderer._helmet`. Verhalten und
  Testabdeckung des genutzten Codes sind unverändert.
- **Kleinere Punkte (CR-24, #74).**
  - **Ton unter Windows.** `SoundPlayer` nutzt dort `winsound.PlaySound` mit `SND_ASYNC` (Standardbibliothek,
    keine neue Abhängigkeit), auf macOS weiter `afplay`, sonst bleibt es stumm. `SND_ASYNC` kann nur
    einen Ton gleichzeitig: Ein neuer Effekt schneidet den vorigen ab, das ist bei kurzen Effekten
    gewollt einfach statt eines Mischers. Backend, Plattform und Attrappen werden hineingereicht, die
    Tests spielen nie echten Ton. Am Windows-Laptop geprüft: `play()` kehrt nach wenigen Millisekunden zurück.
  - **Töne nur erzeugen, wenn sie fehlen.** `ensure_sounds` schreibt vorhandene Dateien nicht neu
    (vorher bei jedem Start). Eine leere oder abgeschnittene Datei zählt als fehlend, geschrieben wird
    über eine Temp-Datei, so bleibt nach einem Abbruch keine kaputte Datei liegen. Einen Ton ändern:
    Datei in `assets/sounds/` löschen oder `ensure_sounds(force=True)`.
  - **Formatierung.** `suit_rig.py` und `pose_tracking.py` sind mit `black` (100 Zeichen Zeilenlänge)
    an den Stil der übrigen Module angeglichen. Der Syntaxbaum beider Dateien ist vor und nach
    der Formatierung identisch (geprüft), es ändert sich kein Verhalten.
  - **`tools/doomscroll/` bleibt im Repo.** Es ist ein ausdrücklich gewünschtes Werkzeug, das jede Person
    selbst einbindet, ohne Einfluss auf das Spiel (eigener Ordner, Tests ohne Kamera). Wer das nicht
    will, kann den Ordner samt `tests/test_doomscroll.py` ohne Folgen für das Spiel löschen.
  - **Kommentar zu `CAMERA_INDEX`** nennt jetzt beide Rechner (Mac und Windows-Laptop mit ELP-Kamera).
- **PERF-10 (#57): Anzug-Renderer in uint8 und im Spielerrechteck.** Das Bild bleibt gleich
  (höchstens 3 Graustufen Abweichung; Referenzbilder `tests/data/suit_ref_*.png`, mit dem
  alten Renderer erzeugt). Bei `scene('side')`, 960×720, auf dem M3: 14,1 → 7,6 ms
  im Median.
  - `Sprite.premultiplied` ist jetzt **uint8**-BGRA. `alpha_over` rechnet mit `cv2.multiply`/
    `cv2.add` statt float32 in NumPy. Rundung einmal beim Laden, dadurch höchstens 1 bis 2
    Graustufen Fehler.
  - `clip_masks`: Die Masken für `clip`/`arm_clip` (Abstandskarte, `floodFill` für den
    Außenbereich) werden nur im Rechteck des Spielers plus `PLAYER_PAD` (50 px) berechnet,
    mit `cv2.compare`/`bitwise_*` statt boolescher Arrays. Das Ergebnis ist identisch: Der
    Rand um das Rechteck ist reiner Hintergrund. Jeder Weg nach außen und jeder nächste
    Spielerpixel liegt daher im Rechteck (Test gegen die alte Vollbildversion). Stoff
    (`region`, `base`) arbeitet im selben Rechteck. Die linke obere Ecke ist gerade, damit
    das halbe Raster von `paint_fabric` gleich bleibt. Die Abstandskarte für weiche Kanten
    wird nur noch gerechnet, wenn sie gebraucht wird (keine Schulterbreite).
  - Helmglas: `nx`, `ny` sind in Sprite-Koordinaten unabhängig vom Gesicht, weil die
    Helmmatrix die Öffnungsellipse auf das Gesicht abbildet. Das Randfeld entsteht deshalb
    einmal in `load_assets`. Der Glanz hängt nur von `nx` ab und ist pro Frame eine Zeile.
    Öffnung und Glasfeld werden in einem `warpAffine` verzerrt.
  - `pose_tracking.find_player` sucht die Spielerkontur einmal pro Frame. `PoseTracker`,
    `PoseEstimator`, `PersonDetector` und `SuitRenderer.render` nehmen sie als `player=`
    entgegen und suchen nur selbst, wenn keine übergeben wird. Die `infer`-Funktion des
    Trackers bekommt sie als dritten Parameter.
  - Der Zeittest (≤ 18 ms) trägt die Markierung `perf` und läuft nur auf Abruf
    (`python -m pytest -m perf`). `pytest.ini` wählt ihn sonst ab, weil ein Zeitbudget
    unter Last und auf geteilten CI-Runnern zufällig scheitert.
  - Restabweichung: Wo mehrere Sprites übereinanderliegen, summieren sich die Rundungen der
    uint8-Schritte. In einem Abgleich mit 192 synthetischen Fällen weicht in 8 Fällen je
    1 Pixel um 4 Graustufen ab, alles andere um höchstens 3. Die Szenen aus dem Issue
    halten ≤ 3 ein. Bewusst so gelassen, weil der Fehler nicht sichtbar ist.
  - Die alten Vorschaubilder in `docs/suit-previews` (Porträt) stammten von einem älteren
    Stand. Neu erzeugt, alter und neuer Renderer liefern dort heute dasselbe Bild.
- **Der Anzug flackert bei niedriger Bildrate (Fehler #88, `frame_pace.py`).**
  Symptom: Raumanzug „flackert wie wild“, der Oberkörper wird nicht richtig erkannt. Das Log
  des Laufs zeigte 3,5 FPS im Greenscreen-Modus (Stufe `suit` rund 180 ms). Reproduziert durch
  die echte Schleife mit echten Kamerabildern, den echten Modellen und den Standard-Einstellungen
  (`ASYNC_INFERENCE = True`):

  | Modus | Bilder mit Maske | Pose im Anzug | Wechsel Pose an/aus | nach dem Fix: Pose / Wechsel |
  |---|---:|---:|---:|---:|
  | Greenscreen, asynchron | 100 % | 0 % | 0 | 100 % / 0 |
  | Greenscreen, synchron | 100 % | 94 % | 8 | 100 % / 0 |
  | YOLO, asynchron | 55 % | 17–45 % | 14–65 | 99 % / 2 (Masken 97 %) |
  | YOLO, synchron | 96 % | 92 % | 12–14 | 100 % / 0 |

  - **Ursache.** Die Altersgrenzen für Modell-Ergebnisse (`POSE_MAX_AGE` 0,2 s, `ASYNC_MAX_MASK_AGE`
    0,3 s) sind für etwa 30 FPS gedacht. Bei 3 FPS ist das Ergebnis des vorigen Bildes beim Eintreffen
    schon 0,3 s alt und wird verworfen: Der Anzug bekam nie eine Pose und fiel auf die grobe Ersatzdarstellung
    zurück. Bei YOLO kam dazu der Takt: Nur jedes dritte Bild wurde berechnet (alle 0,9 s), die Maske war
    für zwei von drei Bildern zu alt, diese Bilder hatten weder Weltraum noch Anzug. Auch ein einzelner
    fehlgeschlagener Pose-Durchlauf ließ die Pose im synchronen Pfad für ein Bild verschwinden.
  - **Lösung.** `FramePace` merkt sich den Median der letzten 8 Bildabstände (erst nach 4 Bildern).
    Der Altersbudget ist `AGE_BUDGET_FRAMES` (3) typische Bilder lang, nie unter dem Basiswert, nie über
    `AGE_BUDGET_CAP` (1 s), sodass ein wirklich altes Ergebnis weiter verworfen wird. Median statt Mittelwert:
    Ein einzelner langer Frame (ein Aussetzer) ändert ihn nicht, ein dauerhaft langsames Spiel schon; der
    vorhandene Vertrag „ein fehlgeschlagener Durchlauf lässt die Pose nach `max_age` verfallen“ bleibt bei
    normaler Bildrate unverändert (getestet). Die optische Fluss-Verfolgung trägt die Pose über die Lücke.
    Der YOLO-Takt wird so verkürzt, dass höchstens die Hälfte des Budgets zwischen zwei Berechnungen
    vergeht (bei 30 FPS weiter jedes dritte Bild, bei 3 FPS jedes Bild); der Worker verwirft Zwischenstände
    (latest-only), es entsteht kein Rückstau.
  - **Nicht gelöst, bewusst getrennt.** Die niedrige Bildrate selbst (die Stufe `suit` braucht auf diesem
    Laptop rund 180 ms) ist ein Performance-Thema (#58 bis #62). Und im Greenscreen-Modus zählt alles
    Nicht-Grüne als Spieler: Hängt der grüne Hintergrund nur auf einem Teil des Bildes, ist die Maske
    Person plus Wand (hier 73 % des Bildes). Dafür ist der YOLO-Modus gedacht. Eine automatische Warnung
    ließ sich nicht sauber abgrenzen (eine große Person vor vollständigem Greenscreen deckt ebenfalls
    viel Fläche ab).
- **PERF-11 (#58): Feather nur im Rechteck der Maske.** `composite_space(..., feather>0)`
  kopiert den Weltraum per `copyTo` dorthin, wo die Maske 0 ist. `distanceTransform`,
  Gewicht und `blendLinear` laufen nur im Rechteck der Maske plus 1 px Rand, denn außerhalb
  ist das Gewicht ohnehin 0. Das Bild ist bitgenau dasselbe (Test gegen die alte
  Vollbildversion, auch bei weichen Maskenkanten, Löchern, mehreren Flecken und am
  Bildrand). Szene `down` 960×720 auf dem M3: 2,0 → 0,7 ms, bei 1470×956: 4,1 → 1,5 ms;
  mit seitlich ausgestreckten Armen ist das Rechteck groß (1,9 → 1,1 ms).
  Den Vorschlag aus dem Issue, den Feather wegzulassen, wenn der Anzug darübermalt, habe
  ich nicht umgesetzt: Dann müsste der Hintergrund wissen, was der Anzug später zeichnet,
  und im Fall „Pose ohne Gesicht“ würde sich das Bild ändern. Die bitgenaue Variante spart
  etwas weniger, ändert aber kein Verhalten.
- **PERF-12 (#59): Gesichtserkennung nur jedes dritte Frame, solange die Pose die Augen
  verfolgt.** `GameLoop._detect_face_for_suit` läuft nach der Pose. Sind beide Augenpunkte
  gültig und hat der Renderer schon einen Kopf, wird die Erkennung bis zu
  `FACE_DETECT_EVERY - 1` (2) Frames übersprungen. In diesen Frames bekommt `suit.dress`
  `face=None`, und `SuitRenderer._head` leitet die Kopfbox aus den Augen ab (kalibriert an der
  letzten Erkennung, `_face_calibration`). Ohne gültige Augen, ohne Kopf (Start, neue Quelle,
  Ausfall) und im Gesichtsscan wird wie bisher in jedem Frame erkannt. Für die Handsuche des
  Lichtschwerts ist `f.face_box` in übersprungenen Frames die Kopfbox des Renderers, damit
  das Gesicht nie als Hand gilt. Die letzte erkannte Box wird bewusst nicht weiterverwendet:
  Sie stünde bei Kopfbewegung zwei Frames lang still, die Augenpunkte bewegen sich mit.
  Spart rund zwei Drittel der Erkennung (live 10,5 ms pro Erkennung auf dem M3).
- **PERF-13 (#60): Kamera in eigenem Lese-Thread.** Gemessen auf dem M3: `read` 15–20 ms im
  Median (Schwelle im Issue: 5 ms). `cameras.LatestFrameReader` ruft `cap.read()` in einem
  eigenen Thread auf (OpenCV gibt dabei die GIL frei) und hält nur das neueste Bild. `read()`
  gibt das neueste noch nicht abgeholte Bild zurück; ältere werden verworfen, damit ein
  langsamer Loop immer das aktuelle Kamerabild zeigt. Gibt es noch keins, wartet es bis zu
  1 s, dann zählt der Aufruf als Fehlversuch wie bisher. Thread-Besitz: Nur der Reader liest
  die Capture. `Camera.switch` und `Camera.release` stoppen ihn (Join) vor `cap.release()`,
  `open_first` und `switch` starten ihn neu. Abschaltbar über `config.CAMERA_THREAD`. Echte
  Kamera mit 80 ms simulierter Arbeit pro Frame: `read` 20,0 → 0,1 ms im Median, 61 → 75
  Frames in 6 s.
- **PERF-14 (#61): Kleine Posten.** Gemessen bei 1470×956 und Maßstab 1,53 auf dem M3.
  - `Blade.draw`: Kopie und Mischung der Glühschicht nur im Rechteck der Spur plus halber
    Linienbreite. Bitgenau wie vorher. 0,85 → 0,08 ms.
  - `_dim`: `cv2.convertScaleAbs(frame, frame, 1 - alpha)` statt einer schwarzen
    Vollbildkopie mit `addWeighted`. Für alle verwendeten Alphas bitgenau. 0,87 → 0,46 ms.
  - `draw_saber`: Beide Glühschichten bleiben. Die äußere (Sigma ≥ `GLOW_QUARTER_SIGMA`, 20,
    also Vollbild ab Maßstab 1,43) wird auf einer Leinwand in Viertel- statt halber Größe
    gezeichnet und weichgezeichnet. Das Sigma auf der Leinwand bleibt ≥ 5 px; die Lichtmenge
    weicht beim echten Schwert um weniger als 3 % ab, im Mittel um gut 1 Graustufe. Bei kleinerem
    Sigma würde die Viertelgröße die Linie dicker machen (14 % mehr Licht bei Maßstab 1,0),
    deshalb gilt die Schwelle. 2,94 → 1,18 ms. Eine Schicht wegzulassen hätte den Look
    geändert, das war nicht nötig.
  - `find_hand` (nur ohne Handschuh) bleibt wie im Issue vorgesehen unverändert.
- **Anzug abschaltbar, Helm bleibt (#131).** Im Startmenü schaltet eine Kachel
  „Anzug: An / nur Helm“ direkt über „Hintergrund“ per Mausklick um; die Wahl steht als
  `suit_on` in `settings.json` (Standard: an). Bei „nur Helm“ bleibt der ganze Ablauf
  gleich (Spielermaske, Weltraum-Compositing, Pose, Gesicht), nur
  `SuitRenderer.render(..., helmet_only=True)` zeichnet allein den Helm und stellt den
  Stift wieder her. Oberkörper und Hände sind damit das echte, ausgeschnittene Kamerabild.
  Ohne Handschuhe gibt es keine `glove_grips`, das Lichtschwert sitzt dann an der per
  Hautfarbe gefundenen Hand. Die Pose läuft weiter, weil sie den Helm über die Augen
  zwischen zwei Gesichtserkennungen hält (#59). Beim Umschalten wird der Renderer
  zurückgesetzt und der Schwert-Tracker bekommt eine neue Quelle, damit keine
  Passform oder Griffposition aus dem anderen Modus übrig bleibt.
- **Schnittgeste: nur ein schneller Wisch schneidet (Teilaufgabe 4, #135).** Vorher schnitt jede
  Berührung. Jetzt zählt ein Treffer von Frucht, Bombe oder Power-up nur, wenn die aktuelle
  Stiftbewegung mindestens `SLICE_MIN_SPEED` (0,8 Spielfeldbreiten/s) hat. Das Tempo misst derselbe
  `motion.StrokeTracker` wie in der Challenge (zeitbasiert, unabhängig von Auflösung und Bildrate);
  die Trefferfläche bleibt die Strecke zwischen zwei Bildern, damit schnelle Wische nicht durch die
  Frucht springen. Direction-Früchte behalten ihre eigene Regel (`CUT_MIN_SPEED` und Richtung).
  - **Grenzwert.** Aus der Challenge-Messung am Demo-Laptop: langsame Berührung 0,65, langsamster
    echter Schnitt 1,35. 0,8 liegt dazwischen, etwas nachsichtiger als bei den Richtungsfrüchten.
    Das ist ein Startwert; ein Versuch am Gerät mit dem klassischen Spiel steht aus.
  - **Niedrige Bildrate.** Die Zeitlücke, nach der die Bahn neu beginnt (`CUT_MAX_GAP`, 0,3 s),
    wächst mit dem typischen Bildabstand (`FramePace`). Ohne das wäre unter etwa 3 FPS nie eine
    Bewegung gemessen und nichts schneidbar gewesen (vgl. #88).
  - **Ohne Messung kein Schnitt.** Nach einem Tracking-Aussetzer braucht es zwei neue Positionen.

- **Schwertgriff an der Pose-Hand (#133).** Ohne gezeichneten Handschuh (Anzug aus, „nur
  Helm“) kommt der Griff aus der BlazePose statt aus der Hautfarbe: `lightsaber.pose_grips`
  nimmt wie MediaPipe Holistic den mittleren Knöchel `(2·Zeigefinger + kleiner Finger)/3`
  und setzt den Griff `SABER_POSE_GRIP` (0,6) vom Handgelenk zum Knöchel, also in die
  Handfläche (Griffpunkt wie die „grip pose“ in OpenXR/Unity XR Hands). Die Handpunkte der
  Pose sind grob, deshalb wird Handgelenk → Knöchel auf `SABER_PALM_MIN`…`SABER_PALM_MAX`
  der Unterarmlänge begrenzt; ohne Knöchel verlängert der Griff den Unterarm. Die
  Hautfarbe bleibt Rückfall (Hintergrund aus, keine Pose, Hand außer Reichweite).
  - **Kein Griff an veralteten Gelenken.** `Pose.stale` markiert Gelenke, die der optische
    Fluss verloren hat und die bis `POSE_JOINT_HOLD` an der alten Stelle stehen. Ein solches
    Handgelenk liefert keinen Griff; das Schwert wird dann bis `SABER_GRIP_HOLD` starr mit
    der Spitze mitgeführt, statt sich hinter einem schnellen Schwung herzuziehen.
  - **Übergang statt Sprung.** Wechselt die Quelle (andere Hand, Haut → Pose/Handschuh),
    gleitet der Griff von der gezeichneten Position mit τ = 55 ms zur neuen, ohne die
    5-px-Grenze und das Ausreißer-Gate des eingeschwungenen Zustands. Nur das allererste
    Bild ohne vorherigen Griff setzt ihn direkt.
  - **Finger über dem Griff** ohne Handschuh: Hautmaske nur im Fenster ±40 px·SCALE um die
    Griffmitte (`hand_skin_patch`), keine Vollbild-Hautsuche.
  - Verworfen: eigenes Handmodell, Vorhersage des Handgelenks (Überschwingen bei 15 fps),
    zweiter One-Euro-Filter auf dem Griff (nur mehr Verzögerung).
  - **Blaues Band am Stift.** Am oberen Rand der Hand ist ein blaues Band um den Stift
    gewickelt. `find_band` sucht den nächsten blauen Fleck in Bandgröße
    (`SABER_BAND_MIN_AREA`…`SABER_BAND_MAX_AREA`) im Umkreis `SABER_BAND_RADIUS` der Spitze;
    eine große blaue Fläche (Pullover) ist zu groß und zählt nicht. Ist das Band da, endet
    die Klinge dort und der Griff beginnt dort, die Achse ist Spitze → Band (gemessen, nicht
    geschätzt). Die Grifflänge misst `hand_length` entlang dieser Achse auf einer lokalen
    Hautmaske bis zum Ende der Faust (kurze Lücken zwischen Fingern überbrückt, höchstens
    `SABER_HILT_MAX`), geglättet mit τ = 150 ms; so steckt der Griff ganz in der Hand. Die
    gemessene Länge bleibt, wenn das Band kurz verdeckt ist und Handschuh, Pose oder Haut
    übernehmen. Das Band ist nur Darstellung; geschnitten wird weiter allein mit der Spitze.

- **Stiftfarbe Weiß als Kugel (#139).** Neue Farbe `WEISS` (HSV: Sättigung ≤ 45,
  Helligkeit ≥ 200) mit `shape="ball"`. Weiß kommt im Raum großflächig vor (Wand, Lampe,
  Shirt), die sonst geltende Regel „größte Kontur“ würde also die falsche Fläche nehmen.
  Für Kugel-Farben wählt `MarkerTracker._ball` die größte Kontur, die rund ist
  (4π·Fläche/Umfang² ≥ `BALL_MIN_CIRCULARITY`, 0,65) und in der Größe einer Kugel liegt
  (`BALL_MIN_AREA`…`BALL_MAX_AREA`, skaliert mit `SCALE²`). Der Punkt ist ihr Mittelpunkt;
  `pen_mask` enthält nur die Kugel, damit der Anzug keine weißen Flächen daneben ausspart.
  Die Farbfelder im Menü verteilen sich jetzt für beliebig viele Farben um die Mitte.
  Grenze: Eine weiße Kugel vor einer gleich hellen weißen Wand ist farblich nicht zu
  trennen.

- **Power-ups wirken sofort (#141, ersetzt die Kreisgeste aus #34).** Eine zerschnittene
  Spezialfrucht startet ihre Wirkung im selben Frame.
  - Entfallen: Vorratsplatz, `circle_gesture.py`, die `CIRCLE_*`-Werte und
    `Game.observe_pen`. Neu: `Game.tick_powerups(now)` schreibt nur die Echtzeit fort.
  - Eine Wirkung zur Zeit: Solange sie läuft, wird keine Spezialfrucht geworfen.
  - Die in Teilaufgabe 4 geforderte Geste ist der Wisch (#135); die Kreisgeste war
    nur für die Power-ups da.

- **Zoom (#144).** Das Kamerabild wird nach dem Zuschnitt auf das Seitenverhältnis
  gezoomt, bevor Erkennung und Spiel es sehen; alle Koordinaten (Stift, Spieler, Früchte)
  sind die des gezoomten Bildes.
  - **Greenscreen-Modus: automatisch auf die Ränder des Greenscreens.** `background.green_span`
    sucht die Spalten mit mindestens `ZOOM_GREEN_COLUMN` (30 %) Hintergrundgrün; die erste
    und letzte sind linker und rechter Rand (der Spieler verdeckt nur die Mitte).
    `fit_to_span` schneidet so zu, dass diese Ränder die Bildränder sind, im
    Seitenverhältnis des Spielfelds, mittig auf dem Grün und nie über das Kamerabild
    hinaus. Die Kanten werden nach innen gerundet, damit kein Streifen Raum sichtbar
    bleibt. Gemessen wird nur außerhalb des Spiels, höchstens jede
    `ZOOM_GREEN_INTERVAL` s, und übernommen nur bei einer Änderung über
    `ZOOM_GREEN_TOLERANCE` -- das Bild steht beim Spielen still. Ein neuer Ausschnitt ist
    eine neue Quelle (`mode_session`), Pose- und YOLO-Zwischenstände werden verworfen.
  - **Andere Modi: Kachel „− Zoom 100 % +“** über der Kameraauswahl, Stufen
    `ZOOM_STEPS` (0,5 bis 2,0), gespeichert als `zoom` in `settings.json`. Unter 100 %
    wird das Bild unten mittig verkleinert, der Rand zeigt den Weltraum; die Spielermaske
    ist außerhalb des Bildrechtecks immer 0 (`clip_to_view`). Über 100 % wird die Mitte
    vergrößert. Ein Zoomwechsel verwirft das Referenzbild des Modus „Normal“.

- **Stiftpunkt glätten und kurze Aussetzer überbrücken (17.12.2026, #146, Teilaufgabe 3).**
  `pen_filter.PenFilter` sitzt zwischen `MarkerTracker.track` und allem, was den Stift
  nutzt (Menüs, Klinge, `StrokeTracker`, Lichtschwert). `f.raw_point` ist die Messung,
  `f.point` der gefilterte Punkt.
  - *Glätten:* One-Euro-Filter aus `smoothing.py`, Tempo in Spielfeldbreiten/s.
    `PEN_FILTER_MIN_CUTOFF` 1,5 Hz in Ruhe, `PEN_FILTER_BETA` 15: Bei einem Wisch mit
    2 Spielfeldbreiten/s liegt die Grenzfrequenz bei rund 30 Hz. Gemessen (30 fps, 960 px):
    ±4 px Zittern in Ruhe werden zu ±1 px, ein schneller Wisch läuft 11 px hinterher.
  - *Überbrücken:* Fehlt der Stift höchstens `PEN_BRIDGE_MAX_GAP` (0,1 s; bei niedriger
    Bildrate bis zu 2 Bildabstände, höchstens `PEN_BRIDGE_CAP` 0,25 s), bleibt der letzte
    Punkt stehen. Typischer Fall ist Bewegungsunschärfe mitten im Wisch: Vorher riss die
    Spur dort ab und der Wisch zerfiel in zwei.
  - *Halten statt Vorhersagen:* Eine Extrapolation würde nach einem echten Stopp ein Stück
    Bahn erfinden, die Früchte schneiden kann. Ein gehaltener Punkt bewegt sich nicht,
    also schneidet er nichts. Erst die nächste Messung setzt die Spur fort, gerade von
    der alten zur neuen Position.
  - *Verhältnis zu CR-01 (#41):* CR-01 gilt weiter für alles, was länger fehlt: Spur
    endet, der Filter beginnt neu am Rohpunkt. Ein Sprung über `CUT_MAX_SPEED` setzt den
    Filter ebenfalls zurück, statt über ihn hinweg zu glätten. Neu ist nur, dass eine
    Lücke bis 0,1 s nicht mehr als Verlust zählt.
  - Tests: `tests/test_pen_filter.py`, in der Schleife `test_main_loop.py`
    (`test_a_short_pen_dropout_keeps_the_last_point_in_the_loop`).

- **Debug-Fenster zeigt Kamerabild und Stift (17.12.2026, #148).** Taste `d` öffnet statt
  der reinen Farbmaske ein Fenster mit einer Kopie von `f.clean`: rotes Kreuz für die
  Rohmessung des Trackers, grüner Kreis für den gefilterten Punkt aus #146, darüber eine
  Textzeile (gefunden, Aussetzer überbrückt, kein Stift). Die Farbmaske bleibt als
  verkleinertes Bild oben rechts. `draw_debug_view` ist eine reine Funktion und zeichnet
  nie auf `f.clean`, damit die Erkennung unberührt bleibt; Tests in
  `tests/test_debug_view.py`.

- **Menü ohne Einstellungskacheln (17.12.2026, #153).** Stiftfarbe, Hintergrund, Anzug,
  Zoom und Kamera haben keine Kachel mehr. Feste Werte stehen in `config.py`:
  `PEN_COLOR = "Weiss"` (Kugel), `BG_MODE = "greenscreen"`, `SUIT_HELMET_ONLY = True`,
  `ZOOM_GREEN_AUTO = True`. Gespeicherte Werte für Hintergrund, Anzug und Zoom in
  `settings.json` werden nicht mehr gelesen, damit eine alte Datei den festen Aufbau
  nicht überschreibt; die Kamera wird weiter gespeichert.
  - *Tasten:* `k` wechselt zur nächsten beim Start gefundenen Kamera (`next_camera`,
    startet einen laufenden Gesichtsscan neu), `z` schaltet den Greenscreen-Zoom aus
    (volles Kamerabild) und wieder an (Ränder werden neu gemessen). Beides erhöht
    `mode_session`, weil sich die Bildgeometrie ändert.
  - *Outfit als Kreis:* Die Outfit-Kachel aus #152 war ein Rechteck für die Maus; der Stift
    zählte nur in einem kleinen Kreis in ihrer Mitte, ohne Ladering. Jetzt ist sie ein
    Verweilkreis wie Start und Challenge (`outfit_target`, unten rechts unter „Spieler
    wechseln“, Beschriftung „Outfit: <Name>“ in der Outfit-Farbe); ein Mausklick in den
    Kreis öffnet die Auswahl weiterhin. `outfits.button`/`draw_button` sind entfernt.
    Der Hinweis „Stift nicht erkannt“ steht über dem Quit-Kreis statt quer darüber.
  - *Bleibt:* die Outfit-Auswahl selbst (#152). Die Modi `normal`, `yolo` und `off` bleiben im
    Code und sind über `config.BG_MODE` erreichbar; nur die Auswahl im Spiel entfällt.
    `zoom_view` kann weiter verkleinern und vergrößern, das Spiel nutzt nur noch 100 %.
  - *Entfernt:* Kachel-Layout und -Zeichnen (`settings_button`, `color_swatches`,
    `background_button`, `suit_button`, `zoom_button`, `camera_button`, Kamera-Panel),
    `pen_allowed`/`pen_for_mode` (Grün und Greenscreen können nicht mehr gemischt
    gewählt werden), `next_zoom`, `background.next_mode`/`MODE_LABELS` und die
    Lade-/Speicherfunktionen für Hintergrund, Anzug und Zoom in `cameras.py`.
- **Outfit-Wahl direkt im Startmenü, Kulisse folgt dem Outfit (17.12.2026, #158).** Das
  eigene Outfit-Panel (#152, #156) und der Outfit-Kreis aus #157 entfallen. Rechts neben
  Start liegen vier Verweilkreise in einem 2×2-Block (`outfit_targets`, Reihenfolge wie
  `outfits.CATALOG`), darunter ein kleiner Schalter „Koch-Extras“ (`extras_target`). Den
  Schalter gibt es nur, solange der Koch gewählt ist; sonst ist er weder sichtbar noch ein
  Verweilziel, damit keine unsichtbare Stelle im Menü etwas umschaltet.
  `menu_layout` hängt beide an `menu_targets` an, damit die `MENU_*`-Indizes gleich
  bleiben; `_menu_screen` wertet Treffer ab dem ersten Outfit-Kreis als Outfit-Wahl
  (`_menu_outfit_choice`) und bleibt im Menü. Mausklicks zählen nur auf diesen Kreisen.
  Jeder Kreis zeigt die Kulisse und die Kopfbedeckung des Outfits (`outfits.draw_choices`),
  so sieht man vor der Wahl, was sich ändert.
  - *Kulisse automatisch:* Der Schalter „Welt: passend/bisher“ aus #156 fällt weg. Astronaut
    zeigt die Raumstation, Ritter den Burghof, Koch die Küche; „Ohne Outfit“ behält den
    bisherigen Weltraum. Der Schlüssel `outfit_world` in `settings.json` wird nicht mehr
    gelesen; `chef_extras` bleibt (`cameras.load_chef_extras`/`save_chef_extras`).
  - *Spieler wechseln:* Der Kreis wird klein (Radius 30 statt 55) und sitzt unten rechts
    wie ein Seitenmenü, der Spielername darüber. So ist rechts von Start Platz für die
    Outfits.
  - *Geprüft* wird das Layout bei 960×540, 1280×720 und 1491×932: Kein Kreis überlappt
    einen anderen oder eine Beschriftung, alles bleibt im Bild (`test_menu.py`).
- **Greenscreen: #161 zurückgenommen, dunkle Kleidung bleibt Spieler (17.12.2026, #162).**
  Die zeitliche Glättung der Maske (`MaskSmoother`, #161) hat im Livetest den Rand nicht
  ruhiger gemacht und ist per Revert entfernt. Das eigentliche Problem war, dass zu viel
  ausgeschnitten wurde, auch ein schwarzer Pullover: Bei sehr dunklen Pixeln wird die
  HSV-Sättigung schon durch einen leichten Grünschimmer (Reflexion vom Greenscreen) hoch,
  und der Farbton liegt im Grünband, z. B. BGR (20, 30, 22). Die Helligkeitsuntergrenze
  in `GREEN_LOWER_HSV` steigt deshalb von 25 auf 60. Dunklere Pixel entscheidet nur noch die
  helligkeitsunabhängige Dominanzregel (`G − max(B, R) ≥ GREEN_DOMINANCE`); sie erkennt
  echtes Schattengrün weiter, schwarzen Stoff mit Grünschimmer aber nicht.
- **Helm bleibt stehen, solange Hand oder Stift vor dem Gesicht sind (17.12.2026, #163).**
  Liegt ein Handpunkt der Pose (Handgelenk, Finger, Daumen: 15–22) oder die Stiftkugel
  (`pen_mask`, nur die als Stift gewählte Kontur) im um 10 % vergrößerten Kopfrechteck,
  misst `SuitRenderer._head` nicht neu: YuNet und die Augenpunkte träfen dann die Hand. Der
  Kopf bleibt an der letzten Stelle, höchstens `HEAD_OCCLUSION_HOLD` = 1 s; danach wird
  wieder normal gemessen, damit ein dauerhaft verdecktes Gesicht den Helm nicht festhält.
  Gilt für Astronautenhelm, Ritterhelm und Kochmütze, weil alle drei dieselbe
  Kopfverfolgung nutzen (`head_occluded` in `suit_rig.py`). Ein Log-Eintrag je Verdeckung.

## Qualitätssicherung
- **Tests:** `fruit-ninja-cv/tests/` (pytest), laufen ohne Kamera/GUI.
- **Logging:** `logs/fruit-ninja.log` (rotierend), Konsole zeigt nur Warnungen/Fehler.
- **CI:** GitHub Actions (`.github/workflows/tests.yml`) führt bei jedem Pull Request
  und bei jedem Push auf `main` alle Tests aus (nicht mehr doppelt für Push und Pull
  Request desselben Branches). In `main` kommt nur Code mit grünen Tests.

## Prozessentscheidungen
- **Noahs Programm ist die gemeinsame Basis.** Es gab zwei parallele Umsetzungen
  (Branches `FruitninjaLeon` und `FruitninjaNoah`). Das Team hat sich für Noahs
  Projekt entschieden (modularer Aufbau, mehr Funktionen, umfangreichere Tests).
  `FruitninjaNoah` wurde mit seiner Historie in `main` übernommen; Leons Stand bleibt
  im Tag `archiv/FruitninjaLeon` erhalten und kann als Ideenquelle dienen (z. B.
  Kalibrierung per Farbhistogramm, Schnitt erst ab Mindestgeschwindigkeit,
  Kamera-Setup für die ELP-USB-Kamera unter Windows).
- **Branches aufgeräumt (12.11.2026).** Auf GitHub gibt es nur noch `main`. Vollständig
  gemergte Branches wurden gelöscht; nicht gemergte Stände liegen als Tags unter
  `archiv/` (`archiv/FruitninjaLeon`, `archiv/setup-projektstruktur`, Letzteres zum
  geschlossenen PR #25). Neue Arbeit läuft weiter über einen Branch pro Issue; nach
  dem Merge wird der Branch gelöscht.
- **Maßgeblich ist `aufgabenstellung.md`.** Noahs frühere `Aufgabenstellung.md`
  wurde nicht übernommen (veraltet; kollidiert unter Windows wegen gleicher
  Schreibweise bis auf Groß-/Kleinschreibung).
- **Iterationen über GitHub.** Aufgaben sind Issues, ein Branch pro Issue, Änderungen
  nur per Pull Request mit Tests. Milestones werden nicht verwendet (Entscheidung
  12.11.2026; es gab nie einen). `main` ist auf GitHub geschützt: Änderungen nur per
  Pull Request mit grüner CI, eine Freigabe durch Dritte ist nicht nötig.
- **Sammel-Issues aufgeteilt (12.11.2026).** Die Reviews #54 (Performance) und #55
  (Fehler, Aufräumen) bleiben als Übersicht; jedes Arbeitspaket hat ein eigenes Issue
  (#56 bis #74), damit eine Aufgabe klein und abgegrenzt bleibt.
- **Performance-Review #54 abgeschlossen (03.12.2026).** Alle Arbeitspakete PERF-09
  bis PERF-15 sind umgesetzt und gemergt (#56 bis #62; PRs #81, #83, #87, #90, #92,
  #93, #94). Der Rechengewinn ist headless gemessen. Nicht geprüft ist die
  Live-Abnahme am Demo-Laptop mit der ELP-Kamera: Stufen `read` und `show` (Taste
  `p`), Bildrate mit Anzug und der Helm bei schneller Kopfbewegung. Das ist beim
  nächsten Test am Gerät nachzuholen; ein neues Issue entsteht nur, wenn dort ein
  Problem auftritt.
- **Helm in uint8, Kosten nicht mehr von der Gesichtsgröße abhängig (#97, 03.12.2026).**
  Die Live-Abnahme zeigte `suit_helmet` bei 50 ms (P95 158 ms) und Einbrüche auf 7 fps.
  Ursache: `_helmet` rechnete Kamera-, Glas- und Tönungsmischung in float32 mit NumPy
  über das ganze Helmrechteck; das wächst mit dem Gesicht (Messung, 960×720, Median:
  100 px Gesichtsbreite 12,5 ms, 180 px 46 ms, 300 px 238 ms). Jetzt: Öffnung und Glas
  als uint8 (Glasstärke in Schritten von 0,1, `GLASS_UNIT`), ein Warp nur über das
  Rechteck der Öffnung, Mischen mit `cv2.multiply`/`cv2.add` (`_lerp8`). Danach
  1,8 / 6,3 / 11,9 ms. Das Bild weicht vom Float-Stand um höchstens 4 Graustufen ab
  (Rauschbild als Worst Case; praktisch alle Pixel innerhalb von 3), Test in
  `test_suit_rig.py`. Nicht geprüft: die Bildrate live am Demo-Laptop sowie die in #97
  vermutete Mehrkosten von `face` und `composite` gegenüber #54 (kein Beleg gefunden).
- **Canvas-Höhe auf 540 Zeilen begrenzt (#97, 03.12.2026).** `MAX_CANVAS_HEIGHT` ist
  jetzt gleich `REF_HEIGHT` (540, vorher 720). Grund: Greenscreen mit Anzug lief auf dem
  Demo-Laptop bei Canvas 1080×720 mit nur 8 bis 11 fps (Frame 85 bis 92 ms im Median);
  die Kosten von Anzug und Compositing wachsen mit der Fläche des Spielers (offline:
  `dress` 19 ms bei Skala 1,0, 33 ms bei 1,6). Live-Stichprobe mit Canvas 810×540
  (13 s, ein 10-s-Fenster): 12,6 fps, Frame 68 ms; `suit` 24 statt 38 ms, `composite`
  9 statt 16 ms. Die Spielkonstanten sind für 540 Zeilen abgestimmt (Skala 1,0). Preis:
  ein etwas weicheres Bild, das Fenster wird hochskaliert (`show` stieg auf 9 ms).
  Das Ziel von 24 fps ist damit nicht erreicht. Weitere Optionen: Anzug nur in jedem
  zweiten Frame (Flackerrisiko, vgl. #88) oder Ziel anpassen. Die Gesichtserkennung
  lief in 53 % der Frames mit 22 ms Median und ist der größte Einzelposten (eigenes Issue).
- **Übersicht für KI-Agenten.** `CLAUDE.md` enthält neben den Regeln Befehle,
  Modul-/Testtabelle und Fallstricke; `AGENTS.md` verweist darauf.
- **Power-ups nur im Challenge-Modus (03.12.2026, #126).** Nach dem Live-Test hat das
  Team entschieden, dass das klassische Spiel ohne Power-ups bleibt.
  - Umsetzung: Klassen-Schalter `Game.POWERUPS = False`, `ChallengeGame.POWERUPS = True`.
  - Der Schalter sperrt Spawn (`_new_fruit`), Kreisgeste (`observe_pen`) und HUD-Kasten.
  - Die Power-up-Mechanik bleibt in `Game`, damit `ChallengeGame` sie ohne Kopie erbt.
- **Pose-Ausschnitt per Detektor verankern (03.12.2026, #123, revidiert PERF-09).**
  - *Befund:* Das Diagnose-Video lief offline durch die echte Pipeline (466 Inferenzen).
    Der Ausschnitt jeder Inferenz kommt aus den Hilfspunkten 33/34 der vorigen.
  - Bei Bildern, die nur den Oberkörper zeigen (Hüfte geschätzt), lief die Pose
    schrittweise nach oben (Schultern 383 → 286 px in 0,6 s), bis eine Inferenz leer
    war und alles zurücksprang. Live sah das aus, als werde der Anzug „nach oben
    eingesaugt“.
  - *Entscheidung:* Der Personendetektor verankert den Ausschnitt vor jeder Inferenz
    (`POSE_DETECT_EVERY = 1`, `0` = bisher, nur nach Verlust).
  - *Gemessen:* leere Inferenzen 58 → 0, Sprung der Schultern pro Inferenz im Median
    8,4 → 2,7 px.
  - *Preis:* Die Detektorzeit fällt bei jeder Inferenz an, laut PERF-09 rund 8 ms auf
    dem Messrechner. Sie läuft im Inferenz-Thread, nicht in der Spielschleife.
- **Pose-Gelenke mit One-Euro-Filter (03.12.2026, #100).**
  - *Problem:* Der Anzug sprang im Takt der Pose-Inferenz. Im asynchronen
    Standardpfad wurde jedes Netzergebnis roh übernommen, die frühere adaptive
    Glättung (`stabilize`) lief nur im synchronen Pfad. Dazwischen schob der
    optische Fluss die Punkte weiter, mit dem nächsten Ergebnis sprangen sie zurück.
  - *Entscheidung:* `PoseTracker` filtert die *ausgegebene* Pose in jedem Frame mit
    einem One-Euro-Filter (Casiez et al., CHI 2012), in beiden Pfaden. Der Filter
    gilt auch für die LK-Zwischenstände.
  - `current` bleibt ungefiltert, damit der Fluss von den gemessenen Punkten weiterläuft.
  - Zeitbasis sind Sekunden, nicht Frames.
  - Das Tempo wird wie bei MediaPipe in Körpergrößen pro Sekunde gemessen, also
    unabhängig vom Abstand zur Kamera.
  - Ein Gelenk, das im letzten Frame ungültig war, startet ohne Vorgeschichte, damit
    es nicht vom alten Ort hereingleitet. Ein Reset (Quelle, Körper verloren) leert
    den Filter.
  - *Werte:* `min_cutoff 0.3`, `beta 10`. MediaPipes Werte (`0.05`/`80`) sind für eine
    Inferenz mit 30 Hz gedacht. Bei unserem 10-Hz-Sprung dämpften sie die Bewegung von
    Frame zu Frame in der Simulation nur auf 0,8 bis 0,9. Unsere Werte erreichen
    0,3 bis 0,5, bei einer Verzögerung von 1,6 % der Körpergröße.
  - *Kosten:* 0,01 ms pro Frame.
  - *Offen:* Die Live-Abnahme mit der Kamera fehlt.
- **Gelenk-Sichtbarkeit mit Hysterese und Haltezeit (03.12.2026, #101).**
  - *Problem:* Arme, Handschuhe und Hüften des Anzugs blinkten. `Pose.valid` prüfte
    hart auf Konfidenz 0,5. Verlor der optische Fluss ein Gelenk, setzte `_flow` dessen
    Konfidenz sofort auf 0, und das Glied fehlte bis zur nächsten Inferenz.
  - *Entscheidung:* Die Konfidenz läuft durch einen Tiefpass mit Zeitkonstante
    `POSE_VISIBILITY_TAU = 0.1` s. Die Idee stammt von MediaPipes
    `VisibilitySmoothingCalculator`, hier zeitbasiert statt pro Frame.
  - Hysterese: Ein Gelenk erscheint ab 0,5 und verschwindet erst unter 0,3. Das
    Ergebnis trägt `PoseTracker` als `Pose.shown` ein, `valid()` nutzt es.
  - Ein Gelenk, das LK verliert, bleibt an seiner letzten Stelle. Nach
    `POSE_JOINT_HOLD = 0.15` s verschwindet es sofort, ein neues Netzergebnis frischt es auf.
  - Ein dauerhaft unsicheres Gelenk wird weiter nicht gezeichnet: Es gibt keine
    erfundenen Glieder.
  - *Preis:* Ein neu auftauchendes Gelenk erscheint rund 0,07 s später.
- **Anzuggröße, Taille und Armebene zeitlich stabil (03.12.2026, #102).**
  - *Problem:* Der Anzug „atmete“ auch bei ruhigen Gelenken.
    - Die Breite wird in jedem Frame aus Masken-Scanlines gemessen. Geglättet wurde
      nur unter 15 % Änderung, und zwar pro Frame statt pro Zeit.
    - Die Taille hatte keine Glättung.
    - Ob ein Arm hinter dem Torso liegt, entschied eine einzige Schwelle auf dem
      verrauschten z-Wert.
  - *Entscheidung:* Größe und Taille folgen der Messung exponentiell mit
    `SUIT_SIZE_TAU = 0.15` s, zeitbasiert und ohne Sonderfall für große Änderungen.
    Eine echte Größenänderung (Schritt auf die Kamera zu) ist nach 0,5 s zu über 95 %
    übernommen. Ein Maskenrand, der von Frame zu Frame flackert, wirkt nur noch zu
    rund 11 %.
  - Die Armebene hat eine Hysterese: Ein Arm geht über `0.12 × Breite` nach hinten und
    kommt erst unter `0.04 × Breite` wieder nach vorn.
  - Ein Quellwechsel verwirft alle drei Zustände.
- **Pose-Altersbudget deckt den Ergebnistakt (03.12.2026, #116).**
  - *Befund live* (MacBook, Greenscreen, ~17 Bilder/s): Die Pose fiel 69-mal in 80 s für
    1–2 Frames ganz aus.
  - Das Budget `max(POSE_MAX_AGE, 3 × Bildabstand)` = 0,2 s war kürzer als der Abstand
    zweier Ergebnisse (`POSE_INTERVAL` + Latenz + Frame-Raster, gemessen bis 0,54 s).
  - Jeder Ausfall ließ alle Glieder verschwinden und setzte Filter (#100) und
    Hysterese (#101) zurück.
  - *Entscheidung:* Untergrenze des Budgets ist `POSE_INTERVAL + AGE_BUDGET_FRAMES ×
    Bildabstand`, höchstens `AGE_BUDGET_CAP`. Das Budget passt sich also selbst an,
    wenn `POSE_INTERVAL` geändert wird.
  - Zusätzlich `POSE_MAX_AGE` 0,2 → 0,4 s: Live lieferte ab und zu eine Inferenz keine
    Pose (Konfidenz zu niedrig), der Abstand verdoppelte sich, `pose_age` bis 0,32 s.
    Mit nur der Untergrenze blieben 26 Lücken in 61 s, mit 0,4 s war es 1 in 49 s.
  - Preis: Der optische Fluss führt die Pose bei einem echten Verlust bis zu 0,4 s weiter.
- **Helm mit One-Euro-Filter (03.12.2026, #117).**
  - *Problem:* Der Helm ruckelte im 3-Frame-Takt. Seine Box kommt abwechselnd von
    YuNet und aus den Augen der Pose (#59). Die Position war bewusst ungeglättet,
    die Größe nur bei weniger als 18 % Änderung pro Frame geglättet, die Neigung roh.
  - *Entscheidung:* Mitte, Größe (Skala Kopfbreite) und Neigung (Skala 45°) laufen
    durch `smoothing.OneEuroFilter`.
  - Werte `HELMET_FILTER_MIN_CUTOFF 0.5`, `HELMET_FILTER_BETA 1`. Der Helm ist damit
    ruhiger als die Gelenke.
  - *Simulation:* ±4 px Sprung alle 3 Frames bei 17 Bildern/s ergibt 0,33 der
    Rohbewegung. Nach einem sehr schnellen Schwenk (5 Kopfbreiten/s) liegt der Helm
    2 Frames später noch 4 px daneben.
  - Ein neuer Kopf (nach Verlust oder Quellwechsel) startet ohne Vorgeschichte.
- **Anzug-Stil „Stoff auf Maske“ (03.12.2026, #121; vom Team nach Live-Test angenommen).**
  - *Befund live* (Diagnose-Aufnahme, Greenscreen, 49 s):
    - Die Kamera zeigt meist nur den Oberkörper, BlazePose rät Ellbogen und Hüfte.
    - Unterarme und Handschuhe waren nur in 35–63 % der Frames da und wechselten
      52–74-mal, auch mit Filter (#100), Hysterese (#101) und Budget-Fix (#116).
    - Torso (Schultern) und Helm (Gesicht) waren zu 100 % da.
    - Die Greenscreen-Maske ist ruhig.
  - *Vorschlag:* `SUIT_STYLE = "fabric"`. Der Körper ist Stoff auf der Maske
    (`suit.paint_fabric`), an der Pose hängen nur Torso-Sprite (nur Schultern, keine
    Hüften) und Helm. Ohne Handschuhe greift das Lichtschwert an der Haut-Hand.
  - `"rig"` bleibt als bisheriger Sprite-Anzug (`--suit rig`).
  - *Preis:* Arme sind glatte Stoffröhren ohne Ärmel-Details. Arme vor der Brust
    verschwinden hinter dem Torso-Sprite, der Stift bleibt sichtbar.

## Abgleich mit der Aufgabenstellung (Stand 12.11.2026)
Geprüft am Code des Stands 93621a2, nicht an einer Live-Vorführung.

| Teilaufgabe / Anforderung | Stand | Beleg bzw. was fehlt |
|---|---|---|
| 1 Bilderfassung: USB-Kamera fortlaufend einlesen | erfüllt | `cameras.py`, Schleife in `main.py` |
| 1 Bildrate und Auflösung für flüssiges Spiel | teilweise | 1080p MJPG mit 30 fps, Canvas auf 720 Zeilen begrenzt; mit Anzug nur rund 15 Bilder/s am Demo-Laptop (#54) |
| 2 Stift in jedem Bild finden | erfüllt | `marker_tracker.py` (HSV-Farbe, größte Kontur) |
| 2 Position der Stiftspitze | erfüllt | `MarkerTracker._tip`, `PEN_POINT = "tip"` |
| 2 Zuverlässig bei wechselndem Licht und unruhigem Hintergrund | teilweise | feste Farbbereiche, nur mit synthetischen Bildern getestet; stiftfarbene Gegenstände stören (#71) |
| 3 Position über mehrere Bilder verfolgen | erfüllt | `blade.py` (Spur der letzten Punkte) |
| 3 Bewegungsbahn, Richtung, Geschwindigkeit | erfüllt | `motion.StrokeTracker`: Bahn, Richtung und Tempo, im klassischen Spiel und in der Challenge (#135) |
| 3 Messrauschen glätten, Aussetzer überbrücken | erfüllt | `pen_filter.PenFilter`: One-Euro-Filter auf dem Stiftpunkt, Lücken bis 0,1 s werden mit dem letzten Punkt überbrückt (#146) |
| 4 Schnelle Wischbewegung als Schnitt erkennen | erfüllt | nur ein Wisch ab `SLICE_MIN_SPEED` schneidet (#135) |
| 4 Langsame oder ruhende Bewegung nicht werten | erfüllt | `Game._is_swipe`, `tests/test_swipe.py` (#135) |
| 5 Fruit-Ninja-Variante | erfüllt | `game.py`, `fruit.py` |
| 5 Kamerakoordinaten auf das Spielfeld übertragen | erfüllt | Kamerabild wird auf den Canvas zugeschnitten, skaliert und gespiegelt; Stiftpunkt in Canvas-Koordinaten |
| 5 Schnittbahn trifft Frucht | erfüllt | Abstand Fruchtmitte zu Klingensegment (`utils.point_segment_distance`) |
| 5 Punkte, optional Bomben und Leben | erfüllt | Punkte, Kombos, Bomben, 3 Leben, Bestenliste |
| Echtzeit: geringe Verzögerung | teilweise | Rechenzeit gemessen (#54); die Verzögerung Kamera → Bildschirm ist nicht gemessen |
| Robustheit ohne aufwendige Kalibrierung | erfüllt | feste Farbbereiche, keine Kalibrierung; der Modus „Normal“ braucht ein Referenzbild (Taste `b`) |
| Schnittspur anzeigen | erfüllt | `Blade.draw`, Lichtschwert |
| Debug-Fenster mit Kamerabild und Stiftposition | erfüllt | Taste `d`: Kamerabild mit Rohmessung (rotes Kreuz) und gefiltertem Punkt (grüner Kreis), Farbmaske klein oben rechts (`draw_debug_view`, #148) |
| Testcase-basiert, alle Tests auf GitHub | erfüllt | 381 Tests in `fruit-ninja-cv/tests/`, CI bei jedem Pull Request |
| Inkrementell-iterativ, über GitHub abgebildet | erfüllt | Issues #1 bis #74, Pull Requests |
| Architekturentscheidungen in `Architektur.md` | erfüllt | diese Datei |
| Logfiles zum Debuggen | erfüllt | `logging_config.py`, `logs/fruit-ninja.log` |

Glättung und Überbrückung im Tracking (3) sind seit #146 umgesetzt. Teilweise offen
sind noch die gemessene Verzögerung und die Robustheit bei
wechselndem Licht. Die frühere Teilaufgabe 6
(Netzwerk, gegen einen zweiten Spieler) wurde gestrichen (#128). Außerhalb der
Aufgabenstellung: Ton läuft unter Windows (`winsound`) und macOS (`afplay`).

## Bewusste Nicht-Ziele
- Kein ML für die Stifterkennung (klassische Bildverarbeitung). Ausnahme:
  Spielererkennung per Gesicht (siehe oben).


## Einheitliche Passform (12.11.2026)

Rumpf und Gliedmaßen verwenden jetzt eine gemeinsame, zeitlich stabilisierte
Größenbasis aus Schulterabstand und mehreren Körperbreiten zwischen Schultern
und Hüfte. Einzelne Arme/Beine werden nicht mehr separat schmalgerechnet.
Links/rechts gelten identische Breitenverhältnisse. Schulterbereich und Taille
passen zur gemeinsamen Körpergröße; an Ellbogen/Knien überlappen die Teile um
zehn Prozent ihrer Segmentlänge. Handschuhe sind breiter als zuvor und haben eine
Mindestlänge unabhängig von perspektivisch verkürzten Finger-Landmarks.

Eine eng begrenzte Zugabe außerhalb der Kamerasilhouette (5,5 Prozent der
Größenbasis, maximal 18 Pixel) lässt Raum für EVA-Polsterung und größere Hände.
Geschlossene Zwischenräume zwischen Armen bleiben frei. Der Stift wird zuletzt
aus dem Original wiederhergestellt. Helm-Asset und Helm-Rendering bleiben
unverändert; neue Regressionen sichern die gemeinsame Größe und Mindesthandschuhe.

Das ist eine Passformschätzung in Bildkoordinaten, keine Messung des tatsächlichen
Körperumfangs in Zentimetern. Größere Teile kosten zusätzliche Renderzeit; aktuelle
Messwerte stehen oben. Die Posen-Vorschauen wurden erneut erzeugt und geprüft.
Ein neuer Live-Webcam-Test wurde für diese Korrektur nicht durchgeführt.


## Bewegliche, zusammenhängende Ärmel (12.11.2026)

Die tatsächlich sichtbaren Querschnitte der Oberarm- und Unterarmgrafik werden
beim einmaligen Laden auf ein gemeinsames, leicht verjüngtes Ärmelprofil gebracht.
Vorher war der Oberarmbund trotz ähnlicher Gesamtbreite erheblich schmaler als
der anschließende Unterarmring. Die vorhandenen Texturen und Alpha-Kanten bleiben
erhalten; Helmgrafik und Helm-Rendering werden nicht verändert.

Oberarm/Unterarm sind breiter (56/54 Prozent der gemeinsamen Körpergrößenbasis),
die Handschuhe werden dazu passend auf 55 Prozent skaliert. Die Schulteranschlüsse
liegen unter dem Brustteil. An Armsegmentenden beträgt die Überlappung 22 Prozent
der Ärmelbreite, unabhängig von der perspektivisch verkürzten Knochenlänge.
Die breiteren Ärmel erhalten bis zu 16 Prozent der Größenbasis / maximal 48 Pixel
Maskenzugabe, ausschließlich außerhalb geschlossener Zwischenräume. Ein gemeinsames
Distanzfeld ersetzt dafür große Morphologiekernel. Die Positionen folgen den
aktuellen Posepunkten ohne zusätzliche Glättung; es gibt keine gespeicherte alte
Armmaske. Fehlende Gelenke blenden betroffene Teile aus. Der Stift bleibt zuletzt
aus dem Originalbild wiederhergestellt.

Vier zusätzliche Regressionen prüfen passende sichtbare Bundbreiten, kurze
projizierte Armsegmente, schnelle Wechsel unten/seitlich/verschränkt/oben und
Trackingverlust sowie die sichtbare Polsterbreite. Insgesamt 353 Tests bestanden (einschließlich der neuen Performance-Tests auf main).
Die reproduzierbaren Vorschaubilder wurden erneuert und visuell geprüft.
Render-Median bei 960×720: 37,4 ms; getaktete Testpipeline am öffentlichen
Portrait: 65,0 ms Mittel (ca. 15,4 verarbeitete Testbilder/s), ohne Kamera/Anzeige.
Das ist keine Live-FPS-Messung. Schnelle reale Armbewegungen, Drehungen zur Kamera
und wechselnde Beleuchtung benötigen weiterhin eine Live-Abnahme.


Integration: main / faa6023 mit den Performance-Änderungen aus PR #45 wurde übernommen. Lazy-YOLO-Laden, zeitbasierte Spielbewegung, halbaufgelöstes Tracking und die Performance-Anzeige bleiben erhalten. Die zwischenzeitliche Integration auf demselben Branch (3e240c6) bleibt erhalten: Pose-Rig und gemeinsame Performance-Diagnose verwenden weiterhin das unveränderte Kamerabild und eine Gesichtserkennung je Frame. Die gemeinsame Testsuite besteht aus 353 erfolgreichen Tests.


### Feinabstimmung: Arme 10 Prozent kleiner

Auf Rückmeldung wurden Oberarm- und Unterarmbreite sowie Handschuhbreite/-länge
gegenüber der vorigen Armkorrektur gemeinsam um 10 Prozent reduziert. Aktuelle
Breiten relativ zur Körpergrößenbasis: Oberarm 0,504, Unterarm 0,486, Handschuh
0,495. Anatomische Segmentlängen und Gelenkpositionen folgen weiterhin direkt
der Pose. Angeglichene Bundprofile, Schulteranschlüsse, breitenabhängige
Gelenküberlappung und Bewegungsverhalten bleiben erhalten. Rumpf und Helm sind
unverändert. Nach Übernahme des aktuellen main bestehen 371 Tests; 17 plattformabhängige
Shell-Tests sind unter Windows übersprungen. Vorschauen und Headless-Messungen wurden
erneuert. Die Größenänderung benötigt weiterhin eine Live-Webcam-Abnahme.
