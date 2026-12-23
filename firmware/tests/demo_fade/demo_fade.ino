// Light demo for a puck's show light, no radio: shows color quality and brightness on its own.
//
// Loop: black -> red (3 s up, 3 s hold, 3 s down), then green, blue and white the same way, then a rainbow
// fade with all pixels together around the hue wheel for 6 s, then repeat. Full brightness (no power cap): white here is R+G+B,
// which is what the show firmware mixes (the W die stays off).
//
// Spatial dithering (more than one pixel): levels are worked out as fractions, after the gamma curve, and the fraction
// is spread over the pixels: level 1.4 = 8 of 19 pixels at 2, the rest at 1. The eye averages them through the
// diffuser, so a fade has ~N x 255 steps instead of 255, and the bottom of a fade goes 18, 17, ... 1 pixels at level 1
// before dark instead of one jump. The pixels that take the extra step are spread out (SPREAD below), not bunched.
//   DITHER=1: spatial always. 0: never (plain).
// Temporal dithering: every pixel shows the same value and the fraction becomes how often it is shown one level up,
// from a running accumulator per channel (level 1.25 = 1, 1, 1, 2, ...). Frames go out as fast as the pixels take them
// (~1 ms for 19), so the flicker is far above what the eye follows except right at the bottom, where a small
// fraction means rare pulses. Staggered: each pixel's accumulator starts at a different phase, so the pulses are
// spread over the pixels and the total light is steadier.
//   DITHER=3: temporal, all pixels together. 4: temporal, staggered.
//   DITHER=5 (default): cycle through temporal together, temporal staggered, plain; serial says which.
//
// Defaults suit the 7-pixel RGBW Jewel on Pro - carrier board 3 (QT Py RP2040, show light on the TX pad, GPIO20).
// Build: tools/flash.sh carrier3 firmware/tests/demo_fade
// Other show lights: PIXELS=n ORDER=GRB / RGB=1 work as in zone_puck. The 3W NeoPixel, at its show cap:
//   RGB=1 PIXELS=1 BUDGET=600 tools/flash.sh carrier4 firmware/tests/demo_fade
// 19 pixels (Jewel + 12 RGBW ring chained from its DOUT, as the Pro - integrated option): PIXELS=19. Serial logs the
// pack voltage on A0 once a second, with that second's minimum, to watch the sag.
#include <Adafruit_NeoPixel.h>
#include <math.h>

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
#ifndef DITHER
#define DITHER 5
#endif
enum Mode : uint8_t { PLAIN = 0, SPATIAL = 1, TEMPORAL = 3, STAGGERED = 4 };
const char* modeName(uint8_t m) {
  return m == SPATIAL ? "spatial" : m == TEMPORAL ? "temporal" : m == STAGGERED ? "stagger" : "plain";
}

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
constexpr float GAMMA = 2.6f;                // same curve as Adafruit's gamma8 / gamma32

// Optional power cap, as the show firmware (BUDGET=n in flash.sh): channel cost r + 0.934 g + 0.917 b (zone_puck's
// measured weights, offset left out) held to the budget by scaling the color down. The 3W puck: BUDGET=600, so white
// stops near 210 per channel and pure colors are untouched. No BUDGET = full brightness (the Jewel's show build).
#ifndef PUCK_POWER_BUDGET
#define PUCK_POWER_BUDGET 765
#endif

// Order in which pixels take the extra step (rank 0 first). 19 = Jewel (0 = center, 1-6 around) then the 12-ring
// (7-18): center, then alternating ring / Jewel positions on opposite sides, so a few lit pixels stay spread out.
// Other counts: a stride of about 0.618 N along the chain.
#if SHOW_PIXELS == 19
constexpr uint8_t SPREAD[19] = {0, 7, 13, 1, 4, 10, 16, 2, 5, 8, 14, 11, 17, 3, 6, 9, 15, 12, 18};
#endif
uint8_t rankOf[SHOW_PIXELS];                 // rankOf[pixel] = when it takes the extra step

uint16_t gcd16(uint16_t a, uint16_t b) { while (b) { uint16_t t = a % b; a = b; b = t; } return a; }

void buildRanks() {
#if SHOW_PIXELS == 19
  for (uint8_t k = 0; k < 19; k++) rankOf[SPREAD[k]] = k;
#else
  uint16_t stride = (uint16_t)(SHOW_PIXELS * 0.618f + 0.5f);
  if (stride < 1) stride = 1;
  while (stride > 1 && gcd16(stride, SHOW_PIXELS) != 1) stride++;
  for (uint16_t k = 0; k < SHOW_PIXELS; k++) rankOf[(k * stride) % SHOW_PIXELS] = k;
#endif
}

uint8_t mode = PLAIN;
float accT[3];                               // temporal: one accumulator per channel, shared by all pixels
float accP[SHOW_PIXELS][3];                  // staggered: one per pixel and channel

void resetAcc() {
  for (int c = 0; c < 3; c++) accT[c] = 0;
  for (uint16_t i = 0; i < SHOW_PIXELS; i++)
    for (int c = 0; c < 3; c++) accP[i][c] = (float)rankOf[i] / SHOW_PIXELS;   // phases spread in SPREAD order
}

