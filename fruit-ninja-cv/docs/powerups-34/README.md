# Power-ups (#34, #141)

Vorschau im Verzeichnis `fruit-ninja-cv`:

```console
python tools/preview_powerups.py
python -m pytest tests/test_powerups.py
```

![Symbole und Effektanzeige](powerups.png)

Die Vorschau verwendet ausschließlich synthetische Daten und zeigt die drei Symbole
mit ihrer Effektanzeige.

Ein Power-up wirkt, sobald seine Frucht zerschnitten wird (#141). Die frühere
Aktivierung per Kreisgeste und ihre Auswertung sind entfallen. Solange eine Wirkung
läuft, erscheint keine weitere Spezialfrucht. Ein Schild ersetzt das sofortige
Bomben-Game-over genau einmal. Doppelpunkte betreffen Schnittpunkte (einschließlich
Richtungsfrüchten), nicht den späteren Kombobonus. Zeitlupe verlangsamt auch Würfe
und Kombofenster; der Challenge-Countdown bleibt in Echtzeit.

Noch mit echter Webcam prüfen: ob die Wirkdauern ohne die Wahl des Zeitpunkts passen.
