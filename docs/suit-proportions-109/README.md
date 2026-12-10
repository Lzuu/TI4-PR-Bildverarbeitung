# Einheitliche Teileproportionen (#109)

## Darstellung und Umfang

Die beweglichen Einzelbilder gehören zum Modus `SUIT_STYLE="rig"`. Der inzwischen
eingeführte Standard `fabric` malt Stoff auf die aktuelle Personenmaske und zeichnet
keine Arm-/Hand-/Beinsprites. Er bleibt unverändert, ebenso der Nur-Helm-Schalter.
Zum Live-Ansehen in `fruit-ninja-cv/config.py` auf `rig` stellen, normal starten und
den Anzugkörper einschalten. Keine neuen Modelle oder Abhängigkeiten installieren.

`suit_proportions.py` ist die einzige Teilekonfiguration. Oberarm und Unterarm
verwenden 30 % bzw. 28 % der gemeinsamen Bekleidungsschulterweite aus #108,
Oberschenkel 36 %, Unterschenkel 30 %. Dies sind ein zusammengehöriges visuelles
Profil und abstimmbare Startwerte, keine behaupteten anatomischen Normmaße.

Der bisherige Code verwendete für mehrere Teile deren gesamte Alpha-Boundingbox.
Bei der 384-px-Ladeversion waren beispielsweise beim Handschuh 270 px gegenüber
205 px Materialbreite (Alpha >32) enthalten, beim Oberschenkel 254 gegenüber 159.
Die tatsächliche Materialbreite wird nun für alle Gliedmaßenteile einheitlich
beim Laden gemessen. Der Handschuh nutzt die Manschette als Breitenreferenz und
erbt die **sichtbare distale Unterarmweite**; Stiefel entsprechend die distale
Unterschenkelweite. Das vermeidet einen unabhängigen Vergrößerungsfaktor.

Auszug aus `material-audit.json`, Werte pro gemeinsamer Körperbreite:

| Materialstation | relative Weite |
|---|---:|
| Oberarm am Ellbogen | 0,279 |
| Unterarm am Ellbogen | 0,275 |
| Unterarm am Handgelenk | 0,254 |
| Handschuhmanschette | 0,254 |
| Handschuh einschließlich Daumen, maximal | 0,394 |
| Unterschenkel am Knöchel | 0,232 |
| Stiefelmanschette | 0,232 |

`part['width']` bezeichnet die konfigurierte Materialstation: bei Handschuh und
Stiefel die Manschette, bei übrigen Gliedmaßen die maximale Materialbreite.
Canvasbreite und maximale Handschuhweite sind damit ausdrücklich andere Größen.
Vorhandene Anker wurden geprüft und erhalten; die ursprünglichen PNG-Dateien
und die lokale einmalige Ärmelaufbereitung bleiben erhalten.

Die Breite hängt vom gemeinsamen Körpermaß ab, nicht von der verkürzten
projizierten Knochenlänge. Die Achse folgt den aktuellen Gelenken. Handschuhe
nutzen zuverlässige Handpunkte und sonst die Unterarmrichtung; die vordere Länge
ist auf 0,32–0,46 Körperweiten begrenzt, der rückwärtige Anteil auf 0,055.
Eine sehr kleine Fingerprojektion lässt die Hand deshalb nicht kollabieren.
Ohne brauchbare Richtung/Handposition entsteht kein frei schwebendes Teil.
Links/rechts nutzen dieselbe Konfiguration und die bisherigen Spiegelungsanker.

## Reproduktion und visuelle Prüfung

Aus `fruit-ninja-cv`, mit bestehenden Projektabhängigkeiten und dem lokalen
Git-Ausgangsstand `e237c46`:

```console
python tools/preview_suit_proportions.py
python tools/preview_suit_proportions.py --style fabric
python -m pytest tests/test_suit_proportions.py tests/test_suit_rig.py tests/test_suit_perf.py
python -m pytest
```

Das Werkzeug verwendet die vorhandenen synthetischen Körperszenen und das
freigegebene NASA-Gesicht (`tests/data/QUELLEN.md`). Es erzeugt:

- [Sprite-Anzug vorher/nachher](comparison-rig.png)
- [Bewegung/Ausfall/Wiederkehr im Sprite-Anzug](sequence-rig.png)
- [Stoffmodus als unveränderter Vergleich](comparison-fabric.png)
- [Stoffmodus-Sequenz](sequence-fabric.png)
- `material-audit.json` und Zeitmessungen je Stil.

Visuell geprüft: schmal/lang, breit/kurz, unten/seitlich/oben/verschränkte Arme,
leichte Neigung, nahe/ferne Kamera, Bildrand und Ausfälle. Die Ärmel sind weniger
überbreit, die Handschuhmanschetten passen zum Ärmelabschluss. Helm und Gesicht
bleiben erhalten; keine neuen Halte- oder Glättungsregeln wurden eingeführt.
Im Stoff-Vergleich sind alle neun Szenen nach Ausschluss der Beschriftung
pixelgleich zur Basis. Bestehende geringe Pixeltest-Toleranzen bleiben erhalten;
die beiden Sprite-Referenzen wurden für die absichtliche Änderung nach Sichtprüfung
aktualisiert. Unabhängige Compositing-Orakel bleiben unverändert.

Neue Tests prüfen schwache transparente Ränder, Padding-Unabhängigkeit, ungültige
Materialanker, tatsächliche Manschettenweiten, gemeinsame Skalierung, Seitensymmetrie,
kurze Arm-/Fingerprojektionen, abgeschnittene Beine und verlorene Handgelenke.
Bestehende Tests prüfen schnelle Bewegung ohne Geisterteile, Stift-/Gesichtserhalt,
Spiegelung und Reset sowie die Schwert-Handverankerung aus #133.

## Laufzeit und Grenzen

Warmmessung unter Windows/Python 3.13/OpenCV 4.13.0 mit einem OpenCV-Thread,
synthetische 960×720-Szene, jeweils 40 Gesamtrenderaufrufe:

| Rendering | Median vorher/nachher (ms) | P95 vorher/nachher (ms) |
|---|---|---|
| Sprite-Rig | 13,047 / 12,318 | 15,091 / 12,874 |
| Stoff | 8,454 / 8,429 | 10,200 / 8,778 |

Neue Materialmetriken werden einmal beim Laden berechnet und gecacht. Pro Frame
kommen nur wenige Skalierungen und die schon vorhandene Handgeometrie hinzu.
Die kleineren Spriteflächen können die Renderzeit senken; die kurzen Messreihen
beweisen keinen generellen Geschwindigkeitsgewinn und keine Gesamtspiel-FPS.
Die in den JSONs ebenfalls ausgewiesene Körpermaßschätzung ist unverändert und
zeigt die Schwankung der aufeinanderfolgenden Messreihen.

Offen sind echte Webcam-Versuche mit mehreren Körperformen/Abständen sowie
Verdeckung und Bewegung. Übergänge an Schulter/Ellbogen/Knie und die Ebenenwahl
sind weiterhin eigene Arbeitspakete #110/#111; ihre vollständige Lösung wird hier
nicht behauptet. Nicht sichtbare Körperteile werden weiterhin nicht erfunden.
