// Color-order test for an external NeoPixel (e.g. the 3W LED, #4544): lights ONE data byte at a
// time, so what you see tells you the pixel's byte order (NEO_RGB, NEO_GRB, ...).
//
//   step 1: byte 1 only     step 2: byte 2 only     step 3: byte 3 only     step 4: all off
//   each 2 s, repeating. Count the steps by the on-board status NeoPixel: 1, 2 or 3 white blips
//   at the start of each step, and the serial log names the step.
//
// Example: byte 1 = red, byte 2 = green, byte 3 = blue  -> NEO_RGB.
//          byte 1 = green, byte 2 = red, byte 3 = blue  -> NEO_GRB.
//
// Low level (LEVEL, one channel at a time): safe on USB power for the 3W LED (~25 mA).
// SHIM_PIXELS (tools/flash.sh SHIM=1): pixels before the test LED, sent dark (NeoRGB shifter).

#include <Adafruit_NeoPixel.h>

#ifndef SHIM_PIXELS
#define SHIM_PIXELS 0
#endif
constexpr uint8_t  LEVEL = 32;
constexpr uint32_t STEP_MS = 2000;

#if defined(ARDUINO_ADAFRUIT_QTPY_RP2040) || defined(ADAFRUIT_QTPY_M0)
  constexpr int DATA_PIN = 20;             // TX pad
  #define HAS_STATUS 1
#elif defined(ARDUINO_SEEED_XIAO_RP2040)
  constexpr int DATA_PIN = D6;
  #define HAS_STATUS 1
#else
  constexpr int DATA_PIN = PIN_NEOPIXEL;
#endif

// NEO_RGB: setPixelColor(i, a, b, c) sends bytes a, b, c in that order on the wire.
Adafruit_NeoPixel strip(SHIM_PIXELS + 1, DATA_PIN, NEO_RGB + NEO_KHZ800);
#ifdef HAS_STATUS
Adafruit_NeoPixel status(1, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);
#endif

void setup() {
  Serial.begin(115200);
#ifdef HAS_STATUS
  pinMode(NEOPIXEL_POWER, OUTPUT); digitalWrite(NEOPIXEL_POWER, HIGH);
  status.begin(); status.setBrightness(20);
#endif
  strip.begin(); strip.clear(); strip.show();
}

void loop() {
  static int lastStep = -1;
  uint32_t t = millis();
  int step = (t / STEP_MS) % 4;            // 0..2 = byte 1..3, 3 = off
  uint32_t inStep = t % STEP_MS;

  if (step != lastStep) {
    lastStep = step;
    uint8_t b[3] = {0, 0, 0};
    if (step < 3) b[step] = LEVEL;
    for (int i = 0; i < SHIM_PIXELS; i++) strip.setPixelColor(i, 0, 0, 0);
    strip.setPixelColor(SHIM_PIXELS, b[0], b[1], b[2]);
    strip.show();
    if (step < 3) Serial.printf("[color] step %d: byte %d only (wire bytes %u,%u,%u)\n", step + 1, step + 1, b[0], b[1], b[2]);
    else          Serial.printf("[color] step 4: all off\n");
  }
#ifdef HAS_STATUS
  // Step marker: n short white blips at the start of step n (none during "off").
  bool on = step < 3 && inStep < (uint32_t)(step + 1) * 300 && (inStep % 300) < 120;
  static bool lastOn = false;
  if (on != lastOn) { lastOn = on; status.setPixelColor(0, on ? 0xFFFFFF : 0); status.show(); }
#endif
}
