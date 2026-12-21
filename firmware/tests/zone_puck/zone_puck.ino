// PUCK test firmware: render one zone (Dimmer, R, G, B, Strobe) on the on-board NeoPixel.
// Behaves like a pro LED fixture: no built-in programs, console does fades/chases.
//
//   Smoothing    Dimmer/RGB glide to each new value over one frame interval (~50 ms),
//                rendered at 1 kHz (200 Hz with NODITHER), so 20 Hz radio updates don't step.
//   Dimmer curve intensity = (dimmer/255)^2.2; RGB are the color mix (linear).
//   Dithering    1 kHz temporal dithering between 8-bit levels: smooth fades into black.
//   Strobe       0..9 = open, 10..255 = 1..20 Hz; 30 ms flash (or half period if shorter).
//                Phase comes from the bridge's strobe clock in every packet and is carried
//                forward on the puck's clock between packets, so all pucks (any bank) flash together.
//   Failsafe     no packet for 2 s -> hold, then fade to dark over 1 s.
//   Radio        no reset line (RST tied to GND): started with retries after its power-on reset, then
//                re-initialised if it stops answering over SPI or after 10 s without packets.
//   Power cap    estimated drive cost of R+G+B at full dimmer is held to POWER_BUDGET (or the sag
//                ceiling, if lower) by scaling all three together (hue kept), before the dimmer curve:
//                100% = the most the limit allows, and the curve keeps its shape over the whole fader. Cost per channel follows
//                the measured power curve, so any color at the cap draws about the same power:
//                one channel at 255, or white at ~101 each.
//   Sag limit    with a pack voltage reading (INA260 build, or BATT=1: A0 divider), a learned power
//                ceiling holds the show LED down whenever the pack sags under load more than SAG_FRAC
//                below its resting voltage, or below SAG_FLOOR_V. Keeps the boost out of its stall (seen 2026-12-06:
//                5 V rail collapsed to the pack voltage and stayed there, QT Py browned out) and dims
//                near the end of the pack instead of cutting out.
//   Watchdog     RP2040: a hung loop resets the board after WDT_MS; boot writes the LED dark first,
//                which unloads the boost so it can restart.
//
// Boards:
//   Feather RP2040 RFM: show light = on-board NeoPixel, status = red D13 LED
//   QT Py RP2040 / Xiao RP2040 / QT Py M0 + RFM69 breakout: show light = external NeoPixel
//                              on TX, status = on-board NeoPixel (no D13 LED). Wiring: docs/hardware.md
//
// Status (for untethered tests):
//   Show light   dark at power-on, then the zone code, played once: short red blinks (150 ms on /
//                450 ms off), count = zone (1-16)
//                then dark until the first packet for our bank (no glow on stage before the show)
//   Status       1 Hz blip = good link (>= 18 of 20 packets/s for our bank)   [QT Py: green]
//                fast blink = losing packets                                   [QT Py: amber]
//                solid = no signal                                             [QT Py: red]
//
// Later: zone from the rotary switch, external 3W NeoPixel, power tuning, telemetry.

#include <stdarg.h>
#include <PuckProtocol.h>
#ifdef ARDUINO_ARCH_RP2040
#include <pico/unique_id.h>
#endif
#include <Adafruit_NeoPixel.h>
#if defined(ARDUINO_ARCH_RP2040) && !defined(USE_TINYUSB)
#include <tusb.h>
static bool usbHost() { return tud_mounted(); }   // enumerated by a computer, not just USB power
#else
static bool usbHost() { return true; }            // can't tell here: wait for the monitor as before
#endif

// Optional INA260 on the LED's 5 V feed (3W LED test puck, docs/hardware.md): logs current and
// trips the show LED off (latched until reset) if it exceeds INA_TRIP_MA. If the INA260 doesn't
// answer at boot, the show LED stays dark. Build: INA=<trip mA> tools/flash.sh ...
// Battery rundown (INA260 on the battery side): the log also counts mAh / mWh drawn since boot, and
// CUTOFF=<mV> turns the show LED off (latched) once the pack stays below that voltage for 5 s.
#ifdef PUCK_INA260
#include <Wire.h>
#ifndef INA_TRIP_MA
#define INA_TRIP_MA 150
#endif
#if defined(ARDUINO_ADAFRUIT_QTPY_RP2040)
  #define INA_WIRE Wire1            // STEMMA QT port (SDA1 GPIO22 / SCL1 GPIO23)
#else
  #define INA_WIRE Wire
#endif
constexpr uint8_t INA_ADDR = 0x40;
bool inaOk = false, inaTripped = false;
float inaMa = 0, inaV = 0, inaMaxMa = 0, inaTripMa = 0, inaMinV = 99;   // inaMaxMa / inaMinV: per 1 s report (sag)
double inaMah = 0, inaMwh = 0;      // drawn since boot
uint32_t inaLastUs = 0;
bool inaCutoff = false;             // pack fell below INA_CUTOFF_MV (rundown test)
bool inaRead(uint8_t reg, int16_t& v) {
  INA_WIRE.beginTransmission(INA_ADDR); INA_WIRE.write(reg);
  if (INA_WIRE.endTransmission(false) != 0) return false;
  if (INA_WIRE.requestFrom(INA_ADDR, (uint8_t)2) != 2) return false;
  v = (int16_t)((INA_WIRE.read() << 8) | INA_WIRE.read());
  return true;
}
bool inaPoll() {                    // current LSB 1.25 mA, bus voltage LSB 1.25 mV
  int16_t c, vb;
  if (!inaRead(0x01, c) || !inaRead(0x02, vb)) { inaOk = false; return false; }
  inaMa = c * 1.25f; inaV = (uint16_t)vb * 0.00125f;
  if (fabsf(inaMa) > fabsf(inaMaxMa)) inaMaxMa = inaMa;
  if (inaV > 1.0f && inaV < inaMinV) inaMinV = inaV;   // > 1 V: ignore the pack switched off
  uint32_t us = micros();
  if (inaLastUs) { double h = (us - inaLastUs) / 3.6e9; inaMah += fabsf(inaMa) * h; inaMwh += fabsf(inaMa) * inaV * h; }
  inaLastUs = us;
  return true;
}
#endif

// Rundown test: HOLD=r,g,b tools/flash.sh ... renders that color at full dimmer, ignoring DMX and
// the failsafe (radio still runs and logs), so a long battery test doesn't depend on the console.
#ifdef PUCK_HOLD_R
constexpr float HOLD_RGB[3] = {PUCK_HOLD_R, PUCK_HOLD_G, PUCK_HOLD_B};
#endif

// Zone 1..16. Default: a build setting (tools/flash.sh passes -DPUCK_ZONE=<n> per role: puck = 1,
// qtpuck = 2). ZONE_SW=1 builds (-DPUCK_ZONE_SWITCH) read it at boot from the rotary switch instead:
// 4 code bits, internal pull-ups, switch common to GND, so a bit is 1 when its pin is grounded and
// zone = code + 1 (switch 0-F = zone 1-16). Pins as on the carrier PCB (docs/hardware.md):
//   bit 1 = A1, bit 2 = RX, bit 4 = SDA, bit 8 = SCL
// Feather RP2040 RFM (3W breadboard puck): bit 1 = A1, bit 2 = A2, bit 4 = A3, bit 8 = D24 (A0 = battery sense).
// No switch yet? Jumper those pins to GND by hand (nothing grounded = zone 1). Read once at boot:
// press reset after changing them.
#ifndef PUCK_ZONE
#define PUCK_ZONE 1
#endif
static_assert(PUCK_ZONE >= 1 && PUCK_ZONE <= 16, "PUCK_ZONE must be 1..16");
#ifdef PUCK_ZONE_SWITCH
#if defined(ARDUINO_ADAFRUIT_QTPY_RP2040)
  constexpr uint8_t ZONE_PINS[4] = {28, 5, 24, 25};     // A1, RX, SDA, SCL (GPIO); INA260 is on Wire1, not these
  const char* const ZONE_PIN_NAMES[4] = {"A1", "RX", "SDA", "SCL"};
#elif defined(ARDUINO_SEEED_XIAO_RP2040)
  constexpr uint8_t ZONE_PINS[4] = {D1, D7, D4, D5};    // A1, RX, SDA, SCL
  const char* const ZONE_PIN_NAMES[4] = {"A1", "RX", "SDA", "SCL"};
  #ifdef PUCK_INA260
  #error "Xiao: the INA260 uses SDA/SCL (Wire), which are zone bits 4/8. Build without ZONE_SW, or without INA"
  #endif
#elif defined(ARDUINO_ADAFRUIT_FEATHER_RP2040_RFM)
  constexpr uint8_t ZONE_PINS[4] = {A1, A2, A3, 24};    // GPIO 27, 28, 29, 24: side by side on the header
  const char* const ZONE_PIN_NAMES[4] = {"A1", "A2", "A3", "D24"};
#else
  #error "ZONE_SW: no zone switch pins for this board (QT Py RP2040, Xiao RP2040 or Feather RP2040 RFM)"
