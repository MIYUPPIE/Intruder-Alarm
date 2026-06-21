"""Run the intruder alarm.

    python -m intruder_alarm
    python -m intruder_alarm --url http://192.168.1.50/cam-hi.jpg --no-window

Pulls frames from the ESP32-CAM, recognises faces against the known_faces
folder, and calls the ESP32 alarm endpoint when an unknown face appears.
Press 'q' in the preview window (or Ctrl-C) to quit.
"""

import argparse
import os
import time
import urllib.request
from datetime import datetime

import numpy as np

from . import config
from .core import alarm_due, load_known_faces, recognize_frame, trigger_alarm


def parse_args():
    p = argparse.ArgumentParser(prog="intruder_alarm", description=__doc__)
    p.add_argument("--url", default=config.CAM_URL, help="camera JPEG URL")
    p.add_argument("--alarm-url", default=config.ALARM_URL, help="alarm endpoint")
    p.add_argument("--faces", default=config.KNOWN_FACES_DIR, help="known-faces folder")
    p.add_argument("--tolerance", type=float, default=config.TOLERANCE)
    p.add_argument("--cooldown", type=float, default=config.ALARM_COOLDOWN_S)
    p.add_argument("--no-window", action="store_true", help="run headless")
    p.add_argument("--save-snapshots", action="store_true", help="save intruder JPEGs")
    return p.parse_args()


def fetch_frame(url, timeout):
    """Pull one JPEG from the camera and decode it to a BGR image."""
    import cv2

    resp = urllib.request.urlopen(url, timeout=timeout)
    buf = np.asarray(bytearray(resp.read()), dtype=np.uint8)
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def draw_overlay(frame, results):
    import cv2

    for r in results:
        top, right, bottom, left = r["location"]
        color = (0, 255, 0) if r["is_known"] else (0, 0, 255)
        cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
        cv2.rectangle(frame, (left, bottom - 35), (right, bottom), color, cv2.FILLED)
        cv2.putText(frame, r["name"], (left + 6, bottom - 6),
                    cv2.FONT_HERSHEY_COMPLEX, 0.8, (255, 255, 255), 2)
    return frame


def save_snapshot(frame, directory):
    import cv2

    os.makedirs(directory, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(directory, f"intruder-{stamp}.jpg")
    cv2.imwrite(path, frame)
    print(f"Saved snapshot: {path}")


def main():
    import cv2

    args = parse_args()
    show_window = config.SHOW_WINDOW and not args.no_window
    save_snapshots = config.SAVE_SNAPSHOTS or args.save_snapshots

    print(f"Loading known faces from '{args.faces}' ...")
    known_encodings, known_names, skipped = load_known_faces(args.faces)
    print(f"Loaded {len(known_names)} face(s): {', '.join(known_names) or '(none)'}")
    if skipped:
        print(f"Skipped (no face found): {', '.join(skipped)}")
    if not known_encodings:
        print("WARNING: no known faces loaded — everyone will be treated as an intruder.")

    last_alarm_ts = None
    print(f"Watching {args.url}  (Ctrl-C to stop)")

    try:
        while True:
            try:
                frame = fetch_frame(args.url, config.HTTP_TIMEOUT_S)
                if frame is None:
                    continue
            except Exception as exc:
                print(f"Camera read failed ({exc}); retrying in 1s")
                time.sleep(1)
                continue

            results = recognize_frame(
                frame, known_encodings, known_names, args.tolerance, config.FRAME_SCALE
            )

            intruder = any(not r["is_known"] for r in results)
            if intruder and alarm_due(last_alarm_ts, time.monotonic(), args.cooldown):
                print(f"[{datetime.now():%H:%M:%S}] Intruder! Triggering alarm.")
                trigger_alarm(args.alarm_url, config.HTTP_TIMEOUT_S)
                last_alarm_ts = time.monotonic()
                if save_snapshots:
                    save_snapshot(frame, config.SNAPSHOT_DIR)

            if show_window:
                cv2.imshow("Intruder Alarm", draw_overlay(frame, results))
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        if show_window:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
