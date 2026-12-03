# Fruit Ninja CV – Wiki

Willkommen im Wiki zum Projekt **Fruit Ninja CV**: ein Fruit-Ninja-Klon, den man mit
einem **farbigen Stift als Schwert** vor einer Webcam spielt. Das Projekt entsteht im
Modul *Bildverarbeitung* (TI, 4. Semester, HS Albstadt-Sigmaringen) mit **OpenCV und
Python**, inkrementell-iterativ und testgetrieben.

Dieses Wiki erklärt, **was wo im Projekt gemacht wird** und wofür jede Datei zuständig
ist. Es ersetzt nicht `Architektur.md` (Entscheidungsverlauf) und nicht die README
(Funktionsbeschreibung), sondern ist der **Einstieg und das Nachschlagewerk**.

## Wo fange ich an?

| Ich möchte … | Seite |
|---|---|
| das Spiel installieren und starten | [Erste Schritte](Erste-Schritte) |
| wissen, wie man spielt und welche Tasten es gibt | [Spielablauf und Bedienung](Spielablauf-und-Bedienung) |
| verstehen, wie ein Kamerabild zum Spielbild wird | [Architektur-Überblick](Architektur-Ueberblick) |
| wissen, wie die Algorithmen im Detail funktionieren | [Technische Dokumentation](Technische-Dokumentation) |
| wissen, wofür eine bestimmte Datei da ist | [Modul-Referenz](Modul-Referenz) |
| einen Wert (Tempo, Schwellen, Größen) ändern | [Konfiguration](Konfiguration) |
| Bilder, Sounds und Modelle verstehen | [Assets und Modelle](Assets-und-Modelle) |
| ein Hilfsprogramm aus `tools/` nutzen | [Werkzeuge](Werkzeuge) |
| Tests laufen lassen oder schreiben | [Tests und CI](Tests-und-CI) |
| wissen, wie wir arbeiten (Issues, Branches, PRs) | [Entwicklungsprozess](Entwicklungsprozess) |

## Das Projekt in einem Absatz

Eine USB-Kamera filmt den Spieler. Der Stift wird über seine **Farbe (HSV)** gefunden,
seine Spitze ist das Schwert. Früchte fliegen von unten ins Bild; berührt oder
schneidet die Spur des Stifts eine Frucht, wird sie zerschnitten. Bomben dürfen nicht
getroffen werden, verpasste Früchte kosten Leben. Optional wird der Spieler per
Gesicht erkannt, vor einen Weltraum-Hintergrund gestellt, trägt einen Raumanzug mit
echtem Gesicht im Helm und schwingt ein Lichtschwert.

## Verzeichnisse auf einen Blick

| Pfad | Inhalt |
|---|---|
| `fruit-ninja-cv/` | das gesamte Programm (Python-Module, Tests, Assets, Werkzeuge) |
| `fruit-ninja-cv/tests/` | pytest-Tests, laufen ohne Kamera und Fenster |
| `fruit-ninja-cv/tools/` | Hilfsprogramme: Vorschauen, Messungen, Auswertungen |
| `docs/` | Messberichte, Modellquellen, Anzug-Dokumentation |
| `docs/wiki/` | dieses Wiki |
| `Architektur.md` | Architekturentscheidungen (ADR-Kurzform) und Verlauf |
| `aufgabenstellung.md` | die offizielle Aufgabenstellung |
| `.github/` | Issue-Vorlagen, Pull-Request-Vorlage, CI-Workflow |
| `CLAUDE.md`, `AGENTS.md` | Projektregeln und Kurzübersicht für KI-Assistenten |

## Stand der Aufgabenstellung

Umgesetzt sind Bilderfassung, Stifterkennung und -verfolgung, Schnittgeste
(Challenge-Modus), das Spiel selbst, Schnittspur und Debug-Maske. **Nicht umgesetzt**
ist der Netzwerkmodus (Teilaufgabe 6, „gegen einen zweiten Spieler“); im Code gibt es
keinen Netzwerkcode. Die ausführliche Gegenüberstellung steht in `Architektur.md`
unter „Abgleich mit der Aufgabenstellung“ (Stand 12.11.2026, teils überholt).

> Hinweis zur Pflege: Dieses Wiki beschreibt den Stand zum Zeitpunkt der Erstellung.
> Wer ein Modul hinzufügt, entfernt oder seine Aufgabe ändert, passt die
> [Modul-Referenz](Modul-Referenz) im selben Pull Request an.
