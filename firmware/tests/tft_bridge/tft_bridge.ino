// Bridge + 3.5" TFT FeatherWing: HX8357D display on SPI, touch on I2C. Either wing works (detected at boot):
//   resistive V2 (#3651 rev 2: TSC2007 at 0x48, IRQ on D6) or capacitive (#5872: FT5336 at 0x38).
// The capacitive one picked up phantom touches along one edge from the bench wiring (2026-12-08);
// resistive ignores stray capacitance and works with gloves.
// Same DMX in / radio out as dmx_bridge, plus a screen. Tests whether the display can share the SPI
// bus with the RFM69 without delaying radio sends (docs/hardware.md, "Two display options").
//
// Wiring: Feather plugged into the wing. Display CS D9, DC D10 (wing defaults: the TCS/DC jumpers must be
// bridged; a white screen with nothing drawn = they're cut or the panel missed its setup), touch on SDA/SCL.
// Unit DMX as in dmx_bridge (yellow -> RX).
//
// Rule: the radio send is the clock. Each loop pass sends if a send is due; otherwise it draws ONE
// small item (a zone tile or the status line, ~2-5 ms) and only if the next send is more than
// GUARD_MS away. So drawing never starts a long bus transaction right before a send.
//
// Screen (landscape 480x320): status line at the top, 16 zone tiles (colour = R,G,B x dimmer, then
// zone number and dimmer), two buttons at the bottom:
//   SLICED  = full redraw done in slices (should not make sends late)
//   BLOCK   = full redraw done in one go (expected to make sends late: shows the problem)
// Tap a tile: it's outlined and logged (checks the touch mapping). A dot is drawn where you touch.
//
// Serial log twice a second: DMX fps/errors, sends, late sends (> LATE_MS after they were due),
// worst lateness, longest single draw step, and draw steps per second.

#include <PuckProtocol.h>
#include <Adafruit_NeoPixel.h>
#include <Adafruit_HX8357.h>
#include <Adafruit_TSC2007.h>
#include <Wire.h>
#include <hardware/uart.h>
#include <hardware/irq.h>
#include <hardware/gpio.h>

constexpr int8_t   TX_POWER_DBM = 13;
constexpr uint32_t BANK_HZ      = 20;
constexpr uint16_t DMX_START    = 1;
constexpr uint32_t DMX_HOLD_MS  = 3000;
constexpr uint     DMX_RX_PIN   = PIN_SERIAL1_RX;
constexpr uint     DMX_TXD_PIN  = PIN_SERIAL1_TX;
uart_inst_t* const DMX_UART     = uart0;
constexpr uint32_t LOG_MS       = 500;
constexpr uint32_t TX_PERIOD_MS = 1000 / (BANK_HZ * puck::NUM_BANKS);   // 25 ms
constexpr uint32_t GUARD_MS     = 10;      // don't start a draw step this close to the next send
constexpr uint32_t LATE_MS      = 3;       // a send this late (or more) counts as late
constexpr uint32_t TILE_MIN_MS  = 100;     // redraw a changed tile at most 10x a second
constexpr uint32_t TOUCH_MS     = 30;      // touch poll interval

// ---------- DMX receiver (ISR side), same as dmx_bridge ----------
volatile uint8_t  rxBuf[513];
volatile uint16_t rxIdx = 0;
volatile bool     rxInFrame = false;
volatile uint8_t  dmxLatest[512];
volatile uint16_t dmxLatestSlots = 0;
volatile uint32_t dmxFrames = 0, dmxBreaks = 0, dmxFramingErr = 0, dmxOverrun = 0, dmxOtherStart = 0;
volatile uint32_t dmxLastFrameMs = 0;

static void publishFrame() {
  if (!rxInFrame || rxIdx < 2) return;
  if (rxBuf[0] != 0) { dmxOtherStart++; return; }
  uint16_t n = rxIdx - 1;
  for (uint16_t i = 0; i < n; i++) dmxLatest[i] = rxBuf[i + 1];
  dmxLatestSlots = n;
  dmxFrames++;
  dmxLastFrameMs = millis();
}