#endif
#endif
// ZONE_BTN=1 builds (-DPUCK_ZONE_BUTTON), for the NeoPuck Lite: no zone switch. The zone is set with the board's
// BOOT button and kept in flash (EEPROM emulation, last flash sector); PUCK_ZONE is used until one is saved.
//   Within ZONE_BTN_WINDOW_MS of power-up or reset, hold BOOT for 2 s: the show light glows dim white (setup).
//   Let go, then tap BOOT once per zone (1-16; 13 = NON-DMX). Each tap flashes white; after a short pause the
//   puck blinks the count back (red, blue for 13). Hold BOOT 2 s to save: solid green, let go: three green flashes, restart
//   and plays the new zone code. Holding without tapping, or 60 s without a press, leaves the zone unchanged.
// (Holding BOOT while plugging in or pressing reset still enters the bootloader: start the hold after power-up.)
#ifdef PUCK_ZONE_BUTTON
#ifndef ARDUINO_ARCH_RP2040
  #error "ZONE_BTN: needs an RP2040 board (reads the BOOTSEL button)"
#endif
#ifdef PUCK_ZONE_SWITCH
  #error "ZONE_BTN and ZONE_SW: pick one way to set the zone"
#endif
#include <EEPROM.h>
constexpr uint8_t  ZONE_EE_MAGIC = 0x5A;         // byte 0: marks a saved zone; byte 1: the zone (1..16)
#ifndef ZONE_BTN_WINDOW_MS
#define ZONE_BTN_WINDOW_MS 15000                 // the hold must start this soon after boot (covers the zone code)
#endif
bool zoneSaved = false;
#endif
uint8_t ZONE = PUCK_ZONE;
uint8_t ZONE_CODE = 0xFF;          // raw switch code, 0xFF = no switch (build setting)
// Zone switch position C (code 0xC, would be zone 13) is reserved: NON-DMX mode (2026-12-15). The puck
// blinks 13 times in BLUE at boot (not red) to show it isn't a DMX zone, then stays dark and ignores show
// frames; the radio keeps receiving (stats logged). For bridge <-> puck protocol work: later the bridge
// sends standalone modes/colors/speeds to it. D, E, F may become similar positions (presets) later.
constexpr uint8_t NONDMX_CODE = 0xC;
bool nonDmx = false;

void readZone() {
#ifdef PUCK_ZONE_SWITCH
  for (uint8_t p : ZONE_PINS) pinMode(p, INPUT_PULLUP);
  delay(5);                        // let the pull-ups charge the wires
  uint8_t code = 0;
  for (int i = 0; i < 4; i++) if (digitalRead(ZONE_PINS[i]) == LOW) code |= 1 << i;
  ZONE_CODE = code;
  ZONE = code + 1;
  nonDmx = code == NONDMX_CODE;
#elif defined(PUCK_ZONE_BUTTON)
  EEPROM.begin(256);
  uint8_t z = EEPROM.read(1);
  zoneSaved = EEPROM.read(0) == ZONE_EE_MAGIC && z >= 1 && z <= 16;
  if (zoneSaved) ZONE = z;
  nonDmx = ZONE == NONDMX_CODE + 1;   // ZONE_CODE stays 0xFF: no switch
#endif
}
// Hard power cap: max total channel cost (capCost below; red at 255 costs 255). On the 3W NeoPixel
// 255 = ~1 W budget (protocol.md / CLAUDE.md): one color at full, or white at ~101 each.
// 765 = no cap: OK ONLY for small NeoPixels (on-board / breadboard).
// The external 3W NeoPixel MUST use 255 (or less). Build override: BUDGET=n tools/flash.sh ...
#ifndef PUCK_POWER_BUDGET
#define PUCK_POWER_BUDGET 765
#endif
#ifndef SHOW_PIXELS
#define SHOW_PIXELS 1   // (defined here too: the cap below needs it)
#endif
// PUCK_CAP_TOTAL (TOTAL=1): BUDGET is for ALL the show pixels together, split evenly (two chained 3W LEDs for a
// sphere: BUDGET=600 PIXELS=2 TOTAL=1 = 300 each, the same pack power as one LED at 600). Without it the budget
// applies to EACH pixel (the Jewel builds: PIXELS=7 BUDGET=765 = uncapped). Everything below works per pixel.
// PUCK_AUTO_PIXELS (AUTO2=1, needs BATT=1): one or two 3W LEDs, found at power-on (autoLedTest below); BUDGET is
// the total, split across the LEDs found. Until the test has run, two are assumed (the lower, safe per-LED cap).
#if defined(PUCK_AUTO_PIXELS) && !defined(PUCK_BATT_SENSE)
#error "AUTO2=1 needs BATT=1: the second LED is found from the pack voltage on A0"
#endif
#if defined(PUCK_CAP_TOTAL) || defined(PUCK_AUTO_PIXELS)
#define BUDGET_PER_PIXEL (PUCK_POWER_BUDGET / SHOW_PIXELS)
#else
#define BUDGET_PER_PIXEL PUCK_POWER_BUDGET
#endif
static_assert(BUDGET_PER_PIXEL <= 765, "POWER_BUDGET is a sum of three 0..255 channel costs");
#ifdef PUCK_AUTO_PIXELS
uint16_t POWER_BUDGET = BUDGET_PER_PIXEL;   // per LED; set at power-on from the number of LEDs found
uint8_t  showLeds = SHOW_PIXELS;            // LEDs assumed until the test has run
#else
constexpr uint16_t POWER_BUDGET = BUDGET_PER_PIXEL;
#endif
// Channel cost model, from a sweep of 44 colors on the 3W LED from 3xAA through the MiniBoost
// (firmware/tests/cap_sweep, test 2, 2026-12-05). Pack POWER adds up across channels (pack current
// doesn't: it climbs as the pack sags), and each channel is close to linear above a small threshold:
// power ~ k_c * (v - 17.7), with green and blue costing 0.934 and 0.917 of red. Fits every color with
// a channel >= 64 to within 4%. Normalized so red at 255 costs 255 (~925 mW from the pack), so at
// BUDGET=255 every color draws about the same: one channel at 255, white ~101 each, yellow ~140,140.
constexpr float CAP_V0 = 17.7f;
constexpr float CAP_W[3] = {255.0f / (255.0f - CAP_V0), 0.934f * 255.0f / (255.0f - CAP_V0),
                            0.917f * 255.0f / (255.0f - CAP_V0)};
inline float capCost(float r, float g, float b) {
  float v[3] = {r, g, b}, c = 0;
  for (int i = 0; i < 3; i++) if (v[i] > CAP_V0) c += CAP_W[i] * (v[i] - CAP_V0);
  return c;
}
// Scale factor (<= 1) that brings r,g,b down to cost == budget. Piecewise linear: solve with the
// channels above the threshold, then re-check which stay above it after scaling.
inline float capScale(float r, float g, float b, float budget) {
  float v[3] = {r, g, b}, s = 1.0f;
  for (int iter = 0; iter < 4; iter++) {
    float num = budget, den = 0;
    for (int i = 0; i < 3; i++) if (v[i] * s > CAP_V0) { num += CAP_W[i] * CAP_V0; den += CAP_W[i] * v[i]; }
    if (den <= 0) break;
    s = num / den;
  }
  return s < 1.0f ? s : 1.0f;
}

// ---- Sag limit (see header) ----
// Pack voltage source: the INA260 (battery side) if built in, else BATT=1 (-DPUCK_BATT_SENSE): the pack
// divider on A0 (carrier PCB: 1M/1M, ratio 2). Without either, the limit is off.
#if defined(PUCK_INA260) || defined(PUCK_BATT_SENSE)
  #define PUCK_SAG_LIMIT 1
#endif
#ifndef SAG_FRAC
#define SAG_FRAC 0.15f        // allowed drop under load, fraction of the resting voltage. Breadboard, ~3 ohm path:
#endif                        // 2026-12-06 the boost stalled at ~17% (3.80 -> 3.17 V; 9% was fine); 2026-12-05
                              // fresh cells ran at ~24% (4.2 -> 3.2 V). Retune on the carrier PCB (lower R).
