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
// Screen (landscape 480x320), two pages. Both: status line at the top, bottom bar (BAR_H) for menu buttons.
//   Grid page: 16 zone tiles (dimmer value at the top, free space, color swatch = R,G,B x dimmer, zone label).
//     Tap a tile to select it (yellow outline); tap the selected tile again to open its zone page.
//   Zone page: the 16 zones collapse to a strip above the bottom bar (swatch + label; tap one to switch zones).
//     The area above is for that zone: live DMX values, and (2026-12-15) the pucks that answered pings in that zone:
//     ID, mode, battery, signal both ways, uptime, last heard. Puck checks, per-puck LED off and guarded non-DMX
//     controls later. "< ZONES" goes back.
// Page changes use the sliced full-screen clear (requestFullRedraw), so they never delay a send.
// (The REDRAW SLICED / BLOCK test buttons were removed after the 2026-12-08 test: a blocking full redraw
// stops sending ~210 ms.)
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
// ---- Ping / reply (first round trip, 2026-12-15; PuckProtocol.h, docs/protocol.md) ----
// Once a second one show frame goes out as CMD_PING (same zone data), then the radio listens for a puck's reply
// until just before the next send slot. Only NON-DMX pucks (zone switch position C) answer for now.
constexpr uint32_t PING_MS = 1000;
constexpr uint32_t LISTEN_GUARD_MS = 2;    // stop listening this long before the next send
bool listening = false;
uint32_t listenUntil = 0, pingEndUs = 0, pingsSent = 0, pingReplies = 0, pingMisses = 0, replyBad = 0;
uint8_t pingSeq = 0;
uint8_t reply[puck::FRAME_LEN];
// Pucks heard from (ping replies), by unique ID. Shown on the zone page of the zone each one reports.
struct PuckInfo {
  uint8_t uid[8]; uint8_t zone, code, flags; uint16_t battMv; int8_t pingRssi; int16_t replyRssi;
  uint32_t uptimeS, good, lost, heardMs;
};
constexpr uint8_t MAX_PUCKS = 16;
PuckInfo pucks[MAX_PUCKS];
uint8_t numPucks = 0;
constexpr uint32_t PUCK_STALE_MS = 5000;   // not heard this long: shown as LOST
// ---- Bridge -> puck command (set color), sent from the pucks page (2026-12-15) ----
// Goes out in place of one show frame, then the bridge listens for the puck's ack until its next slot;
// resent in the following slots until acked, up to CMD_TRIES.
constexpr uint8_t CMD_TRIES = 5;
struct PendingCmd { bool active; uint8_t uid[8]; uint8_t rgb[3]; uint8_t seq, tries; uint32_t startMs; } cmd = {};
uint8_t cmdSeq = 0;
bool listenCmd = false;                    // the current listen window is for a command ack
uint8_t selUid[8]; bool haveSel = false;   // puck picked on the pucks page
char cmdMsg[24] = ""; uint16_t cmdMsgColor = 0xCE59;
// Pucks page items (bits of pkDirty), drawn one per step: title, 5 rows, 8 swatches, buttons, message.
constexpr uint8_t PK_ROWS = 5, PK_SWATCHES = 8;
enum : uint8_t { PK_TITLE = 0, PK_ROW0 = 1, PK_SW0 = PK_ROW0 + PK_ROWS, PK_BTNS = PK_SW0 + PK_SWATCHES, PK_MSG, PK_COUNT };
constexpr uint32_t PK_ROWS_MASK = ((1UL << PK_ROWS) - 1) << PK_ROW0;
uint32_t pkDirty = 0;
uint32_t lateSends = 0, maxLateMs = 0;            // since the last log line
uint32_t lateTotal = 0;

// ---------- display ----------
Adafruit_HX8357 tft(9, 10, -1);                   // CS D9, DC D10, reset = Feather reset
Adafruit_TSC2007 rtp;
enum TouchKind { TOUCH_NONE, TOUCH_CAP, TOUCH_RES } touchKind = TOUCH_NONE;
constexpr uint8_t TSC_IRQ_PIN = 6;               // D6: low while pressed (resistive V2)

constexpr int16_t W = 480, H = 320;
constexpr int16_t STATUS_H = 30, BAR_H = 44;      // BAR_H: bottom bar, reserved for buttons/text
constexpr int16_t TILE_W = W / 8, TILE_H = (H - STATUS_H - BAR_H) / 2;   // 60 x 123