static void dmxIrq() {
  uart_hw_t* hw = uart_get_hw(DMX_UART);
  while (!(hw->fr & UART_UARTFR_RXFE_BITS)) {
    uint32_t dr = hw->dr;
    if (dr & UART_UARTDR_OE_BITS) dmxOverrun++;
    if (dr & UART_UARTDR_BE_BITS) { publishFrame(); dmxBreaks++; rxIdx = 0; rxInFrame = true; continue; }
    if (dr & UART_UARTDR_FE_BITS) { dmxFramingErr++; rxInFrame = false; continue; }
    if (!rxInFrame) continue;
    rxBuf[rxIdx++] = (uint8_t)dr;
    if (rxIdx == 513) { publishFrame(); rxInFrame = false; }
  }
}

static void dmxBegin() {
  uart_init(DMX_UART, 250000);
  uart_set_format(DMX_UART, 8, 2, UART_PARITY_NONE);
  uart_set_hw_flow(DMX_UART, false, false);
  uart_set_fifo_enabled(DMX_UART, true);
  gpio_set_function(DMX_RX_PIN, GPIO_FUNC_UART);
  gpio_pull_up(DMX_RX_PIN);
  irq_set_exclusive_handler(UART0_IRQ, dmxIrq);
  irq_set_enabled(UART0_IRQ, true);
  uart_set_irq_enables(DMX_UART, true, false);
}

// ---------- bridge ----------
Adafruit_NeoPixel statusPixel(1, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);
RF69 radio = puck::makeModule();
uint8_t dmx[512];
uint16_t dmxSlots = 0;
uint8_t frame[puck::FRAME_LEN];
uint8_t seq[puck::NUM_BANKS] = {0};
puck::StrobeClock strobeClock;
uint32_t sent = 0, txErrors = 0;
uint32_t lateSends = 0, maxLateMs = 0;            // since the last log line
uint32_t lateTotal = 0;

// ---------- display ----------
Adafruit_HX8357 tft(9, 10, -1);                   // CS D9, DC D10, reset = Feather reset
Adafruit_TSC2007 rtp;
enum TouchKind { TOUCH_NONE, TOUCH_CAP, TOUCH_RES } touchKind = TOUCH_NONE;
constexpr uint8_t TSC_IRQ_PIN = 6;               // D6: low while pressed (resistive V2)

constexpr int16_t W = 480, H = 320;
constexpr int16_t STATUS_H = 30, BTN_H = 44;
constexpr int16_t TILE_W = W / 8, TILE_H = (H - STATUS_H - BTN_H) / 2;   // 60 x 123
constexpr int16_t SWATCH_H = TILE_H - 40;

struct Tile { uint16_t color; uint8_t dim; bool dirty; uint32_t drawnMs; };
Tile tiles[16];
int8_t selected = -1;
bool statusDirty = true;
uint8_t buttonsDirty = 3;                         // bit 0 = left button, bit 1 = right
constexpr int8_t BANDS = 20;                      // sliced full redraw: 480x16 bands, ~5 ms each
int8_t sliceClear = -1;                           // next band to clear, -1 = none
uint32_t drawSteps = 0, maxDrawUs = 0;            // since the last log line
char statusText[80] = "";
// Text goes through off-screen canvases and is sent in one bulk transfer: GFX text with a background
// colour drawn straight to the TFT goes pixel by pixel (~14 ms for the status line).
constexpr int16_t STATUS_W = 456, TXT_W = TILE_W - 4, TXT_H = 36;
GFXcanvas16 statusCanvas(STATUS_W, 16);
GFXcanvas16 tileText(TXT_W, TXT_H);

void setStatusPixel(uint32_t c) {
  static uint32_t last = 1;
  if (c != last) { statusPixel.setPixelColor(0, c); statusPixel.show(); last = c; }
}

uint16_t zoneColor(uint8_t z, uint8_t& dimOut) {
  const uint8_t* f = &dmx[puck::dmxZoneStart(z, DMX_START) - 1];
  uint16_t d = f[puck::CH_DIMMER];
  dimOut = d;
  uint8_t r = f[puck::CH_RED] * d / 255, g = f[puck::CH_GREEN] * d / 255, b = f[puck::CH_BLUE] * d / 255;
  return tft.color565(r, g, b);
}

void tileRect(uint8_t i, int16_t& x, int16_t& y) { x = (i % 8) * TILE_W; y = STATUS_H + (i / 8) * TILE_H; }