#ifndef SAG_FLOOR_V
#define SAG_FLOOR_V 3.0f      // never load the pack below this (1.0 V/cell, NiMH or alkaline)
#endif
#ifndef BATT_DIVIDER
#define BATT_DIVIDER 2.0f     // A0 divider ratio (carrier and breadboard: 1M/1M)
#endif
#ifdef PUCK_BATT_SENSE
// A0 pack reading (average of 4 ADC reads every 10 ms). With the INA260 also built in, the INA260 drives the sag limit
// and A0 is only logged next to it, to check the divider + ADC against a reference.
float a0V = 0, a0MinV = 99;
#endif
// The limit is a learned power ceiling (same units as POWER_BUDGET), not a percentage, so it's remembered between
// cues: the first bright cue after boot overshoots for ~0.1 s while it learns, later ones start at the ceiling
// (a percentage reset to 100% whenever the LED went dim, so every jump to full flashed bright, then dropped).
float sagBudget = POWER_BUDGET, sagMinBudget = POWER_BUDGET;   // ceiling now; lowest this 1 s report
float restV = 0, packV = 0;                  // resting estimate (LED near dark), latest reading
// Settle time after the pack reading comes up (boot, or SW1 switched on): on the carrier, A0 starts low (the RP2040's
// reset pull-down, then C3 recharging through the 1M/1M divider, ~50 ms) and read as a deep sag, cutting the
// ceiling to 20 at every power-on (2026-12-14).
#ifndef SAG_SETTLE_MS
#define SAG_SETTLE_MS 300
#endif
// Called every 10 ms with a fresh pack reading and the LED's current drive cost.
void sagUpdate(float v, float cost) {
  packV = v;
  static uint32_t onSince = 0;                            // when the pack reading came up; 0 = off
  uint32_t t = millis();
  if (v < 1.0f) { onSince = 0; return; }                  // pack switched off (USB powering the board)
  if (!onSince) onSince = t ? t : 1;
  if (t - onSince < SAG_SETTLE_MS) return;                // reading still settling
  if (restV < 1.0f || v > restV) restV = v;               // first reading, or the pack recovered
  else if (cost < 20.0f) restV += (v - restV) * 0.05f;    // LED near dark: follow the pack down as it drains
  float vmin = max(SAG_FLOOR_V, restV * (1.0f - SAG_FRAC));
  // Over the floor: cut below what's drawn now. The pack voltage takes a while to respond (cells, 1000 uF), so a
  // shallow dip gets one cut per 100 ms (else it keeps cutting until the voltage catches up: 2026-12-06, a 1 mV dip
  // cut the ceiling 35%); a deep one (> 0.15 V under, e.g. a jump to full) is cut every 10 ms.
  // Only cut while the LED is drawing (cost >= 20): with it near dark, a dip isn't the LED's doing.
  static uint32_t lastCut = 0;
  if (v < vmin && cost >= 20.0f && (v < vmin - 0.15f || t - lastCut >= 100)) { sagBudget = min(sagBudget, cost) * 0.95f; lastCut = t; }
  else if (v < vmin) {}                                   // shallow dip, waiting for the last cut to take effect
  else if (v > vmin + 0.10f && cost >= 0.9f * sagBudget) sagBudget += 0.2f;   // pushing it with headroom: +20/s
  else sagBudget += 0.01f;                                // otherwise drift up very slowly (+1/s)
  sagBudget = constrain(sagBudget, 20.0f, (float)POWER_BUDGET);
  if (sagBudget < sagMinBudget) sagMinBudget = sagBudget;
}
constexpr float    DIMMER_GAMMA = 2.2f;
constexpr float    STROBE_FLASH_S = 0.030f;
constexpr uint32_t HOLD_MS = 2000, FADE_MS = 1000;
// Temporal dithering (default on): render at 1 kHz and alternate each channel between neighbouring
// 8-bit levels so the average is the exact fractional value. Smooths the bottom of slow fades
// (steps, and hue drift as channels round separately; test 2, 2026-12-05). Off for comparison:
// NODITHER=1 tools/flash.sh ... (-DPUCK_NO_DITHER).
#ifndef PUCK_NO_DITHER
#define PUCK_DITHER 1
#endif
#ifdef PUCK_DITHER
constexpr uint32_t RENDER_US = 1000;     // 1 kHz
constexpr uint16_t CAP_SLACK = 4;        // dithered channels can each sit up to 1 above their value (~1.07 cost each)
#else
constexpr uint32_t RENDER_US = 5000;     // 200 Hz
constexpr uint16_t CAP_SLACK = 0;
#endif
constexpr uint32_t GOOD_FPS = 18;
constexpr uint32_t OUTAGE_MS = 500;      // a gap longer than this counts as a dropout
constexpr uint32_t RESYNC_MS = 1000;     // after this long without packets, accept any sequence number
constexpr uint32_t RADIO_REINIT_MS = 10000;   // no packets this long: re-initialise the radio (no reset line)
constexpr int8_t   TX_POWER_DBM = 13;
constexpr uint32_t WDT_MS = 4000;   // watchdog: loop() normally runs every ~1 ms; RP2040 max 8.3 s
uint32_t radioReinits = 0, lastReinitMs = 0;
constexpr int8_t   SEQ_SLACK = 4;        // packets of timing slack when telling a bridge silence from radio loss

#if defined(ADAFRUIT_QTPY_M0)
  constexpr int SHOW_PIXEL_PIN = 6;              // external NeoPixel on TX/D6
  constexpr int STATUS_PIXEL_POWER = 12;         // variant.cpp: D12 = on-board NeoPixel power
  #define STATUS_ON_PIXEL 1
#elif defined(ARDUINO_ADAFRUIT_QTPY_RP2040)
  constexpr int SHOW_PIXEL_PIN = 20;             // external NeoPixel on the TX pad (GPIO20), same spot as the M0
  constexpr int STATUS_PIXEL_POWER = NEOPIXEL_POWER;   // GPIO11 = on-board NeoPixel power
  #define STATUS_ON_PIXEL 1
#elif defined(ARDUINO_SEEED_XIAO_RP2040)
  constexpr int SHOW_PIXEL_PIN = D6;             // external NeoPixel on D6/TX (GPIO0), same spot as the QT Py's TX
  constexpr int STATUS_PIXEL_POWER = NEOPIXEL_POWER;   // GPIO11 = on-board NeoPixel power
  #define STATUS_ON_PIXEL 1
#elif defined(ARDUINO_ADAFRUIT_FEATHER_RP2040_RFM) && defined(PUCK_EXT_LED)
  // Feather 3W puck (EXTLED=1): show LED on D5 (Pro - breadboard (Feather): via 330 ohm -> NeoRGB shifter -> 3W
  // NeoPixel), on-board NeoPixel (GPIO4, always powered: no power pin) is the status light. docs/hardware.md.
  // LEDPIN=<pin> (-DSHOW_PIN) moves the show LED: NeoPuck Lite uses LEDPIN=A1 (GPIO27, neater wiring; free because
  // the Lite sets its zone with BOOT, not the zone switch pins A1/A2/A3/D24).
  #ifndef SHOW_PIN
  #define SHOW_PIN 5
  #endif
  constexpr int SHOW_PIXEL_PIN = SHOW_PIN;
  #ifdef PUCK_ZONE_SWITCH
  static_assert(SHOW_PIN != A1 && SHOW_PIN != A2 && SHOW_PIN != A3 && SHOW_PIN != 24,
                "LEDPIN: that pin is a zone switch bit (A1/A2/A3/D24) in ZONE_SW builds");
  #endif
  constexpr int STATUS_PIXEL_POWER = -1;
  #define STATUS_ON_PIXEL 1
#else
  constexpr int SHOW_PIXEL_PIN = PIN_NEOPIXEL;   // Feather bench puck: on-board NeoPixel is the show light, D13 = status
#endif

uint8_t MY_BANK = 0;               // set in setup() once the zone is known

// Temporary level shifter: a WS2811 powered at 5 V placed before the show LED (NeoRGB #5888 or
// one spare NeoPixel) regenerates the data line at 5 V, but eats the first pixel's 3 bytes.
// SHIM_PIXELS = how many such pixels sit before the show LED; they're sent dark.
// tools/flash.sh: SHIM=1 tools/flash.sh xiaopuck ... (docs/hardware.md). 0 = 74AHCT125 or direct.
#ifndef SHIM_PIXELS
#define SHIM_PIXELS 0
#endif

// Show LED byte order: small NeoPixels are GRB; the 3W NeoPixel (#4544) is RGB (measured
// 2026-12-05 with firmware/tests/color_order). Build: RGB=1 tools/flash.sh ... (-DSHOW_RGB=1),
// or any Adafruit order, RGBW included: ORDER=GRBW tools/flash.sh ... (-DSHOW_NEO=NEO_GRBW).
// RGBW pixels get W = 0 (white is mixed from R+G+B, so the power cap still covers everything).
#if defined(SHOW_NEO)
constexpr neoPixelType SHOW_ORDER = SHOW_NEO;
#elif defined(SHOW_RGB)
constexpr neoPixelType SHOW_ORDER = NEO_RGB;
#else
constexpr neoPixelType SHOW_ORDER = NEO_GRB;
#endif
// Show light = SHOW_PIXELS identical pixels after the shim(s) (PIXELS=7 tools/flash.sh ...: a 7-pixel Jewel as a
// stand-in for a cluster of 5050s in place of the 3W LED), all set to the same color.
#ifndef SHOW_PIXELS
#define SHOW_PIXELS 1
#endif
// Byte offsets within one pixel, from Adafruit's neoPixelType encoding (W offset == R offset on 3-byte types).
constexpr uint8_t OFF_R = (SHOW_ORDER >> 4) & 3, OFF_G = (SHOW_ORDER >> 2) & 3, OFF_B = SHOW_ORDER & 3,
                  OFF_W = (SHOW_ORDER >> 6) & 3;
constexpr uint8_t SHOW_BPP = (OFF_W != OFF_R) ? 4 : 3;
// The shim is a 3-byte WS2811 and an RGBW show light is 4 bytes per pixel, so the strip is driven as raw bytes:
// a 3-byte strip long enough for everything (trailing bytes past the last pixel go nowhere).
constexpr uint16_t STRIP_BYTES = 3 * SHIM_PIXELS + SHOW_BPP * SHOW_PIXELS;
Adafruit_NeoPixel pixel((STRIP_BYTES + 2) / 3, SHOW_PIXEL_PIN, NEO_RGB + NEO_KHZ800);
#ifdef STATUS_ON_PIXEL
Adafruit_NeoPixel statusPixel(1, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);
#endif
SX1231 radio = puck::makeModule();   // SX1231 driver: also accepts chip revisions 0x21-0x23 (PuckProtocol.h)
volatile bool rxFlag = false;
volatile uint32_t irqCount = 0;    // DIO0 interrupts seen (diagnostic)
void onRx() { rxFlag = true; irqCount++; }
// IRQPOLL=1 (-DPUCK_IRQ_POLL): radio diagnostic for "solid red, nothing received". Every ~1 ms, read the radio's
// PayloadReady flag over SPI (so packets are caught even if the G0/DIO0 wire is broken) and sample the live RSSI.
// Once a second: DIO0 pin level, interrupts vs. packets found by polling, and the RSSI peak/floor. The bridge sends
// 40 frames/s, so a peak well above the floor (e.g. -40..-90 dBm vs ~-100) means RF is arriving.
#ifdef PUCK_IRQ_POLL
uint32_t polledPkts = 0;
float rssiPeak = -200, rssiFloor = 0;
#include <SPI.h>
// Read one RFM69 register directly (RadioLib keeps its register access protected). Same bus and CS as RadioLib.
uint8_t rfmReadReg(uint8_t reg) {
  SPI.beginTransaction(SPISettings(2000000, MSBFIRST, SPI_MODE0));
  digitalWrite(PIN_RFM_CS, LOW);
  SPI.transfer(reg & 0x7F);
  uint8_t v = SPI.transfer(0);
  digitalWrite(PIN_RFM_CS, HIGH);
  SPI.endTransaction();
  return v;
}
#endif

