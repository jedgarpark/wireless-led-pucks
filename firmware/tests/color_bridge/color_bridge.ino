// Bench test 3a (BRIDGE): step all 16 zones through a list of colors, one per second, at full
// dimmer, no strobe. Sends both banks, each at 20 Hz. Pair with zone_puck.

#include <PuckProtocol.h>
#include <Adafruit_NeoPixel.h>

constexpr int8_t   TX_POWER_DBM = 13;
constexpr uint32_t BANK_HZ      = 20;
constexpr uint16_t DMX_START    = 1;
constexpr uint32_t COLOR_MS     = 1000;

struct NamedColor { const char* name; uint8_t r, g, b; };
const NamedColor COLORS[] = {
  {"red", 255, 0, 0}, {"green", 0, 255, 0}, {"blue", 0, 0, 255}, {"white", 255, 255, 255},
  {"yellow", 255, 180, 0}, {"cyan", 0, 255, 255}, {"magenta", 255, 0, 255}, {"orange", 255, 60, 0},
};
constexpr size_t NUM_COLORS = sizeof(COLORS) / sizeof(COLORS[0]);

Adafruit_NeoPixel statusPixel(1, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);
RF69 radio = puck::makeModule();
uint8_t dmx[512];
uint8_t frame[puck::FRAME_LEN];
uint8_t seq[puck::NUM_BANKS] = {0};
uint32_t sent = 0, txErrors = 0;

void setup() {
  statusPixel.begin();
  statusPixel.setBrightness(20);
  statusPixel.setPixelColor(0, statusPixel.Color(0, 0, 255));  // blue = bridge
  statusPixel.show();

  Serial.begin(115200);
  while (!Serial && millis() < 3000) {}
  pinMode(LED_BUILTIN, OUTPUT);

  int16_t s = puck::beginRadio(radio, TX_POWER_DBM);
  Serial.printf("[bridge] radio init: %s (%d)\n", s == RADIOLIB_ERR_NONE ? "OK" : "FAIL", s);
  while (s != RADIOLIB_ERR_NONE) { digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN)); delay(100); }
}

void loop() {
  static uint32_t nextTx = millis();
  static uint8_t bank = 0;
  static size_t lastIdx = SIZE_MAX;
  uint32_t now = millis();
  if ((int32_t)(now - nextTx) < 0) return;
  nextTx += 1000 / (BANK_HZ * puck::NUM_BANKS);
  if ((int32_t)(now - nextTx) > 0) nextTx = now;

  size_t idx = (now / COLOR_MS) % NUM_COLORS;
  const NamedColor& c = COLORS[idx];
  for (uint8_t z = 1; z <= puck::NUM_ZONES; z++) {
    uint8_t* f = &dmx[puck::dmxZoneStart(z, DMX_START) - 1];
    f[puck::CH_DIMMER] = 255; f[puck::CH_RED] = c.r; f[puck::CH_GREEN] = c.g; f[puck::CH_BLUE] = c.b;
    f[puck::CH_STROBE] = 0;
  }

  puck::buildFrame(frame, dmx, DMX_START, bank, seq[bank]++);
  if (radio.transmit(frame, puck::FRAME_LEN) == RADIOLIB_ERR_NONE) sent++; else txErrors++;
  bank = (bank + 1) % puck::NUM_BANKS;
  digitalWrite(LED_BUILTIN, (sent & 0x10) != 0);

  if (idx != lastIdx) {
    lastIdx = idx;
    Serial.printf("[bridge] color=%-7s sent=%lu txErr=%lu\n", c.name, sent, txErrors);
  }
}