struct Tile { uint16_t color; uint8_t dim; bool dirty; uint32_t drawnMs; };
Tile tiles[16];
int8_t selected = -1;
enum Page : uint8_t { PAGE_GRID, PAGE_ZONE, PAGE_PUCKS } page = PAGE_GRID;
// Zone page items, drawn one per step like the tiles. Bits of infoDirty: INFO_TITLE.. lines, INFO_SWATCH, INFO_BAR.
enum : uint8_t { INFO_TITLE = 0, INFO_LINE1, INFO_LINE2, INFO_LINE3, INFO_LINE4, INFO_LINE5, INFO_SWATCH, INFO_BAR, INFO_COUNT };
constexpr uint8_t INFO_PUCKS = (1 << INFO_LINE4) | (1 << INFO_LINE5);   // the two puck lines
uint8_t infoDirty = 0;
uint32_t infoDrawnMs = 0;
uint8_t zoneRaw[5] = {0};                         // selected zone's D, R, G, B, strobe as last drawn
bool statusDirty = true;
constexpr int8_t BANDS = 20;                      // sliced full redraw: 480x16 bands, ~5 ms each
int8_t sliceClear = -1;                           // next band to clear, -1 = none
uint32_t drawSteps = 0, maxDrawUs = 0;            // since the last log line
char statusText[80] = "";
// Text goes through off-screen canvases and is sent in one bulk transfer: GFX text with a background
// color drawn straight to the TFT goes pixel by pixel (~14 ms for the status line).
constexpr int16_t STATUS_W = 456, TXT_W = TILE_W - 4;
GFXcanvas16 statusCanvas(STATUS_W, 16);
GFXcanvas16 tileText(TXT_W, 16);
constexpr int16_t INFO_X = 8, INFO_W = 340;       // zone page text column (the big swatch sits to its right)
GFXcanvas16 infoText(INFO_W, 24);
constexpr int16_t PUCK_W = W - 2 * INFO_X;      // puck lines run full width, below the swatch
GFXcanvas16 puckText(PUCK_W, 16);
constexpr int16_t BTN_TXT_W = 112;                // bottom-bar button labels
GFXcanvas16 btnText(BTN_TXT_W, 16);
constexpr uint16_t TEXT_COLOR = 0xCE59;   // light gray (RGB 200,200,200): pure white was a bit glaring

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

// Tile layout, top to bottom: dimmer value | free space (for more per-zone info later) | color swatch | zone label.
constexpr int16_t TXT_LINE_H = 16;                                      // text size 2
constexpr int16_t DIM_Y = 4, LABEL_Y = TILE_H - 4 - TXT_LINE_H;
constexpr int16_t SWATCH_RECT_H = 20, SWATCH_Y = LABEL_Y - 4 - SWATCH_RECT_H;

// One centered line of text in the tile, drawn off-screen first so it doesn't flicker.
void tileLine(int16_t x, int16_t y, const char* text) {
  tileText.fillScreen(HX8357_BLACK);
  tileText.setTextColor(TEXT_COLOR);
  tileText.setTextSize(2);
  tileText.setCursor((TXT_W - 12 * (int16_t)strlen(text)) / 2, 0);
  tileText.print(text);
  tft.drawRGBBitmap(x + 2, y, tileText.getBuffer(), TXT_W, TXT_LINE_H);
}

// Grid page tile.
void drawGridTile(uint8_t i) {
  int16_t x, y; tileRect(i, x, y);
  Tile& t = tiles[i];
  tft.drawRect(x, y, TILE_W, TILE_H, i == selected ? HX8357_YELLOW : 0x4208);
  tft.drawRect(x + 1, y + 1, TILE_W - 2, TILE_H - 2, i == selected ? HX8357_YELLOW : HX8357_BLACK);
  char buf[8];
  snprintf(buf, sizeof buf, "%u", t.dim);   tileLine(x, y + DIM_Y, buf);
  tft.fillRect(x + 4, y + SWATCH_Y, TILE_W - 8, SWATCH_RECT_H, t.color);
  tft.drawRect(x + 3, y + SWATCH_Y - 1, TILE_W - 6, SWATCH_RECT_H + 2, 0x4208);   // keeps a dark zone visible
  snprintf(buf, sizeof buf, "Z%u", i + 1);  tileLine(x, y + LABEL_Y, buf);
}

// Zone page: the collapsed strip, two rows of 8 just above the bottom bar.
constexpr int16_t MINI_H = 38, MINI_Y0 = H - BAR_H - 2 * MINI_H;   // strip starts at y 200
constexpr int16_t MINI_SW_H = 12;
void miniRect(uint8_t i, int16_t& x, int16_t& y) { x = (i % 8) * TILE_W; y = MINI_Y0 + (i / 8) * MINI_H; }
void drawMiniTile(uint8_t i) {
  int16_t x, y; miniRect(i, x, y);
  Tile& t = tiles[i];
  tft.drawRect(x, y, TILE_W, MINI_H, i == selected ? HX8357_YELLOW : 0x4208);
  tft.drawRect(x + 1, y + 1, TILE_W - 2, MINI_H - 2, i == selected ? HX8357_YELLOW : HX8357_BLACK);
  tft.fillRect(x + 4, y + 4, TILE_W - 8, MINI_SW_H, t.color);
  tft.drawRect(x + 3, y + 3, TILE_W - 6, MINI_SW_H + 2, 0x4208);
  char buf[8]; snprintf(buf, sizeof buf, "Z%u", i + 1);
  tileLine(x, y + 4 + MINI_SW_H + 3, buf);
}

