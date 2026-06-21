# ESP32-CAM Intruder Alarm

A face-recognition intruder alarm. An **ESP32-CAM** streams its video over WiFi.
A small **Python** program on your computer pulls those frames, recognises faces
against a folder of trusted people, and when it sees a face it does *not* know it
calls back to the ESP32-CAM, which sounds a **buzzer** (and can swing a servo
toward the intruder).

![Face recognition in action](docs/demo-recognition.png)

## How it works

The recognition runs on your computer, not on the ESP32 — the ESP32 is just the
eyes and the siren. That keeps the firmware tiny and lets you use the much more
accurate `dlib`/`face_recognition` models.

```
                 HTTP GET /cam-hi.jpg
   ┌───────────┐ ───────────────────▶ ┌──────────────────────┐
   │ ESP32-CAM │   JPEG frames        │  Python client       │
   │           │ ◀─────────────────── │  (this repo)         │
   │  buzzer   │                      │  - load known faces  │
   │  servo    │   HTTP GET /intruder │  - detect + match    │
   │  (PIR)    │ ◀─────────────────── │  - on unknown face:  │
   └───────────┘   "sound the alarm"  │      call /intruder  │
                                      └──────────────────────┘
```

1. The ESP32-CAM connects to your WiFi and serves JPEG frames at `/cam-hi.jpg`.
2. The Python client loads every photo in [`known_faces/`](known_faces/) and
   encodes each face once at startup.
3. For every frame it detects faces, compares them to the known set, and draws a
   green box for a match or a red box for a stranger.
4. When a stranger appears it calls `GET /intruder` on the ESP32-CAM, which
   sounds the buzzer. A cooldown stops one intruder from spamming the buzzer.

## Features

- Live WiFi camera stream at three resolutions.
- Face recognition with labelled, colour-coded bounding boxes.
- Buzzer alarm triggered only by **unknown** faces.
- Alarm cooldown so the buzzer is not re-triggered every frame.
- Optional servo "alert swing" and optional PIR motion logging (compile-time
  flags in the firmware).
- Optional intruder snapshots saved to disk.
- Everything configurable by environment variable or command-line flag — no code
  edits needed to point it at a different camera.

## Repository layout

```
intruder-alarm/
├── firmware/intruder_alarm/      ESP32-CAM Arduino sketch
│   ├── intruder_alarm.ino
│   └── secrets.example.h         copy to secrets.h, add WiFi credentials
├── intruder_alarm/               Python package (the recognition client)
│   ├── __main__.py               entry point:  python -m intruder_alarm
│   ├── core.py                   pure logic + camera/recognition I/O
│   └── config.py                 defaults + env-var overrides
├── known_faces/                  one photo per trusted person
├── tests/                        fast, hardware-free gate tests
├── docs/                         screenshots
├── requirements.txt              runtime deps
└── requirements-dev.txt          test deps
```

## Hardware

| Part | Notes |
| --- | --- |
| AI-Thinker ESP32-CAM | the camera + WiFi + web server |
| FTDI / USB-TTL adapter | to flash the ESP32-CAM (it has no USB) |
| Active or passive buzzer | the alarm, on GPIO 12 |
| Servo (optional) | "alert swing", on GPIO 13 |
| PIR motion sensor (optional) | motion logging, on GPIO 2 |
| 5V power supply | the ESP32-CAM is hungry; use a solid 5V source |

### Wiring

| Signal | ESP32-CAM pin |
| --- | --- |
| Buzzer (+) | GPIO 12 |
| Servo signal (optional) | GPIO 13 |
| PIR out (optional) | GPIO 2 |
| Buzzer / servo / PIR ground | GND |
| Servo / PIR power | 5V |

> **Note:** GPIO 12 and 13 are flash/strapping pins on the ESP32-CAM. They work
> as outputs after boot, but make sure nothing holds GPIO 12 HIGH while the board
> powers up, or flash-voltage detection can fail.

## 1. Flash the firmware

1. Install the **Arduino IDE** and add ESP32 board support
   (Boards Manager → "esp32" by Espressif).
2. Install libraries via Library Manager:
   - **esp32cam** by yoursunny
   - **ESP32Servo** (only if you keep the servo enabled)
3. Open [`firmware/intruder_alarm/intruder_alarm.ino`](firmware/intruder_alarm/intruder_alarm.ino).
4. Copy `secrets.example.h` to `secrets.h` in the same folder and fill in your
   WiFi SSID and password. (`secrets.h` is git-ignored.)
