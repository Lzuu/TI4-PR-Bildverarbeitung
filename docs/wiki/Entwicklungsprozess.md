# Entwicklungsprozess

Das Projekt wird **inkrementell-iterativ** entwickelt und über GitHub abgebildet. Die
verbindlichen Regeln stehen in `CLAUDE.md` (für alle Beteiligten und Assistenten) und
in `aufgabenstellung.md`.

## Ablauf einer Aufgabe

1. **Issue** anlegen (Vorlage `aufgabe` oder `fehler`): Ziel, Akzeptanzkriterien (werden
   zu Testfällen), betroffene Dateien. Es gibt **keine Milestones**.
2. **Branch** pro Issue, z. B. `97-helm-performance`.
3. **Tests zuerst:** Testfälle in `fruit-ninja-cv/tests/` ergänzen oder anpassen, dann
   implementieren.
4. **Alle Tests laufen lassen** (`python -m pytest` in `fruit-ninja-cv/`).
5. **Pull Request** gegen `main` mit `Closes #<Nummer>` (Vorlage prüft die Checkliste).
6. **Merge** per Pull Request mit grüner CI. `main` ist geschützt, direkte Pushes werden
   abgelehnt; eine Freigabe durch Dritte ist nicht nötig.

## Checkliste im Pull Request

- Neue oder angepasste Testfälle vorhanden.
- Alle Tests lokal ausgeführt, CI grün.
- Wichtige Abläufe schreiben Log-Meldungen.
- Architekturentscheidung getroffen? Dann in `Architektur.md` festgehalten.

## Architekturentscheidungen

Stehen in **`Architektur.md`** als Punkte unter „Architekturentscheidungen
(ADR-Kurzform)“. Die Datei ist lang und überwiegend Verlauf: nicht ganz lesen, sondern
den Abschnitt zum Thema suchen. Neue Entscheidungen werden als weiterer Punkt
angehängt, mit Begründung und, wenn vorhanden, Messwerten.

## Logging

Über `logging_config.py`, Datei `logs/fruit-ninja.log`. **Wichtige Abläufe loggen, nicht
pro Frame.** Die Performance-Zeile (Median/P95 je Stufe) kommt von `perf.py`.

## Performance-Arbeit

- Erst messen, dann ändern: Taste `p` im Spiel, `tools/benchmark_*.py` ohne Kamera.
- Zahlen immer mit Gerät und Datum; die Zeiten am Demo-Laptop weichen stark von denen
  anderer Rechner ab.
- Nach einer Änderung ein **Bildvergleich** (z. B. höchstens 3 bis 4 Graustufen
  Abweichung) und ein Zeitbudget-Test (`-m perf`).
- Eine Live-Abnahme mit Kamera ersetzt kein Test, aber ohne sie ist eine Aussage über
  die Bildrate unbelegt.

## Verzeichnisregeln

- Maßgeblich ist `aufgabenstellung.md` in **Kleinschreibung**. Keine zweite Datei mit
  gleichem Namen in anderer Schreibweise anlegen (Windows unterscheidet nicht).
- Laufzeitdateien (`models/`, `assets/`, `faces/`, `logs/`, `settings.json`,
  `highscores.json`) stehen nicht in Git.
- Gesichtsbilder sind biometrische Daten und bleiben lokal.

## Hilfsmittel für KI-Assistenten

`CLAUDE.md` enthält neben den Regeln Befehle, eine Modul- und Testtabelle und typische
Fallstricke. `AGENTS.md` verweist darauf. Dieses Wiki ist die ausführlichere, für
Menschen geschriebene Ergänzung.