void drawTile(uint8_t i) { if (page == PAGE_GRID) drawGridTile(i); else drawMiniTile(i); }

// Zone page: one line of the zone's info (text size 2, or 3 for the title).
constexpr int16_t INFO_Y[6] = {STATUS_H + 8, STATUS_H + 44, STATUS_H + 70, STATUS_H + 96, STATUS_H + 130, STATUS_H + 150};
void infoLine(uint8_t k, const char* text, uint8_t size = 2) {
  infoText.fillScreen(HX8357_BLACK);
  infoText.setTextColor(TEXT_COLOR);
  infoText.setTextSize(size);
  infoText.setCursor(0, 0);
  infoText.print(text);
  tft.drawRGBBitmap(INFO_X, INFO_Y[k], infoText.getBuffer(), INFO_W, 8 * size);
}

// Zone page, two full-width lines about the pucks in zone z (from ping replies): the most recently heard one in
// detail, plus how many more. Line 0: count, ID, mode, battery. Line 1: signal both ways, uptime, last heard.
// The PUCKS button and the zone page's puck lines show only on zones 13-16 (switch positions C-F: C = NON-DMX, D-F reserved for similar modes).
// Only NON-DMX pucks answer pings so far; a roll call of every zone's pucks is planned (docs/protocol.md).
inline bool pucksZone(int8_t z0) { return z0 >= 12 && z0 < 16; }   // z0 = 0-based zone (selected)
void puckLine(uint8_t k, const char* text, uint16_t color = TEXT_COLOR) {
  puckText.fillScreen(HX8357_BLACK);
  puckText.setTextColor(color);
  puckText.setTextSize(2);
  puckText.setCursor(0, 0);
  puckText.print(text);
  tft.drawRGBBitmap(INFO_X, INFO_Y[4 + k], puckText.getBuffer(), PUCK_W, 16);
}
void drawPuckLine(uint8_t k, uint8_t z) {
  const PuckInfo* p = nullptr;
  uint8_t n = 0;
  for (uint8_t i = 0; i < numPucks; i++)
    if (pucks[i].zone == z) { n++; if (!p || (int32_t)(pucks[i].heardMs - p->heardMs) > 0) p = &pucks[i]; }
  char buf[48];
  if (!pucksZone(z - 1)) { puckLine(k, ""); return; }   // zones 1-12: DMX pucks don't answer pings (yet)
  if (!p) { puckLine(k, k == 0 ? "Pucks: none heard (ping 1/s)" : ""); return; }
  uint32_t ago = (millis() - p->heardMs) / 1000;
  bool stale = millis() - p->heardMs >= PUCK_STALE_MS;
  if (k == 0) {
    char batt[10] = "batt ?";
    if (p->flags & puck::RFLAG_BATT) snprintf(batt, sizeof batt, "%.2f V", p->battMv / 1000.0f);
    const uint8_t* u = p->uid;
    snprintf(buf, sizeof buf, "%u puck%s: %02X%02X%02X%02X%02X%02X%02X%02X %s%s", n, n == 1 ? "" : "s",
             u[0], u[1], u[2], u[3], u[4], u[5], u[6], u[7], (p->flags & puck::RFLAG_NONDMX) ? "NON-DMX " : "", batt);
    puckLine(0, buf);
  } else {
    snprintf(buf, sizeof buf, "RSSI %d/%d dBm  up %lus  %s %lus ago", p->pingRssi, p->replyRssi, p->uptimeS,
             stale ? "LOST" : "heard", ago);
    puckLine(1, buf, stale ? HX8357_RED : TEXT_COLOR);
  }
}

