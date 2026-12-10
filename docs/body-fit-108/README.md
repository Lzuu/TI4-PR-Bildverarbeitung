# Körpergerechte Anzug-Passform (#108)

## Änderung

Ein gemeinsames `BodyMeasurements`-Modell liefert Schulterzentrum, Hüftzentrum,
Querachse, Bekleidungsbreiten, Rumpflänge und Qualitätsklasse. Der Renderer benutzt
diese Referenz für den Rumpf und die gemeinsame Basisgröße, ohne Helmgeometrie oder
die bestehenden lokalen Teilfaktoren aus #109 zu ändern. Stoffmodus ist weiterhin
Standard; der alternative Sprite-Rig wird ebenfalls unterstützt.

Gemessen wird nur in Bildkoordinaten. Sechs Querschnitte folgen der Rumpfneigung,
nehmen ausschließlich die zentrale zusammenhängende Maskenregion und verwerfen
Randabschnitte, fehlende Zentren, volle Suchbereiche sowie verdächtige Armkonturen.
Mehrere verwertbare Schnitte ergeben robuste Perzentile. Körperlandmarken und
Silhouette begrenzen sich gegenseitig. Brust und Hüfte erhalten dieselben 8 %
Bekleidungszugabe. Es gibt keine aus einem einzelnen Bild behauptete exakte
3D-Umfangsmessung.

Aktuelle Grenzen: Schulterspanne mindestens 8 px, höchstens 1,5 Bildkantenlängen;
Maskenweiten 0,65–1,45 Schulterspannen, Rumpflänge 0,65–2,4, Hüftgelenkspanne
0,25–1,5. Der Rumpf muss überwiegend unterhalb der Schulterachse liegen. Das sind
konservative Startwerte für frontal sichtbare Oberkörper mit leichter Neigung,
keine universellen anatomischen Konstanten. Starke Drehung in die Tiefe und extreme
Verhältnisse können auf den Fallback führen.

Im Stoffmodus werden Hüften nur bei geeigneten zentralen Querschnitten nahe der
Hüfte verwendet. Eine volle/leere Maske oder außerhalb liegende Hüften genügen
nicht. Bei fehlenden/implausiblen Hüften läuft die Achse begrenzt 1,35 Schulterspannen
weiter. Ein verlässlich beobachtetes Längenverhältnis wird höchstens 0,3 s überbrückt
und mit der aktuellen Größe skaliert; danach nähert sich die zeitgefilterte Länge
dem Fallback. Größe und Taille behalten die Filter aus #102. Ohne Schultermessung
wird kein altes Körpermaß wiederverwendet; der bestehende konservative Gesichts-
Fallback bleibt verfügbar. Quellwechsel und vollständiger Verlust verwerfen Zustände.

## Reproduktion und visuelle Prüfung

Im Verzeichnis `fruit-ninja-cv`, mit den bestehenden Projektabhängigkeiten:

```console
python tools/preview_body_fit.py --baseline 0d64e42 --style fabric
python tools/preview_body_fit.py --baseline 0d64e42 --style rig
python -m pytest tests/test_body_fit.py tests/test_suit_rig.py tests/test_suit_perf.py
python -m pytest
```

Kein Modell-Download, Kamera oder Fenster für die Vorschauen. Der lokale
Git-Ausgangsstand `0d64e42` wird nur für den alten Renderer geladen. Testdaten sind
synthetische Körper mit dem vorhandenen freigegebenen NASA-Gesicht aus
`tests/data` (Quellen dort). Die Szenen sind kein realer Trackingversuch.

- [Stoffmodus vorher/nachher](comparison-fabric.png)
- [Sprite-Rig vorher/nachher](comparison-rig.png)
- [Stoffmodus: Bewegung, Hüftverlust, vollständiger Ausfall und Wiederkehr](sequence-fabric.png)
- [Sprite-Rig: dieselbe Folge](sequence-rig.png)

Die Kontaktbögen wurden visuell geprüft: schmal/lang, breit/kurz, Arme unten,
seitlich, oben und verschränkt, 20° Neigung, mehrere Abstände und linker Bildrand.
Der bisher teils über die Hüfte hinausgezogene Rumpf endet näher an den beobachteten
Hüften. Der Helm und das sichtbare Gesicht sind gleich geblieben; Stiftpixel bleiben
erhalten. Zusätzliche Ärmelproportionen, Anschlüsse und Verdeckungen werden hier
bewusst nicht als erledigt bewertet (#109–111).

Die beiden bestehenden Renderreferenzen wurden für diese beabsichtigte Änderung
nach Sichtprüfung neu erzeugt; OpenCV-Toleranz und Hintergrundprüfung bleiben
streng. Die übrigen Compositing-Orakel sind unverändert. Geometrietests prüfen
Skalierung, Neigung, Translation/Spiegelung, Körperformen, Armkontamination,
fehlende/ausreißende Gelenke, Maskenfehler, Bildrand, beide Renderstile und Reset.

## Laufzeit und verbleibende Live-Prüfung

Warmmessung auf Windows/Python 3.13/OpenCV 4.13.0, ein OpenCV-Thread, synthetische
960×720-Szene mit verschränkten Armen. 100 Maßschätzungen und 40 Renderaufrufe;
Rohwerte in `measurements-fabric.json` und `measurements-rig.json`.

| Median (ms) | vorher | nachher |
|---|---:|---:|
| Maßschätzung, Stoff-Vergleich | 0,709 | 1,590 |
| Gesamtrendering Stoff | 14,489 | 13,974 |
| Maßschätzung, Rig-Vergleich | 0,711 | 1,506 |
| Gesamtrendering Rig | 26,087 | 24,920 |

Die Modellprüfung kostet hier isoliert ungefähr 0,8–0,9 ms mehr. Kleinere gezeichnete
Flächen können das Gesamtrendering entlasten; diese kurze Warmmessung ist kein
garantierter Geschwindigkeitsgewinn und keine Gesamtspiel-FPS-Messung. Die tatsächliche
Stoff-Schätzung prüft zusätzlich Hüftstütze; sie ist in der Gesamtrenderzeit enthalten.

Offen: mit echter ELP-Webcam mehrere Personen/Körperformen und Kameraabstände,
wechselnde Kleidung/Licht, teilweise sichtbare Hüften, schnelle Armbewegung und
kurze Verdeckung testen. Grenzwerte/Fallback-Häufigkeit, gefühlte Passform und
Laufzeit am Demo-Gerät bewerten. Der Agent hat keine Kamera/GUI gestartet.
