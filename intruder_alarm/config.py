"""Runtime configuration.

Every value can be overridden with an environment variable so you never have to
edit code to point the program at a different camera. The defaults assume the
ESP32-CAM prints its IP address to the serial monitor on boot — copy that IP in
here (or export the env vars) before running.
"""

import os

# Where the ESP32-CAM serves the high-res JPEG frames it captures.
CAM_URL = os.environ.get("INTRUDER_CAM_URL", "http://192.168.1.50/cam-hi.jpg")

# Endpoint that sounds the buzzer. Must match the route in the firmware.
ALARM_URL = os.environ.get("INTRUDER_ALARM_URL", "http://192.168.1.50/intruder")

# Folder of known faces. Each image file name (without extension) is the
# person's label, e.g. known_faces/olayemi.jpg -> "Olayemi".
KNOWN_FACES_DIR = os.environ.get("INTRUDER_FACES_DIR", "known_faces")

# Lower = stricter match. 0.6 is the dlib default; 0.5 is tighter.
TOLERANCE = float(os.environ.get("INTRUDER_TOLERANCE", "0.6"))

# Minimum seconds between two alarm calls, so one intruder does not spam the
# ESP32 with a request on every single frame.
ALARM_COOLDOWN_S = float(os.environ.get("INTRUDER_ALARM_COOLDOWN", "10"))

# Downscale factor applied before detection. Smaller = faster, less accurate.
FRAME_SCALE = float(os.environ.get("INTRUDER_FRAME_SCALE", "0.25"))

# HTTP timeout (seconds) for camera reads and alarm calls.
HTTP_TIMEOUT_S = float(os.environ.get("INTRUDER_HTTP_TIMEOUT", "5"))

# Show a live OpenCV window with bounding boxes. Set to 0 for headless servers.
SHOW_WINDOW = os.environ.get("INTRUDER_SHOW_WINDOW", "1") == "1"

# Save a JPEG of every intruder to SNAPSHOT_DIR.
SAVE_SNAPSHOTS = os.environ.get("INTRUDER_SAVE_SNAPSHOTS", "0") == "1"
SNAPSHOT_DIR = os.environ.get("INTRUDER_SNAPSHOT_DIR", "snapshots")