// Store a reply in the puck table (new ID: add it; table full: replace the one heard longest ago).
void storeReply(float rssi) {
  const uint8_t* r = reply;
  uint8_t i = 0;
  while (i < numPucks && memcmp(pucks[i].uid, r + puck::OFF_R_UID, 8) != 0) i++;
  if (i == numPucks) {
    if (numPucks < MAX_PUCKS) numPucks++;
    else { i = 0; for (uint8_t j = 1; j < MAX_PUCKS; j++) if ((int32_t)(pucks[j].heardMs - pucks[i].heardMs) < 0) i = j; }
  }
  PuckInfo& p = pucks[i];
  uint8_t oldZone = p.zone;
  memcpy(p.uid, r + puck::OFF_R_UID, 8);
  p.zone = r[puck::OFF_R_ZONE]; p.code = r[puck::OFF_R_CODE]; p.flags = r[puck::OFF_R_FLAGS];
  p.battMv = puck::getU16(r + puck::OFF_R_BATT_MV); p.pingRssi = (int8_t)r[puck::OFF_R_PING_RSSI];
  p.replyRssi = (int16_t)lroundf(rssi); p.uptimeS = puck::getU32(r + puck::OFF_R_UPTIME_S);
  p.good = puck::getU32(r + puck::OFF_R_GOOD); p.lost = puck::getU32(r + puck::OFF_R_LOST);
  p.heardMs = millis();
  if (page == PAGE_ZONE && (p.zone == selected + 1 || oldZone == selected + 1)) infoDirty |= INFO_PUCKS;
  if (page == PAGE_PUCKS && (p.zone == selected + 1 || oldZone == selected + 1)) pkDirty |= PK_ROWS_MASK;
}

constexpr int16_t BACK_X = 4, BACK_W = 120;       // "< ZONES" button in the bottom bar (zone page)
constexpr int16_t PUCKS_X = W - 4 - 120, PUCKS_W = 120;   // "PUCKS >" button (zone page)
static_assert(BACK_W >= BTN_TXT_W + 4 && PUCKS_W >= BTN_TXT_W + 4, "buttons must fit the label canvas");

// ---- Pucks page: the pucks heard in the open zone; tap one, then a color swatch to send it ----
// Items (bits of pkDirty), drawn one per step: title, 5 rows, 8 swatches, buttons, message.
constexpr int16_t PK_TITLE_Y = STATUS_H + 6, PK_ROW_Y0 = STATUS_H + 30, PK_ROW_H = 27;
constexpr int16_t PK_SW_Y = MINI_Y0 + 4, PK_SW_H = 2 * MINI_H - 8;
constexpr int16_t OFF_X = BACK_X + BACK_W + 8, OFF_W = 116, MSG_X = OFF_X + OFF_W + 10, MSG_W = W - MSG_X - 4;
GFXcanvas16 msgText(MSG_W, 16);
const uint8_t SWATCH_RGB[PK_SWATCHES][3] = {{255, 0, 0}, {255, 100, 0}, {255, 220, 0}, {0, 255, 0},
                                            {0, 255, 255}, {0, 0, 255}, {255, 0, 255}, {255, 255, 255}};