// Adds the fraction to an accumulator; returns 1 when it carries over (the level-up frame).
inline uint8_t step(float& acc, float frac) {
  acc += frac;
  if (acc >= 1.0f) { acc -= 1.0f; return 1; }
  return 0;
}

// One channel c at a fractional level v (0..255) for pixel i.
uint8_t chan(float v, uint16_t i, int c) {
  if (v <= 0) return 0;
  if (v >= 255) return 255;
  uint8_t base = (uint8_t)v;
  float frac = v - base;
  switch (mode) {
    case SPATIAL: {                          // floor, plus 1 on the first round(frac x N) pixels in SPREAD order
      uint16_t extra = (uint16_t)(frac * SHOW_PIXELS + 0.5f);
      return base + (rankOf[i] < extra ? 1 : 0);
    }
    case TEMPORAL: {                         // the same for every pixel: work it out once a frame (pixel 0)
      static uint8_t up[3];
      if (i == 0) up[c] = step(accT[c], frac);
      return base + up[c];
    }
    case STAGGERED:
      return base + step(accP[i][c], frac);
    default:
      return (uint8_t)(v + 0.5f);
  }
}

// r, g, b: levels 0..255 with their fractions (gamma already applied).
void showAll(float r, float g, float b) {
  float cost = r + 0.934f * g + 0.917f * b;
  if (cost > PUCK_POWER_BUDGET) {
    float k = PUCK_POWER_BUDGET / cost;
    r *= k; g *= k; b *= k;
  }
  for (uint16_t i = 0; i < SHOW_PIXELS; i++) strip.setPixelColor(i, chan(r, i, 0), chan(g, i, 1), chan(b, i, 2), 0);
  strip.show();
}

float gammaF(float x01) { return 255.0f * powf(x01, GAMMA); }   // 0..1 -> 0..255, fraction kept

// Pack voltage on A0 (carrier PCB: 1M/1M divider, as zone_puck's BATT=1), logged once a second over USB serial with
// the second's minimum (the sag), the color in use and its level: watch the full-level holds for the deepest sag.
constexpr float BATT_DIVIDER = 2.0f;
float packV() {
  uint32_t sum = 0;
  for (int i = 0; i < 4; i++) sum += analogRead(A0);
  return sum / 4.0f / 4095.0f * 3.3f * BATT_DIVIDER;
}
const char* phase = "";
float phaseLevel = 0;

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
#ifdef PIN_RFM_CS
  pinMode(PIN_RFM_CS, OUTPUT); digitalWrite(PIN_RFM_CS, HIGH);   // radio not used: keep it off the SPI bus
#endif
  buildRanks();
  resetAcc();
  strip.begin();
  strip.show();
}

void loop() {
  uint32_t now = millis();
  uint32_t t = now % CYCLE_MS;
  static const uint8_t CYCLE_MODES[] = {TEMPORAL, STAGGERED, PLAIN};
  uint8_t m = DITHER == 5 ? CYCLE_MODES[(now / CYCLE_MS) % 3] : DITHER;
  if (SHOW_PIXELS == 1 && (m == SPATIAL || m == STAGGERED)) m = m == STAGGERED ? TEMPORAL : PLAIN;
  if (m != mode) { mode = m; resetAcc(); }
  if (t < N_COLORS * COLOR_MS) {
    const RGB& c = COLORS[t / COLOR_MS];
    uint32_t u = t % COLOR_MS;
    float level;                                   // 0..1, linear in time
    if (u < RAMP_MS) level = (float)u / RAMP_MS;
    else if (u < RAMP_MS + HOLD_MS) level = 1.0f;
    else level = 1.0f - (float)(u - RAMP_MS - HOLD_MS) / RAMP_MS;
    float k = gammaF(level) / 255.0f;              // gamma: the fade looks even to the eye
    showAll(c.r * k, c.g * k, c.b * k);
    static const char* const NAMES[] = {"red", "green", "blue", "white"};
    phase = NAMES[t / COLOR_MS]; phaseLevel = k * 255.0f;
  } else {
    // Rainbow: all pixels the same color, fading once around the hue wheel over the 6 s.
    uint32_t u = t - N_COLORS * COLOR_MS;
    uint32_t c = strip.ColorHSV((uint32_t)u * 65536 / RAINBOW_MS);   // no gamma yet: applied with the fraction kept
    showAll(gammaF(((c >> 16) & 0xFF) / 255.0f), gammaF(((c >> 8) & 0xFF) / 255.0f), gammaF((c & 0xFF) / 255.0f));
    phase = "rainbow"; phaseLevel = 255;
  }
  static float vMin = 99.0f;
  static uint32_t lastLog = 0, frames = 0;
  float v = packV();
  if (v < vMin) vMin = v;
  if (now - lastLog >= 1000) {
    lastLog = now;
    Serial.printf("[demo] %lu s  %-8s %-7s level %6.2f  pack %.3f V  min %.3f V  (%u pixels, %lu frames/s)\n",
                  now / 1000, modeName(mode), phase, phaseLevel, v, vMin, SHOW_PIXELS, frames);
    vMin = 99.0f;
    frames = 0;
  }
  frames++;
  // No delay: frames go out as fast as the pixels take them (temporal dithering needs the rate).
}
