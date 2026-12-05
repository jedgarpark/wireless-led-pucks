// Bench tests 1 + 3 (BRIDGE): receive real DMX512 from the M5Stack Unit DMX and broadcast it.
// Same radio output as fx_bridge (two bank frames, 20 Hz each, shared strobe clock), but the
// DMX buffer comes from the console instead of a canned sequence. Pair with zone_puck.
//
// Wiring (docs/hardware.md, "DMX input"): Unit DMX Grove yellow -> Feather RX (GPIO1),
// red -> 5V (USB), black -> GND, white (unit's TXD) best left unconnected: its pull-up keeps the
// unit's auto-direction circuit in receive. If it is connected to TX (GPIO0, e.g. through a Grove
// shield), setup() pulls GPIO0 up. The unit's logic side is 3.3 V (on-board LDO).
//
// DMX receive: RP2040 UART0 at 250 kbaud 8N2, driven by our own IRQ (not Serial1) so we can see
// the break: a break arrives as a 0x00 with the BE flag in UARTDR, which marks the start of a
// frame. Frames with a non-zero start code (RDM, text, etc.) are ignored.
//
// DMX loss: the bridge keeps sending the last good look for DMX_HOLD_MS, then stops
// transmitting so the pucks run their own failsafe (hold 2 s, fade to dark over 1 s).
//
// Status NeoPixel: green = DMX OK, yellow = DMX lost (still sending), red = DMX lost (not
// sending), blue = no DMX seen since boot. Serial log twice a second: DMX rate and errors,
// zone 1 and zone 16 (test 1 pass criteria).

#include <PuckProtocol.h>
#include <Adafruit_NeoPixel.h>
#include <hardware/uart.h>
#include <hardware/irq.h>
#include <hardware/gpio.h>

constexpr int8_t   TX_POWER_DBM = 13;
constexpr uint32_t BANK_HZ      = 20;      // each bank's update rate
constexpr uint16_t DMX_START    = 1;       // console address of zone 1
constexpr uint32_t DMX_HOLD_MS  = 3000;    // keep sending the last look this long after DMX stops
constexpr uint     DMX_RX_PIN   = PIN_SERIAL1_RX;   // GPIO1 = UART0 RX on the Feather RP2040 RFM
constexpr uint     DMX_TXD_PIN  = PIN_SERIAL1_TX;   // GPIO0: pulled up in case the unit's TXD wire is connected
                                                    // (Grove shields wire it to the Feather's TX). LOW = unit transmits.
uart_inst_t* const DMX_UART     = uart0;
constexpr uint32_t LOG_MS       = 500;

// ---------- DMX receiver (ISR side) ----------
volatile uint8_t  rxBuf[513];              // [0] = start code, [1..512] = slots
volatile uint16_t rxIdx = 0;
volatile bool     rxInFrame = false;       // true after a break, until the frame is done
volatile uint8_t  dmxLatest[512];
volatile uint16_t dmxLatestSlots = 0;
volatile uint32_t dmxFrames = 0, dmxBreaks = 0, dmxFramingErr = 0, dmxOverrun = 0, dmxOtherStart = 0;
volatile uint32_t dmxLastFrameMs = 0;

static void publishFrame() {
  if (!rxInFrame || rxIdx < 2) return;     // need start code + at least one slot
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
    if (dr & UART_UARTDR_BE_BITS) {        // break = start of the next frame
      publishFrame();
      dmxBreaks++;
      rxIdx = 0; rxInFrame = true;
      continue;
    }
    if (dr & UART_UARTDR_FE_BITS) {        // framing error mid-frame: drop this frame
      dmxFramingErr++;
      rxInFrame = false;
      continue;
    }
    if (!rxInFrame) continue;
    rxBuf[rxIdx++] = (uint8_t)dr;
    if (rxIdx == 513) { publishFrame(); rxInFrame = false; }   // full frame: don't wait for the next break
  }
}

static void dmxBegin() {
  uart_init(DMX_UART, 250000);
  uart_set_format(DMX_UART, 8, 2, UART_PARITY_NONE);
  uart_set_hw_flow(DMX_UART, false, false);
  uart_set_fifo_enabled(DMX_UART, true);
  gpio_set_function(DMX_RX_PIN, GPIO_FUNC_UART);
  gpio_pull_up(DMX_RX_PIN);                // idle high if the unit is unplugged
  irq_set_exclusive_handler(UART0_IRQ, dmxIrq);
  irq_set_enabled(UART0_IRQ, true);
  uart_set_irq_enables(DMX_UART, true, false);   // RX + RX timeout
}

// ---------- bridge ----------
Adafruit_NeoPixel statusPixel(1, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);
RF69 radio = puck::makeModule();
uint8_t dmx[512];                          // main-loop copy, zeros until the first frame
uint16_t dmxSlots = 0;
uint8_t frame[puck::FRAME_LEN];
uint8_t seq[puck::NUM_BANKS] = {0};
puck::StrobeClock strobeClock;
uint32_t sent = 0, txErrors = 0;

