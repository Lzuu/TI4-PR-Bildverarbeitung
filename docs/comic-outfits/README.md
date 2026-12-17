# Comic-Outfits: Ritter und Koch

## Bedienung

Spiel wie bisher aus `fruit-ninja-cv` mit `python main.py` starten. Im Startmenü
rechts über Zoom/Kamera den **Outfit-Schalter** anklicken oder mit dem Stift
darauf verweilen. Eine Karte per Klick oder Dwell wählen; oben bleibt das echte
Kamerabild für die Live-Vorschau sichtbar. **OK** schließt die Auswahl.

| Auswahl | Kopf | Waffe |
|---|---|---|
| Astronaut (Vorgabe) | vorhandener transparenter Astronautenhelm | vorhandenes Lichtschwert |
| Ritter | neuer offener Comic-Ritterhelm | neues Comic-Schwert |
| Koch | neue Comic-Kochmütze | neuer hölzerner Kochlöffel |
| Ohne Outfit | echter Kopf | echter Stift mit normaler Schnittspur |

Die Wahl bleibt über Runden/Neustart erhalten. Der Schalter für Anzugkörper bzw.
nur Helm bleibt beim Astronauten verfügbar. Ritter und Koch behalten die echte
Kleidung; eine vollständige Ritterrüstung/Kochjacke wurde nicht angefordert.
Damit werden die umfassenderen Aufgaben #36/#37 nicht vollständig abgeschlossen.
Weiterhin mit der kamerabasierten Stiftspitze und der bestehenden Schnittgeste
schneiden. Die ganze sichtbare Schwert-/Löffelfläche ist keine neue Kollisionsfläche.

![Auswahl mit Vorschau](selection.png)

## Grafiken und Rendering

Alle vier angeforderten Assets liegen unter `fruit-ninja-cv/outfit_assets/`,
einschließlich normierter Anker und exakter Prompts in `generation.json`.
Sie wurden mit dem eingebauten Imagegen-Werkzeug einmalig erzeugt und visuell
geprüft, orientiert am bestehenden Frucht-Comicstil. Keine neue Abhängigkeit oder
Modellgenerierung im laufenden Spiel. Die vorhandenen Personen-, Gesichts- und
Hand-/Stiftinformationen werden wiederverwendet.

![Ritter und Koch in verschiedenen Schwungpositionen](outfits.png)

Der Helm wird an der tatsächlichen transparenten Öffnung auf das Gesicht abgebildet;
Original-Kamerapixel bleiben darin sichtbar. Die Mütze sitzt oberhalb der Stirn.
Position, Größe und Neigung folgen dem vorhandenen Kopf-Filter. Bei fehlender Pose
überbrückt eine an den Bildabstand angepasste Haltezeit die periodisch ausgelassene
Gesichtssuche (normal 0,12 s, maximal 0,4 s). Ein längerer Ausfall oder Kamerawechsel
entfernt die alte Kopfbedeckung. Schnelle Bewegung bei niedriger Bildrate kann
weiterhin sichtbare Verzögerungen erzeugen; es werden keine Gesichter erfunden.

Spitze und Griffzentrum der neuen Waffen werden mit der vorhandenen Waffenpose
verbunden. Größe/Ausrichtung können deshalb mit Kameraabstand und Stift-Hand-
Abstand variieren. Die bestehende Hand-/Band-/Hautzuordnung und Fingerüberdeckung
bleiben aktiv. Auswahlwechsel setzen Zustände zurück und vermeiden alte Anzugteile.
Jeder angezeigte Frame verwendet eine konsistente Kombination. Bei sehr kurzem
projiziertem Stift-Hand-Abstand kann die Waffe verkürzt wirken; dieses geometrische
Limit wird nicht durch künstliche Treffer oder eine markerlose Steuerung verdeckt.

Erkennung verwendet ausschließlich das Originalbild, bevor Kopf/Grafiken gezeichnet
werden. Auch bei „Ohne Outfit“ bleibt der aktuelle Stift vor einem ersetzten
Hintergrund sichtbar. Fehlende Grafiken/Anker werden einmal geloggt; Kopf fällt
auf das echte Bild zurück, die Waffe auf eine einfache Controllerlinie. Im Bild
erscheint ein Hinweis. Beschädigte/fehlende Dateien nach Behebung durch Neustart
neu laden (auch Fehler sind gecacht).

## Reproduktion und Prüfung

Aus `fruit-ninja-cv`:

```console
python tools/preview_outfits.py
python -m pytest tests/test_outfits.py
python -m pytest
```

Vorschaubilder verwenden synthetische Körper und das bereits freigegebene NASA-
Gesicht aus `tests/data` (Quellen dort). Sie zeigen unterschiedliche Waffenwinkel
am errechneten Handgriff und beide Kopfbedeckungen; es sind keine echten Webcam-
Aufnahmen. Automatisch geprüft: Auswahlpaare/Persistenz, Mauswechsel durch alle
Outfits, Stift-Dwell durch echte Bildverarbeitung, Alpha-Compositing/Gesichtserhalt,
Griff-/Spitzenanker, Bildrand, Kopfverlust/Quellwechsel, niedrige Bildrate, Betrieb
ohne Hintergrund/ohne Stift, Controllererhalt und kontrollierter Asset-Ausfall.
Bestehende Tests für Spielregeln, Anzug, Tracking und Schwert bleiben aktiv.

Warmmessung unter Windows/Python 3.13/OpenCV 4.13.0, ein OpenCV-Thread, synthetisches
960×720-Bild, 100 Messungen nach Warm-up, Bildkopie und Kopf-/Waffenrendering:

| Outfit | Median | P95 |
|---|---:|---:|
| Ritter | 1,364 ms | 1,555 ms |
| Koch | 1,058 ms | 1,252 ms |

Rohwerte in `measurements.json`. Erkennung, Kamera und Display sind nicht enthalten;
die Messung ist keine Aussage zur tatsächlichen Spiel-FPS.

Noch mit echter Webcam prüfen: Kopf schnell bewegen/neigen, unterschiedliche
Abstände, Platz über dem Kopf, Verdeckung, Stift-/Bandfarben, linke/rechte Hand,
Schwünge und häufige Outfitwechsel bei verschiedenen Hintergründen. Keine Kamera
oder GUI wurde vom Agenten gestartet.