void drawTile(uint8_t i) {
  int16_t x, y; tileRect(i, x, y);
  Tile& t = tiles[i];
  tft.fillRect(x + 2, y + 2, TILE_W - 4, SWATCH_H - 2, t.color);
  tft.drawRect(x, y, TILE_W, TILE_H, i == selected ? HX8357_YELLOW : 0x4208);
  tft.drawRect(x + 1, y + 1, TILE_W - 2, TILE_H - 2, i == selected ? HX8357_YELLOW : HX8357_BLACK);
  tileText.fillScreen(HX8357_BLACK);
  tileText.setTextColor(HX8357_WHITE);
  tileText.setTextSize(2);
  tileText.setCursor(4, 1);  tileText.printf("Z%u", i + 1);
  tileText.setCursor(4, 19); tileText.printf("%3u", t.dim);
  tft.drawRGBBitmap(x + 2, y + SWATCH_H, tileText.getBuffer(), TXT_W, TXT_H);
}

void drawStatus() {
  statusCanvas.fillScreen(HX8357_BLACK);
  statusCanvas.setTextColor(HX8357_WHITE);
  statusCanvas.setTextSize(2);
  statusCanvas.setCursor(0, 0);
  statusCanvas.print(statusText);
  tft.drawRGBBitmap(4, 7, statusCanvas.getBuffer(), STATUS_W, 16);
}

void drawButton(uint8_t b) {             // one button per step (~8 ms each)
  int16_t y = H - BTN_H, x = b ? W / 2 + 2 : 0;
  tft.fillRect(x, y, W / 2 - 2, BTN_H, b ? 0x8000 : 0x0320);
  tft.setTextColor(HX8357_WHITE);
  tft.setTextSize(2);
  tft.setCursor(x + 30, y + 14);
  tft.print(b ? "REDRAW BLOCK" : "REDRAW SLICED");
}

void markAllDirty() { for (auto& t : tiles) t.dirty = true; statusDirty = true; buttonsDirty = 3; }

// Draw at most one item. Returns true if it drew something.
bool drawStep() {
  if (sliceClear >= 0) {                          // sliced full-screen clear, one band at a time
    tft.fillRect(0, sliceClear * (H / BANDS), W, H / BANDS, HX8357_BLACK);
    if (++sliceClear == BANDS) { sliceClear = -1; markAllDirty(); }
    return true;
  }
  if (statusDirty) { drawStatus(); statusDirty = false; return true; }
  if (buttonsDirty) { uint8_t b = (buttonsDirty & 1) ? 0 : 1; drawButton(b); buttonsDirty &= ~(1 << b); return true; }
  static uint8_t next = 0;                        // round robin so every tile gets a turn
  uint32_t now = millis();
  for (uint8_t k = 0; k < 16; k++) {
    uint8_t i = (next + k) % 16;
    Tile& t = tiles[i];
    if (t.dirty && now - t.drawnMs >= TILE_MIN_MS) {
      drawTile(i); t.dirty = false; t.drawnMs = now; next = (i + 1) % 16;
      return true;
    }
  }
  return false;
}

void blockingRedraw() {                           // the wrong way, for comparison
  tft.fillScreen(HX8357_BLACK);
  drawStatus(); drawButton(0); drawButton(1);
  for (uint8_t i = 0; i < 16; i++) { drawTile(i); tiles[i].dirty = false; tiles[i].drawnMs = millis(); }
}

void handleTouch(int16_t x, int16_t y) {
  tft.fillCircle(x, y, 3, HX8357_WHITE);          // shows where the touch landed
  if (y >= H - BTN_H) {
    if (x < W / 2) { Serial.println("[touch] REDRAW SLICED"); sliceClear = 0; }
    else           { Serial.println("[touch] REDRAW BLOCK");  uint32_t t0 = millis(); blockingRedraw();
                     Serial.printf("[touch] blocking redraw took %lu ms\n", millis() - t0); }
    return;
  }
  if (y >= STATUS_H) {
    uint8_t i = (y - STATUS_H) / TILE_H * 8 + x / TILE_W;
    if (i < 16) {
      int8_t old = selected;
      selected = (selected == i) ? -1 : i;
      if (old >= 0) tiles[old].dirty = true;
      tiles[i].dirty = true; tiles[i].drawnMs = 0;
      Serial.printf("[touch] zone %u %s\n", i + 1, selected == i ? "selected" : "deselected");
    }
  }
}

