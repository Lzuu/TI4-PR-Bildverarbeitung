# Kreisgesten und Power-ups (#34)

Reproduktion im Verzeichnis `fruit-ninja-cv` nach Installation der bestehenden
Projektabhängigkeiten:

```console
python tools/preview_powerups.py
python -m pytest tests/test_powerups.py
python -m pytest
```

![Symbole, Vorratsplatz und Effektanzeige](powerups.png)

Die Vorschau verwendet ausschließlich synthetische Daten. Sie zeigt die drei
unterschiedlichen Symbole, einen gefüllten Vorratsplatz und zwei aktive Timer.
Die erzeugte PNG wurde visuell auf Lesbarkeit und Überlagerungen geprüft.

`evaluation.json` enthält reproduzierbare Testfälle und gemessene Zeiten dieses
Entwicklungsrechners (Python 3.13, Windows). 60 verrauschte Kreise mit beiden
Drehrichtungen, 8/15/30/60/120 Hz, 60/100/160 px Radius bei 960 px Breite und
0,65/1,4/2,2 s Dauer: **60 erkannt**. 60 negative Bahnen (offene Bögen, Geraden,
Zittern): **0 Aktivierungen**. Zufallssaat 34. Die Kombinationen bilden einen
synthetischen Stichprobenvergleich, keine vollständige Kreuzproduktmessung.
Für 7.808 Positionsabfragen lag der Median bei rund **0,044 ms**, das 95. Perzentil
bei **1,78 ms**, das Maximum bei **3,00 ms**. Laufzeiten können auf anderen Rechnern
abweichen. Das ist die isolierte Gestenanalyse, keine Gesamtspiel-FPS-Messung.

Die automatischen Tests prüfen zusätzlich Auflösungs-/Zeitvariation, Stiftverlust,
Lücken, Sprünge, unbrauchbare Zeitstempel, Kamerawechsel, Sperrzeit, Ein-Platz-Regel,
alle drei Effekte einschließlich Ablauf über eine längere Kamerapause, einfache und
gleichzeitige Bombentreffer, Fehlwürfe, Richtungsschnitte und Challenge-Echtzeit.
Headless-Integrationstests führen für jedes Power-up synthetische Kamerabilder durch
die echte Stifterkennung und Spielschleife: Einsammeln, Kreis zeichnen, aktivieren.

Ein Schild ersetzt in diesem Spiel das sofortige Bomben-Game-over genau einmal.
Der sichtbare Vorratsplatz ist während des aktiven Effekts für neue Fähigkeiten
gesperrt. Doppelpunkte betreffen Schnittpunkte (einschließlich Richtungsfrüchten),
nicht den späteren Kombobonus. Zeitlupe verlangsamt auch Würfe und Kombofenster
entsprechend der bestehenden Spielzeitarchitektur; Challenge-Countdown und
Gestenprüfung bleiben in Echtzeit.

Noch mit echter Webcam prüfen: gewöhnliche Schnitte versus absichtliche Kreise bei
mehreren Personen und Abständen, wechselndes Licht und Verdeckung durch den Körper,
niedrige Bildraten sowie gefühlte Bedienbarkeit während einer Bombenwelle. Dabei
beabsichtigte Erkennungen und unbeabsichtigte Aktivierungen getrennt zählen und die
Schwellen bei Bedarf anhand der aufgezeichneten Diagnosedaten anpassen. Hier wurde
keine echte Kamera und kein interaktives Spielfenster gestartet.
