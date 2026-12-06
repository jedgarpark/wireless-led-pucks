// Power-cap sweep for the 3W LED test puck (QT Py RP2040 + NeoRGB shim + 3W NeoPixel + INA260 on the
// battery side, docs/hardware.md). Ignores the radio: steps through a table of output colors on its
// own, holds each, and logs the average pack current and voltage from the INA260 as CSV:
//
//   sweep,<r>,<g>,<b>,<mA>,<V>
//
// Used to fit the zone_puck power-cap model to real mixed-color draw (test 2, 2026-12-05).
// Runs once, 6 s after boot, then goes dark. Safety: LED off for good if the pack current goes
// over TRIP_MA or the INA260 stops answering.
//
// Build: tools/flash.sh qtpuck firmware/tests/cap_sweep

#include <Adafruit_NeoPixel.h>
#include <Wire.h>

constexpr int      DATA_PIN = 20;          // TX pad
constexpr uint8_t  SHIM = 1;               // NeoRGB shifter takes the first pixel
constexpr uint8_t  INA_ADDR = 0x40;
constexpr float    TRIP_MA = 600;
constexpr uint32_t SETTLE_MS = 800, MEASURE_MS = 700, LEAD_MS = 6000;

Adafruit_NeoPixel strip(SHIM + 1, DATA_PIN, NEO_RGB + NEO_KHZ800);
Adafruit_NeoPixel status(1, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);

struct C { uint8_t r, g, b; };
const C TABLE[] = {
  {0, 0, 0},
  // single channels
  {32, 0, 0}, {64, 0, 0}, {96, 0, 0}, {128, 0, 0}, {160, 0, 0}, {192, 0, 0}, {224, 0, 0}, {255, 0, 0},
  {0, 64, 0}, {0, 128, 0}, {0, 192, 0}, {0, 255, 0},
  {0, 0, 64}, {0, 0, 128}, {0, 0, 192}, {0, 0, 255},
  // white
  {32, 32, 32}, {48, 48, 48}, {64, 64, 64}, {80, 80, 80}, {85, 85, 85}, {92, 92, 92},
  {98, 98, 98}, {104, 104, 104}, {108, 108, 108}, {116, 116, 116}, {128, 128, 128},
  // two-channel mixes
  {64, 64, 0}, {96, 96, 0}, {128, 128, 0}, {160, 160, 0},
  {0, 96, 96}, {0, 128, 128}, {0, 160, 160},
  {96, 0, 96}, {128, 0, 128}, {160, 0, 160},
  // unequal mixes
  {196, 98, 0}, {200, 50, 50}, {150, 100, 50}, {60, 120, 180},
  // drift check
  {255, 0, 0}, {108, 108, 108}, {0, 0, 0},
};

bool inaRead(uint8_t reg, int16_t &v) {
  Wire1.beginTransmission(INA_ADDR); Wire1.write(reg);
  if (Wire1.endTransmission(false) != 0) return false;
  if (Wire1.requestFrom(INA_ADDR, (uint8_t)2) != 2) return false;
  v = (int16_t)((Wire1.read() << 8) | Wire1.read());
  return true;
}

bool tripped = false;
void show(uint8_t r, uint8_t g, uint8_t b) {
  if (tripped) r = g = b = 0;
  for (int i = 0; i < SHIM; i++) strip.setPixelColor(i, 0, 0, 0);
  strip.setPixelColor(SHIM, r, g, b);
  strip.show();
}

// Waits ms while checking the trip; if avg != nullptr, averages current/voltage over the wait.
bool waitCheck(uint32_t ms, float *avgMa, float *avgV) {
  uint32_t t0 = millis(); double sa = 0, sv = 0; uint32_t n = 0;
  while (millis() - t0 < ms) {
    int16_t ci, vi;
    if (!inaRead(0x01, ci) || !inaRead(0x02, vi)) { tripped = true; show(0, 0, 0); Serial.println("# INA260 stopped answering: LED off"); return false; }
    float ma = fabsf(ci * 1.25f), v = vi * 0.00125f;
    if (ma > TRIP_MA) { tripped = true; show(0, 0, 0); Serial.printf("# TRIP at %.0f mA: LED off\n", ma); return false; }
    sa += ma; sv += v; n++;
    delay(10);
  }
  if (avgMa) { *avgMa = sa / n; *avgV = sv / n; }
  return true;
}

void setup() {
  Serial.begin(115200);
  pinMode(NEOPIXEL_POWER, OUTPUT); digitalWrite(NEOPIXEL_POWER, LOW);   // status pixel off
  strip.begin(); show(0, 0, 0);
  Wire1.begin();
  int16_t id;
  if (!inaRead(0xFE, id) || (uint16_t)id != 0x5449) { tripped = true; }
  else { Wire1.beginTransmission(INA_ADDR); Wire1.write(0x00); Wire1.write(0x66); Wire1.write(0xDF); Wire1.endTransmission(); }
  delay(LEAD_MS);
  if (tripped) { Serial.println("# INA260 NOT FOUND: no sweep"); return; }
  Serial.println("# sweep start: r,g,b,mA,V");
  for (const C &c : TABLE) {
    show(c.r, c.g, c.b);
    float ma, v;
    if (!waitCheck(SETTLE_MS, nullptr, nullptr)) break;
    if (!waitCheck(MEASURE_MS, &ma, &v)) break;
    Serial.printf("sweep,%u,%u,%u,%.1f,%.3f\n", c.r, c.g, c.b, ma, v);
  }
  show(0, 0, 0);
  Serial.println("# sweep done");
}

void loop() { if (!tripped) waitCheck(100, nullptr, nullptr); }
