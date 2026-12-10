# Gesichtserkennung: Ursache, Änderung und Messung (#115)

## Bestätigte Codeursache

Die bisherige Taktung verlangte gleichzeitig gültige Augen und einen gehaltenen
Kopf. Fiel eines davon aus, wurde `face_skips` zurückgesetzt und YuNet erneut
ausgeführt. Das erklärt den möglichen Mehrverbrauch; welche Bedingung im
ursprünglichen Laptop-Log dominierte, lässt sich daraus nachträglich nicht ablesen.

Die Anzugerkennung läuft nun unabhängig davon alle `FACE_DETECT_EVERY` Frames
(Standard 3, erster Frame sofort). Eine neue Kamera/Modussitzung oder Bildgröße
erzwingt ebenfalls sofortige Suche. Wiederholte Quellwechsel können die Quote
deshalb bewusst erhöhen. Vollständige Spieleridentifikation ist ausgenommen.
Anzug und Schwert teilen die Entscheidung auch bei leerem Ergebnis; keine zweite
Suche durch den Schwertpfad. Ohne Anzug bleibt dessen bisherige eigene Suche gleich.

Keine Helmoptik geändert. Zwischen Suchframes bewegt die aktuelle Pose den Helm;
die bestehende Kalibrierung, Filterung und begrenzte Haltezeit bleiben erhalten.
Bei fehlender Pose kann Neuverankerung bis zu zwei Frames länger dauern. Sehr
niedrige Bildraten können deshalb sichtbare Lücken ergeben; kein altes Gesicht
wird unbegrenzt festgehalten. Das ist bei der Live-Abnahme ausdrücklich zu prüfen.

## Reproduktion ohne Kamera/Fenster

Im Verzeichnis `fruit-ninja-cv` mit den bestehenden Abhängigkeiten und vorbereiteten
YuNet/SFace-/Pose-Modellen (kein Download durch dieses Benchmark-Werkzeug):

```console
python tools/benchmark_face_detection.py
python -m pytest tests/test_face_cadence.py tests/test_main_loop.py tests/test_perf.py
python -m pytest
```

Das Werkzeug verwendet das bereits freigegebene NASA-Foto
`tests/data/armstrong_portrait.jpg` (Quelle in `tests/data/QUELLEN.md`), skaliert auf
810×540. YuNet arbeitet mit 320 Pixel Eingabebreite. Pro Einstellung 12 Warm-ups,
60 gemessene Suchaufrufe; mit/ohne ununterbrochen konkurrierende echte BlazePose-
Inferenz in einem separaten Thread. Threadzahl wird vor Start gesetzt und am Ende
wiederhergestellt. Es werden keine Modelle zwischen Threads geteilt.

Messung auf diesem Windows-Entwicklungsrechner, OpenCV 4.13.0; Rohwerte in
`benchmark.json`:

| OpenCV-Threads | Pose parallel | Face Mittel / P95 (ms) | Mittel je Spielframe bei 1/3 (ms) |
|---|---|---|---|
| 1 | nein | 6,56 / 7,59 | 2,19 |
| 1 | ja | 8,68 / 9,80 | 2,89 |
| 2 | nein | 8,35 / 9,95 | 2,78 |
| 2 | ja | 8,59 / 9,74 | 2,86 |
| 4 | nein | 6,73 / 7,67 | 2,24 |
| 4 | ja | 7,40 / 8,67 | 2,47 |

Auf diesem Rechner gewinnt eine Begrenzung auf 1/2 Threads nicht. Das vorhandene
Limit 4 bleibt erhalten. Der Versuch belegt weder die Ursache der ursprünglichen
22-ms-Suchzeit noch die Performance auf dem Demo-Laptop. Das ununterbrochene
Pose-Szenario ist ein Belastungsversuch, keine Simulation der normalen 10-Hz-Last.
Keine Gesamtspiel-FPS oder menschliche Bewegungsqualität daraus ableiten.

## Diagnose und verbleibende Live-Abnahme

Die Tests reproduzieren das frühere 100-%-Verhalten bei fehlenden Augen und
prüfen nun 10 Aufrufe in 30 Frames, auch bei wechselnder Augengültigkeit und
dauerhaft leerem Suchergebnis. Weitere Tests prüfen Quellwechsel, geteilte Scans,
keine alten Messungen, Gründe und amortisierte Kosten. Bestehende Helmtests
prüfen weiterhin schnelle Kopfbewegung und Wechsel zwischen YuNet/Pose-Boxen.

Im Spiel Taste `p`: Die neue Zeile `Face/frame` zeigt Summe der face-Zeit geteilt
durch alle Spielframes sowie Aufrufe/Frames. Die bisherige face-Median/P95-Zeile
bleibt die Kostenanzeige pro tatsächlichem Aufruf. Gründe stehen als Zähler im
Perf-Log; fehlende Augen und fehlender Kopf werden zusätzlich unabhängig gezählt,
während die `face_due_*`-Gründe je Aufruf exklusiv sind (kein Kopf hat Vorrang).

Noch erforderlich: 60 s Greenscreen mit Anzug auf dem ELP-Demo-Laptop, keine
Gesichtsscan-Phase; Quote ≤40 %, face-Zeit im Mittel ≤4 ms pro Spielframe und
Helm bei schneller Kopfbewegung visuell stabil. Bei weiter teuren Aufrufen denselben
Threadvergleich am Laptop wiederholen. Keine Webcam oder GUI durch den Agenten
gestartet. Issue #115 erst nach dieser Live-Abnahme vollständig schließen.
