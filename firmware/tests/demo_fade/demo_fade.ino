// Light demo for a puck's show light, no radio: shows color quality and brightness on its own.
//
// Loop: black -> red (3 s up, 3 s hold, 3 s down), then green, blue and white the same way, then a rainbow
// fade with all pixels together around the hue wheel for 6 s, then repeat. Full brightness (no power cap): white here is R+G+B,
// which is what the show firmware mixes (the W die stays off).
//
// Defaults suit the 7-pixel RGBW Jewel on Pro - carrier board 3 (QT Py RP2040, show light on the TX pad, GPIO20).
// Build: tools/flash.sh carrier3 firmware/tests/demo_fade
// Other show lights: PIXELS=n ORDER=GRB / RGB=1 work as in zone_puck. The 3W NeoPixel, at its show cap:
//   RGB=1 PIXELS=1 BUDGET=600 tools/flash.sh carrier4 firmware/tests/demo_fade
// 19 pixels (Jewel + 12 RGBW ring chained from its DOUT, as the Pro - integrated option): PIXELS=19. Serial logs the
// pack voltage on A0 once a second, with that second's minimum, to watch the sag.
#include <Adafruit_NeoPixel.h>

#ifndef SHOW_PIXELS
#define SHOW_PIXELS 7
#endif
#if defined(SHOW_NEO)
constexpr neoPixelType ORDER = SHOW_NEO;
#elif defined(SHOW_RGB)
constexpr neoPixelType ORDER = NEO_RGB;
#else
constexpr neoPixelType ORDER = NEO_GRBW;   // the Jewel
#endif

#if defined(ARDUINO_ADAFRUIT_QTPY_RP2040)
constexpr int PIN = 20;                    // TX pad, as zone_puck
#elif defined(ARDUINO_SEEED_XIAO_RP2040)
constexpr int PIN = D6;
#else
constexpr int PIN = PIN_NEOPIXEL;
#endif

Adafruit_NeoPixel strip(SHOW_PIXELS, PIN, ORDER + NEO_KHZ800);

constexpr uint32_t RAMP_MS = 3000, HOLD_MS = 3000, RAINBOW_MS = 6000;
constexpr uint32_t COLOR_MS = 3 * RAMP_MS;   // up, hold, down (HOLD_MS == RAMP_MS)
struct RGB { uint8_t r, g, b; };
constexpr RGB COLORS[] = {{255, 0, 0}, {0, 255, 0}, {0, 0, 255}, {255, 255, 255}};
constexpr uint8_t N_COLORS = sizeof(COLORS) / sizeof(COLORS[0]);
constexpr uint32_t CYCLE_MS = N_COLORS * COLOR_MS + RAINBOW_MS;

// Optional power cap, as the show firmware (BUDGET=n in flash.sh): channel cost r + 0.934 g + 0.917 b (zone_puck's
// measured weights, offset left out) held to the budget by scaling the color down. The 3W puck: BUDGET=600, so white
// stops near 210 per channel and pure colors are untouched. No BUDGET = full brightness (the Jewel's show build).
#ifndef PUCK_POWER_BUDGET
#define PUCK_POWER_BUDGET 765
#endif

void showAll(uint8_t r, uint8_t g, uint8_t b) {
  float cost = r + 0.934f * g + 0.917f * b;
  if (cost > PUCK_POWER_BUDGET) {
    float k = PUCK_POWER_BUDGET / cost;
    r = (uint8_t)(r * k); g = (uint8_t)(g * k); b = (uint8_t)(b * k);
  }
  for (uint16_t i = 0; i < SHOW_PIXELS; i++) strip.setPixelColor(i, r, g, b, 0);
  strip.show();
}

// Pack voltage on A0 (carrier PCB: 1M/1M divider, as zone_puck's BATT=1), logged once a second over USB serial with
// the second's minimum (the sag), the color in use and its level: watch the full-level holds for the deepest sag.
constexpr float BATT_DIVIDER = 2.0f;
float packV() {
  uint32_t sum = 0;
  for (int i = 0; i < 4; i++) sum += analogRead(A0);
  return sum / 4.0f / 4095.0f * 3.3f * BATT_DIVIDER;
}
const char* phase = "";
uint8_t phaseLevel = 0;

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
#ifdef PIN_RFM_CS
  pinMode(PIN_RFM_CS, OUTPUT); digitalWrite(PIN_RFM_CS, HIGH);   // radio not used: keep it off the SPI bus
#endif
  strip.begin();
  strip.show();
}

void loop() {
  uint32_t t = millis() % CYCLE_MS;
  if (t < N_COLORS * COLOR_MS) {
    const RGB& c = COLORS[t / COLOR_MS];
    uint32_t u = t % COLOR_MS;
    float level;                                   // 0..1, linear in time
    if (u < RAMP_MS) level = (float)u / RAMP_MS;
    else if (u < RAMP_MS + HOLD_MS) level = 1.0f;
    else level = 1.0f - (float)(u - RAMP_MS - HOLD_MS) / RAMP_MS;
    uint8_t k = strip.gamma8((uint8_t)(level * 255.0f + 0.5f));   // gamma: the fade looks even to the eye
    showAll(c.r * k / 255, c.g * k / 255, c.b * k / 255);
    static const char* const NAMES[] = {"red", "green", "blue", "white"};
    phase = NAMES[t / COLOR_MS]; phaseLevel = k;
  } else {
    // Rainbow: all pixels the same color, fading once around the hue wheel over the 6 s.
    uint32_t u = t - N_COLORS * COLOR_MS;
    uint32_t c = strip.gamma32(strip.ColorHSV((uint32_t)u * 65536 / RAINBOW_MS));
    showAll((c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF);
    phase = "rainbow"; phaseLevel = 255;
  }
  static float vMin = 99.0f;
  static uint32_t lastLog = 0;
  float v = packV();
  if (v < vMin) vMin = v;
  if (millis() - lastLog >= 1000) {
    lastLog = millis();
    Serial.printf("[demo] %lu s  %-7s level %3u  pack %.3f V  min %.3f V  (%u pixels)\n",
                  millis() / 1000, phase, phaseLevel, v, vMin, SHOW_PIXELS);
    vMin = 99.0f;
  }
  delay(10);
}
