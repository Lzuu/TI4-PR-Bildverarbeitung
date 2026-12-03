# Gesichtserkennung

Dateien: `face_id.py`, `enroll.py`, `model_download.py`, `keyboard.py`. Tests:
`test_face_id.py` (lädt als einziger echte Modelle), `test_model_download.py`,
`test_keyboard.py`.

Das Spiel kennt Spieler am **Gesicht**. Zwei ONNX-Modelle über OpenCV:

| Modell | Aufgabe | OpenCV-Klasse |
|---|---|---|
| YuNet | Gesichter finden (Box und 5 Landmarken, Konfidenz) | `cv2.FaceDetectorYN` |
| SFace | Gesicht ausrichten und in einen Merkmalsvektor umrechnen | `cv2.FaceRecognizerSF` |

## Ablauf

1. **Erkennen:** `FaceIdentifier.detect` liefert alle Gesichter, das **größte zuerst**
   (Mindestkonfidenz `FACE_DETECT_SCORE = 0,8`).
2. **Ausrichten:** `aligned_crop` schneidet das Gesicht auf 112×112 px aus und richtet es an den
   Landmarken aus.
3. **Merkmal:** `feature` berechnet einen Vektor und **normiert** ihn auf Länge 1.
4. **Vergleich:** `best_match` vergleicht gegen die Galerie (`name → Liste von Vektoren`) mit der
   **Kosinus-Ähnlichkeit**. Ab `FACE_MATCH_THRESHOLD = 0,363` (Empfehlung des SFace-Autors) gilt es
   als dieselbe Person.

`scan(frame)` verkleinert das Bild auf `FACE_INPUT_WIDTH = 640` px Breite, nimmt das größte
Gesicht und liefert `(Name, Ähnlichkeit, Box in Bildkoordinaten, ausgerichteter Ausschnitt)`.

`largest_face_box(frame, width=320)` macht **nur die Erkennung** (kein Vergleich) auf einer auf 320 px
verkleinerten Kopie. Sie platziert den Helm des Anzugs und schließt das Gesicht bei der Handsuche aus.
Sie läuft nicht in jedem Bild: Solange die Pose beide Augen liefert und der Renderer einen Kopf hält,
nur jedes `FACE_DETECT_EVERY = 3`-te Bild (#59), sonst jedes.

## Der Scan-Bildschirm (`FaceScanner`)

Das Gesicht muss im Kreis sein und nah genug an der Kamera (`face_in_circle`). `update(in_circle, name,
crop)` entscheidet je Bild:

- **Bekannter Spieler:** wird nach `FACE_VOTES_NEEDED = 5` übereinstimmenden Bildern akzeptiert
  (`("known", name)`).
- **Unbekanntes Gesicht:** alle `FACE_SCAN_INTERVAL = 0,3 s` wird ein ausgerichteter Ausschnitt
  aufgenommen. Nach `FACE_SCAN_CROPS = 8` Ausschnitten ist es ein **neuer Spieler**
  (`("new", crops)`), und es folgt die Namenseingabe.
- **Lücken:** Verlässt das Gesicht den Kreis länger als `FACE_SCAN_GAP = 0,5 s`, werden Stimmen und
  Ausschnitte verworfen. Eine **Sitzung gehört zu einer durchgehenden Person**, eine andere
  Person kann den Scan nicht übernehmen (CR-03). Kürzere Lücken (verpasste Erkennung) werden
  toleriert.

## Einlernen und Speichern

`enroll(faces_dir, name, crops)` fügt den Spieler der Galerie hinzu und speichert die Ausschnitte als
`faces/<Name>/<Zeitstempel>_<i>.png` (112×112). Der Spieler ist in der laufenden Sitzung auch dann
nutzbar, wenn das Speichern scheitert (Ordner nicht schreibbar, ungültiger Name): das wird geloggt,
und `saved < added` zeigt es an (#65). Beim Start lädt `load_gallery` alle Ordner `faces/<Name>/`.
Namen werden geprüft (`name_problem`, maximal `NAME_MAX_LENGTH = 16`), Bildpfade mit Umlauten gehen
über `utils.imread`/`imwrite`.

`create_identifier` gibt `None` zurück, wenn die Modelle fehlen (Download scheitert, Hash falsch). Dann
ist die Erkennung abgeschaltet („alle spielen als Gast“), und das Spiel startet direkt im Menü.

> **Datenschutz:** `faces/` enthält biometrische Daten, steht nicht in Git und darf nicht weitergegeben
> werden.