// Indices into pucks[] of the pucks reporting zone z (up to PK_ROWS), in table order.
uint8_t zonePucks(uint8_t z, uint8_t* idx) {
  uint8_t n = 0;
  for (uint8_t i = 0; i < numPucks && n < PK_ROWS; i++) if (pucks[i].zone == z) idx[n++] = i;
  return n;
}
void textAt(GFXcanvas16& c, int16_t x, int16_t y, int16_t w, const char* text, uint16_t color = TEXT_COLOR) {
  c.fillScreen(HX8357_BLACK); c.setTextColor(color); c.setTextSize(2); c.setCursor(0, 0); c.print(text);
  tft.drawRGBBitmap(x, y, c.getBuffer(), w, 16);
}
void drawButton(int16_t x, int16_t w, const char* label) {
  int16_t y = H - BAR_H + 4, h = BAR_H - 8;
  tft.drawRect(x, y, w, h, 0x8410);
  btnText.fillScreen(HX8357_BLACK); btnText.setTextColor(TEXT_COLOR); btnText.setTextSize(2);
  btnText.setCursor((BTN_TXT_W - 12 * (int16_t)strlen(label)) / 2, 0); btnText.print(label);
  // The label canvas is drawn whole (a bitmap can't be cropped: rows are BTN_TXT_W wide), so buttons are >= BTN_TXT_W + 4.
  tft.drawRGBBitmap(x + (w - BTN_TXT_W) / 2, y + (h - 16) / 2, btnText.getBuffer(), BTN_TXT_W, 16);
}
void drawPkItem(uint8_t k) {
  uint8_t z = selected + 1;
  char buf[48];
  if (k == PK_TITLE) {
    snprintf(buf, sizeof buf, "ZONE %u PUCKS: tap one, then a color", z);
    textAt(puckText, INFO_X, PK_TITLE_Y, PUCK_W, buf);
  } else if (k < PK_SW0) {
    uint8_t r = k - PK_ROW0, idx[PK_ROWS], n = zonePucks(z, idx);
    int16_t y = PK_ROW_Y0 + r * PK_ROW_H;
    if (r >= n) {
      tft.drawRect(4, y, W - 8, PK_ROW_H - 3, HX8357_BLACK);
      textAt(puckText, INFO_X, y + 5, PUCK_W, (r == 0) ? "No pucks heard in this zone" : "");
      return;
    }
    const PuckInfo& p = pucks[idx[r]];
    bool sel = haveSel && memcmp(selUid, p.uid, 8) == 0;
    bool stale = millis() - p.heardMs >= PUCK_STALE_MS;
    char batt[8] = "?";
    if (p.flags & puck::RFLAG_BATT) snprintf(batt, sizeof batt, "%.2fV", p.battMv / 1000.0f);
    const uint8_t* u = p.uid;
    snprintf(buf, sizeof buf, "%02X%02X%02X%02X %s %s %ddBm %s", u[4], u[5], u[6], u[7],
             (p.flags & puck::RFLAG_NONDMX) ? "NON-DMX" : "DMX", batt, p.replyRssi,
             stale ? "LOST" : "ok");
    tft.drawRect(4, y, W - 8, PK_ROW_H - 3, sel ? HX8357_YELLOW : 0x4208);
    textAt(puckText, INFO_X, y + 5, PUCK_W, buf, stale ? HX8357_RED : TEXT_COLOR);
  } else if (k < PK_BTNS) {
    uint8_t i = k - PK_SW0;
    int16_t x = i * TILE_W;
    const uint8_t* c = SWATCH_RGB[i];
    tft.fillRect(x + 4, PK_SW_Y, TILE_W - 8, PK_SW_H, tft.color565(c[0], c[1], c[2]));
  } else if (k == PK_BTNS) {
    drawButton(BACK_X, BACK_W, "< ZONE");
    drawButton(OFF_X, OFF_W, "OFF");
  } else {
    textAt(msgText, MSG_X, H - BAR_H + (BAR_H - 16) / 2, MSG_W, cmdMsg, cmdMsgColor);
  }
}
void setMsg(const char* m, uint16_t color = TEXT_COLOR) {
  snprintf(cmdMsg, sizeof cmdMsg, "%s", m); cmdMsgColor = color; pkDirty |= 1UL << PK_MSG;
}
void sendColor(uint8_t r, uint8_t g, uint8_t b) {
  if (!haveSel) { setMsg("pick a puck first", HX8357_YELLOW); return; }
  cmd.active = true; memcpy(cmd.uid, selUid, 8);
  cmd.rgb[0] = r; cmd.rgb[1] = g; cmd.rgb[2] = b;
  cmd.seq = ++cmdSeq; cmd.tries = 0; cmd.startMs = millis();
  setMsg("sending...");
  Serial.printf("[cmd] seq %u: set color %u,%u,%u -> %02X%02X%02X%02X%02X%02X%02X%02X\n", cmd.seq, r, g, b,
                selUid[0], selUid[1], selUid[2], selUid[3], selUid[4], selUid[5], selUid[6], selUid[7]);
}
void drawInfoItem(uint8_t k) {
  uint8_t z = selected + 1;
  const uint8_t* f = &dmx[puck::dmxZoneStart(z, DMX_START) - 1];
  char buf[40];
  switch (k) {
    case INFO_TITLE: snprintf(buf, sizeof buf, "ZONE %u", z); infoLine(0, buf, 3); break;
    case INFO_LINE1: snprintf(buf, sizeof buf, "Dimmer %3u  Strobe %3u", f[puck::CH_DIMMER], f[puck::CH_STROBE]);
                     infoLine(1, buf); break;
    case INFO_LINE2: snprintf(buf, sizeof buf, "R %3u  G %3u  B %3u", f[puck::CH_RED], f[puck::CH_GREEN], f[puck::CH_BLUE]);
                     infoLine(2, buf); break;
    case INFO_LINE3: { uint16_t c = puck::dmxZoneStart(z, DMX_START);
                       snprintf(buf, sizeof buf, "DMX ch %u-%u", c, c + puck::DMX_FOOTPRINT - 1); infoLine(3, buf); break; }
    case INFO_LINE4: case INFO_LINE5: drawPuckLine(k == INFO_LINE4 ? 0 : 1, z); break;
    case INFO_SWATCH:
      tft.fillRect(INFO_X + INFO_W + 14, STATUS_H + 12, W - (INFO_X + INFO_W + 14) - 10, 110, tiles[selected].color);
      tft.drawRect(INFO_X + INFO_W + 13, STATUS_H + 11, W - (INFO_X + INFO_W + 14) - 8, 112, 0x4208);
      break;
    case INFO_BAR: {
      int16_t y = H - BAR_H + 4, h = BAR_H - 8;
      tft.drawRect(BACK_X, y, BACK_W, h, 0x8410);
      btnText.fillScreen(HX8357_BLACK); btnText.setTextColor(TEXT_COLOR); btnText.setTextSize(2);
      btnText.setCursor((BTN_TXT_W - 12 * 7) / 2, 0); btnText.print("< ZONES");
      tft.drawRGBBitmap(BACK_X + (BACK_W - BTN_TXT_W) / 2, y + (h - 16) / 2, btnText.getBuffer(), BTN_TXT_W, 16);
      if (pucksZone(selected)) drawButton(PUCKS_X, PUCKS_W, "PUCKS >");
      else tft.fillRect(PUCKS_X, y, PUCKS_W, h, HX8357_BLACK);
      break;
    }
  }
}

