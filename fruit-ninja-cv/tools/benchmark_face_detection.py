"""Offline YuNet timing with/without actual concurrent BlazePose, no webcam/GUI.

Run from fruit-ninja-cv after model preparation. Does not download models.
"""
import json
from pathlib import Path
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cv2
import numpy as np
import face_id
import pose_tracking


def measure(threads, busy, frame, identifier):
    cv2.setNumThreads(threads)  # process-wide; set before the background owner starts
    stop = threading.Event()
    errors = []
    rounds = [0]
    tracker = pose_tracking.create_tracker(download=False) if busy else None
    if busy and tracker.infer is None:
        raise RuntimeError('Cached pose models required for contention comparison')
    mask = np.full(frame.shape[:2], 255, np.uint8)

    def pose_work():
        try:
            while not stop.is_set():
                tracker.infer(frame, mask)
                rounds[0] += 1
        except Exception as exc:
            errors.append(str(exc))

    worker = threading.Thread(target=pose_work) if busy else None
    if worker:
        worker.start()
    costs = []
    try:
        for i in range(72):
            t = time.perf_counter()
            identifier.largest_face_box(frame, 320)
            cost = (time.perf_counter() - t) * 1000
            if i >= 12:
                costs.append(cost)
    finally:
        stop.set()
        if worker:
            worker.join()
    if errors:
        raise RuntimeError(errors[0])
    return dict(threads=threads, concurrent_pose=busy, pose_calls=rounds[0],
                face_ms_mean=float(np.mean(costs)), face_ms_median=float(np.median(costs)),
                face_ms_p95=float(np.percentile(costs, 95)),
                every_third_frame_ms=float(np.mean(costs)/3))


def main():
    paths = face_id.ensure_models(download=False)
    identifier = face_id.FaceIdentifier(paths['detector'], paths['recognizer'])
    image = cv2.imread('tests/data/armstrong_portrait.jpg')
    frame = cv2.resize(image, (810, 540))
    original = cv2.getNumThreads()
    try:
        results = [measure(n, busy, frame, identifier) for n in (1, 2, 4) for busy in (False, True)]
    finally:
        cv2.setNumThreads(original)
    out = Path('docs/face-detection-115')
    out.mkdir(parents=True, exist_ok=True)
    report = dict(opencv=cv2.__version__, trials=60, canvas=[810,540], results=results,
                  limitations='Offline NASA portrait, saturated pose worker; not a live laptop acceptance test.')
    (out/'benchmark.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