uint8_t frame[puck::FRAME_LEN];

// --- Received state + smoothing (index 0..3 = Dimmer, R, G, B) ---
float fromV[4] = {0}, toV[4] = {0};
uint32_t segStartMs = 0, segLenMs = 50;
uint8_t strobeRaw = 0;
float strobePhaseRx = 0;        // bridge's phase for our zone when the last packet was sent
uint32_t strobeRxUs = 0;        // when we handled that packet
uint8_t rawIn[puck::ZONE_BYTES] = {0};

bool haveFrame = false, haveSeq = false;
uint8_t lastSeq = 0;
uint32_t lastFrameMs = 0;

// --- Stats ---
uint8_t uid[8] = {0};                     // RP2040 flash unique ID (ping replies)
uint32_t totPings = 0, totReplies = 0;     // pings answered; other pucks' replies heard
bool stdSet = false;                 // NON-DMX: a color from the bridge is showing
uint8_t stdRGB[3] = {0, 0, 0};
uint32_t totGood = 0, totLost = 0, totCrc = 0, totBad = 0, totOther = 0;
uint32_t winGood = 0, winLost = 0, lastFps = 0;
float rssiSum = 0, rssiMin = 0;
// Session stats for range walks (since boot)
float sessRssiMin = 0;
uint32_t longestGapMs = 0, outages = 0, outageMs = 0, degradedSecs = 0;
uint32_t silences = 0, silentMs = 0;      // gaps where the bridge wasn't sending (not radio loss)
uint8_t outR = 0, outG = 0, outB = 0;

float smoothed(int i, uint32_t now) {
  float t = (float)(now - segStartMs) / segLenMs;
  if (t >= 1.0f) return toV[i];
  return fromV[i] + (toV[i] - fromV[i]) * t;
}

// Serial log with a full-size buffer: the SAMD core's Serial.printf truncates at ~80 chars.
void logf(const char* fmt, ...) {
  char buf[256];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(buf, sizeof(buf), fmt, ap);
  va_end(ap);
  Serial.print(buf);
}

// Status light: on-board NeoPixel (with color) on the QT Py, Xiao and Feather 3W puck (EXTLED=1); red D13 LED on the
// Feather bench puck, whose NeoPixel is the show light.
void setStatus(bool on, uint8_t r, uint8_t g, uint8_t b) {
#ifdef STATUS_ON_PIXEL
  static uint32_t last = 0xFFFFFFFF;
  uint32_t c = on ? statusPixel.Color(r, g, b) : 0;
  if (c != last) { statusPixel.setPixelColor(0, c); statusPixel.show(); last = c; }
#else
  (void)r; (void)g; (void)b;
  digitalWrite(LED_BUILTIN, on);
#endif
}

void setup() {
  readZone();
  readUid();
  MY_BANK = puck::bankOf(ZONE);
  pixel.begin();
  pixel.setBrightness(255);  // brightness handled explicitly below
  writeShow(0, 0, 0);   // dark until the zone code (a dim "alive" glow here read as an extra flash)


  Serial.begin(115200);
  // Wait (up to 3 s) for a serial monitor only when a computer is attached: on battery, boot straight on.
  // (USB enumerates within a few hundred ms, hence the 0.8 s grace before deciding there's no computer.)
  while (!Serial && millis() < 3000 && (millis() < 800 || usbHost())) {}
#ifdef STATUS_ON_PIXEL
  if (STATUS_PIXEL_POWER >= 0) { pinMode(STATUS_PIXEL_POWER, OUTPUT); digitalWrite(STATUS_PIXEL_POWER, HIGH); }
  statusPixel.begin();
#ifndef STATUS_BRIGHTNESS
#define STATUS_BRIGHTNESS 5   // on-board status NeoPixel, 0..255 (was 20 until 2026-12-15): STATUS=n in flash.sh
#endif
  statusPixel.setBrightness(STATUS_BRIGHTNESS);
#else
  pinMode(LED_BUILTIN, OUTPUT);
#endif

#ifdef PUCK_INA260
  INA_WIRE.begin();
  int16_t id = 0;
  inaOk = inaRead(0xFE, id) && id == 0x5449;   // manufacturer ID "TI"
  if (inaOk) {
    // Average 64 samples at 588 us conversions (~75 ms per reading): the WS2811's PWM makes
    // single samples jump between on and off current. 0x6000 reserved bits, AVG=011, VBUSCT=011,
    // ISHCT=011, MODE=111 (continuous current + voltage).
    INA_WIRE.beginTransmission(INA_ADDR);
    INA_WIRE.write(0x00); INA_WIRE.write(0x66); INA_WIRE.write(0xDF);
    inaOk = INA_WIRE.endTransmission() == 0;
  }
  logf("[puck] INA260: %s (id 0x%04X), trip at %d mA, power budget %u\n",
       inaOk ? "OK" : "NOT FOUND - show LED stays dark", (uint16_t)id, INA_TRIP_MA, POWER_BUDGET);
#endif
  int16_t s = puck::startRadio(radio, TX_POWER_DBM);   // waits out power-on reset, retries
#ifdef PUCK_ZONE_SWITCH
  logf("[puck] zone switch code %X (%s=%u %s=%u %s=%u %s=%u grounded) -> zone %u\n", ZONE_CODE,
       ZONE_PIN_NAMES[0], ZONE_CODE & 1, ZONE_PIN_NAMES[1], (ZONE_CODE >> 1) & 1,
       ZONE_PIN_NAMES[2], (ZONE_CODE >> 2) & 1, ZONE_PIN_NAMES[3], (ZONE_CODE >> 3) & 1, ZONE);
#elif defined(PUCK_ZONE_BUTTON)
  logf("[puck] zone %u %s; to change it, hold BOOT 2 s within %u s of power-up\n", ZONE,
       zoneSaved ? "saved with the BOOT button" : "from the build (none saved yet)", ZONE_BTN_WINDOW_MS / 1000);
#else
  logf("[puck] zone %u from the build (no zone switch: ZONE_SW=1 to read it)\n", ZONE);
#endif
  logf("[puck] show light: %u pixel(s), power cap %u per pixel%s\n", SHOW_PIXELS, POWER_BUDGET,
#if defined(PUCK_AUTO_PIXELS)
       " (AUTO2: two LEDs assumed until the power-on LED test)");
#elif defined(PUCK_CAP_TOTAL)
       " (BUDGET split across all of them)");
#else
       "");
#endif
  logf("[puck] unique ID %02X%02X%02X%02X%02X%02X%02X%02X\n", uid[0], uid[1], uid[2], uid[3], uid[4], uid[5], uid[6], uid[7]);
  if (nonDmx) logf("[puck] zone 13 (switch position %X) = NON-DMX mode: 13 blue blinks, then dark; show frames are received "
                  "and counted but ignored\n", NONDMX_CODE);
  logf("[puck] zone %u (bank %u, DMX ch %u-%u), radio init: %s (%d)\n",
                ZONE, MY_BANK, puck::dmxZoneStart(ZONE), puck::dmxZoneStart(ZONE) + puck::DMX_FOOTPRINT - 1,
                s == RADIOLIB_ERR_NONE ? "OK" : "FAIL", s);
  // Still failing: keep retrying every 0.5 s with a fast blink (QT Py: magenta) rather than hang. A radio that
  // never answers (no reset line) needs a power cycle.
  while (s != RADIOLIB_ERR_NONE) {
    uint32_t t0 = millis();
    while (millis() - t0 < 500) { setStatus((millis() / 100) % 2, 255, 0, 255); delay(10); }
    if ((s = puck::beginRadio(radio, TX_POWER_DBM)) == RADIOLIB_ERR_NONE) logf("[puck] radio init OK on a later retry\n");
  }

  radio.setIrqAction(onRx);
  radio.startReceive();
#ifdef ARDUINO_ARCH_RP2040
  if (watchdog_caused_reboot()) logf("[puck] RESET BY WATCHDOG: the loop hung (brownout?); LED was blanked at boot\n");
  rp2040.wdt_begin(WDT_MS);   // fed at the top of loop()
#endif
#ifdef PUCK_BATT_SENSE
  analogReadResolution(12);   // A0 reading scales by 4095
#endif
}

