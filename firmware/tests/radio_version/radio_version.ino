// Bench test 1: confirm the RFM69 answers over SPI.
// Reads RegVersion (0x10); an SX1231/RFM69 returns 0x24.
// Uses raw SPI (no radio library) and the board's own PIN_RFM_* definitions.

#include <SPI.h>
#include <PuckProtocol.h>   // only for this board's PIN_RFM_* pins

const uint8_t REG_OPMODE     = 0x01;  // reset default 0x04 (standby)
const uint8_t REG_BITRATEMSB = 0x02;  // reset default 0x1A
const uint8_t REG_VERSION    = 0x10;  // expect 0x24

SPISettings rfmSPI(1000000, MSBFIRST, SPI_MODE0);

uint8_t readReg(uint8_t addr) {
  SPI.beginTransaction(rfmSPI);
  digitalWrite(PIN_RFM_CS, LOW);
  SPI.transfer(addr & 0x7F);          // MSB clear = read
  uint8_t v = SPI.transfer(0x00);
  digitalWrite(PIN_RFM_CS, HIGH);
  SPI.endTransaction();
  return v;
}

void writeReg(uint8_t addr, uint8_t val) {
  SPI.beginTransaction(rfmSPI);
  digitalWrite(PIN_RFM_CS, LOW);
  SPI.transfer(addr | 0x80);          // MSB set = write
  SPI.transfer(val);
  digitalWrite(PIN_RFM_CS, HIGH);
  SPI.endTransaction();
}

// Write two patterns to RegSyncValue1 (0x2F), read each back, then restore.
bool writeReadbackOK() {
  const uint8_t REG_SYNCVALUE1 = 0x2F;
  uint8_t orig = readReg(REG_SYNCVALUE1);
  writeReg(REG_SYNCVALUE1, 0xA5); bool a = readReg(REG_SYNCVALUE1) == 0xA5;
  writeReg(REG_SYNCVALUE1, 0x5A); bool b = readReg(REG_SYNCVALUE1) == 0x5A;
  writeReg(REG_SYNCVALUE1, orig);
  return a && b;
}

void resetRadio() {
  // RFM69 reset is active HIGH: pulse >100 us, then wait 5 ms.
#if PIN_RFM_RST != RADIOLIB_NC   // QT Py pucks: RST not wired
  pinMode(PIN_RFM_RST, OUTPUT);
  digitalWrite(PIN_RFM_RST, HIGH);
  delayMicroseconds(200);
  digitalWrite(PIN_RFM_RST, LOW);
  delay(10);
#endif
}

void setup() {
  Serial.begin(115200);
  while (!Serial && millis() < 3000) {}

  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(PIN_RFM_CS, OUTPUT);
  digitalWrite(PIN_RFM_CS, HIGH);
  SPI.begin();
  resetRadio();
}

void loop() {
  uint8_t ver = readReg(REG_VERSION);
  uint8_t op  = readReg(REG_OPMODE);
  uint8_t br  = readReg(REG_BITRATEMSB);
  bool rw = writeReadbackOK();
  bool ok = (ver == 0x24) && rw;

  Serial.printf("RegVersion=0x%02X %s  write/readback %s  RegOpMode=0x%02X  RegBitrateMsb=0x%02X\n",
                ver, ver == 0x24 ? "OK" : "FAIL (expected 0x24)", rw ? "OK" : "FAIL", op, br);

  // LED: slow blink = radio OK, fast blink = not found
  int ms = ok ? 500 : 100;
  for (int i = 0; i < (ok ? 1 : 5); i++) {
    digitalWrite(LED_BUILTIN, HIGH); delay(ms);
    digitalWrite(LED_BUILTIN, LOW);  delay(ms);
  }
}
