"""Core logic for the intruder alarm.

The pure, deterministic decisions (which known face a distance vector matches,
whether a name should be labelled, whether the alarm cooldown has elapsed) live
here as plain functions with no camera, network or ML dependency, so they can be
unit-tested instantly. The heavy I/O (HTTP, OpenCV, dlib) imports lazily inside
the functions that need it.
"""

import os


# ---------------------------------------------------------------------------
# Pure decision logic (no hardware, no ML, fully unit-testable)
# ---------------------------------------------------------------------------
def name_from_filename(filename):
    """'olayemi okanlawon.jpg' -> 'Olayemi Okanlawon'."""
    stem = os.path.splitext(os.path.basename(filename))[0]
    return stem.replace("_", " ").strip().title()


def match_face(face_distances, known_names, tolerance=0.6):
    """Pick the closest known face for one detected face.

    Args:
        face_distances: distance from the detected face to each known encoding.
        known_names: label for each known encoding (same order/length).
        tolerance: max distance still considered a match. Lower = stricter.

    Returns:
        (name, distance). name is the matched label, or None if the closest
        known face is still farther away than ``tolerance`` (an intruder).
        distance is None only when there are no known faces at all.
    """
    if len(face_distances) == 0:
        return None, None
    best_index = min(range(len(face_distances)), key=lambda i: face_distances[i])
    best_distance = float(face_distances[best_index])
    name = known_names[best_index] if best_distance <= tolerance else None
    return name, best_distance


def alarm_due(last_alarm_ts, now, cooldown_seconds):
    """True if enough time has passed since the last alarm to fire again."""
    return last_alarm_ts is None or (now - last_alarm_ts) >= cooldown_seconds


# ---------------------------------------------------------------------------
# I/O (camera, recognition, alarm) — heavy imports are local on purpose
# ---------------------------------------------------------------------------
def load_known_faces(path):
    """Encode every image in ``path`` into a face encoding.

    Files that contain no detectable face are skipped (the original script
    crashed on them). Returns (encodings, names, skipped_filenames).
    """
    import cv2
    import face_recognition

    encodings, names, skipped = [], [], []
    if not os.path.isdir(path):
        raise FileNotFoundError(f"Known-faces folder not found: {path}")

    for filename in sorted(os.listdir(path)):
        full = os.path.join(path, filename)
        image = cv2.imread(full)
        if image is None:
            continue  # not an image file
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        found = face_recognition.face_encodings(rgb)
        if not found:
            skipped.append(filename)
            continue
        encodings.append(found[0])
        names.append(name_from_filename(filename))

    return encodings, names, skipped


def recognize_frame(frame, known_encodings, known_names, tolerance, scale):
    """Detect and classify every face in one BGR frame.

    Returns a list of dicts: {name, is_known, location} where location is the
    (top, right, bottom, left) box in full-resolution pixels.
    """
    import cv2
    import face_recognition

    small = cv2.resize(frame, (0, 0), fx=scale, fy=scale)
    rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

    locations = face_recognition.face_locations(rgb)
    encodings = face_recognition.face_encodings(rgb, locations)

    results = []
    inv = int(round(1 / scale))
    for encoding, (top, right, bottom, left) in zip(encodings, locations):
        distances = face_recognition.face_distance(known_encodings, encoding)
        name, _ = match_face(distances, known_names, tolerance)
        results.append(
            {
                "name": name or "Unknown",
                "is_known": name is not None,
                "location": (top * inv, right * inv, bottom * inv, left * inv),
            }
        )
    return results


def trigger_alarm(alarm_url, timeout):
    """Call the ESP32 alarm endpoint. Returns True on HTTP 200."""
    import requests

    try:
        response = requests.get(alarm_url, timeout=timeout)
        return response.status_code == 200
    except requests.RequestException as exc:  # pragma: no cover - network path
        print(f"Alarm request failed: {exc}")
        return False