void setStatus(uint32_t c) {
  static uint32_t last = 1;
  if (c != last) { statusPixel.setPixelColor(0, c); statusPixel.show(); last = c; }
}

void printZone(uint8_t z) {
  const uint8_t* f = &dmx[puck::dmxZoneStart(z, DMX_START) - 1];
  Serial.printf(" z%-2u D%3u R%3u G%3u B%3u S%3u", z, f[puck::CH_DIMMER], f[puck::CH_RED],
                f[puck::CH_GREEN], f[puck::CH_BLUE], f[puck::CH_STROBE]);
}

void setup() {
  // First thing: the RP2040's reset-default pull-down on GPIO0 can fight the unit's 100k pull-up
  // and switch it into transmit (driving a break onto the DMX line). Pull it up instead. A pull-up,
  // not an output: if the cable is crossed, GPIO0 sees the unit's data output and must not drive it.
  pinMode(DMX_TXD_PIN, INPUT_PULLUP);

  statusPixel.begin();
  statusPixel.setBrightness(20);
  setStatus(statusPixel.Color(0, 0, 255));   // blue = no DMX yet

  Serial.begin(115200);
  while (!Serial && millis() < 3000) {}
  pinMode(LED_BUILTIN, OUTPUT);

  int16_t s = puck::beginRadio(radio, TX_POWER_DBM);
  Serial.printf("[bridge] radio init: %s (%d), DMX start %u, hold %lu ms\n",
                s == RADIOLIB_ERR_NONE ? "OK" : "FAIL", s, DMX_START, DMX_HOLD_MS);
  while (s != RADIOLIB_ERR_NONE) { digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN)); delay(100); }

  dmxBegin();
}

void loop() {
  static uint32_t nextTx = millis(), nextLog = millis(), lastFrames = 0, lastSeen = 0;
  static uint8_t bank = 0;
  uint32_t now = millis();

  // Take the newest complete DMX frame.
  noInterrupts();
  uint32_t frames = dmxFrames, lastMs = dmxLastFrameMs;
  if (frames != lastSeen) {
    for (uint16_t i = 0; i < 512; i++) dmx[i] = dmxLatest[i];
    dmxSlots = dmxLatestSlots;
  }
  interrupts();
  if (frames != lastSeen) { lastSeen = frames; digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN)); }
  // Slots past the end of a short frame stay at their last value (zeros at boot).

  // Wiring diagnostic: how often each Grove pin reads low (DMX data = lots of lows on RX).
  static uint32_t rxLow = 0, txLow = 0, samples = 0;
  samples++;
  if (!gpio_get(DMX_RX_PIN)) rxLow++;
  if (!gpio_get(DMX_TXD_PIN)) txLow++;

  bool everDmx = frames > 0;
  uint32_t age = now - lastMs;
  bool dmxOk = everDmx && age < 1000;
  bool sending = everDmx && age < DMX_HOLD_MS;
  setStatus(!everDmx ? statusPixel.Color(0, 0, 255)
            : dmxOk  ? statusPixel.Color(0, 255, 0)
            : sending ? statusPixel.Color(255, 160, 0)
                      : statusPixel.Color(255, 0, 0));

  if ((int32_t)(now - nextLog) >= 0) {
    nextLog += LOG_MS;
    noInterrupts();
    uint32_t brk = dmxBreaks, fe = dmxFramingErr, oe = dmxOverrun, other = dmxOtherStart;
    interrupts();
    uint32_t fps = (frames - lastFrames) * 1000 / LOG_MS;
    lastFrames = frames;
    Serial.printf("[dmx] %3lu fps slots=%3u brk=%lu fe=%lu oe=%lu alt=%lu %s |", fps, dmxSlots, brk, fe, oe, other,
                  !everDmx ? "NO DMX" : dmxOk ? "ok" : sending ? "LOST(hold)" : "LOST(off)");
    printZone(1); printZone(16);
    Serial.printf(" | sent=%lu txErr=%lu | lows rx=%lu tx=%lu of %lu\n", sent, txErrors, rxLow, txLow, samples);
    rxLow = txLow = samples = 0;
  }

  if ((int32_t)(now - nextTx) < 0) return;
  nextTx += 1000 / (BANK_HZ * puck::NUM_BANKS);      // 25 ms: alternate banks
  if ((int32_t)(now - nextTx) > 0) nextTx = now;
  if (!sending) return;                               // pucks' own failsafe takes over

  strobeClock.update(dmx, DMX_START, micros());
  puck::buildFrame(frame, dmx, DMX_START, bank, seq[bank]++, &strobeClock);
  if (radio.transmit(frame, puck::FRAME_LEN) == RADIOLIB_ERR_NONE) sent++; else txErrors++;
  bank = (bank + 1) % puck::NUM_BANKS;
}
