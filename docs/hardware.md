# Hardware

Prices and part numbers were checked during planning (Nov–Dec 2026); verify stock before ordering.

## Bench DMX source

- QLC+ 5.3.1 (arm64) on macOS. No USB-DMX drivers needed; **don't install FTDI VCP drivers** (they interfere with QLC+). In Inputs/Outputs, enable the ENTTEC's output on Universe 1.
- ENTTEC DMX USB Pro (70304): female XLR5 out, male XLR5 in, 1500 V isolation, RDM. Its input can later capture the SHoW Baby's output.
- Cable to the Unit DMX: **XLR5 male → XLR3 male, straight-through** (1-1, 2-2, 3-3; not phase-reversed). ENTTEC's own 70029 adapter (5M → 3F) does not fit the Unit DMX on its own.

## Bridge

| Part | Notes |
| --- | --- |
| Feather RP2040 RFM69, 915 MHz (Adafruit #5712) | Bridge MCU + radio |
| uFL SMT antenna connector | Solder onto the Feather's uFL footprint; remove any wire antenna |
| SMA-to-uFL cable (#851) | **SMA**, not RP-SMA. Leave the uFL end connected; strain-relieve it |
| 915 MHz SMA antenna | Right-angle mini quad-band GSM 2 dBi (permanent); GSG ANT700 (adjustable, for tests). Not the ANT500 (too long) or the #3340 kit (RP-SMA) |
| M5Stack Unit DMX (U183) | CA-IS3092W isolated RS-485 (5 kVrms), XLR3 **female**, 120 Ω termination switch (turn on: bridge is end of line). Grove pins: GND, 5V, UART_RX, UART_TX — RX/TX naming is from the M5 host's view; swap if no data. No enable pin exposed |
| SHoW Baby (City Theatrical) | Show-time DMX source, set as receiver; XLR5 female out → XLR5 male to XLR3 male cable |

Mount the antenna high, on a metal lid/plate for a ground plane.

## Puck prototype

| Part | Notes |
| --- | --- |
| Feather RP2040 RFM69, 915 MHz | 78 mm quarter-wave wire antenna on the antenna pad |
| Adafruit 3W NeoPixel, WS2811 (#4544) | Needs 5 V at ≥0.5 A. Aluminum board needs extra heatsinking at full power. Color order varies (`NEO_GRB` vs `NEO_RGB`) |
| Adafruit MiniBoost 5V @ 1A (TPS61023, #4654) | 3×AA → 5 V for LED (and Feather) |
| 3×AA holder | NiMH preferred; alkaline supported; avoid lithium AA (3 fresh = ~5.4 V) |
| 74AHCT125 (#1787) | 3.3 V → 5 V NeoPixel data; powered from 5 V, OE to GND |
| ~1000 µF cap, ~330 Ω resistor | Across LED supply; in series with data |
| Rotary zone switch | SUNGMUN TDR-16(LG), LCSC C51025660 — confirm pinout from datasheet |
| Power switch | Rated ≥2 A (LED + boost can pull 1–1.5 A from the cells), or small switch driving a P-MOSFET |
| Status LED | 0402/0603 at 0.5–1 mA, rear/battery side; firmware option to keep dark |
| INA260 (test only) | Current measurement |

### Power and LED wiring (battery puck)

```
3×AA pack (+) ──► power switch ──┬──► MiniBoost VIN
                                 │
                                 └──► 100k ──┬── A0 (battery sense)
                                             │
                                           100k + 100 nF
                                             │
3×AA pack (−) ───────────────────────────────┴──► GND (common to everything)

MiniBoost 5V out ──┬──► 1000 µF cap (+) ──► 3W NeoPixel 5V
                   ├──► QT Py 5V pad (Feather: USB pin)
                   ├──► RFM69 breakout VIN
                   └──► 74AHCT125 VCC

QT Py TX ──► 74AHCT125 in ──► out ──► 330 Ω ──► 3W NeoPixel DIN
             (OE to GND)
```

- Switch before the boost: when off, the boost and the battery divider draw nothing.
- One common ground for pack, boost, board, LED and level shifter. Put the 1000 µF cap close to the LED.
- **Level shifter is required** for the 3W LED: its WS2811 runs at 5 V and needs ≥ 0.7 × VDD ≈ 3.5 V for a logic high; the RP2040's 3.3 V is below spec (works on the bench, marginal across temperature, wire length and parts). Custom PCB: 74AHCT1G125 (SOT-23-5). The small breadboard NeoPixel runs from 3 V, so it needs none.
- Current: ~200 mA at 5 V for the LED at the ~1 W cap, plus board and radio, well inside the MiniBoost's 1 A. Full 3 W would be near its limit.
- **Unchecked:** how the QT Py's / Feather's USB power path behaves with 5 V fed in from the boost. Until checked, switch the battery off before plugging in USB.

### Level shifter wiring: 74AHCT125 (breadboard, Xiao or QT Py)

14-pin DIP across the breadboard's center gap. Only channel 1 is used: 3.3 V data in, 5 V data out.

```
        ┌──∪──┐
 1OE  1 │     │ 14  VCC
  1A  2 │     │ 13  4OE
  1Y  3 │     │ 12  4A
 2OE  4 │     │ 11  4Y
  2A  5 │     │ 10  3OE
  2Y  6 │     │  9  3A
 GND  7 │     │  8  3Y
        └─────┘
```

| Pin | Name | Connect to |
| --- | --- | --- |
| 14 | VCC | 5 V rail (bench 5 V supply or MiniBoost output, same as the 3W LED); 0.1 µF from pin 14 to pin 7, close to the chip |
| 7 | GND | Common ground |
| 1 | 1OE | GND (channel enable, active low) |
| 2 | 1A | Xiao D6/TX (GPIO0); QT Py TX (GPIO20) |
| 3 | 1Y | 330 Ω → 3W NeoPixel DIN |
| 4, 10, 13 | 2OE, 3OE, 4OE | 5 V (unused channels off) |
| 5, 9, 12 | 2A, 3A, 4A | GND (no floating inputs) |
| 6, 8, 11 | 2Y, 3Y, 4Y | Not connected |

3W NeoPixel: 5V and GND to the same 5 V rail with the 1000 µF cap close to the LED; DOUT not connected.

Before connecting the 3W LED:
- Reflash `zone_puck` with **`POWER_BUDGET = 255`**. The bench default (765, no cap) would let full white draw ~3 W (~600 mA).
- Power the LED from a bench 5 V supply (test 2 in `test-plan.md`), not the Xiao's/QT Py's 5V pad; the boards' USB power path current limit is unchecked. Join the supply's ground to the board's GND.
- Move the TX wire from the small NeoPixel to pin 2; the small NeoPixel comes off (no spare pin for it).

### First LED bench test (no batteries)

- 5V 2A supply (#276) + DC jack terminal adapter (#368) powers the LED and the 74AHCT125.
- JST SM 3-pin cable set (#1663) to connect the LED.
- Common ground: supply, Feather, LED.
- Set the power cap in code from the first upload (`POWER_BUDGET = 255` in `zone_puck`, ~1 W). Thermal-tape the LED to scrap aluminum.
- Don't stare into it.

### QT Py RP2040 breadboard puck (small prototype)

QT Py RP2040 + RFM69HCW breakout (#3070, 915 MHz) + one small NeoPixel. Same chip as the planned puck PCB (so OTA updates and power can be tested), and the same Arduino core and `picotool` upload path as the Feathers. Uses only the 11 edge pads (pin budget below). Firmware: `zone_puck` builds for it unchanged (flash role `qtpuck`); radio pins are set in `PuckProtocol.h`. Pins checked against the core's `variants/adafruit_qtpy/pins_arduino.h`; first run 2026-12-03: 20 packets/s, 0 lost, RSSI ~−31 dBm on the bench.

The QT Py M0 (SAMD21) was the first breadboard puck (2026-12-02, results in `test-plan.md`). It has the same pad labels, so the **wiring below is identical**: swap the board on the breadboard. Flash role for the M0 is now `qtpuckm0`. The M0 isn't planned for the real puck: no ready-made OTA loader.

**Seeed Xiao RP2040** (flash role `xiaopuck`) is a drop-in on the same breadboard: same footprint and pad positions, so the wiring is identical; only its labels differ. Same RP2040 and core; 2 MB flash (enough for firmware + an OTA image). First run 2026-12-03: 20 packets/s, 0 lost, RSSI ~−31 dBm on the bench, no code or wiring changes beyond the pin map.

| QT Py pad | Xiao pad | Xiao GPIO | Puck use |
| --- | --- | --- | --- |
| A0 | D0/A0 | 26 | Battery sense |
| A1 | D1/A1 | 27 | Zone switch |
| A2 | D2/A2 | 28 | Radio G0 |
| A3 | D3/A3 | 29 | Radio CS |
| SDA | D4/SDA | 6 | Zone switch |
| SCL | D5/SCL | 7 | Zone switch |
| TX | D6/TX | 0 | NeoPixel data |
| RX | D7/RX | 1 | Zone switch |
| SCK / MI / MO | D8 / D9 / D10 | 2 / 4 / 3 | Radio SPI |
| 5V / GND / 3V | 5V / GND / 3V3 | — | Power |

On-board NeoPixel (status) is GPIO12 with power on GPIO11, same as the QT Py RP2040. The Xiao also has a small RGB user LED (GPIO16/17/25, active low), unused for now.

| RFM69 breakout | QT Py pad | RP2040 GPIO | Notes |
| --- | --- | --- | --- |
| VIN | 5V | — | Breakout has its own 3.3 V regulator and level shifting |
| GND | GND | — | |
| SCK | SCK | 6 | SPI0 |
| MISO | MI | 4 | |
| MOSI | MO | 3 | |
| CS | A3 | 26 | |
| G0 | A2 | 27 | Packet-received interrupt |
| RST | GND | — | **Tie to GND** (no QT Py pin; pin budget below). Left floating, radio init failed (RadioLib −16, register writes didn't stick); tied low it's held in run. A hung radio needs a power cycle |
| EN | — | — | Leave unconnected (pulled up on the breakout) |
| ANT | — | — | **Needs an antenna**: 78 mm (3.1") wire on the ANT pad, or uFL/SMA |

| NeoPixel | QT Py pad | RP2040 GPIO | Notes |
| --- | --- | --- | --- |
| DIN | TX | 20 | ~330 Ω series resistor |
| + | 3V | — | One small pixel only; 3.3 V supply avoids a level shifter. The 3W LED needs 5 V + 74AHCT1G125 |
| − | GND | — | |

- The QT Py has **no D13 LED**. Its on-board NeoPixel (RP2040: GPIO12, power on GPIO11; M0: D11, power D12) is the status light: green blip = good, amber blink = losing packets, red = no signal, magenta blink = radio not found. **No external status LED on the prototype.**

**Pin budget (QT Py / Xiao prototype, decided 2026-12-03):** the 11 edge pads only, no STEMMA QT cable. Radio RST and the external status LED are dropped to fit:

| Pad | Use | Status |
| --- | --- | --- |
| SCK / MI / MO | Radio SPI | Wired |
| A3 | Radio CS | Wired |
| A2 | Radio G0 (interrupt) | Wired |
| TX | NeoPixel data (later 3W LED via level shifter) | Wired |
| A0 | Battery voltage: 100k/100k divider from the pack after the power switch (no drain when off), 100 nF on A0. Fresh alkaline ~4.8 V reads ~2.4 V | Planned (decided 2026-12-03: keep on the prototype) |
| A1, SDA, SCL, RX | Rotary zone switch, 4 code bits (internal pull-ups, common to GND) | Planned; zone set by `flash.sh` until wired |

- No spare pads. Also usable without a cable: the on-board NeoPixel (status) and, on the QT Py RP2040, the BOOT button as an input (e.g. arming OTA updates).
- The custom puck PCB uses a bare RP2040 (30 GPIOs), so it can have radio RST and a status LED again; this budget only applies to QT Py/Xiao-based pucks.

## Real puck PCB: requirements for OTA updates

Over-the-air firmware updates are a planned feature (see `protocol.md`). Design the puck PCB so they work:

- **MCU:** RP2040 (or RP2350), whose Arduino core already has power-fail-safe, signed OTA updates.
- **QSPI flash:** room for the program, a LittleFS partition holding at least one compressed update image plus settings, and growth. 2 MB is plenty for today's ~77 KB firmware; 4 MB costs little more.
- **Battery sense** on an ADC pin (decided 2026-12-03, prototype and PCB): divider from the pack after the power switch so it doesn't drain in storage. The boost hides battery sag (LED stays bright, then the puck goes dark abruptly, worst on NiMH), so this is the only warning: low-battery status, battery level in telemetry for a pre-show check, and pucks refuse an OTA update when the battery is too low to finish.
- **Keep a wired recovery path** for the first flash and for a bad update: USB data pins or pogo pads (USB D+/D−, or SWD), plus BOOTSEL and RUN reachable on test pads.
- **Status LED** so a puck can show "updating" and "update failed".
- Optional: a button or arming jumper, so pucks accept updates only after a physical action, if signing alone isn't enough.

## Power / runtime estimates (unverified — measure with INA260)

| Battery | ~1 W LED cap | Full 3 W |
| --- | --- | --- |
| 3×AA NiMH (~2000 mAh) | ~4.5–5 h | ~1.5–1.8 h |
| 3×AA alkaline | ~3.5–4.5 h | ~1 h, dims |
| 1×18650 | ~6–7 h | ~2 h |

Costume pucks: keep skin-contact surfaces below ~40–43 °C over 3 h; LED faces outward.

## RF notes

- If the production's Multiverse/SHoW Baby gear is on 900 MHz (e.g. 5907 card) rather than 2.4 GHz, the 915 MHz pucks share its band — coordinate with the RF coordinator / City Theatrical.
- FCC: continuous data at 902–928 MHz → low power (Part 15.249) or hopping/wideband (15.247). Test at low power first.