// ---- Boot zone code (see header) ----
constexpr uint8_t  BOOT_LEVEL = 80;                       // blink brightness (red channel)
constexpr uint32_t BOOT_LEAD_MS = 400, BOOT_BLINK_MS = 600, BOOT_ON_MS = 150, BOOT_TAIL_MS = 600;   // blink = 150 on / 450 off: short flashes, easy to count
// count = zone (zone 16 takes ~11 s); ZONE is set at the top of setup(), before these are used
#define ZONE_BLINKS  ((uint32_t)ZONE)
#define BOOT_CODE_MS (BOOT_LEAD_MS + ZONE_BLINKS * BOOT_BLINK_MS + BOOT_TAIL_MS)

uint8_t r0 = 1, g0 = 1, b0 = 1;   // last color written to the show light

void writeShow(uint8_t r, uint8_t g, uint8_t b) {
  // Power cap here too, so the boot code obeys it.
  if (capCost(r, g, b) > POWER_BUDGET + CAP_SLACK) { float s = capScale(r, g, b, POWER_BUDGET); r = r * s; g = g * s; b = b * s; }
#ifdef PUCK_INA260
  if (!inaOk || inaTripped || inaCutoff) r = g = b = 0;
#endif
  // Resend unchanged colors every 100 ms anyway: an LED that powers up after the board (battery
  // switched on with USB already powering the QT Py) otherwise keeps its power-on state until
  // the color changes (seen 2026-12-05: dark, or lit after a cutoff).
  static uint32_t lastSend = 0;
  uint32_t t = millis();
  if (r == r0 && g == g0 && b == b0 && t - lastSend < 100) return;
  uint8_t* buf = pixel.getPixels();
  memset(buf, 0, pixel.numPixels() * 3);   // shims dark, W = 0
  for (uint16_t i = 0; i < SHOW_PIXELS; i++) {
    uint8_t* px = buf + 3 * SHIM_PIXELS + i * SHOW_BPP;
    px[OFF_R] = r; px[OFF_G] = g; px[OFF_B] = b;
  }
  pixel.show();
  r0 = r; g0 = g; b0 = b; lastSend = t;
}

// level 0..1 of the boot red (blue in NON-DMX mode).
void showBoot(float level) {
  uint8_t v = (uint8_t)(level * BOOT_LEVEL + 0.5f);
  if (level > 0 && v == 0) v = 1;
  if (nonDmx) writeShow(0, 0, v);
  else        writeShow(v, 0, 0);
}

#ifdef PUCK_AUTO_PIXELS
// ---- Second-LED test (AUTO2=1) ----
// WS2811s only receive, so the puck can't ask how many LEDs are chained. Instead, once the pack reading has settled
// (power-on, or SW1 switched on with USB already in), it reads the pack with both LEDs dark, then with only the
// SECOND LED lit YELLOW for 150 ms (yellow so it can't be mistaken for the red zone-code blinks; ~0.9 W, the cost of
// red 255), then dark again. One LED: that data goes nowhere and the pack doesn't move. Two: the pack dips (~45 mV
// measured on carrier 4, fresh NiMH). The dip is the yellow reading against the AVERAGE of the dark readings before
// and after it, which cancels a slowly drifting pack. Both LEDs are held dark from the moment the pack comes up:
// with SW1 switched on mid-show the LEDs were lit until the test, and the pack, still recovering, ROSE during it
// (2026-12-21: -126 and -61 mV "dips" with two LEDs, read as one). It also waits for the pack reading to stop
// moving (A0's 1M/1M + 100 nF filter charges for ~50 ms after SW1 on), not just a fixed time. (A wrap bug, now - autoT0
// with autoT0 = now | 1, once started the test the instant the pack came up: readings 3.25 -> 3.77 -> 3.90 V while
// the filter charged.) The zone code waits for the result. Runs again whenever the pack is switched back on; while it's off (USB only)
// the LEDs have no power, and the safe two-LED cap stays in place.
constexpr uint32_t AUTO_SETTLE_MS = 300, AUTO_BASE_MS = 100, AUTO_LOAD_MS = 150, AUTO_MEASURE_MS = 80, AUTO_POST_MS = 150;
constexpr uint32_t AUTO_STABLE_MS = 100;     // the reading counts as settled after two steps this long ...
constexpr float    AUTO_STABLE_V = 0.005f;   // ... that each moved less than this
constexpr uint32_t AUTO_MAX_WAIT_MS = 3000;  // never settled: skip the test, keep the two-LED cap
constexpr uint32_t AUTO_GIVE_UP_MS = 1500;   // no pack by then (USB only): show the zone code anyway
constexpr float    AUTO_DROP_V = 0.030f;     // dip that means a second LED is there
enum AutoState : uint8_t { AUTO_WAIT, AUTO_BASE, AUTO_LOAD, AUTO_POST, AUTO_DONE };
AutoState autoState = AUTO_WAIT;
uint32_t autoT0 = 0;                         // when this state began (AUTO_WAIT: when the pack came up; 0 = off)
float    autoBaseSum = 0, autoLoadSum = 0, autoPostSum = 0, autoDropMv = 0;
uint16_t autoBaseN = 0, autoLoadN = 0, autoPostN = 0;
uint32_t autoSettleMs = 0;                   // how long the pack reading took to settle (logged)
bool     autoTested = false;                 // a test has finished since boot

// First LED dark, second LED r,g,b (no data reaches it if it isn't there).
void autoWritePixels(uint8_t r, uint8_t g, uint8_t b) {
  uint8_t* buf = pixel.getPixels();
  memset(buf, 0, pixel.numPixels() * 3);
  uint8_t* px = buf + 3 * SHIM_PIXELS + SHOW_BPP;   // pixel 2
  px[OFF_R] = r; px[OFF_G] = g; px[OFF_B] = b;
  pixel.show();
  r0 = g0 = b0 = 1;   // makes the next writeShow() send; the sag limit sees this as dark (cost 0)
}

// The test owns the show light from the moment the pack comes up (held dark) until its result.
bool autoLedTestRunning() { return (autoState == AUTO_WAIT && autoT0) || autoState == AUTO_BASE || autoState == AUTO_LOAD || autoState == AUTO_POST; }
// The zone code may start: the test is done, or there's been no pack to test with.
bool autoLedReady(uint32_t nowMs) {
  return autoTested || (nowMs >= AUTO_GIVE_UP_MS && !autoT0) || nowMs >= AUTO_SETTLE_MS + AUTO_MAX_WAIT_MS + 1000;
}

// Called every 10 ms with a fresh A0 pack reading.
void autoLedSample(float v, uint32_t now) {
  if (v < 1.0f) {                                              // pack off: test again when it comes back
    autoState = AUTO_WAIT; autoT0 = 0;
    return;
  }
  switch (autoState) {
    case AUTO_WAIT: {                                          // pack up: LEDs dark until the reading settles
      static float lastV = 0; static uint32_t lastStep = 0; static uint8_t still = 0;
      if (!autoT0) { autoT0 = now ? now : 1; lastV = v; lastStep = now; still = 0; }   // (not now | 1: that can be
                                                                                    // 1 ms ahead, and now - autoT0 wraps)
      if ((now - autoT0) % 100 < 10) autoWritePixels(0, 0, 0);  // resent: an LED powering up may come up lit
      if (now - lastStep >= AUTO_STABLE_MS) {
        still = fabsf(v - lastV) < AUTO_STABLE_V ? still + 1 : 0;
        lastV = v; lastStep = now;
      }
      if (now - autoT0 >= AUTO_SETTLE_MS + AUTO_MAX_WAIT_MS) {
        autoState = AUTO_DONE; autoTested = true;
        showLeds = SHOW_PIXELS; POWER_BUDGET = BUDGET_PER_PIXEL; sagBudget = sagMinBudget = POWER_BUDGET;   // safe cap
        logf("[puck] show LEDs: pack reading never settled (%.3f V after %lu ms): test skipped, cap stays %u per LED\n",
             v, now - autoT0, POWER_BUDGET);
        break;
      }
      if (now - autoT0 >= AUTO_SETTLE_MS && still >= 2) {
        autoSettleMs = now - autoT0;
        autoState = AUTO_BASE; autoT0 = now; autoBaseSum = 0; autoBaseN = 0;
        autoWritePixels(0, 0, 0);
      }
      break;
    }
    case AUTO_BASE:                                            // dark; read the second half
      if (now - autoT0 >= AUTO_BASE_MS / 2) { autoBaseSum += v; autoBaseN++; }
      if (now - autoT0 >= AUTO_BASE_MS) {
        autoState = AUTO_LOAD; autoT0 = now; autoLoadSum = 0; autoLoadN = 0;
        float y = capScale(255, 255, 0, min(255.0f, (float)BUDGET_PER_PIXEL));   // yellow, ~red 255's power
        autoWritePixels((uint8_t)(255 * y), (uint8_t)(255 * y), 0);
      }
      break;
    case AUTO_LOAD:                                            // second LED yellow; read the last 80 ms
      if (now - autoT0 >= AUTO_LOAD_MS - AUTO_MEASURE_MS) { autoLoadSum += v; autoLoadN++; }
      if (now - autoT0 >= AUTO_LOAD_MS) {
        autoState = AUTO_POST; autoT0 = now; autoPostSum = 0; autoPostN = 0;
        autoWritePixels(0, 0, 0);
      }
      break;
    case AUTO_POST:                                            // dark again; read the last 80 ms
      if (now - autoT0 >= AUTO_POST_MS - AUTO_MEASURE_MS) { autoPostSum += v; autoPostN++; }
      if (now - autoT0 >= AUTO_POST_MS) {
        float pre = autoBaseSum / (autoBaseN ? autoBaseN : 1), load = autoLoadSum / (autoLoadN ? autoLoadN : 1);
        float post = autoPostSum / (autoPostN ? autoPostN : 1), base = (pre + post) / 2.0f;
        autoDropMv = (base - load) * 1000.0f;
        showLeds = (base - load) >= AUTO_DROP_V ? 2 : 1;
        POWER_BUDGET = min(765, PUCK_POWER_BUDGET / showLeds);
        sagBudget = sagMinBudget = POWER_BUDGET;
        autoState = AUTO_DONE; autoTested = true;
        logf("[puck] show LEDs: %u found (pack dark %.3f V, LED 2 yellow %.3f V, dark again %.3f V: dip %.0f mV, "
             "threshold %.0f; settled after %lu ms) -> cap %u per LED (BUDGET %u total)\n", showLeds, pre, load, post,
             autoDropMv, AUTO_DROP_V * 1000.0f, autoSettleMs, POWER_BUDGET, PUCK_POWER_BUDGET);
      }
      break;
    case AUTO_DONE:
      break;
  }
}
#endif

