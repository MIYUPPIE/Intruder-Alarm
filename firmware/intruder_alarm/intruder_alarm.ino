/*
 * Intruder Alarm — ESP32-CAM firmware
 * -----------------------------------
 * Streams JPEG frames over WiFi and sounds a buzzer alarm on demand.
 *
 * A companion Python program (see ../../intruder_alarm) pulls frames from the
 * camera, runs face recognition, and calls GET /intruder whenever it sees a
 * face that is not in the known list. This sketch answers that call by sounding
 * the buzzer (and optionally swinging a servo toward the intruder).
 *
 * HTTP endpoints
 *   GET /              status page listing the endpoints
 *   GET /cam-lo.jpg    320x240 JPEG
 *   GET /cam-mid.jpg   350x530 JPEG
 *   GET /cam-hi.jpg    800x600 JPEG  (used by the Python program)
 *   GET /intruder      sound the alarm, returns 200 text/plain
 *
 * Hardware: AI-Thinker ESP32-CAM
 * Libraries: "esp32cam" by yoursunny, "ESP32Servo" (only if USE_SERVO is set)
 *
 * Setup: copy secrets.example.h to secrets.h and fill in your WiFi credentials.
 */

#include <WebServer.h>
#include <WiFi.h>
#include <esp32cam.h>
#include "secrets.h"

// ---------------------------------------------------------------------------
// Hardware configuration
// ---------------------------------------------------------------------------
// NOTE: GPIO 12 and 13 are flash/strapping-related pins on the ESP32-CAM.
// They work fine as outputs after boot, but make sure nothing holds GPIO 12
// HIGH while the board is powering up or the flash voltage detection can fail.
#define BUZZER_PIN 12

// Optional features — comment a line out to compile without that hardware.
#define USE_PIR
#define USE_SERVO

#ifdef USE_PIR
  #define PIR_PIN 2
#endif

#ifdef USE_SERVO
  #include <ESP32Servo.h>
  #define SERVO_PIN 13
  #define SERVO_REST_ANGLE 90    // resting / "all clear" position
  #define SERVO_ALERT_ANGLE 0    // swing here when an intruder is seen
  Servo alertServo;
#endif

const unsigned long ALARM_DURATION_MS = 1000;  // how long the buzzer sounds

// ---------------------------------------------------------------------------
// Globals
// ---------------------------------------------------------------------------
WebServer server(80);

static auto loRes  = esp32cam::Resolution::find(320, 240);
static auto midRes = esp32cam::Resolution::find(350, 530);
static auto hiRes  = esp32cam::Resolution::find(800, 600);

#ifdef USE_PIR
int lastPirState = LOW;
#endif

// ---------------------------------------------------------------------------
// Camera streaming
// ---------------------------------------------------------------------------
void serveJpg() {
  auto frame = esp32cam::capture();
  if (frame == nullptr) {
    Serial.println("CAPTURE FAIL");
    server.send(503, "", "");
    return;
  }
  Serial.printf("CAPTURE OK %dx%d %db\n", frame->getWidth(), frame->getHeight(),
                static_cast<int>(frame->size()));

  server.setContentLength(frame->size());
  server.send(200, "image/jpeg");
  WiFiClient client = server.client();
  frame->writeTo(client);
}

void serveAt(esp32cam::Resolution res, const char* failMsg) {
  if (!esp32cam::Camera.changeResolution(res)) {
    Serial.println(failMsg);
  }
  serveJpg();
}

void handleJpgLo()  { serveAt(loRes,  "SET-LO-RES FAIL"); }
void handleJpgMid() { serveAt(midRes, "SET-MID-RES FAIL"); }
void handleJpgHi()  { serveAt(hiRes,  "SET-HI-RES FAIL"); }

// ---------------------------------------------------------------------------
// Alarm
// ---------------------------------------------------------------------------
void triggerAlarm() {
  Serial.println("INTRUDER detected — sounding alarm");

#ifdef USE_SERVO
  alertServo.write(SERVO_ALERT_ANGLE);
#endif

  tone(BUZZER_PIN, 1000, ALARM_DURATION_MS);
  delay(ALARM_DURATION_MS);
  noTone(BUZZER_PIN);

#ifdef USE_SERVO
  alertServo.write(SERVO_REST_ANGLE);
#endif

  Serial.println("Alarm finished");
}

void handleIntruder() {
  triggerAlarm();
  server.send(200, "text/plain", "Intruder alarm triggered");
}

// ---------------------------------------------------------------------------
// Status page
// ---------------------------------------------------------------------------
void handleRoot() {
  String page =
    "<!doctype html><html><head><meta charset=\"utf-8\">"
    "<title>Intruder Alarm</title></head><body>"
    "<h1>ESP32-CAM Intruder Alarm</h1><ul>"
    "<li><a href=\"/cam-lo.jpg\">/cam-lo.jpg</a> (320x240)</li>"
    "<li><a href=\"/cam-mid.jpg\">/cam-mid.jpg</a> (350x530)</li>"
    "<li><a href=\"/cam-hi.jpg\">/cam-hi.jpg</a> (800x600)</li>"
    "<li><a href=\"/intruder\">/intruder</a> (sound alarm)</li>"
    "</ul></body></html>";
  server.send(200, "text/html", page);
}

// ---------------------------------------------------------------------------
// Setup / loop
// ---------------------------------------------------------------------------
void setup() {
  Serial.begin(115200);
  Serial.println();

  pinMode(BUZZER_PIN, OUTPUT);
#ifdef USE_PIR
  pinMode(PIR_PIN, INPUT);
#endif
#ifdef USE_SERVO
  alertServo.setPeriodHertz(50);
  alertServo.attach(SERVO_PIN, 500, 2400);
  alertServo.write(SERVO_REST_ANGLE);
#endif

  {
    using namespace esp32cam;
    Config cfg;
    cfg.setPins(pins::AiThinker);
    cfg.setResolution(hiRes);
    cfg.setBufferCount(2);
    cfg.setJpeg(80);

    bool ok = Camera.begin(cfg);
    Serial.println(ok ? "CAMERA OK" : "CAMERA FAIL");
  }

  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();

  Serial.print("Camera ready at http://");
  Serial.println(WiFi.localIP());
  Serial.println("  /cam-lo.jpg");
  Serial.println("  /cam-mid.jpg");
  Serial.println("  /cam-hi.jpg");
  Serial.println("  /intruder");

  server.on("/", handleRoot);
  server.on("/cam-lo.jpg", handleJpgLo);
  server.on("/cam-mid.jpg", handleJpgMid);
  server.on("/cam-hi.jpg", handleJpgHi);
  server.on("/intruder", handleIntruder);
  server.begin();

  Serial.println("HTTP server started");
}

void loop() {
  server.handleClient();

#ifdef USE_PIR
  int pirState = digitalRead(PIR_PIN);
  if (pirState == HIGH && lastPirState == LOW) {
    Serial.println("Motion detected (PIR)");
  }
  lastPirState = pirState;
#endif
}