void drawStatus() {
  statusCanvas.fillScreen(HX8357_BLACK);
  statusCanvas.setTextColor(TEXT_COLOR);
  statusCanvas.setTextSize(2);
  statusCanvas.setCursor(0, 0);
  statusCanvas.print(statusText);
  tft.drawRGBBitmap(4, 7, statusCanvas.getBuffer(), STATUS_W, 16);
}

void markAllDirty() {
  for (auto& t : tiles) { t.dirty = true; t.drawnMs = 0; }
  statusDirty = true;
  infoDirty = page == PAGE_ZONE ? (1 << INFO_COUNT) - 1 : 0;
  pkDirty = page == PAGE_PUCKS ? (1UL << PK_COUNT) - 1 : 0;
}
// Full-screen redraw (page changes), cleared one band per draw step so no send is delayed.
void requestFullRedraw() { sliceClear = 0; }

void openPage(uint8_t p) {   // uint8_t, not Page: the Arduino prototype generator runs before the enum
  page = (Page)p;
  if (p == PAGE_ZONE) {
    const uint8_t* f = &dmx[puck::dmxZoneStart(selected + 1, DMX_START) - 1];
    for (uint8_t k = 0; k < 5; k++) zoneRaw[k] = f[k];
  }
  requestFullRedraw();
  Serial.printf("[ui] %s page\n", p == PAGE_GRID ? "grid" : p == PAGE_ZONE ? "zone" : "pucks");
}