// NON-DMX: the bridge's color, under the power cap (and the sag ceiling when lower), like show output.
void showStandalone() {
  float limit = POWER_BUDGET;
#ifdef PUCK_SAG_LIMIT
  if (sagBudget < limit) limit = sagBudget;
#endif
  float r = stdRGB[0], g = stdRGB[1], b = stdRGB[2];
  if (capCost(r, g, b) > limit) { float k = capScale(r, g, b, limit); r *= k; g *= k; b *= k; }
  outR = (uint8_t)(r + 0.5f); outG = (uint8_t)(g + 0.5f); outB = (uint8_t)(b + 0.5f);
  writeShow(outR, outG, outB);
}

// True while the boot indication owns the show light: the zone code (once, from the first call),
// then dark until the first packet arrives.
bool renderBoot(uint32_t nowMs) {
  static uint32_t startMs = 0;
#ifdef PUCK_AUTO_PIXELS
  if (!startMs && !autoLedReady(nowMs)) { showBoot(0.0f); return true; }   // dark until the LED count is known
#endif
  if (!startMs) startMs = nowMs | 1;
  uint32_t t = nowMs - startMs;
  if (t < BOOT_CODE_MS) {
    bool on = t >= BOOT_LEAD_MS && t < BOOT_LEAD_MS + ZONE_BLINKS * BOOT_BLINK_MS
              && (t - BOOT_LEAD_MS) % BOOT_BLINK_MS < BOOT_ON_MS;
    showBoot(on ? 1.0f : 0.0f);
    return true;
  }
#ifdef PUCK_HOLD_R
  return false;                                            // rundown test: no wait for the radio
#endif
  if (haveFrame && !nonDmx) return false;                  // NON-DMX: show frames never drive the LED
  if (nonDmx && stdSet) { showStandalone(); return true; }  // NON-DMX: the color the bridge sent
  showBoot(0.0f);                                          // dark: pucks may be on before the bridge
  return true;
}

// ---- BOOT-button zone setup (ZONE_BTN=1, see the zone notes at the top) ----
#ifdef PUCK_ZONE_BUTTON
constexpr uint32_t ZB_HOLD_MS = 2000, ZB_PAUSE_MS = 1200, ZB_IDLE_MS = 60000, ZB_POLL_MS = 20;
constexpr uint8_t  ZB_GLOW = 12, ZB_TAP = 80;            // setup glow / tap flash (white, each channel)

// BOOTSEL is read by briefly switching off the flash chip select, so poll it at most every ZB_POLL_MS
// (that also debounces it). Feeds the watchdog: setup blocks loop().
bool zbPressed() {
  static uint32_t last = 0;
  static bool state = false;
  rp2040.wdt_reset();
  uint32_t now = millis();
  if (now - last >= ZB_POLL_MS) { last = now; state = BOOTSEL; }
  return state;
}

// Wait up to ms with the light at (r, g, b). Returns true as soon as BOOT is pressed.
bool zbShowFor(uint32_t ms, uint8_t r, uint8_t g, uint8_t b) {
  uint32_t t0 = millis();
  while (millis() - t0 < ms) { writeShow(r, g, b); if (zbPressed()) return true; delay(1); }
  return false;
}

// Show (r, g, b) for ms regardless of the button (save confirmation).
void zbFlash(uint32_t ms, uint8_t r, uint8_t g, uint8_t b) {
  uint32_t t0 = millis();
  while (millis() - t0 < ms) { writeShow(r, g, b); rp2040.wdt_reset(); delay(1); }
}

// Blink n back: red, blue for zone 13 (NON-DMX), same timing as the boot code. Stops if BOOT is pressed.
void zbBlinkCount(uint8_t n) {
  bool blue = n == NONDMX_CODE + 1;
  if (zbShowFor(BOOT_LEAD_MS, 0, 0, 0)) return;
  for (uint8_t i = 0; i < n; i++) {
    if (zbShowFor(BOOT_ON_MS, blue ? 0 : BOOT_LEVEL, 0, blue ? BOOT_LEVEL : 0)) return;
    if (zbShowFor(BOOT_BLINK_MS - BOOT_ON_MS, 0, 0, 0)) return;
  }
}

void zoneSetup() {
  logf("[puck] zone setup: tap BOOT once per zone (1-16), then hold 2 s to save\n");
  setStatus(false, 0, 0, 0);
  while (zbPressed()) writeShow(ZB_GLOW, ZB_GLOW, ZB_GLOW);   // wait for the entry hold to end
  uint8_t count = 0;
  bool echoed = true;                                          // count already blinked back
  uint32_t idleMs = millis();
  for (;;) {
    writeShow(ZB_GLOW, ZB_GLOW, ZB_GLOW);
    if (zbPressed()) {
      uint32_t t0 = millis();
      while (zbPressed() && millis() - t0 < ZB_HOLD_MS) writeShow(ZB_TAP, ZB_TAP, ZB_TAP);
      if (zbPressed()) {                                       // held 2 s: save (or cancel) and restart
        if (count) {
          EEPROM.write(0, ZONE_EE_MAGIC); EEPROM.write(1, count); EEPROM.commit();
          logf("[puck] zone %u saved, restarting\n", count);
          while (zbPressed()) writeShow(0, BOOT_LEVEL, 0);     // solid green while still held: saved, let go
          for (int i = 0; i < 3; i++) { zbFlash(150, 0, BOOT_LEVEL, 0); zbFlash(150, 0, 0, 0); }
        } else {
          logf("[puck] zone setup cancelled (no taps), zone %u unchanged\n", ZONE);
          while (zbPressed()) writeShow(0, 0, 0);
          zbFlash(600, 0, 0, 0);
        }
        rp2040.reboot();
      }
      count = count % 16 + 1;                                  // tap
      echoed = false;
      idleMs = millis();
      logf("[puck] zone setup: %u\n", count);
    } else if (!echoed && millis() - idleMs >= ZB_PAUSE_MS) {
      zbBlinkCount(count);
      echoed = true;
      idleMs = millis();
    } else if (millis() - idleMs >= ZB_IDLE_MS) {
      logf("[puck] zone setup timed out, zone %u unchanged\n", ZONE);
      writeShow(0, 0, 0);
      rp2040.reboot();
    }
    delay(1);
  }
}

// Called from loop() in the first ZONE_BTN_WINDOW_MS: a 2 s hold of BOOT enters setup.
void checkZoneButton(uint32_t now) {
  static uint32_t downMs = 0;
  static uint32_t last = 0;
  if (now - last < ZB_POLL_MS) return;
  last = now;
  if (!BOOTSEL) { downMs = 0; return; }
  if (!downMs) downMs = now | 1;
  else if (now - downMs >= ZB_HOLD_MS) zoneSetup();            // doesn't return
}
#endif

// ---- Reply to a ping (first round trip, 2026-12-15; PuckProtocol.h / docs/protocol.md) ----

void readUid() {
#ifdef ARDUINO_ARCH_RP2040
  pico_unique_board_id_t id;
  pico_get_unique_board_id(&id);
  memcpy(uid, id.id, 8);
#endif
}

void sendReply(uint8_t seq, float rssi, uint8_t extraFlags = 0) {
  static uint8_t r[puck::FRAME_LEN];
  puck::beginReply(r, seq);
  memcpy(r + puck::OFF_R_UID, uid, 8);
  r[puck::OFF_R_ZONE] = ZONE;
  r[puck::OFF_R_CODE] = ZONE_CODE;
  uint8_t flags = (nonDmx ? puck::RFLAG_NONDMX : 0) | extraFlags;
#ifdef PUCK_BATT_SENSE
  if (a0V > 1.0f) { flags |= puck::RFLAG_BATT; puck::putU16(r + puck::OFF_R_BATT_MV, (uint16_t)(a0V * 1000.0f + 0.5f)); }
#endif
  r[puck::OFF_R_FLAGS] = flags;
  r[puck::OFF_R_PING_RSSI] = (uint8_t)(int8_t)constrain(lroundf(rssi), -128, 127);
  puck::putU32(r + puck::OFF_R_UPTIME_S, millis() / 1000);
  puck::putU32(r + puck::OFF_R_GOOD, totGood);
  puck::putU32(r + puck::OFF_R_LOST, totLost);
  uint32_t t0 = micros();
  int16_t s = radio.transmit(r, puck::FRAME_LEN);   // ~5 ms; DIO0 fires "packet sent" on the way
  rxFlag = false;                                    // ...which isn't a received packet
  radio.startReceive();
  totPings++;
  logf("[puck] %s seq %u (RSSI %.0f dBm): reply %s in %lu us\n", extraFlags ? "command" : "ping", seq, rssi,
       s == RADIOLIB_ERR_NONE ? "sent" : "TX FAILED", micros() - t0);
}

