// Low-level hold test: is the flicker near the bottom of a fade stepping, the pixels' own PWM, or data errors?
//
// For white, then red, green and blue: hold each raw level from 10 down to 1 for 1 s, then 0 (dark) for 2 s. All
// pixels get the same value (no gamma, no power cap). Serial logs each step, so what you see can be matched to a level.
//   - steady shimmer at a fixed level (worse on a phone camera)  -> the pixels' PWM at tiny duty
//   - each step looks steady, but the jumps between steps show   -> stepping: dithering would smooth fades
//   - random single-pixel sparkles, different each time          -> data errors (wiring to the ring)
//
// Build (Jewel + 12 RGBW ring on Pro - carrier board 3): PIXELS=19 tools/flash.sh carrier3 firmware/tests/low_levels
// Other show lights: ORDER=GRB / RGB=1 as in demo_fade.
#include <Adafruit_NeoPixel.h>

#ifndef SHOW_PIXELS
#define SHOW_PIXELS 7
#endif
#if defined(SHOW_NEO)
constexpr neoPixelType ORDER = SHOW_NEO;
#elif defined(SHOW_RGB)
constexpr neoPixelType ORDER = NEO_RGB;
#else
constexpr neoPixelType ORDER = NEO_GRBW;
#endif

#if defined(ARDUINO_ADAFRUIT_QTPY_RP2040)
constexpr int PIN = 20;                    // TX pad, as zone_puck
#elif defined(ARDUINO_SEEED_XIAO_RP2040)
constexpr int PIN = D6;
#else
constexpr int PIN = PIN_NEOPIXEL;
#endif

Adafruit_NeoPixel strip(SHOW_PIXELS, PIN, ORDER + NEO_KHZ800);

constexpr uint32_t STEP_MS = 1000, DARK_MS = 2000;
constexpr uint8_t TOP = 10;
struct Col { const char* name; uint8_t r, g, b; };
constexpr Col COLS[] = {{"white", 1, 1, 1}, {"red", 1, 0, 0}, {"green", 0, 1, 0}, {"blue", 0, 0, 1}};

void showAll(uint8_t r, uint8_t g, uint8_t b) {
  for (uint16_t i = 0; i < SHOW_PIXELS; i++) strip.setPixelColor(i, r, g, b, 0);
  strip.show();
}

void setup() {
  Serial.begin(115200);
#ifdef PIN_RFM_CS
  pinMode(PIN_RFM_CS, OUTPUT); digitalWrite(PIN_RFM_CS, HIGH);   // radio not used: keep it off the SPI bus
#endif
  strip.begin();
  strip.show();
}

void hold(uint32_t ms) {                    // keep re-sending the same frame, as the show firmware does
  uint32_t t0 = millis();
  while (millis() - t0 < ms) { strip.show(); delay(10); }
}

void loop() {
  for (const Col& c : COLS) {
    for (uint8_t lv = TOP; lv >= 1; lv--) {
      Serial.printf("[low] %-5s level %2u\n", c.name, lv);
      showAll(c.r * lv, c.g * lv, c.b * lv);
      hold(STEP_MS);
    }
    Serial.printf("[low] %-5s level  0 (dark)\n", c.name);
    showAll(0, 0, 0);
    hold(DARK_MS);
  }
}
