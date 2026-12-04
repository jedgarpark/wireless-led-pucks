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
| MiniBoost 5V @ 1A (TPS61023) | 3×AA → 5 V for LED (and Feather) |
| 3×AA holder | NiMH preferred; alkaline supported; avoid lithium AA (3 fresh = ~5.4 V) |
| 74AHCT125 (#1787) | 3.3 V → 5 V NeoPixel data; powered from 5 V, OE to GND |
| ~1000 µF cap, ~330 Ω resistor | Across LED supply; in series with data |
| Rotary zone switch | SUNGMUN TDR-16(LG), LCSC C51025660 — confirm pinout from datasheet |
| Power switch | Rated ≥2 A (LED + boost can pull 1–1.5 A from the cells), or small switch driving a P-MOSFET |
| Status LED | 0402/0603 at 0.5–1 mA, rear/battery side; firmware option to keep dark |
| INA260 (test only) | Current measurement |

### First LED bench test (no batteries)

- 5V 2A supply (#276) + DC jack terminal adapter (#368) powers the LED and the 74AHCT125.
- JST SM 3-pin cable set (#1663) to connect the LED.
- Common ground: supply, Feather, LED.
- Cap brightness in code from the first upload (~85/255). Thermal-tape the LED to scrap aluminum.
- Don't stare into it.

### QT Py RP2040 breadboard puck (small prototype)

QT Py RP2040 + RFM69HCW breakout (#3070, 915 MHz) + one small NeoPixel. Same chip as the planned puck PCB (so OTA updates and power can be tested), 13 GPIOs including the STEMMA QT port, and the same Arduino core and `picotool` upload path as the Feathers. Firmware: `zone_puck` builds for it unchanged (flash role `qtpuck`); radio pins are set in `PuckProtocol.h`. Pins checked against the core's `variants/adafruit_qtpy/pins_arduino.h`; first run 2026-12-03: 20 packets/s, 0 lost, RSSI ~−31 dBm on the bench.

The QT Py M0 (SAMD21) was the first breadboard puck (2026-12-02, results in `test-plan.md`). It has the same pad labels, so the **wiring below is identical**: swap the board on the breadboard. Flash role for the M0 is now `qtpuckm0`. The M0 isn't planned for the real puck: 11 GPIOs for 13 needs, and no ready-made OTA loader.

| RFM69 breakout | QT Py pad | RP2040 GPIO | Notes |
| --- | --- | --- | --- |
| VIN | 5V | — | Breakout has its own 3.3 V regulator and level shifting |
| GND | GND | — | |
| SCK | SCK | 6 | SPI0 |
| MISO | MI | 4 | |
| MOSI | MO | 3 | |
| CS | A3 | 26 | |
| G0 | A2 | 27 | Packet-received interrupt |
| RST | A1 | 28 | Optional; RadioLib can run without it if a pin is needed later |
| EN | — | — | Leave unconnected (pulled up on the breakout) |
| ANT | — | — | **Needs an antenna**: 78 mm (3.1") wire on the ANT pad, or uFL/SMA |

| NeoPixel | QT Py pad | RP2040 GPIO | Notes |
| --- | --- | --- | --- |
| DIN | TX | 20 | ~330 Ω series resistor |
| + | 3V | — | One small pixel only; 3.3 V supply avoids a level shifter. The 3W LED needs 5 V + 74AHCT1G125 |
| − | GND | — | |

- The QT Py has **no D13 LED**. Its on-board NeoPixel (RP2040: GPIO12, power on GPIO11; M0: D11, power D12) is the status light: green blip = good, amber blink = losing packets, red = no signal, magenta blink = radio not found.
- Left free for later: A0 (battery voltage), SDA/SCL (OLED for range tests, or the rotary switch), RX, and on the RP2040 the STEMMA QT pair (SDA1/SCL1 = GPIO22/23) and the BOOT button (readable as an input).
- Pin budget for the real puck is 13 needed, 13 available on the RP2040 (11 on the M0, which needs workarounds: skip radio RST, or read the rotary switch on one analog pin through a resistor ladder).

## Real puck PCB: requirements for OTA updates

Over-the-air firmware updates are a planned feature (see `protocol.md`). Design the puck PCB so they work:

- **MCU:** RP2040 (or RP2350), whose Arduino core already has power-fail-safe, signed OTA updates.
- **QSPI flash:** room for the program, a LittleFS partition holding at least one compressed update image plus settings, and growth. 2 MB is plenty for today's ~77 KB firmware; 4 MB costs little more.
- **Battery sense** on an ADC pin (divider from the pack, switched so it doesn't drain in storage): pucks refuse an update when the battery is too low to finish.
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