// Touch -> screen. TOUCH_RAW_LOG=1 logs every sample while a finger is down (calibration).
#ifndef TOUCH_RAW_LOG
#define TOUCH_RAW_LOG 1
#endif
// Raw -> landscape screen (rotation 1). Capacitive: the fm-1_flasher calibration (9 targets, ~15 px).
// Resistive: Adafruit's touchpaint_featherwing numbers for the TSC2007 (portrait), turned to landscape;
// check with TOUCH_RAW_LOG and adjust.
constexpr int16_t TSC_MINX = 300, TSC_MAXX = 3800, TSC_MINY = 185, TSC_MAXY = 3700;
constexpr uint16_t TSC_MIN_Z = 100;              // pressure below this = not a touch
// FT5336 read directly (its Arduino library and the TSC2007's both define TS_Point, so they can't share a
// sketch): registers 0x02 = number of touches, 0x03..0x06 = point 1 X/Y (12 bits each).
constexpr uint8_t FT5336_ADDR = 0x38;
bool ft5336Begin() {
  Wire.beginTransmission(FT5336_ADDR); Wire.write(0xA3);           // vendor ID register
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(FT5336_ADDR, (uint8_t)1) != 1) return false;
  return Wire.read() == 0x11;                                      // FocalTech
}
bool ft5336Read(int16_t& x, int16_t& y) {
  uint8_t d[5];
  Wire.beginTransmission(FT5336_ADDR); Wire.write(0x02);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(FT5336_ADDR, (uint8_t)5) != 5) return false;
  for (auto& b : d) b = Wire.read();
  if (d[0] == 0 || d[0] > 5) return false;
  x = ((d[1] & 0x0F) << 8) | d[2];
  y = ((d[3] & 0x0F) << 8) | d[4];
  return true;
}

void mapTouch(int16_t rx, int16_t ry, int16_t& x, int16_t& y) {
  if (touchKind == TOUCH_CAP) {
    x = 1.077f * ry - 17.7f;
    y = 321.2f - 1.087f * rx;
  } else {
    int16_t px = map(rx, TSC_MINX, TSC_MAXX, 0, H);   // portrait x (0..319)
    int16_t py = map(ry, TSC_MINY, TSC_MAXY, 0, W);   // portrait y (0..479)
    x = py;
    y = H - 1 - px;
  }
  x = constrain(x, 0, W - 1); y = constrain(y, 0, H - 1);
}

// One touch sample: true + raw point while pressed.
bool readTouch(int16_t& rx, int16_t& ry, uint16_t& z) {
  if (touchKind == TOUCH_CAP) {
    z = 1;
    return ft5336Read(rx, ry);
  }
  if (digitalRead(TSC_IRQ_PIN)) return false;      // IRQ high = not pressed, skip the I2C read
  TS_Point p = rtp.getPoint();
  rx = p.x; ry = p.y; z = p.z;
  return z >= TSC_MIN_Z && !(rx == 0 && ry == 0);
}

void pollTouch() {                        // a tap acts on release, at the last point seen
  static bool wasDown = false;
  static int16_t lastRx, lastRy;
  static uint8_t samples = 0;
  int16_t rx, ry; uint16_t z;
  if (readTouch(rx, ry, z)) {
    lastRx = rx; lastRy = ry; samples++; wasDown = true;
    if (TOUCH_RAW_LOG) Serial.printf("[touch]   raw %d,%d z=%u\n", rx, ry, z);
    return;
  }
  if (wasDown && samples) {
    int16_t x, y; mapTouch(lastRx, lastRy, x, y);
    Serial.printf("[touch] tap: %u samples, last raw %d,%d -> screen %d,%d\n", samples, lastRx, lastRy, x, y);
    handleTouch(x, y);
  }
  wasDown = false; samples = 0;
}

void setup() {
  pinMode(DMX_TXD_PIN, INPUT_PULLUP);
  statusPixel.begin();
  statusPixel.setBrightness(20);
  setStatusPixel(statusPixel.Color(0, 0, 255));

  Serial.begin(115200);
  while (!Serial && millis() < 3000) {}
  pinMode(LED_BUILTIN, OUTPUT);

  uint32_t t0 = millis();
  tft.begin();
  delay(300);
  tft.begin();   // send the setup again: the panel has its own reset supervisor and can miss the first one
                 // at power-on (white screen). Seen on this wing in the fm-1_flasher project.
  tft.setRotation(1);
  tft.fillScreen(HX8357_BLACK);
  Serial.printf("[tft] HX8357 up, fillScreen etc. %lu ms\n", millis() - t0);
  Wire.begin();
  pinMode(TSC_IRQ_PIN, INPUT_PULLUP);
  if (rtp.begin(0x48, &Wire)) touchKind = TOUCH_RES;
  else if (ft5336Begin()) touchKind = TOUCH_CAP;
  Serial.printf("[tft] touch: %s\n", touchKind == TOUCH_RES ? "resistive (TSC2007)"
                : touchKind == TOUCH_CAP ? "capacitive (FT5336)" : "NOT FOUND");

  int16_t s = puck::beginRadio(radio, TX_POWER_DBM);
  Serial.printf("[bridge] radio init: %s (%d), DMX start %u\n", s == RADIOLIB_ERR_NONE ? "OK" : "FAIL", s, DMX_START);
  while (s != RADIOLIB_ERR_NONE) { digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN)); delay(100); }

  dmxBegin();
  markAllDirty();
}