// Draw at most one item. Returns true if it drew something.
bool drawStep() {
  if (sliceClear >= 0) {                          // sliced full-screen clear, one band at a time
    tft.fillRect(0, sliceClear * (H / BANDS), W, H / BANDS, HX8357_BLACK);
    if (++sliceClear == BANDS) { sliceClear = -1; markAllDirty(); }
    return true;
  }
  if (statusDirty) { drawStatus(); statusDirty = false; return true; }
  uint32_t now = millis();
  if (page == PAGE_ZONE && infoDirty) {
    // Title, labels, bar right away; the live value lines and swatch at most 10x a second.
    for (uint8_t k = 0; k < INFO_COUNT; k++) {
      if (!(infoDirty & (1 << k))) continue;
      bool live = k == INFO_LINE1 || k == INFO_LINE2 || k == INFO_SWATCH;
      if (live && now - infoDrawnMs < TILE_MIN_MS) continue;
      drawInfoItem(k); infoDirty &= ~(1 << k);
      if (live && !(infoDirty & ((1 << INFO_LINE1) | (1 << INFO_LINE2) | (1 << INFO_SWATCH)))) infoDrawnMs = now;
      return true;
    }
  }
  if (page == PAGE_PUCKS) {
    for (uint8_t k = 0; k < PK_COUNT; k++)
      if (pkDirty & (1UL << k)) { drawPkItem(k); pkDirty &= ~(1UL << k); return true; }
    return false;                                 // no tiles on this page
  }
  static uint8_t next = 0;                        // round robin so every tile gets a turn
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

void selectZone(uint8_t i) {
  int8_t old = selected;
  selected = i;
  if (old >= 0) tiles[old].dirty = true;
  tiles[i].dirty = true; tiles[i].drawnMs = 0;
}

void handleTouch(int16_t x, int16_t y) {
  if (page == PAGE_GRID) {
    if (y < STATUS_H || y >= H - BAR_H) return;   // bottom bar: no grid-page buttons yet
    uint8_t i = (y - STATUS_H) / TILE_H * 8 + x / TILE_W;
    if (i >= 16) return;
    if (i == selected) { Serial.printf("[touch] zone %u: open\n", i + 1); openPage(PAGE_ZONE); }
    else { selectZone(i); Serial.printf("[touch] zone %u selected\n", i + 1); }
    return;
  }
  if (page == PAGE_PUCKS) {
    if (y >= H - BAR_H) {
      if (x >= BACK_X && x < BACK_X + BACK_W) { Serial.printf("[touch] back to the zone page\n"); openPage(PAGE_ZONE); }
      else if (x >= OFF_X && x < OFF_X + OFF_W) sendColor(0, 0, 0);
      return;
    }
    if (y >= PK_ROW_Y0 && y < PK_ROW_Y0 + PK_ROWS * PK_ROW_H) {
      uint8_t r = (y - PK_ROW_Y0) / PK_ROW_H, idx[PK_ROWS], n = zonePucks(selected + 1, idx);
      if (r >= n) return;
      memcpy(selUid, pucks[idx[r]].uid, 8); haveSel = true;
      pkDirty |= PK_ROWS_MASK;
      setMsg("now tap a color");
      Serial.printf("[touch] puck row %u picked\n", r);
      return;
    }
    if (y >= PK_SW_Y && y < PK_SW_Y + PK_SW_H) {
      uint8_t i = x / TILE_W;
      if (i < PK_SWATCHES) sendColor(SWATCH_RGB[i][0], SWATCH_RGB[i][1], SWATCH_RGB[i][2]);
    }
    return;
  }
  // Zone page
  if (y >= H - BAR_H) {
    if (x >= BACK_X && x < BACK_X + BACK_W) { Serial.printf("[touch] back to the grid\n"); openPage(PAGE_GRID); }
    else if (x >= PUCKS_X && x < PUCKS_X + PUCKS_W && pucksZone(selected)) {
      Serial.printf("[touch] pucks page\n"); openPage(PAGE_PUCKS);
    }
    return;
  }
  if (y >= MINI_Y0) {                             // the strip: switch zones in place
    uint8_t i = (y - MINI_Y0) / MINI_H * 8 + x / TILE_W;
    if (i >= 16 || i == selected) return;
    int8_t old = selected;
    selectZone(i);
    const uint8_t* f = &dmx[puck::dmxZoneStart(i + 1, DMX_START) - 1];
    for (uint8_t k = 0; k < 5; k++) zoneRaw[k] = f[k];
    infoDirty |= (1 << INFO_TITLE) | (1 << INFO_LINE1) | (1 << INFO_LINE2) | (1 << INFO_LINE3) | (1 << INFO_SWATCH) | INFO_PUCKS;
    if (pucksZone(old) != pucksZone(i)) infoDirty |= 1 << INFO_BAR;   // PUCKS button appears / goes
    infoDrawnMs = 0;
    Serial.printf("[touch] zone page: zone %u\n", i + 1);
  }
}

// Touch -> screen. TOUCH_RAW_LOG=1 logs every sample while a finger is down (calibration).
#ifndef TOUCH_RAW_LOG
#define TOUCH_RAW_LOG 0
#endif
// Raw -> landscape screen (rotation 1). Capacitive: the fm-1_flasher calibration (9 targets, ~15 px).
// Resistive: affine fit from tests/tft_touch_cal (9 targets, 2026-12-08: mean 3.2 px, worst 5.0 px):
// x = a*rx + b*ry + c, y = d*rx + e*ry + f. Rerun tft_touch_cal for another panel.
constexpr float TSC_CAL[6] = {0.002183f, 0.129605f, -31.36f, -0.089903f, 0.000033f, 337.09f};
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
    x = lroundf(TSC_CAL[0] * rx + TSC_CAL[1] * ry + TSC_CAL[2]);
    y = lroundf(TSC_CAL[3] * rx + TSC_CAL[4] * ry + TSC_CAL[5]);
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

void logReply(float rssi, uint32_t dtUs) {
  const uint8_t* r = reply;
  const uint8_t* u = r + puck::OFF_R_UID;
  uint8_t fl = r[puck::OFF_R_FLAGS];
  char batt[16] = "n/a";
  if (fl & puck::RFLAG_BATT) snprintf(batt, sizeof batt, "%.3f V", puck::getU16(r + puck::OFF_R_BATT_MV) / 1000.0f);
  uint32_t good = puck::getU32(r + puck::OFF_R_GOOD), lost = puck::getU32(r + puck::OFF_R_LOST);
  Serial.printf("[ping] seq %u reply%s after %lu us from %02X%02X%02X%02X%02X%02X%02X%02X: zone %u (switch %X)%s, "
                "batt %s, ping heard at %d dBm, reply heard at %.0f dBm, up %lu s, frames %lu good %lu lost "
                "(%lu/%lu pings answered)\n",
                r[puck::OFF_SEQ], r[puck::OFF_SEQ] == pingSeq ? "" : " (SEQ MISMATCH)", dtUs,
                u[0], u[1], u[2], u[3], u[4], u[5], u[6], u[7], r[puck::OFF_R_ZONE], r[puck::OFF_R_CODE],
                (fl & puck::RFLAG_NONDMX) ? " NON-DMX" : "", batt, (int8_t)r[puck::OFF_R_PING_RSSI], rssi,
                puck::getU32(r + puck::OFF_R_UPTIME_S), good, lost, pingReplies, pingsSent);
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
    if (page == PAGE_ZONE && selected >= 0) {
      const uint8_t* f = &dmx[puck::dmxZoneStart(selected + 1, DMX_START) - 1];
      if (f[0] != zoneRaw[0] || f[4] != zoneRaw[4]) infoDirty |= 1 << INFO_LINE1;
      if (f[1] != zoneRaw[1] || f[2] != zoneRaw[2] || f[3] != zoneRaw[3]) infoDirty |= 1 << INFO_LINE2;
      if (memcmp(f, zoneRaw, 4) != 0) infoDirty |= 1 << INFO_SWATCH;
      memcpy(zoneRaw, f, 5);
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
    if (page == PAGE_ZONE) infoDirty |= INFO_PUCKS;   // "heard N s ago"
    if (page == PAGE_PUCKS) pkDirty |= PK_ROWS_MASK;  // LOST / ok
    lateSends = maxLateMs = drawSteps = maxDrawUs = 0;
  }

  // 0. Listening for a ping reply: take it as soon as it's in, or give up before the next send slot.
  if (listening) {
    if (digitalRead(PIN_RFM_DIO0)) {           // PayloadReady (RX mode)
      uint32_t dtUs = micros() - pingEndUs;
      float rssi = radio.getRSSI();
      int16_t rs = radio.readData(reply, puck::FRAME_LEN);
      listening = false;
      bool ok = rs == RADIOLIB_ERR_NONE && puck::isReply(reply);
      if (ok) storeReply(rssi);
      if (listenCmd) {
        uint8_t fl = reply[puck::OFF_R_FLAGS];
        if (ok && reply[puck::OFF_SEQ] == cmd.seq && memcmp(reply + puck::OFF_R_UID, cmd.uid, 8) == 0
            && (fl & puck::RFLAG_ACK)) {
          cmd.active = false;
          char m[24];
          if (fl & puck::RFLAG_REFUSED) setMsg("REFUSED: DMX zone", HX8357_RED);
          else { snprintf(m, sizeof m, "OK %lums%s", millis() - cmd.startMs, cmd.tries > 1 ? " resent" : "");
                 setMsg(m, HX8357_GREEN); }
          Serial.printf("[cmd] seq %u acked%s after %lu us (try %u), reply heard at %.0f dBm\n", cmd.seq,
                        (fl & puck::RFLAG_REFUSED) ? " but REFUSED" : "", dtUs, cmd.tries, rssi);
        } else Serial.printf("[cmd] seq %u: unexpected reply (%d)\n", cmd.seq, rs);
      } else if (ok) { pingReplies++; logReply(rssi, dtUs); }
      else { replyBad++; Serial.printf("[ping] seq %u: bad reply (%d)\n", pingSeq, rs); }
    } else if ((int32_t)(now - listenUntil) >= 0) {
      listening = false;
      radio.standby();
      if (listenCmd) {
        Serial.printf("[cmd] seq %u: no ack (try %u of %u)\n", cmd.seq, cmd.tries, CMD_TRIES);
        if (cmd.tries >= CMD_TRIES) { cmd.active = false; setMsg("no answer", HX8357_RED); }
      } else {
      pingMisses++;
      Serial.printf("[ping] seq %u: no reply (%lu replies, %lu missed of %lu pings)\n", pingSeq, pingReplies,
                    pingMisses, pingsSent);
      }
    }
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
      if (cmd.active) {                       // a command takes this slot (no show frame, bank not advanced)
        puck::buildSetColor(frame, cmd.seq, cmd.uid, cmd.rgb[0], cmd.rgb[1], cmd.rgb[2]);
        listening = false;
        cmd.tries++;
        if (radio.transmit(frame, puck::FRAME_LEN) == RADIOLIB_ERR_NONE) {
          pingEndUs = micros();
          radio.startReceive();
          listening = true; listenCmd = true;
          listenUntil = nextTx - LISTEN_GUARD_MS;
        } else {
          txErrors++;
          if (cmd.tries >= CMD_TRIES) { cmd.active = false; setMsg("TX error", HX8357_RED); }
        }
        return;
      }
      static uint32_t nextPing = 0;
      bool ping = (int32_t)(now - nextPing) >= 0;
      if (ping) nextPing = now + PING_MS;
      uint8_t sq = seq[bank]++;
      puck::buildFrame(frame, dmx, DMX_START, bank, sq, &strobeClock, ping ? puck::CMD_PING : puck::CMD_SHOW);
      listening = false;
      if (radio.transmit(frame, puck::FRAME_LEN) == RADIOLIB_ERR_NONE) sent++; else { txErrors++; ping = false; }
      if (ping) {
        pingsSent++; pingSeq = sq; pingEndUs = micros();
        radio.startReceive();
        listening = true; listenCmd = false;
        listenUntil = nextTx - LISTEN_GUARD_MS;
      }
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
