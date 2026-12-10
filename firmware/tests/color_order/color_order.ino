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
// RGBW / several pixels (e.g. a 7-pixel RGBW Jewel): BPP=4 PIXELS=7 tools/flash.sh ... -> 4 byte steps, then off;
// every test pixel shows the same byte. Order example: byte 1 green, 2 red, 3 blue, 4 white -> NEO_GRBW (ORDER=GRBW).

#include <Adafruit_NeoPixel.h>

#ifndef SHIM_PIXELS
#define SHIM_PIXELS 0
#endif
#ifndef TEST_BPP
#define TEST_BPP 3
#endif
#ifndef TEST_PIXELS
#define TEST_PIXELS 1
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

// Raw bytes on the wire (3-byte shim + TEST_BPP-byte test pixels), so the strip is a plain 3-byte buffer.
constexpr uint16_t STRIP_BYTES = 3 * SHIM_PIXELS + TEST_BPP * TEST_PIXELS;
Adafruit_NeoPixel strip((STRIP_BYTES + 2) / 3, DATA_PIN, NEO_RGB + NEO_KHZ800);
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
  int step = (t / STEP_MS) % (TEST_BPP + 1);   // 0..BPP-1 = byte 1..BPP, BPP = off
  uint32_t inStep = t % STEP_MS;

  if (step != lastStep) {
    lastStep = step;
    uint8_t* buf = strip.getPixels();
    memset(buf, 0, strip.numPixels() * 3);
    if (step < TEST_BPP)
      for (int i = 0; i < TEST_PIXELS; i++) buf[3 * SHIM_PIXELS + i * TEST_BPP + step] = LEVEL;
    strip.show();
    if (step < TEST_BPP) Serial.printf("[color] step %d: byte %d only\n", step + 1, step + 1);
    else                 Serial.printf("[color] step %d: all off\n", step + 1);
  }
#ifdef HAS_STATUS
  // Step marker: n short white blips at the start of step n (none during "off").
  bool on = step < TEST_BPP && inStep < (uint32_t)(step + 1) * 300 && (inStep % 300) < 120;
  static bool lastOn = false;
  if (on != lastOn) { lastOn = on; status.setPixelColor(0, on ? 0xFFFFFF : 0); status.show(); }
#endif
}