void loop() {
  static uint32_t nextTx = millis(), nextLog = millis(), nextTouch = 0, lastFrames = 0, lastSeen = 0;
  static uint8_t bank = 0;
  uint32_t now = millis();

  noInterrupts();
  uint32_t frames = dmxFrames, lastMs = dmxLastFrameMs;
  bool fresh = frames != lastSeen;
  if (fresh) { for (uint16_t i = 0; i < 512; i++) dmx[i] = dmxLatest[i]; dmxSlots = dmxLatestSlots; }
  interrupts();
  if (fresh) {
    lastSeen = frames;
    for (uint8_t z = 1; z <= 16; z++) {
      uint8_t d; uint16_t c = zoneColor(z, d);
      Tile& t = tiles[z - 1];
      if (c != t.color || d != t.dim) { t.color = c; t.dim = d; t.dirty = true; }
    }
  }

  bool everDmx = frames > 0;
  uint32_t age = now - lastMs;
  bool dmxOk = everDmx && age < 1000;
  bool sending = everDmx && age < DMX_HOLD_MS;
  setStatusPixel(!everDmx ? statusPixel.Color(0, 0, 255) : dmxOk ? statusPixel.Color(0, 255, 0)
                 : sending ? statusPixel.Color(255, 160, 0) : statusPixel.Color(255, 0, 0));

  if ((int32_t)(now - nextLog) >= 0) {
    nextLog += LOG_MS;
    noInterrupts();
    uint32_t fe = dmxFramingErr, oe = dmxOverrun;
    interrupts();
    uint32_t fps = (frames - lastFrames) * 1000 / LOG_MS;
    lastFrames = frames;
    Serial.printf("[dmx] %3lu fps fe=%lu oe=%lu %s | sent=%lu txErr=%lu late=%lu (total %lu) maxLate=%lu ms"
                  " | draw %lu steps/s, longest %lu us\n",
                  fps, fe, oe, !everDmx ? "NO DMX" : dmxOk ? "ok" : sending ? "LOST(hold)" : "LOST(off)",
                  sent, txErrors, lateSends, lateTotal, maxLateMs, drawSteps * 1000 / LOG_MS, maxDrawUs);
    snprintf(statusText, sizeof statusText, "DMX %2lu fps %-4s sent %lu late %lu",
             fps, !everDmx ? "none" : dmxOk ? "ok" : "LOST", sent, lateTotal);
    statusDirty = true;
    lateSends = maxLateMs = drawSteps = maxDrawUs = 0;
  }

  // 1. Send if due: this always comes first.
  if ((int32_t)(now - nextTx) >= 0) {
    uint32_t late = now - nextTx;
    nextTx += TX_PERIOD_MS;
    if ((int32_t)(now - nextTx) > 0) nextTx = now;
    if (sending) {
      if (late >= LATE_MS) { lateSends++; lateTotal++; }
      if (late > maxLateMs) maxLateMs = late;
      strobeClock.update(dmx, DMX_START, micros());
      puck::buildFrame(frame, dmx, DMX_START, bank, seq[bank]++, &strobeClock);
      if (radio.transmit(frame, puck::FRAME_LEN) == RADIOLIB_ERR_NONE) sent++; else txErrors++;
      bank = (bank + 1) % puck::NUM_BANKS;
    }
    return;
  }

  // 2. Otherwise, one small display or touch step, only if the next send isn't close.
  if ((int32_t)(nextTx - now) <= (int32_t)GUARD_MS) return;
  if (touchKind != TOUCH_NONE && (int32_t)(now - nextTouch) >= 0) { nextTouch = now + TOUCH_MS; pollTouch(); return; }
  uint32_t t0 = micros();
  if (drawStep()) {
    uint32_t dt = micros() - t0;
    drawSteps++;
    if (dt > maxDrawUs) maxDrawUs = dt;
  }
}