// ---- Bridge -> puck commands (PuckProtocol.h). Only the addressed puck answers. ----
uint8_t lastCmdSeq = 0; bool haveCmdSeq = false;

void handleCommand(float rssi) {
  if (memcmp(frame + puck::OFF_C_UID, uid, 8) != 0) return;          // for another puck
  uint8_t seq = frame[puck::OFF_SEQ], op = frame[puck::OFF_C_OP];
  const uint8_t* a = frame + puck::OFF_C_ARG;
  bool repeat = haveCmdSeq && seq == lastCmdSeq;                     // bridge resent: our ack was lost
  haveCmdSeq = true; lastCmdSeq = seq;
  uint8_t fl = puck::RFLAG_ACK;
  if (op == puck::OP_SET_COLOR && nonDmx) {
    stdRGB[0] = a[0]; stdRGB[1] = a[1]; stdRGB[2] = a[2]; stdSet = true;
  } else {
    fl |= puck::RFLAG_REFUSED;                                       // DMX zone, or an unknown opcode
  }
  sendReply(seq, rssi, fl);
  logf("[puck] command seq %u op %u (%u,%u,%u)%s: %s\n", seq, op, a[0], a[1], a[2], repeat ? " (resent)" : "",
       (fl & puck::RFLAG_REFUSED) ? (nonDmx ? "unknown opcode, refused" : "refused: DMX zone, not NON-DMX") : "color set");
}

void handlePacket() {
  float rssi = radio.getRSSI();   // read while still in RX (readData switches the radio to standby). Reads 0 dBm when very close to the bridge (receiver overload)
  int16_t s = radio.readData(frame, puck::FRAME_LEN);
  radio.startReceive();

  if (s == RADIOLIB_ERR_CRC_MISMATCH) { totCrc++; return; }
  if (s == RADIOLIB_ERR_NONE && puck::isReply(frame)) { totReplies++; return; }   // another puck's reply
  if (s == RADIOLIB_ERR_NONE && puck::isCommand(frame)) { handleCommand(rssi); return; }
  if (s != RADIOLIB_ERR_NONE || !puck::frameValid(frame)) { totBad++; return; }
  // Ping (any bank): NON-DMX pucks answer right away (the bridge listens until its next send slot).
  if (puck::frameCmd(frame) == puck::CMD_PING && nonDmx) sendReply(frame[puck::OFF_SEQ], rssi);
  if (puck::frameBank(frame) != MY_BANK) { totOther++; return; }   // other bank: not for us

  uint32_t now = millis();
  uint32_t sinceLast = haveFrame ? now - lastFrameMs : 0;
  uint8_t seq = frame[puck::OFF_SEQ];
  bool bridgeSilent = false;
  if (haveSeq) {
    uint8_t gap = (uint8_t)(seq - lastSeq);
    if (sinceLast >= RESYNC_MS) {
      // Long gap: either we missed packets the bridge kept sending, or the bridge wasn't sending
      // (DMX lost, rebooted). Its sequence only advances when it sends, so compare the sequence
      // gap (mod 256) with the packets it would have sent in that time (one per bank per 50 ms).
      uint32_t expect = sinceLast / 50;
      int8_t diff = (int8_t)(uint8_t)(gap - (uint8_t)expect);
      if (diff >= -SEQ_SLACK && diff <= SEQ_SLACK) {
        uint32_t est = expect ? expect - 1 : 0;   // bridge kept sending: real loss
        totLost += est; winLost += est;
      } else {
        bridgeSilent = true;                      // not a radio loss: don't count it
        silences++; silentMs += sinceLast;
      }
    } else {
      if (gap == 0 || gap >= 128) return;         // duplicate or old
      totLost += gap - 1; winLost += gap - 1;
    }
  }
  haveSeq = true;
  lastSeq = seq;

  if (!bridgeSilent) {
    if (sinceLast > longestGapMs) longestGapMs = sinceLast;
    if (sinceLast > OUTAGE_MS) { outages++; outageMs += sinceLast; }
  }
  uint8_t cmd = puck::frameCmd(frame);
  if (cmd == puck::CMD_SHOW || cmd == puck::CMD_PING) {   // a ping carries the bank's show data too
    const uint8_t* z = puck::zoneData(frame, ZONE);
    memcpy(rawIn, z, puck::ZONE_BYTES);
    // New smoothing segment: glide from where we are now to the new values over one frame interval.
    uint32_t interval = haveFrame ? now - lastFrameMs : 0;
    for (int i = 0; i < 4; i++) {
      fromV[i] = haveFrame ? smoothed(i, now) : z[i];
      toV[i] = z[i];
    }
    segStartMs = now;
    segLenMs = interval < 30 ? 30 : interval > 100 ? 100 : interval;
    strobeRaw = z[puck::CH_STROBE];
    strobePhaseRx = puck::zoneStrobePhase(frame, ZONE);
    strobeRxUs = micros();
  }

  haveFrame = true;
  lastFrameMs = now;
  totGood++; winGood++;
  rssiSum += rssi;
  if (winGood == 1 || rssi < rssiMin) rssiMin = rssi;
  if (totGood == 1 || rssi < sessRssiMin) sessRssiMin = rssi;
}

void render(uint32_t nowMs, uint32_t nowUs) {
#ifdef PUCK_AUTO_PIXELS
  if (autoLedTestRunning()) return;   // the second-LED test owns the show light (~0.25 s)
#endif
  if (renderBoot(nowMs)) return;   // zone code, then dark until the first packet

  // Strobe gate
  float gate = 1.0f;
  float hz = puck::strobeHz(strobeRaw);
  if (hz > 0.0f) {
    float phase = strobePhaseRx + (nowUs - strobeRxUs) * 1e-6f * hz;   // bridge phase, carried forward
    phase -= (int)phase;
    float onFrac = STROBE_FLASH_S * hz; if (onFrac > 0.5f) onFrac = 0.5f;
    gate = phase < onFrac ? 1.0f : 0.0f;
  }

  // Failsafe fade
  uint32_t age = nowMs - lastFrameMs;
  float fail = 1.0f;
  if (age > HOLD_MS) fail = age >= HOLD_MS + FADE_MS ? 0.0f : 1.0f - (float)(age - HOLD_MS) / FADE_MS;

  float dim = powf(smoothed(0, nowMs) / 255.0f, DIMMER_GAMMA);
  // Power limit = the cap, or the learned sag ceiling when lower. It SCALES the color at full dimmer down to fit,
  // then the dimmer curve applies, so 100% is the brightest allowed and the curve keeps its shape over the whole
  // fader. (It used to clip after the curve: a color over the limit topped out partway up and the rest of the
  // fader did nothing; 2026-12-06, 100% looked ~10% brighter than 75%.) Hue kept either way.
  float limit = POWER_BUDGET;
#ifdef PUCK_SAG_LIMIT
  if (sagBudget < limit) limit = sagBudget;
#endif
  float cr = smoothed(1, nowMs), cg = smoothed(2, nowMs), cb = smoothed(3, nowMs);
#ifdef PUCK_HOLD_R
  cr = HOLD_RGB[0]; cg = HOLD_RGB[1]; cb = HOLD_RGB[2]; dim = gate = fail = 1.0f;   // rundown: full, steady
#endif
  if (capCost(cr, cg, cb) > limit) { float s = capScale(cr, cg, cb, limit); cr *= s; cg *= s; cb *= s; }
  float k = dim * gate * fail;
  float r = cr * k, g = cg * k, b = cb * k;
  outR = (uint8_t)(r + 0.5f);
  outG = (uint8_t)(g + 0.5f);
  outB = (uint8_t)(b + 0.5f);

#ifdef LOG_LOW_END
  // Fade test: log every output change at the bottom of the range (steps / hue drift near black).
  static uint8_t lr = 255, lg = 255, lb = 255;
  if ((outR != lr || outG != lg || outB != lb) && max(outR, max(outG, outB)) <= LOG_LOW_END) {
    logf("[low] t=%lu ms dimmer %.1f -> out %u,%u,%u (exact %.2f,%.2f,%.2f)\n", nowMs, smoothed(0, nowMs),
         outR, outG, outB, r, g, b);
  }
  lr = outR; lg = outG; lb = outB;
#endif
#ifdef PUCK_DITHER
  // First-order error feedback per channel: output floor(accumulated), keep the remainder.
  static float acc[3] = {0, 0, 0};
  float want[3] = {r, g, b};
  uint8_t o[3];
  for (int i = 0; i < 3; i++) {
    acc[i] += want[i];
    float f = floorf(acc[i]);
    if (f > 255.0f) f = 255.0f;
    if (f < 0.0f) f = 0.0f;
    o[i] = (uint8_t)f;
    acc[i] -= f;
  }
  writeShow(o[0], o[1], o[2]);
#else
  writeShow(outR, outG, outB);
#endif
}

void updateStatusLed(uint32_t now) {
  bool signal = haveFrame && (now - lastFrameMs) < 500;
  if (!signal)                  setStatus(true, 255, 0, 0);                    // solid = no signal
  else if (lastFps >= GOOD_FPS) setStatus((now % 1000) < 80, 0, 255, 0);       // 1 Hz blip = good
  else                          setStatus((now % 200) < 100, 255, 120, 0);     // 5 Hz = losing packets
}

