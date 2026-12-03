# Tests und CI

Das Projekt ist **testgetrieben**: Für jede Änderung werden zuerst Testfälle ergänzt
oder angepasst, dann wird implementiert. Die Logik ist so geschnitten, dass sie
**headless** getestet wird, ohne Kamera und Fenster.

## Tests ausführen

Alle Befehle im Ordner `fruit-ninja-cv/`:

```bash
python -m pytest                       # alle Tests (rund 780, wenige Sekunden)
python -m pytest tests/test_game.py    # eine Datei
python -m pytest tests/test_game.py -k combo   # ein einzelner Test
python -m pytest -m perf               # Zeitbudget-Tests, nur auf Abruf
```

Hat `python` kein OpenCV (`ModuleNotFoundError: cv2`), die lokale Umgebung nehmen:
`.venv\Scripts\python -m pytest` (macOS/Linux: `.venv/bin/python`). Fehlt sie:
`python -m venv .venv`, dann `pip install -r requirements-dev.txt`.

Eine Aufgabe ist **erst fertig, wenn alle Tests grün sind.**

## Welche Datei testet was

| Bereich | Testdateien |
|---|---|
| Schleife und Bildschirme | `test_main_loop.py`, `test_menu.py`, `test_screen.py`, `test_perf_loop.py` |
| Spiellogik | `test_game.py`, `test_fruit.py`, `test_blade.py`, `test_challenge.py`, `test_motion.py`, `test_powerups.py`, `test_difficulty.py`, `test_highscore.py` |
| Eingabe | `test_marker_tracker.py`, `test_colors.py`, `test_dwell.py`, `test_keyboard.py`, `test_cameras.py`, `test_cut_log.py` |
| Spieler erkennen | `test_face_id.py`, `test_model_download.py` |
| Hintergrund und Pose | `test_background.py`, `test_yolo_seg.py`, `test_pose_tracking.py`, `test_pose_models.py`, `test_smoothing.py`, `test_frame_pace.py` |
| Anzug | `test_suit.py`, `test_suit_rig.py`, `test_suit_perf.py`, `test_suit_timings.py` |
| Lichtschwert | `test_lightsaber.py`, `test_saber_art.py`, `test_saber_stability.py` |
| Nebenläufigkeit | `test_inference_worker.py`, `test_async_perception.py` |
| Darstellung und Hilfen | `test_fruit_sprites.py`, `test_heart.py`, `test_geometry.py`, `test_image_io.py`, `test_paths.py`, `test_sound.py`, `test_perf.py` |
| Zusatzskript | `test_doomscroll.py` |

## Tests schreiben

- **Durch die echte Schleife:** `tests/loop_harness.py` mit
  `run_loop(monkeypatch, tmp_path, FakeCamera([...]), frames, BG_MODE=..., ...)`,
  `green_frame()` und `with_pen(frame, x)`. Beispiele in `test_main_loop.py`.
- **Zeit und Zufall hineinreichen:** `time_fn`/`clock` (bei `DwellTracker`,
  `FaceScanner`, `BodySegmenter`, `FrameStats`), `rng` (bei `Game` und `Fruit`),
  `dt` (bei `Game.update`). Niemals echte Uhren im Test.
- **Netze durch Attrappen ersetzen:** `FakeNet` in `test_yolo_seg.py`, `sample_pose()`
  in `test_pose_tracking.py`. Nur `test_face_id.py` lädt echte Modelle (einmal je Datei).
- **Größen:** `config.WIDTH`, `HEIGHT`, `SCALE` gelten in Tests als 960×540 und 1.0;
  ändern nur mit `monkeypatch.setattr(config, ...)`.
- **Keine doppelten Tests** und **kein Test, der nur eine Konstante festschreibt.**
- **Zeitbudget-Tests** bekommen die Markierung `@pytest.mark.perf` und laufen nur auf
  Abruf, weil sie vom Rechner abhängen.

## Kontinuierliche Integration (CI)

`.github/workflows/tests.yml` führt `python -m pytest` bei **jedem Pull Request** und bei
jedem Push auf `main` aus (Windows, Python 3.14). Die Gesichtsmodelle werden
zwischengespeichert, das Ergebnis als `test-results.xml` hochgeladen. Ein Pull Request wird
nur mit grüner CI gemergt.
