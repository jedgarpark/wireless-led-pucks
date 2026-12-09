// Touch calibration for the 3.5" TFT FeatherWing V2, resistive (TSC2007 at 0x48, IRQ on D6).
// Landscape (rotation 1), same as tft_bridge. No radio, no DMX.
//
// 1. Nine crosshairs appear one at a time. Press and hold each (a fingernail or stylus is best)
//    until it turns green, then lift.
// 2. The sketch fits an affine map  x = ax*rx + bx*ry + cx,  y = ay*rx + by*ry + cy  by least squares,
//    prints the constants (paste into tft_bridge's TSC_CAL) and the error at each target.
// 3. Test mode: a dot is drawn wherever you press; the 9 targets stay on screen for reference.
//    Tap the top-left corner box (labelled CAL) to calibrate again.

#include <Adafruit_HX8357.h>
#include <Adafruit_TSC2007.h>
#include <Wire.h>

Adafruit_HX8357 tft(9, 10, -1);
Adafruit_TSC2007 ts;
constexpr uint8_t  IRQ_PIN = 6;
constexpr uint16_t MIN_Z = 100;            // pressure below this = not a touch
constexpr int16_t  W = 480, H = 320, M = 30;
constexpr uint8_t  N = 9;
const int16_t tx[N] = {M, W / 2, W - 1 - M, M, W / 2, W - 1 - M, M, W / 2, W - 1 - M};
const int16_t ty[N] = {M, M, M, H / 2, H / 2, H / 2, H - 1 - M, H - 1 - M, H - 1 - M};
float rxAvg[N], ryAvg[N];
float cal[6] = {0, 0, 0, 0, 0, 0};          // ax, bx, cx, ay, by, cy
bool haveCal = false;

bool readRaw(int16_t& rx, int16_t& ry) {
  if (digitalRead(IRQ_PIN)) return false;
  TS_Point p = ts.getPoint();
  if (p.z < MIN_Z || (p.x == 0 && p.y == 0)) return false;
  rx = p.x; ry = p.y;
  return true;
}

void crosshair(int16_t x, int16_t y, uint16_t c) {
  tft.drawFastHLine(x - 12, y, 25, c);
  tft.drawFastVLine(x, y - 12, 25, c);
  tft.drawCircle(x, y, 6, c);
}

// Hold-to-sample: collect while pressed, keep the middle half (drops the press and lift edges).
bool sampleHold(float& mx, float& my) {
  static int16_t bx[400], by[400];
  uint16_t n = 0;
  while (!readRaw(bx[0], by[0])) delay(5);
  uint32_t t0 = millis();
  while (n < 400) {
    int16_t x, y;
    if (!readRaw(x, y)) {                    // allow brief dropouts while held
      uint32_t gap = millis();
      bool back = false;
      while (millis() - gap < 60) { if (readRaw(x, y)) { back = true; break; } delay(2); }
      if (!back) break;
    }
    bx[n] = x; by[n] = y; n++;
    if (millis() - t0 > 700 && n >= 40) break;   // enough: ~0.7 s of samples
    delay(5);
  }
  while (true) {                             // wait for a clean release
    uint32_t t = millis(); bool up = true;
    while (millis() - t < 150) { int16_t x, y; if (readRaw(x, y)) { up = false; break; } delay(5); }
    if (up) break;
  }
  if (n < 20) return false;
  uint16_t a = n / 4, b = n - n / 4;
  float sx = 0, sy = 0;
  for (uint16_t i = a; i < b; i++) { sx += bx[i]; sy += by[i]; }
  mx = sx / (b - a); my = sy / (b - a);
  return true;
}

// Least squares for v = p0*rx + p1*ry + p2 over the N points (3x3 normal equations, Cramer's rule).
bool fit(const int16_t* target, float* p) {
  double S[3][3] = {{0}}, T[3] = {0};
  for (uint8_t i = 0; i < N; i++) {
    double r[3] = {rxAvg[i], ryAvg[i], 1.0};
    for (int a = 0; a < 3; a++) { T[a] += r[a] * target[i]; for (int b = 0; b < 3; b++) S[a][b] += r[a] * r[b]; }
  }
  auto det3 = [](double m[3][3]) {
    return m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
         + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
  };
  double d = det3(S);
  if (fabs(d) < 1e-9) return false;
  for (int c = 0; c < 3; c++) {
    double m[3][3];
    for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) m[a][b] = (b == c) ? T[a] : S[a][b];
    p[c] = det3(m) / d;
  }
  return true;
}

