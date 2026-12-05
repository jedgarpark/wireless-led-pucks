// Bench test 3c (BRIDGE): play a console-style sequence into a DMX buffer and broadcast it.
// Fades are done here (like console crossfades) on each zone's Dimmer channel; strobe is a
// rate on each zone's Strobe channel and is timed on the puck. Pair with zone_puck.
//
// One cycle (46.5 s), then repeat:
//   3x: fade up 3 s from black to a color, hold 1 s, fade down 1 s
//   2x: slow fade up 6 s, hold 1 s, slow fade down 6 s (warm white, purple)
//   strobe white 3 s (~10 Hz)
//   solid amber 2 s
//   fade down 0.5 s
//
// Odd zones (1, 3, ...) use color A, even zones (2, 4, ...) use color B: same timing, different colors.

#include <PuckProtocol.h>
#include <Adafruit_NeoPixel.h>

constexpr int8_t   TX_POWER_DBM = 13;
constexpr uint32_t BANK_HZ      = 20;                 // each bank's update rate
constexpr uint16_t DMX_START    = 1;
constexpr uint8_t  STROBE_10HZ  = 126;                // 10 + (10-1)*245/19 (protocol.md strobe map)

struct RGB { uint8_t r, g, b; };
enum Kind : uint8_t { FADE_UP, HOLD, FADE_DOWN, STROBE };
struct Step { Kind kind; uint32_t ms; RGB color; RGB color2; const char* name; };  // color = odd zones, color2 = even

// Colors: A (odd zones)       B (even zones)
constexpr RGB RED{255, 0, 0},       CYAN{0, 255, 255};
constexpr RGB GREEN{0, 255, 0},     MAGENTA{255, 0, 255};
constexpr RGB BLUE{0, 0, 255},      YELLOW{255, 180, 0};
constexpr RGB WARM{255, 180, 100},  COOL{120, 180, 255};
constexpr RGB PURPLE{140, 0, 255},  LIME{120, 255, 0};
constexpr RGB WHITE{255, 255, 255}, RED_STROBE{255, 0, 0};
constexpr RGB AMBER{255, 120, 0},   DEEP_BLUE{0, 60, 255};

const Step SEQUENCE[] = {
  {FADE_UP, 3000, RED, CYAN, "fade up red/cyan"},          {HOLD, 1000, RED, CYAN, "hold"},          {FADE_DOWN, 1000, RED, CYAN, "fade down"},
  {FADE_UP, 3000, GREEN, MAGENTA, "fade up green/magenta"}, {HOLD, 1000, GREEN, MAGENTA, "hold"},     {FADE_DOWN, 1000, GREEN, MAGENTA, "fade down"},
  {FADE_UP, 3000, BLUE, YELLOW, "fade up blue/yellow"},     {HOLD, 1000, BLUE, YELLOW, "hold"},       {FADE_DOWN, 1000, BLUE, YELLOW, "fade down"},
  {FADE_UP, 6000, WARM, COOL, "slow up warm/cool"},         {HOLD, 1000, WARM, COOL, "hold"},         {FADE_DOWN, 6000, WARM, COOL, "slow down"},
  {FADE_UP, 6000, PURPLE, LIME, "slow up purple/lime"},     {HOLD, 1000, PURPLE, LIME, "hold"},       {FADE_DOWN, 6000, PURPLE, LIME, "slow down"},
  {STROBE,  3000, WHITE, RED_STROBE, "strobe white/red"},
  {HOLD,    2000, AMBER, DEEP_BLUE, "solid amber/blue"},
  {FADE_DOWN, 500, AMBER, DEEP_BLUE, "fade down"},
};
constexpr size_t NUM_STEPS = sizeof(SEQUENCE) / sizeof(SEQUENCE[0]);

Adafruit_NeoPixel statusPixel(1, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);
RF69 radio = puck::makeModule();
uint8_t dmx[512];
uint8_t frame[puck::FRAME_LEN];
uint8_t seq[puck::NUM_BANKS] = {0};
puck::StrobeClock strobeClock;
uint32_t sent = 0, txErrors = 0;

uint32_t cycleMs() { uint32_t t = 0; for (auto& s : SEQUENCE) t += s.ms; return t; }

size_t stepAt(uint32_t t, uint32_t& into) {
  for (size_t i = 0; i < NUM_STEPS; i++) {
    if (t < SEQUENCE[i].ms) { into = t; return i; }
    t -= SEQUENCE[i].ms;
  }
  into = 0; return 0;
}

// Write one zone's footprint into the DMX buffer.
void setZone(uint8_t zone, uint8_t dimmer, RGB c, uint8_t strobe) {
  uint8_t* f = &dmx[puck::dmxZoneStart(zone, DMX_START) - 1];
  f[puck::CH_DIMMER] = dimmer;
  f[puck::CH_RED] = c.r; f[puck::CH_GREEN] = c.g; f[puck::CH_BLUE] = c.b;
  f[puck::CH_STROBE] = strobe;
}

void setup() {
  statusPixel.begin();
  statusPixel.setBrightness(20);
  statusPixel.setPixelColor(0, statusPixel.Color(0, 0, 255));  // blue = bridge
  statusPixel.show();

  Serial.begin(115200);
  while (!Serial && millis() < 3000) {}
  pinMode(LED_BUILTIN, OUTPUT);

  int16_t s = puck::beginRadio(radio, TX_POWER_DBM);
  Serial.printf("[bridge] radio init: %s (%d), cycle %lu ms\n", s == RADIOLIB_ERR_NONE ? "OK" : "FAIL", s, cycleMs());
  while (s != RADIOLIB_ERR_NONE) { digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN)); delay(100); }
}

void loop() {
  static uint32_t nextTx = millis(), start = millis();
  static uint8_t bank = 0;
  static size_t lastStep = SIZE_MAX;
  uint32_t now = millis();
  if ((int32_t)(now - nextTx) < 0) return;
  nextTx += 1000 / (BANK_HZ * puck::NUM_BANKS);      // 25 ms: alternate banks
  if ((int32_t)(now - nextTx) > 0) nextTx = now;

  // "Console": compute this moment's look and write it to every zone.
  uint32_t into;
  size_t i = stepAt((now - start) % cycleMs(), into);
  const Step& st = SEQUENCE[i];
  uint8_t dimmer = 0, strobe = 0;
  switch (st.kind) {
    case FADE_UP:   dimmer = (uint32_t)into * 255 / st.ms; break;
    case HOLD:      dimmer = 255; break;
    case FADE_DOWN: dimmer = 255 - (uint32_t)into * 255 / st.ms; break;
    case STROBE:    dimmer = 255; strobe = STROBE_10HZ; break;
  }
  for (uint8_t z = 1; z <= puck::NUM_ZONES; z++) setZone(z, dimmer, (z % 2) ? st.color : st.color2, strobe);

  // "Bridge": advance the shared strobe clock, then send the next bank.
  strobeClock.update(dmx, DMX_START, micros());
  puck::buildFrame(frame, dmx, DMX_START, bank, seq[bank]++, &strobeClock);
  if (radio.transmit(frame, puck::FRAME_LEN) == RADIOLIB_ERR_NONE) sent++; else txErrors++;
  bank = (bank + 1) % puck::NUM_BANKS;
  digitalWrite(LED_BUILTIN, dimmer > 127);

  if (i != lastStep) {
    lastStep = i;
    Serial.printf("[bridge] %-22s sent=%lu txErr=%lu\n", st.name, sent, txErrors);
  }
}
