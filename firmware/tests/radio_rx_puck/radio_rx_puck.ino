// Bench test 2b (PUCK): radio link test. Receives both banks and reports packet rate,
// loss (from per-bank sequence gaps) and RSSI once a second. Pair with radio_tx_bridge.

#include <PuckProtocol.h>
#include <Adafruit_NeoPixel.h>

Adafruit_NeoPixel statusPixel(1, PIN_NEOPIXEL, NEO_GRB + NEO_KHZ800);
RF69 radio = puck::makeModule();
volatile bool rxFlag = false;
void onRx() { rxFlag = true; }

uint8_t frame[puck::FRAME_LEN];
bool haveSeq[puck::NUM_BANKS] = {false};
uint8_t lastSeq[puck::NUM_BANKS] = {0};

uint32_t totGood = 0, totLost = 0, totCrc = 0, totBad = 0;
uint32_t winGood[puck::NUM_BANKS] = {0}, winLost = 0;
float rssiSum = 0, rssiMin = 0, rssiMax = -200;

void setup() {
  statusPixel.begin();
  statusPixel.setBrightness(20);
  statusPixel.setPixelColor(0, statusPixel.Color(255, 20, 100));  // pink = puck
  statusPixel.show();

  Serial.begin(115200);
  while (!Serial && millis() < 3000) {}
  pinMode(LED_BUILTIN, OUTPUT);

  int16_t s = puck::beginRadio(radio, 13);
  Serial.printf("[puck] radio init: %s (%d)\n", s == RADIOLIB_ERR_NONE ? "OK" : "FAIL", s);
  while (s != RADIOLIB_ERR_NONE) { digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN)); delay(100); }

  radio.setIrqAction(onRx);
  radio.startReceive();
}

void handlePacket() {
  int16_t s = radio.readData(frame, puck::FRAME_LEN);
  float rssi = radio.getRSSI();
  radio.startReceive();

  if (s == RADIOLIB_ERR_CRC_MISMATCH) { totCrc++; return; }
  if (s != RADIOLIB_ERR_NONE || !puck::frameValid(frame)) { totBad++; return; }

  uint8_t b = puck::frameBank(frame), seq = frame[puck::OFF_SEQ];
  if (haveSeq[b]) {
    uint8_t gap = (uint8_t)(seq - lastSeq[b]);
    if (gap == 0 || gap >= 128) return;
    totLost += gap - 1; winLost += gap - 1;
  }
  haveSeq[b] = true;
  lastSeq[b] = seq;

  uint32_t n = winGood[0] + winGood[1];
  totGood++; winGood[b]++;
  rssiSum += rssi;
  if (n == 0 || rssi < rssiMin) rssiMin = rssi;
  if (rssi > rssiMax) rssiMax = rssi;
  digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));
}

void loop() {
  if (rxFlag) { rxFlag = false; handlePacket(); }

  static uint32_t lastReport = 0;
  uint32_t now = millis();
  if (now - lastReport >= 1000) {
    lastReport = now;
    uint32_t n = winGood[0] + winGood[1];
    if (n) {
      Serial.printf("[puck] bank0=%lu bank1=%lu pkt/s lost=%lu RSSI avg/min/max=%.0f/%.0f/%.0f dBm | total good=%lu lost=%lu (%.2f%%) crc=%lu bad=%lu\n",
                    winGood[0], winGood[1], winLost, rssiSum / n, rssiMin, rssiMax,
                    totGood, totLost, 100.0f * totLost / (totGood + totLost), totCrc, totBad);
    } else {
      Serial.printf("[puck] NO PACKETS | total good=%lu lost=%lu crc=%lu bad=%lu\n", totGood, totLost, totCrc, totBad);
    }
    winGood[0] = winGood[1] = winLost = 0; rssiSum = 0; rssiMax = -200;
  }
}