5. To build without the servo or PIR, comment out `#define USE_SERVO` /
   `#define USE_PIR` near the top of the sketch.
6. Select board **AI Thinker ESP32-CAM**, flash, then open the Serial Monitor at
   **115200 baud**. It prints the camera's IP address, e.g. `http://192.168.1.50`.

![Serial monitor](docs/demo-serial-monitor.png)

## 2. Run the Python client

```bash
# from the repo root
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

`face_recognition` builds `dlib`, which needs CMake and a C++ compiler. On
Debian/Ubuntu: `sudo apt install build-essential cmake`. On macOS:
`brew install cmake`. If the build is slow or fails, see Troubleshooting.

Add trusted people to [`known_faces/`](known_faces/) — one clear, front-facing
photo each. The file name becomes the on-screen label (`olayemi.jpg` → "Olayemi",
`john_doe.png` → "John Doe").

Point the client at the IP from the serial monitor and run it:

```bash
export INTRUDER_CAM_URL="http://192.168.1.50/cam-hi.jpg"
export INTRUDER_ALARM_URL="http://192.168.1.50/intruder"
python -m intruder_alarm
```

or pass them as flags:

```bash
python -m intruder_alarm \
  --url http://192.168.1.50/cam-hi.jpg \
  --alarm-url http://192.168.1.50/intruder
```

Press **q** in the preview window (or Ctrl-C) to quit.

## Configuration

Every value has a sensible default and can be set by environment variable; the
most common ones also have a command-line flag.

| Env var | Flag | Default | Meaning |
| --- | --- | --- | --- |
| `INTRUDER_CAM_URL` | `--url` | `http://192.168.1.50/cam-hi.jpg` | camera frame URL |
| `INTRUDER_ALARM_URL` | `--alarm-url` | `http://192.168.1.50/intruder` | alarm endpoint |
| `INTRUDER_FACES_DIR` | `--faces` | `known_faces` | known-faces folder |
| `INTRUDER_TOLERANCE` | `--tolerance` | `0.6` | match strictness (lower = stricter) |
| `INTRUDER_ALARM_COOLDOWN` | `--cooldown` | `10` | min seconds between alarms |
| `INTRUDER_FRAME_SCALE` | — | `0.25` | detection downscale (smaller = faster) |
| `INTRUDER_HTTP_TIMEOUT` | — | `5` | HTTP timeout in seconds |
| `INTRUDER_SHOW_WINDOW` | `--no-window` | `1` | live preview window |
| `INTRUDER_SAVE_SNAPSHOTS` | `--save-snapshots` | `0` | save intruder JPEGs to `snapshots/` |

## Tests

The decision logic (face matching, label parsing, alarm cooldown) is pulled out
into pure functions with no camera, network or ML dependency, so the gate tests
run in well under a second:

```bash
make test            # or:  python -m pytest
```

> If pytest collection fails because of unrelated globally installed plugins
> (e.g. a ROS install), run inside the venv above, or use `make test`, which sets
> `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`.

## Troubleshooting

- **`dlib` won't install** — install CMake and a C++ compiler first
  (`build-essential cmake`). On low-RAM machines the build can be killed by the
  OOM killer; add swap or `pip install dlib` separately first.
- **No window appears / `cv2.imshow` errors on a server** — run headless with
  `--no-window` (or `INTRUDER_SHOW_WINDOW=0`).
- **Camera read fails / timeouts** — confirm the IP from the serial monitor and
  open `http://<ip>/cam-hi.jpg` in a browser. The ESP32-CAM needs a strong 5V
  supply; brownouts show up as repeated `CAPTURE FAIL`.
- **Everyone is flagged as an intruder** — make sure `known_faces/` has photos
  and that the startup log shows them loaded; raise `--tolerance` slightly if a
  known person is missed.
- **A "no face found" skip at startup** — that photo had no detectable face; use
  a clearer, front-facing image.

## Acknowledgements

The on-device camera streaming uses the
[esp32cam](https://github.com/yoursunny/esp32cam) library by yoursunny. The
project was inspired by Robot Zero One's
[Access Control with Face Recognition](https://robotzero.one/access-control-with-face-recognition/),
which runs recognition on the ESP32 itself; this project moves recognition to the
computer for higher accuracy.

## License

[MIT](LICENSE)