void mapPt(float rx, float ry, float& x, float& y) {
  x = cal[0] * rx + cal[1] * ry + cal[2];
  y = cal[3] * rx + cal[4] * ry + cal[5];
}

void drawTestScreen() {
  tft.fillScreen(HX8357_BLACK);
  for (uint8_t i = 0; i < N; i++) crosshair(tx[i], ty[i], 0x7BEF);
  tft.drawRect(0, 0, 60, 30, HX8357_YELLOW);
  tft.setTextColor(HX8357_YELLOW); tft.setTextSize(2);
  tft.setCursor(12, 8); tft.print("CAL");
  tft.setTextColor(HX8357_WHITE);
  tft.setCursor(90, 8); tft.print("Test: press anywhere");
}

void calibrate() {
  tft.fillScreen(HX8357_BLACK);
  tft.setTextColor(HX8357_WHITE); tft.setTextSize(2);
  tft.setCursor(70, H / 2 - 40); tft.print("Press and hold each target");
  Serial.println("[cal] start: press and hold each crosshair");
  for (uint8_t i = 0; i < N; i++) {
    crosshair(tx[i], ty[i], HX8357_WHITE);
    float mx, my;
    while (!sampleHold(mx, my)) { crosshair(tx[i], ty[i], HX8357_RED); delay(300); crosshair(tx[i], ty[i], HX8357_WHITE); }
    rxAvg[i] = mx; ryAvg[i] = my;
    crosshair(tx[i], ty[i], HX8357_GREEN);
    Serial.printf("[cal] target %u at screen %3d,%3d: raw %.0f,%.0f\n", i + 1, tx[i], ty[i], mx, my);
    delay(250);
  }
  haveCal = fit(tx, &cal[0]) && fit(ty, &cal[3]);
  if (!haveCal) { Serial.println("[cal] fit FAILED (points degenerate), try again"); return; }
  Serial.printf("[cal] x = %.6f*rx + %.6f*ry + %.2f\n", cal[0], cal[1], cal[2]);
  Serial.printf("[cal] y = %.6f*rx + %.6f*ry + %.2f\n", cal[3], cal[4], cal[5]);
  Serial.printf("[cal] for tft_bridge: constexpr float TSC_CAL[6] = {%.6ff, %.6ff, %.2ff, %.6ff, %.6ff, %.2ff};\n",
                cal[0], cal[1], cal[2], cal[3], cal[4], cal[5]);
  float worst = 0, sum = 0;
  for (uint8_t i = 0; i < N; i++) {
    float x, y; mapPt(rxAvg[i], ryAvg[i], x, y);
    float e = sqrtf((x - tx[i]) * (x - tx[i]) + (y - ty[i]) * (y - ty[i]));
    sum += e; if (e > worst) worst = e;
    Serial.printf("[cal]   target %u: mapped %5.1f,%5.1f  error %4.1f px\n", i + 1, x, y, e);
  }
  Serial.printf("[cal] error: mean %.1f px, worst %.1f px\n", sum / N, worst);
}

void setup() {
  Serial.begin(115200);
  while (!Serial && millis() < 3000) {}
  tft.begin(); delay(300); tft.begin();      // panel has its own reset supervisor: send the setup twice
  tft.setRotation(1);
  Wire.begin();
  pinMode(IRQ_PIN, INPUT_PULLUP);
  if (!ts.begin(0x48, &Wire)) {
    Serial.println("[cal] TSC2007 not found at 0x48 (resistive V2 wing?)");
    tft.fillScreen(HX8357_RED);
    while (true) delay(100);
  }
  do calibrate(); while (!haveCal);
  drawTestScreen();
}

void loop() {
  int16_t rx, ry;
  if (!readRaw(rx, ry)) { delay(10); return; }
  float x, y; mapPt(rx, ry, x, y);
  int16_t ix = constrain((int16_t)lroundf(x), 0, W - 1), iy = constrain((int16_t)lroundf(y), 0, H - 1);
  if (ix < 60 && iy < 30) {                  // CAL box: wait for release, then calibrate again
    while (readRaw(rx, ry)) delay(10);
    do calibrate(); while (!haveCal);
    drawTestScreen();
    return;
  }
  tft.fillCircle(ix, iy, 2, HX8357_CYAN);
  static uint32_t lastLog = 0;
  if (millis() - lastLog > 200) { lastLog = millis(); Serial.printf("[test] raw %d,%d -> %d,%d\n", rx, ry, ix, iy); }
  delay(10);
}
