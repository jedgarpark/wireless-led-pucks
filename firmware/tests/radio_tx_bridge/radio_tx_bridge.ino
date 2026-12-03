// Bench test 2a (BRIDGE): radio link test. Fills the DMX buffer with a slow ramp and
// broadcasts both banks, each at 20 Hz. Pair with radio_rx_puck.

#include <PuckProtocol.h>
#include <Adafruit_NeoPixel.h>

constexpr int8_t   TX_POWER_DBM = 13;   // bench: boards are close together
constexpr uint32_t BANK_HZ      = 20;

Adafruit_NeoPixel statusPixel(1, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);
RF69 radio = puck::makeModule();
uint8_t dmx[512];
uint8_t frame[puck::FRAME_LEN];
uint8_t seq[puck::NUM_BANKS] = {0};
uint32_t sent = 0, txErrors = 0, lastTxUs = 0;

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
  static uint32_t nextTx = millis(), lastReport = 0;
  static uint8_t bank = 0;
  uint32_t now = millis();
  if ((int32_t)(now - nextTx) < 0) return;
  nextTx += 1000 / (BANK_HZ * puck::NUM_BANKS);
  if ((int32_t)(now - nextTx) > 0) nextTx = now;

  uint8_t t = now / 20;
  for (int c = 0; c < 128; c++) dmx[c] = t + c * 7;

  puck::buildFrame(frame, dmx, 1, bank, seq[bank]++);
  uint32_t t0 = micros();
  if (radio.transmit(frame, puck::FRAME_LEN) == RADIOLIB_ERR_NONE) sent++; else txErrors++;
  lastTxUs = micros() - t0;
  bank = (bank + 1) % puck::NUM_BANKS;
  digitalWrite(LED_BUILTIN, (sent & 0x10) != 0);

  if (now - lastReport >= 1000) {
    lastReport = now;
    Serial.printf("[bridge] sent=%lu txErr=%lu tx_time=%lu us\n", sent, txErrors, lastTxUs);
  }
}