// Re-initialise the radio (settings, receive mode). Used when it stops answering or goes quiet: without a reset
// line this is the only recovery short of a power cycle. Costs a few ms; nothing is lost if nothing is arriving.
void reinitRadio(const char* why, uint32_t now) {
  int16_t s = puck::beginRadio(radio, TX_POWER_DBM);
  if (s == RADIOLIB_ERR_NONE) { radio.setIrqAction(onRx); radio.startReceive(); }
  radioReinits++;
  lastReinitMs = now;
  logf("[puck] radio re-init (%s): %s (%d), %lu since boot\n", why, s == RADIOLIB_ERR_NONE ? "OK" : "FAIL", s,
       radioReinits);
}

void loop() {
#ifdef ARDUINO_ARCH_RP2040
  rp2040.wdt_reset();
#endif
#ifdef PUCK_ZONE_BUTTON
  if (millis() < ZONE_BTN_WINDOW_MS) checkZoneButton(millis());
#endif
#ifdef PUCK_IRQ_POLL
  static uint32_t lastPollUs = 0;
  if (micros() - lastPollUs >= 1000) {
    lastPollUs = micros();
    float rs = radio.getRSSI();
    if (rs > rssiPeak) rssiPeak = rs;
    if (rs < rssiFloor) rssiFloor = rs;
    if (!rxFlag && (rfmReadReg(RADIOLIB_RF69_REG_IRQ_FLAGS_2) & RADIOLIB_RF69_IRQ_PAYLOAD_READY)) {
      polledPkts++; rxFlag = true;   // a packet the interrupt didn't report
    }
  }
#endif
  if (rxFlag) { rxFlag = false; handlePacket(); }

  static uint32_t lastRenderUs = micros();
  uint32_t nowUs = micros();
  if (nowUs - lastRenderUs >= RENDER_US) {
    lastRenderUs = nowUs;
    render(millis(), nowUs);
  }

  uint32_t now = millis();
  updateStatusLed(now);

#ifdef PUCK_BATT_SENSE
  static uint32_t lastBatt = 0;
  if (now - lastBatt >= 10) {
    lastBatt = now;
    uint32_t sum = 0;
    for (int i = 0; i < 4; i++) sum += analogRead(A0);
    a0V = sum / 4.0f / 4095.0f * 3.3f * BATT_DIVIDER;
    if (a0V > 1.0f && a0V < a0MinV) a0MinV = a0V;   // > 1 V: ignore the pack switched off
  #ifdef PUCK_AUTO_PIXELS
    autoLedSample(a0V, now);
  #endif
  #ifndef PUCK_INA260
    sagUpdate(a0V, capCost(r0, g0, b0));
  #endif
  }
#endif
#ifdef PUCK_INA260
  static uint32_t lastIna = 0;
  if (inaOk && now - lastIna >= 10) {
    lastIna = now;
    if (inaPoll() && !inaTripped && fabsf(inaMa) > INA_TRIP_MA) {   // either sign: Vin+/Vin- swapped still trips
      inaTripped = true; inaTripMa = inaMa;
      writeShow(0, 0, 0);
      logf("[puck] INA260 TRIP: %.0f mA > %d mA, show LED off until reset\n", inaMa, INA_TRIP_MA);
    }
    if (!inaOk) { writeShow(0, 0, 0); logf("[puck] INA260 stopped answering: show LED off\n"); }
    else sagUpdate(inaV, capCost(r0, g0, b0));
#ifdef INA_CUTOFF_MV
    static uint32_t lowSince = 0;
    if (inaOk && !inaCutoff) {
      if (inaV * 1000.0f >= INA_CUTOFF_MV || inaV < 1.0f) lowSince = 0;   // < 1 V = pack switched off, not empty
      else if (!lowSince) lowSince = now;
      else if (now - lowSince >= 5000) {
        inaCutoff = true; writeShow(0, 0, 0);
        logf("[puck] CUTOFF: pack %.3f V < %d mV for 5 s at %lus: show LED off. Drew %.0f mAh, %.0f mWh\n",
             inaV, INA_CUTOFF_MV, now / 1000, inaMah, inaMwh);
      }
    }
#endif
  }
#endif

  static uint32_t lastReport = 0;
  if (now - lastReport >= 1000) {
    lastReport = now;
    // Radio health, once a second: re-init if it stops answering, or after RADIO_REINIT_MS without packets
    // (a radio stuck in a bad state looks the same as a bridge that's off), then every RADIO_REINIT_MS.
    uint32_t quietMs = now - (haveFrame ? lastFrameMs : 0);
    if (!puck::radioAlive(radio)) reinitRadio("not answering", now);
    else if (quietMs >= RADIO_REINIT_MS && now - lastReinitMs >= RADIO_REINIT_MS) reinitRadio("no packets", now);
    lastFps = winGood;
    if (haveFrame && winGood < GOOD_FPS) degradedSecs++;
    if (winGood) {
      logf("[puck] %lu fps lost=%lu RSSI avg/min=%.0f/%.0f | %sin D=%u RGB=%u,%u,%u S=%u | out %u,%u,%u | total good=%lu lost=%lu (%.2f%%) crc=%lu bad=%lu\n",
                    winGood, winLost, rssiSum / winGood, rssiMin, nonDmx ? "NON-DMX, ignored: " : "",
                    rawIn[0], rawIn[1], rawIn[2], rawIn[3], rawIn[4], outR, outG, outB,
                    totGood, totLost, 100.0f * totLost / (totGood + totLost), totCrc, totBad);
    } else {
      logf("[puck] NO FRAMES for bank %u | total good=%lu lost=%lu crc=%lu bad=%lu other-bank=%lu\n",
                    MY_BANK, totGood, totLost, totCrc, totBad, totOther);
    }
#ifdef PUCK_IRQ_POLL
    logf("[diag] DIO0 pin now %d | interrupts %lu, packets found only by polling %lu | live RSSI peak %.0f dBm, floor %.0f dBm\n",
         digitalRead(PIN_RFM_DIO0), (uint32_t)irqCount, polledPkts, rssiPeak, rssiFloor);
    rssiPeak = -200; rssiFloor = 0;
    {
      uint8_t op = rfmReadReg(0x01), f1 = rfmReadReg(0x27), f2 = rfmReadReg(0x28);
      static const char* const MODES[8] = {"SLEEP", "STDBY", "FS", "TX", "RX", "?5", "?6", "?7"};
      logf("[diag] OpMode 0x%02X (%s) | IrqFlags1 0x%02X: ModeReady %d RxReady %d TxReady %d PllLock %d Rssi %d Timeout %d "
           "SyncMatch %d | IrqFlags2 0x%02X | version 0x%02X, RegFrf %02X%02X%02X, RegLna 0x%02X, RegRxBw 0x%02X\n",
           op, MODES[(op >> 2) & 7], f1, (f1 >> 7) & 1, (f1 >> 6) & 1, (f1 >> 5) & 1, (f1 >> 4) & 1, (f1 >> 3) & 1,
           (f1 >> 2) & 1, f1 & 1, f2, rfmReadReg(0x10), rfmReadReg(0x07), rfmReadReg(0x08), rfmReadReg(0x09),
           rfmReadReg(0x18), rfmReadReg(0x19));
    }
#endif
    logf("[puck]   session: up %lus, weakest RSSI %.0f dBm, longest gap %lu ms, dropouts(>%lu ms)=%lu totaling %lu ms, seconds <%lu fps=%lu, bridge silent %lu times totaling %lu ms, radio re-inits %lu\n",
                  now / 1000, sessRssiMin, longestGapMs, OUTAGE_MS, outages, outageMs, GOOD_FPS, degradedSecs,
                  silences, silentMs, radioReinits);
#ifdef PUCK_INA260
    logf("[puck]   INA260: %s now %.0f mA max %.0f mA at %.3f V, min %.3f V (%.0f mW) | drawn %.1f mAh %.1f mWh%s%s\n",
         inaOk ? "" : "NOT OK,", inaMa, inaMaxMa, inaV, inaMinV < 99 ? inaMinV : 0.0f, inaMa * inaV, inaMah, inaMwh,
         inaTripped ? " TRIPPED" : "", inaCutoff ? " CUTOFF" : "");
    inaMaxMa = 0; inaMinV = 99;
#endif
#ifdef PUCK_BATT_SENSE
  #ifdef PUCK_INA260
    logf("[puck]   A0 battery: now %.3f V, min %.3f V | INA260 %.3f V | A0 - INA %+.0f mV\n",
         a0V, a0MinV < 99 ? a0MinV : 0.0f, inaV, (a0V - inaV) * 1000.0f);
  #else
    logf("[puck]   A0 battery: now %.3f V, min %.3f V\n", a0V, a0MinV < 99 ? a0MinV : 0.0f);
  #endif
    a0MinV = 99;
#endif
#ifdef PUCK_SAG_LIMIT
    logf("[puck]   sag limit: pack %.3f V, rest %.3f V, floor %.3f V | ceiling %.0f (min %.0f) of budget %u\n", packV, restV,
         max(SAG_FLOOR_V, restV * (1.0f - SAG_FRAC)), sagBudget, sagMinBudget, POWER_BUDGET);
    sagMinBudget = sagBudget;
#endif
    winGood = winLost = 0; rssiSum = 0;
  }
}
