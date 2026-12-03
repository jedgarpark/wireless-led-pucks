// Bench test 0: blink the red D13 LED on the Feather RP2040 RFM69.
// Confirms toolchain, board selection (rp2040:rp2040:adafruit_feather_rfm) and upload.

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);  // LED_BUILTIN is D13 on this board
  Serial.begin(115200);
}

void loop() {
  digitalWrite(LED_BUILTIN, HIGH);
  delay(500);
  digitalWrite(LED_BUILTIN, LOW);
  delay(500);
  Serial.println("blink");
}
