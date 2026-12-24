# Hardware

Prices and part numbers were checked during planning (Nov–Dec 2026); verify stock before ordering.

## Puck designs

Two lines, named by their power system, each built in stages. Write the line with the stage ("Pro - carrier", "Lite - carrier"), never "the carrier" alone. Every design runs the same `zone_puck` firmware; build flags describe the hardware (`EXTLED`, `ZONE_SW`, `BATT`, …), not the design name.

- **NeoPuck Pro:** 3×AA pack (NiMH or alkaline) → MiniBoost 5 V. The show puck.
- **NeoPuck Lite:** one LiPo cell on a Feather RP2040 RFM69, charged over the Feather's USB. A simpler build for a Learn Guide, not the production puck.

| Name | Hardware | Status | Section / files |
| --- | --- | --- | --- |
| NeoPuck Pro - breadboard (QT Py / Xiao) | QT Py or Xiao RP2040 + RFM69HCW breakout #3070, 3×AA, MiniBoost, NeoRGB shifter, 3W LED | Built, tests 2–5 | "Pro - breadboard (QT Py)", "Pro - breadboard (QT Py / Xiao)" |
| NeoPuck Pro - breadboard (Feather) | Feather RP2040 RFM69, 3×AA, MiniBoost, NeoRGB shifter, 3W LED | Documented | "Pro - breadboard (Feather)" |
| NeoPuck Pro - carrier (Xiao / QT Py) | Round PCB carrying the controller, RFM69 breakout and MiniBoost as modules | v0.1 boards built and working (2026-12-14) | "NeoPuck Pro - carrier"; `hardware/carrier/` |
| NeoPuck Pro - integrated | Bare RP2040 + flash, on-board boost, bare RFM69HCW module | Draft | "NeoPuck Pro - integrated"; `hardware/puck-integrated/` |
| NeoPuck Lite - breadboard | Feather RP2040 RFM69 + LiPo, MiniBoost, NeoRGB shifter, 3W LED | Built 2026-12-16 | "NeoPuck Lite - breadboard" |
| NeoPuck Lite - carrier | The Lite on a custom PCB | Idea | — |
| NeoPuck Lite - perma | The Lite on an Adafruit Perma-Proto board | Built 2026-12-17 (Feather Doubler) | "NeoPuck Lite - perma" |

A **Pro - carrier (Feather)** (Feather on an AA carrier PCB) is possible but unlikely: the Feather costs more than a Xiao + breakout. Not puck designs: the **Feather test puck** (flash role `puck` without `EXTLED`: the Feather's own NeoPixel is the show light) and the **NeoPuck Bridge** (the bridge Feather, below). Older notes and dated results say "breadboard puck", "3W puck" or "QT Py puck" for the Pro - breadboard (QT Py / Xiao), "carrier PCB" for the Pro - carrier, "integrated puck" for the Pro - integrated, and "Feather puck" for the Feather test puck.

## Bench DMX source

- **ENTTEC EMU** on macOS is the bench console in use, with the 8-channel GDTF fixture from `fixtures/` patched 16 times from address 1.
- QLC+ 5.3.1 (arm64) also works (tried first). No USB-DMX drivers needed; **don't install FTDI VCP drivers** (they interfere with QLC+). In Inputs/Outputs, enable the ENTTEC's output on Universe 1.
- ENTTEC DMX USB Pro (70304): female XLR5 out, male XLR5 in, 1500 V isolation, RDM. Its input can later capture the SHoW Baby's output.
- Cable to the Unit DMX: **XLR5 male → XLR3 male, straight-through** (1-1, 2-2, 3-3; not phase-reversed). ENTTEC's own 70029 adapter (5M → 3F) does not fit the Unit DMX on its own.

## Bridge

| Part | Notes |
| --- | --- |
| Feather RP2040 RFM69, 915 MHz (Adafruit #5712) | Bridge MCU + radio |
| uFL SMT antenna connector | Solder onto the Feather's uFL footprint; remove any wire antenna |
| SMA-to-uFL cable (#851) | **SMA**, not RP-SMA. Leave the uFL end connected; strain-relieve it |
| 915 MHz SMA antenna | Right-angle mini quad-band GSM 2 dBi (permanent); GSG ANT700 (adjustable, for tests). Not the ANT500 (too long) or the #3340 kit (RP-SMA) |
| M5Stack Unit DMX (U183) | CA-IS3092W isolated RS-485 (5 kVrms), XLR3 **female**, 120 Ω termination switch (turn on: bridge is end of line). Grove pins: GND, 5V, UART_RX, UART_TX. 3.3 V logic (on-board LDO), auto-direction (see DMX input below), no enable pin |
| SHoW Baby (City Theatrical) | Show-time DMX source, set as receiver; XLR5 female out → XLR5 male to XLR3 male cable |

Mount the antenna high, on a metal lid/plate for a ground plane.

**Future option: screen and buttons on the bridge** (noted 2026-12-07, nothing built). Add a small screen and buttons (two options below). Uses:
- Show status: DMX present, start address, the levels each zone is receiving, packet rate.
- **Battery check before a show:** ping every puck, then list them lowest battery first, flag the ones to swap, and show how many pucks answered out of how many are expected. The battery level comes from the puck → bridge telemetry (`protocol.md`).
- Send commands to the pucks: put one puck (or a zone) into a standalone mode (see "standalone modes" under the Pro - carrier), blink a puck to identify it, read its battery level, arm OTA updates.
- **Talking to one exact puck** needs a per-puck address. Each RP2040's flash chip has a unique 64-bit ID that could serve, so the pucks need no setup. Pucks report it in telemetry. The bridge lists the pucks it has heard from (ID, zone, battery, RSSI) and sends commands addressed to an ID, or to "all in zone N". "Which puck is that?" can be answered either way round: pick an ID on the screen and that puck blinks, or press a puck's button and it shows up on the screen. Frame details belong in `protocol.md` once designed.
- **Two display options, pins checked 2026-12-08** against the core's `adafruit_feather_rfm` variant. Neither one clashes with the bridge's pins:
  - Bridge pins in use: DMX on RX (GPIO1), with TX (GPIO0) held as a pulled-up input. Radio CS/RST/DIO0 on GPIO16/17/21 (on-board). NeoPixel on GPIO4, BOOT button on GPIO7.
  - **(a) I2C OLED: Adafruit FeatherWing OLED 128×64, with 3 buttons.** Display on I2C (SDA/SCL = GPIO2/3); buttons on D9, D6, D5 (GPIO9/6/5).
    - Simplest, and no risk to sending. The OLED has its own bus, so it can run on the RP2040's second core with no locking.
    - A full frame is 1 KB: ~25 ms at 400 kHz, ~10 ms at 1 MHz.
    - Enough for status, menus and the battery list (~8 rows a page, scrolled with the buttons).
  - **(b) Touch TFT: Adafruit 3.5" 480×320 TFT FeatherWing V2, HX8357D display.** **Built and tested 2026-12-08 with the resistive version** (#3651 rev 2, TSC2007 touch): `firmware/tests/tft_bridge`, results in `test-plan.md`.
    - Touch makes menus easier, and it allows color picking: choose a color or swatch and send it to one puck, a zone or all of them, with no console. Bigger (89 × 66 mm) and draws more (backlight); fine on USB.
    - Pins (both versions): display CS D9 (GPIO9), DC D10 (GPIO10), SD CS D5 (GPIO5, unused without a card), touch IRQ D6 (GPIO6), touch on I2C (GPIO2/3, the STEMMA QT port shares that bus). LITE (backlight) isn't connected; wire it to a free pin (e.g. D11/D12) for dimming.
    - **Resistive (TSC2007 at 0x48), chosen.** It ignores stray capacitance and works with gloves. The **capacitive** version (#5872, FT5336 at 0x38) reported phantom multi-finger touches along one edge with the bench's loose wires near the glass, enough to press buttons on its own. `tft_bridge` detects either one at boot. Calibrate with `firmware/tests/tft_touch_cal` (9 targets, prints constants for `tft_bridge`; 3.2 px mean error on the bench wing).
    - **A white screen with nothing drawn:** the wing's TCS/DC solder jumpers are cut (the #5872 on hand had been rewired for another project; re-bridged), or the panel missed its setup. The panel has its own reset supervisor, separate from the Feather's reset, so a power-on can reset it after the setup was sent: `tft_bridge` sends the setup twice.
    - **The display shares the SPI bus (SCK/MO/MI = GPIO14/15/8) with the RFM69.** A full-screen redraw **measured 229 ms** in one go (24 MHz SPI), against a radio send every 25 ms. A send itself needs the bus only for the FIFO load and a few registers (then ~5 ms on air).
    - **Draw in time slices (tested):** each loop pass sends if a send is due; otherwise it does one draw step (a zone tile, the status line, one button, or one 480×16 band of a full redraw: ≤ 10 ms each) and only if the next send is more than 10 ms away. Measured: **0 late sends** in ~5,000, including sliced full redraws; a blocking full redraw stopped sending for ~210 ms (~8 sends). Text goes through an off-screen `GFXcanvas16` and one bulk transfer: GFX text with a background color drawn straight to the TFT is pixel by pixel (14 ms for one status line).
  - **Recommendation:** (b), the resistive TFT, is the working option, for touch menus and color picking; (a) stays the simpler fallback if the screen only needs menus, status and the battery check. Either way, **the radio send is the bridge's clock, and display code must never block it.**
  - Stacking: the Feather sits on the Grove shield, so a wing needs stacking headers or a Feather Doubler/Tripler, with the Grove cable still reachable.

**Open question: does the bridge need settings menu items?** (raised 2026-12-18, not decided.) For example, DMX universes or other setup. First thoughts, to check later:
- **Universe:** a DMX cable carries one universe, so the universe is picked on the SHoW Baby (or on the console's output), not on the bridge. The bridge may only need to *show* that DMX is arriving.
- **Start address:** `protocol.md` already assumes one (default 1); today it is fixed in code. This is the likeliest first menu item.
- **Other candidates:**
  - A radio channel or network ID, so two systems can run side by side without hearing each other.
  - TX power.
  - What to do when DMX is lost: hold the last frame, or go dark.
  - A show lock, so the screen can't be changed by accident during a show.
- **Planned: screen dimming / screen off** (decided 2026-12-19). A settings item sets the backlight level and a timeout after which the screen dims or goes off, so it doesn't glow backstage. A touch anywhere wakes it, and that first touch only wakes the screen: it presses nothing underneath. Needs the wing's LITE pad wired to a free PWM pin (D11 or D12; LITE is unconnected today, see "Pins" above). With the backlight off the panel can also be put to sleep (HX8357 display off / sleep commands). The touch controller (TSC2007, IRQ on D6) keeps working, which is what wakes it.
- If any of these exist, the bridge has to keep them through a power cycle (in flash), and the pucks have to match any radio setting.

### DMX input: Unit DMX → Feather RP2040 RFM69

| Unit DMX Grove wire | Feather pin | Notes |
| --- | --- | --- |
| Black (GND) | GND | |
| Red (5V) | USB (5 V) | The unit's own LDO makes 3.3 V for the transceiver |
| Yellow (data out of the unit) | RX (GPIO1, UART0 RX) | 3.3 V logic: safe for the RP2040. M5's read example receives on this wire (Core Port C pin 3) |
| White (unit's TXD) | **Not connected** | |

- From the Unit DMX schematic (`reference/unit_DMX_schematic.png`): the CA-IS3092W's logic side and the RX output run from an on-board ME6206 3.3 V regulator, so nothing on the Grove signal pins goes above 3.3 V. The receiver output (RO) reaches the Grove RXD net through a 2N7002 with 100k pull-ups. The DMX side has 4.7k bias resistors (A up, B down), so with no DMX cable connected the output idles high instead of chattering.
- Direction is automatic: a 2N7002 holds DE/RE# low (receive) whenever TXD is high, and TXD has a 100k pull-up to 3.3 V. Leaving the white wire unconnected keeps the unit receiving. Driving it low would make the unit transmit onto the DMX line.
- If no DMX shows up, check the `lows rx=… tx=…` diagnostic in the `dmx_bridge` log: it shows which pin, if any, the data is reaching. Swapping the signal wires is safe (both 3.3 V, firmware drives neither).
- **Grove Shield for Particle Mesh (Seeed, files in `reference/Grove Shield for Particle Mesh/`): works (2026-12-04).** Its UART port is labelled TX (yellow position) and RX (white position), and a continuity check seemed to confirm that, but on the bench the first re-pinned cable put DMX on the Feather's TX pin. **Go by the firmware, not the silkscreen:** `dmx_bridge` logs `lows rx=… tx=…` (how often each pin reads low). DMX data shows up as a large count on one pin; if it's `tx`, move the data wire to the other signal position at the shield end. Working state: `rx` large, `tx=0`.
  - Use only the unit's yellow (data) wire at the shield end; leave its white (TXD) wire out and insulated so the unit stays in receive. Black and red as normal.
  - Power on this port is 3V3 only (no VUSB on any Grove port, per the schematic). The Unit DMX ran fine on it on the bench (40 fps, no errors). If DMX is ever flaky, feed the unit's red wire from the Feather's USB pin.
- **Also on 3V3 over plain jumpers (2026-12-08, the TFT test):** red wire to the Feather's 3V3, no adapter board, with the TFT FeatherWing on the same rail. Still 40 fps, no framing or overrun errors. Why it works: the red wire only feeds the unit's ME6206 3.3 V LDO, so on 3.3 V in it passes ~3.1–3.2 V through to the CA-IS3092W (near its ~3.0 V minimum, but receiving takes little; its isolated side is set to 3.3 V, SEL tied low). Fine for the bench. **For the show build, use the USB pin (5 V)** for margin, and to take the unit's isolated-supply current off the Feather's 3V3 regulator, which also feeds the radio (and the TFT).
- **Grove FeatherWing #5862 (the bridge case build): its Grove power pin is 3V3** (checked 2026-12-17), so plugged straight in, the Unit DMX runs on 3V3 as above. To get 5 V, cut or lift the red wire at the wing end and run it to the Feather's USB pin.
- **Grove Shield for Wio Lite (Seeed #103020252): doesn't work with the Feather.** Its UART port is crossed the same way (yellow → Feather TX, measured 2026-12-04), but the Feather RP2040 RFM69 didn't power up on it (no USB enumeration). It's made for Wio Lite boards; its header pinout evidently isn't a Feather match. Don't use it.
- With either shield, `dmx_bridge` also pulls GPIO0 up (input, not output) in case a straight cable is used by mistake: the unit stays in receive and nothing is driven against its data output; there just won't be any DMX.
- Termination switch on: the bridge is the end of the line.
- Firmware: `firmware/tests/dmx_bridge` (UART0 at 250 kbaud 8N2, break detected from the UART's break flag; frames with a non-zero start code are ignored).

## NeoPuck Pro - breadboard (QT Py / Xiao / Feather)

Parts below are the Pro line's (3×AA). The controller is the QT Py or Xiao RP2040 with an RFM69 breakout, or a Feather RP2040 RFM69.

| Part | Notes |
| --- | --- |
| Feather RP2040 RFM69, 915 MHz | 78 mm quarter-wave wire antenna on the antenna pad |
| Adafruit 3W NeoPixel, WS2811 (#4544) | Needs 5 V at ≥0.5 A. Aluminum board needs extra heatsinking at full power. Color order: **`NEO_RGB`** (measured 2026-12-05 with `firmware/tests/color_order`; small NeoPixels are GRB). Build `zone_puck` with `RGB=1` |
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
- **Level shifter is required** for the 3W LED: its WS2811 runs at 5 V and needs ≥ 0.7 × VDD ≈ 3.5 V for a logic high; the RP2040's 3.3 V is below spec (works on the bench, marginal across temperature, wire length and parts). Custom PCB: 74AHCT1G125 (SOT-23-5). The small breadboard NeoPixel runs from 3 V, so it needs none, but at 3 V its green and blue are starved: full white looks amber (R120 G255 B255 looks white, 2026-12-04). Bench-only; the 3W LED runs at 5 V.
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

### Temporary shifter: NeoRGB #5888 or a spare NeoPixel (bench only, while the 74AHCT125 is out of stock)

A WS2811 powered at 5 V regenerates the data signal on its output at about its own supply voltage. Put one in front of the 3W LED and it works as the level shifter. The Adafruit NeoRGB Stemma (#5888) has a 3 V/5 V-tolerant input buffer, so it's the most reliable choice; a single 5 V NeoPixel from a strip or breakout works the same way.

```
Xiao D6/TX (GPIO0) / QT Py TX (GPIO20) ──► NeoRGB JST white (signal in)
5 V bench supply ──► NeoRGB JST red        GND ──► NeoRGB JST black (common with the board)
NeoRGB signal OUT ──► 330 Ω ──► 3W NeoPixel DIN
NeoRGB RGB outputs: not connected
```

- The shim pixel takes the first 3 bytes of the data. Build with **`SHIM=1`** so the firmware sends a dark pixel first and the show color second: `SHIM=1 tools/flash.sh xiaopuck firmware/tests/zone_puck` (sets `-DSHIM_PIXELS=1`; combine with `ZONE=n` if needed).
- Run the NeoRGB at 5 V, not 12–16 V, so its output level matches the 3W LED's supply.
- Unverified: the product page doesn't specify the OUT pin's voltage. Check it reaches ~5 V with a meter or scope before relying on it.
- Same checklist as above: `POWER_BUDGET = 255`, bench 5 V supply.
- Not for the real puck: it costs more than a 74AHCT125 and adds a part. Go back to the 74AHCT125 (and a build without `SHIM`) when it arrives.

### Pro - breadboard (QT Py): QT Py RP2040 + RFM69 + NeoRGB shifter + INA260 (test 2)

The 3W version of the Pro - breadboard, first for test 2: the real 3W LED on a 5 V bench supply, with the INA260 measuring the LED's current. The QT Py runs from USB (serial log); the 5 V supply powers only the LED side. Grounds are joined.

```
                    USB (Mac) ──► QT Py RP2040 ──5V pad──► RFM69 VIN
                                   │  3V pad ─────────────► INA260 Vcc
                                   │  STEMMA QT (SDA1/SCL1) ► INA260 SDA/SCL
                                   │  TX (GPIO20) ─────────► NeoRGB SIG (JST white)
                                   │  SCK/MI/MO, A3, A2 ───► RFM69 SCK/MISO/MOSI, CS, G0
                                   └─ GND ──┐
                                            │
5 V 2 A supply (+) ──┬──► NeoRGB VIN (JST red)
                     │
                     └──► INA260 Vin+ ──[shunt]──► Vin− ──┬──► 1000 µF (+) ──► 3W NeoPixel 5V
                                                          │
NeoRGB Neo Out (edge pin) ──► 330 Ω ─────────────────────────────────────────► 3W NeoPixel DIN
                                                                              (DOUT not connected)
5 V supply (−) ── QT Py GND ── RFM69 GND ── INA260 GND ── NeoRGB GND (JST black) ── 1000 µF (−) ── 3W NeoPixel GND
```

| From | To | Notes |
| --- | --- | --- |
| **RFM69HCW breakout (#3070)** | | Same as the Pro - breadboard (QT Py / Xiao) pin map below |
| VIN | QT Py 5V | USB 5 V; breakout has its own 3.3 V regulator |
| GND | QT Py GND | |
| SCK / MISO / MOSI | QT Py SCK / MI / MO | SPI0 (GPIO6 / 4 / 3) |
| CS | QT Py A3 | GPIO26 |
| G0 | QT Py A2 | GPIO27 |
| RST | GND | **Tie to GND.** Floating, radio init fails (−16) |
| EN | — | Leave unconnected |
| ANT | 78 mm wire | Antenna required |
| **NeoRGB #5888 (level shifter)** | | |
| JST black (GND) | Common ground | |
| JST red (VIN) | 5 V supply (+) | Accepts 3–16 V; use 5 V so its output level matches the LED's supply. Before the INA260, so its own draw isn't in the reading |
| JST white (SIG / Neo In) | QT Py TX (GPIO20) | 3 V logic accepted (input level shifter, Feb 2025 board revision and later; check yours) |
| Neo Out (edge pin) | 330 Ω → 3W LED DIN | The WS2811's regenerated data. Output level isn't documented: **meter it (~5 V high) before connecting the LED** |
| Terminal block RED/GRN/BLU/VIN/GND | — | Not connected (the NeoRGB's own outputs stay dark: firmware sends it black) |
| **INA260 (high-side, LED only)** | | |
| Vcc | QT Py 3V | 2.7–5.5 V; logic level = Vcc |
| GND | Common ground | |
| SDA / SCL | QT Py STEMMA QT port (SDA1 GPIO22 / SCL1 GPIO23, `Wire1`) | The INA260 has no STEMMA QT port: use a STEMMA QT-to-male-header cable (blue = SDA, yellow = SCL; red 3.3 V and black GND can power the INA260 too). A separate bus from the SDA/SCL edge pads (GPIO24/25, `Wire`), so it leaves all 11 edge pads free for the zone switch. Board has 10k pull-ups |
| Vin+ | 5 V supply (+) | Terminal block |
| Vin− | LED 5 V rail (1000 µF cap + 3W LED 5V) | The INA260 measures current through Vin+ → Vin−; bus voltage comes from VBus, tied to Vin+ by default (fine for high-side) |
| A0 / A1, Alert | — | Leave as is; default I2C address 0x40 |
| **3W NeoPixel (#4544)** | | |
| 5V | INA260 Vin− | 1000 µF cap across 5V/GND, close to the LED |
| GND | Common ground | |
| DIN | 330 Ω from NeoRGB Neo Out | |
| DOUT | — | Not connected |

Before powering the LED:
- **Don't connect the 5 V supply to the QT Py's 5V pad** while it's on USB (USB power path with external 5 V is unchecked). The QT Py and radio run from USB; only grounds are shared.
- Thermal-tape the 3W LED to scrap aluminum.
- Firmware: `ZONE=2 SHIM=1 RGB=1 BUDGET=32 INA=150 tools/flash.sh qtpuck firmware/tests/zone_puck` (dithering is on by default; `NODITHER=1` turns it off, `LOWLOG=16` logs every output change at the bottom of fades). `SHIM=1` sends the NeoRGB black; `RGB=1` = the 3W LED's byte order; `BUDGET` = power cap (estimated channel power, `protocol.md`; 255 = ~1 W, the code default 765 = no cap, ~3 W at full white); `INA=150` = INA260 current trip in mA (LED off until reset; LED stays dark if the INA260 isn't found). Start low on USB power and step `BUDGET` up: 32 → 128 → 255.
- The INA260 is read by `zone_puck` (`INA=<trip mA>` builds): the log shows mA, V and mW once a second.
- Measured 2026-12-05 on USB power (the "5 V supply" above was the QT Py's 5V pad): red 135 mA, white 95 mA at the cap; full table in `test-plan.md`.

#### Battery version: 3×AA + MiniBoost (TPS61023)

Same puck on its real power path (test 5): 3×AA → power switch → MiniBoost #4654 → 5.2 V for the LED side and, through a Schottky diode, the QT Py. The INA260 moves to the **battery side**, so it reads the whole puck's draw from the cells and the pack voltage (for runtime and NiMH vs. alkaline). USB can stay plugged in for the serial log.

```
3×AA (+) ──► switch ──► INA260 Vin+ ──[shunt]──► Vin− ──► MiniBoost IN
                                                           MiniBoost EN: see table
                                                           MiniBoost OUT (5.2 V) ──┬──► NeoRGB VIN (JST red)
                                                                                   ├──► 1000 µF (+) ──► 3W NeoPixel 5V
                                                                                   └──► Schottky ─►|── QT Py 5V pad
                                                                                        (anode)   (cathode)
USB (Mac, optional, for the log) ──► QT Py RP2040 ── 5V pad ──► RFM69 VIN
                                      │  3V pad ─────────────► INA260 Vcc
                                      │  STEMMA QT (SDA1/SCL1) ► INA260 SDA/SCL
                                      │  TX (GPIO20) ─────────► NeoRGB SIG (JST white)
                                      │  SCK/MI/MO, A3, A2 ───► RFM69 SCK/MISO/MOSI, CS, G0

NeoRGB Neo Out ──► 330 Ω ──► 3W NeoPixel DIN

3×AA (−) ── MiniBoost GND ── QT Py GND ── RFM69 GND ── INA260 GND ── NeoRGB GND ── 1000 µF (−) ── 3W NeoPixel GND
```

Changes from the USB version (everything else is wired as in the table above):

| From | To | Notes |
| --- | --- | --- |
| **3×AA holder** | | NiMH (3.6–4.2 V) or alkaline (up to ~4.8 V fresh). Not lithium AA (~5.4 V, above the MiniBoost's 5 V input) |
| Pack (+) | Power switch → INA260 Vin+ | Switch rated ≥ 1 A. No switch on the bench: unplug the pack |
| Pack (−) | Common ground | |
| **INA260 (battery side)** | | |
| Vin+ | After the switch | |
| Vin− | MiniBoost IN | Reads total current from the cells (LED + NeoRGB + boost losses, + QT Py and radio when USB is unplugged). VBus (tied to Vin+) = pack voltage |
| Vcc / GND / SDA / SCL | As before (QT Py 3V, STEMMA QT) | |
| **MiniBoost 5V @ 1A (#4654)** | | Input 2–5 V (starts at ~1.8–2 V), output 5.2 V. Max out at 4 V in (3 NiMH): 1.4 A; at 3 V in: 0.8 A |
| IN | INA260 Vin− | |
| GND | Common ground | |
| OUT | NeoRGB VIN, LED 5V (with the 1000 µF), Schottky anode | Replaces the QT Py's 5V pad as the LED supply |
| EN | Leave open if it's pulled up on the board, else tie to IN | Low = output fully off ("true disconnect"). Check: OUT reads ~5.2 V with EN open. Later: a GPIO can turn the whole LED side off |
| **Schottky diode** (1N5817, 1N5819, SS14, …) | | Adafruit: feed the QT Py's 5V pad from an external source only through a diode, anode to the source, cathode to the 5V pad |
| Anode | MiniBoost OUT | |
| Cathode (band) | QT Py 5V pad | With USB plugged in too, the QT Py's own protection diode keeps the boost from back-feeding USB, and whichever is higher powers the board |
| **Disconnect** | | |
| QT Py 5V pad → NeoRGB VIN / INA260 Vin+ / LED | — | Those wires come off: the LED side now runs from the boost |

Before switching on:
- Meter MiniBoost OUT with the pack connected and the LED side disconnected: ~5.2 V.
- First run at a low cap again, with the trip set for **battery-side** current (higher than LED current: lower voltage, plus boost losses): `ZONE=2 SHIM=1 RGB=1 BUDGET=32 INA=600 tools/flash.sh qtpuck firmware/tests/zone_puck`, then step `BUDGET` up to 255. Rough expectation at full red: ~0.7 W LED + ~0.2 W board ÷ ~85% boost efficiency ≈ 1.1 W ≈ 250–300 mA from a 3.6–4.2 V pack.
- The A0 battery-sense divider (battery puck diagram above) isn't needed for this test: the INA260 reads the pack voltage.

Bench result (2026-12-05, `test-plan.md`): works as drawn. EN left open: OUT = 5.03 V. At the ~1 W cap the pack supplies ~920 mW (~250–270 mA at 3.4–3.6 V); LED mildly warm, MiniBoost barely warm, NeoRGB cool after ~14 min at full red. ~1.8 Ω of sag in the bench wiring (holder, switch, jumpers): keep the pack-to-boost wires short and heavy.

### Pro - breadboard (Feather): Feather RP2040 RFM69 + NeoRGB shifter + 3×AA (no INA260)

The Pro - breadboard (QT Py) battery version above with a Feather RP2040 RFM69 in place of the QT Py/Xiao + RFM69 breakout. The radio is on the Feather (RST wired to GPIO17, so a hung radio can be reset without a power cycle). There's no INA260; the A0 divider gives the pack voltage for the sag limit. Pins checked against the core's `adafruit_feather_rfm` variant (D5 = GPIO5 as on the bridge; A1–A3 = GPIO27–29); D24 = GPIO24 by the core's numbering, not yet checked on a board.

```
3×AA (+) ──► switch ──┬──► MiniBoost IN
                      └──► 1 M ──┬── A0 (GPIO26)
                                 1 M + 100 nF
                                 │
3×AA (−) ────────────────────────┴──► common GND

MiniBoost OUT (5.03 V) ──┬──► NeoRGB VIN (JST red)
                         ├──► 1000 µF (+) ──► 3W NeoPixel 5V
                         └──► Schottky ─►|── Feather USB pin
                              (anode)   (cathode)

Feather D5 (GPIO5) ──► 330 Ω ──► NeoRGB SIG (JST white)
NeoRGB Neo Out ──► 3W NeoPixel DIN        (short wire; add a second 330 Ω if it's longer than a few cm)

Zone switch: A1 = bit 1, A2 = bit 2, A3 = bit 4, D24 = bit 8, common ──► GND
Antenna: 78 mm wire on the Feather's antenna pad

Common GND: pack (−), MiniBoost, Feather, NeoRGB (JST black), 1000 µF (−), 3W NeoPixel GND, zone switch common
```

| From | To | Notes |
| --- | --- | --- |
| Pack (+) | Switch → MiniBoost IN | Short, heavy wires (the bench wiring had ~1.8 Ω of sag) |
| Pack (+) after the switch | 1 M → A0, 1 M + 100 nF A0 → GND | Battery sense (`BATT=1`, divider ratio 2). After the switch, so it draws nothing when off |
| MiniBoost EN | Open | Pulled up on the board: OUT = 5.03 V |
| MiniBoost OUT | NeoRGB VIN, 3W LED 5V + 1000 µF, Schottky anode | |
| Schottky cathode (band) | Feather **USB** pin | Same role as the QT Py's 5V pad. With USB plugged in for the log, the diode keeps the boost and the computer's 5 V apart. **Not the BAT pin**: the Feather's LiPo charger would try to charge the AAs |
| Feather D5 | 330 Ω → NeoRGB SIG | The resistor at D5 also limits current into the unpowered NeoRGB when USB is on and the pack is off (~8 mA) |
| NeoRGB Neo Out | 3W NeoPixel DIN | |
| A1 / A2 / A3 / D24 | Zone switch bits 1 / 2 / 4 / 8 | Internal pull-ups; grounded = 1; zone = code + 1. Side by side on the header. No switch yet: jumper bits to GND, then reset |

- **Status light:** the Feather's on-board NeoPixel (GPIO4), same colors as the QT Py: green blip = good, amber = losing packets, red = no signal, magenta = radio not found.
- The Feather's orange charge LED may flicker with no LiPo connected; harmless.
- Spare pins: D6, D9–D13, D25, TX/RX, SDA/SCL. SCK/MO/MI are the radio's SPI bus.
- Firmware: `zone_puck` with `EXTLED=1` (show LED on D5, status on the on-board NeoPixel). Without it, a Feather build uses the on-board NeoPixel as the show light (the Feather test puck). First run at a low cap, then step `BUDGET` up to 255:
  `EXTLED=1 ZONE_SW=1 SHIM=1 RGB=1 BATT=1 BUDGET=32 tools/flash.sh puck firmware/tests/zone_puck`
  (the `puck` role points at the second Feather by USB serial; use `ZONE=n` instead of `ZONE_SW=1` before the switch is wired).
- On a LiPo instead of 3×AA, this becomes the **NeoPuck Lite - breadboard** (below).

### First LED bench test (no batteries)

- 5V 2A supply (#276) + DC jack terminal adapter (#368) powers the LED and the 74AHCT125.
- JST SM 3-pin cable set (#1663) to connect the LED.
- Common ground: supply, Feather, LED.
- Set the power cap in code from the first upload (`POWER_BUDGET = 255` in `zone_puck`, ~1 W). Thermal-tape the LED to scrap aluminum.
- Don't stare into it.

### Pro - breadboard (QT Py / Xiao): pin map, and the first small-NeoPixel prototype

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
| A1, SDA, SCL, RX | Rotary zone switch, 4 code bits (internal pull-ups, common to GND): A1 = 1, RX = 2, SDA = 4, SCL = 8; zone = code + 1 | `ZONE_SW=1` builds read them at boot. No switch yet: jumper the bits to GND by hand (none = zone 1; e.g. RX + SDA = code 6 = zone 7), then reset. Without `ZONE_SW` the zone comes from `flash.sh` |

- No spare pads. Also usable without a cable: the on-board NeoPixel (status) and, on the QT Py RP2040, the BOOT button as an input (e.g. arming OTA updates).
- The Pro - integrated PCB uses a bare RP2040 (30 GPIOs), so it can have radio RST and a status LED again; this budget only applies to QT Py/Xiao-based pucks.

## NeoPuck Lite - breadboard: Feather RP2040 RFM69 + LiPo (built 2026-12-16)

The simple build, for a Learn Guide: the Pro - breadboard (Feather) with its 3×AA pack, Schottky diode and power switch replaced by one LiPo cell in the Feather's JST jack. The Feather charges it over USB. Same show LED chain minus the 330 Ω resistor, driven from **A1** instead of D5 (A1 → NeoRGB → 3W NeoPixel; `LEDPIN=A1`, decided 2026-12-16 for neater wiring; tested on the Lite - breadboard the same day) and firmware build (`EXTLED=1`), but no zone switch: the zone is set with the Feather's BOOT button and saved in flash (`ZONE_BTN=1`, "Setting the zone" below; decided 2026-12-16, fewer parts and wires for a Learn Guide).

Breadboard diagram (Adafruit Circuit Designer export v3, 2026-12-16): `reference/circuit-designer_NeoPuck_Lite_breadboard_v3/` (`NeoPuck_Lite_breadboard_v3@3x.png`, parts list in `-parts.csv`, project in `.acdc.json`, netlist in `.bundle.json`). It shows the circuit below: LiPo, off switch (#805) on both ENs, MiniBoost, 1000 µF, NeoRGB, 3W LED and the 78 mm wire antenna. No zone switch, no A0 divider, no 330 Ω. Checked against its netlist 2026-12-16. One open question: the netlist puts NeoRGB DOUT on the JST receptacle's port named GND and NeoRGB GND on the one named DATA, although the drawing's wire colors are right; probably the receptacle part's port names are swapped (check its pin labels in Circuit Designer before the guide uses the netlist).

```
LiPo (JST) ──► Feather BAT ──► MiniBoost IN
MiniBoost OUT (5 V) ──┬──► NeoRGB VIN (JST red)
                      └──► 1000 µF (+) ──► 3W NeoPixel 5V

Feather A1 ──► NeoRGB SIG (JST white);  NeoRGB Neo Out ──► 3W NeoPixel DIN
Off switch (optional): Feather EN + MiniBoost EN ──► switch ──► GND
Antenna: 78 mm wire on the Feather's antenna pad
Common GND: Feather, MiniBoost, NeoRGB, 1000 µF (−), 3W NeoPixel
```

| From | To | Notes |
| --- | --- | --- |
| LiPo | Feather JST battery jack | 3.7 V, with its own protection circuit (cuts off at 3.0 V). #4236 (420 mAh, 35 × 24 × 5 mm, short lead: fits under the Feather) or #1578 (500 mAh) |
| Feather BAT | MiniBoost IN | The LED side runs from the cell directly. No Schottky to the USB pin: the Feather runs from BAT, and USB charges the cell |
| MiniBoost OUT | NeoRGB VIN, 3W LED 5V + 1000 µF | As on the Pro |
| Feather EN + MiniBoost EN | Switch to GND (optional) | Both are pulled up on their boards (MiniBoost EN measured 3.7 V open; check the Feather's), so grounding them turns off the 3.3 V regulator and the boost together. The cell still charges over USB with the switch off. Without a switch, unplug the battery |
| A1 (GPIO27) | NeoRGB SIG | Moved from D5 for neater wiring (`LEDPIN=A1`, 2026-12-16; A1 is free because the Lite has no zone switch). Direct, no 330 Ω (decided 2026-12-16). The Pro's resistor limits current into an unpowered NeoRGB when USB is on and the pack is off; on the Lite the boost runs from BAT, so the NeoRGB is powered whenever the Feather is. Wire kept short |
| NeoRGB Neo Out | 3W LED DIN | As in Pro - breadboard (Feather) |
| A0 divider | Left out (decided 2026-12-16) | See "Battery monitoring" below |

- **Power cap: `BUDGET=128`, fixed for the 420/500 mAh cells** (decided 2026-12-16): ~0.5 W LED, ~180 mA from the cell, under the cells' 0.5C standard discharge. Don't raise it, and don't offer 255 in the guide. **Why 255 pushes it too far:** ~1 W LED draws ~320–350 mA, 0.65–0.75C on these cells: over their standard rating, so the cell runs warmer, sags more under load and ages faster. The current pulses double, which brings back the need for the 1000 µF cap (the no-cap tests below were only at 128). Runtime drops to ~1.25–1.4 h, and a Learn Guide build should have margin rather than run at its limits. More light needs a bigger cell (e.g. 1200 mAh or more), not a higher budget on these.
- **Runtime (estimates):** 420 mAh: ~2.2 h at `BUDGET=128`; 500 mAh: ~2.5 h; ~7–8 h with the LED dark. Based on the Pro's measured ~920 mW at full cap plus ~0.2 W estimated for the Feather and radio ("Power / runtime estimates" below).
- **Charging:** ~200 mA from the Feather's charger, ~2½ h for 420–500 mAh. With the LED on while plugged in, the load can exceed the charge current, so the cell still drains slowly.
- Firmware: `EXTLED=1 LEDPIN=A1 ZONE_BTN=1 SHIM=1 RGB=1 BUDGET=128 tools/flash.sh puck firmware/tests/zone_puck`. (Without `LEDPIN` the show LED is on D5, as on the Pro - breadboard (Feather); `LEDPIN` can't be a zone switch pin in `ZONE_SW` builds.) `ZONE=n` sets the zone used until one is saved with the button (default 1). First build (2026-12-16, the `puck` Feather, wired per the v3 diagram with the LED on D5, no 330 Ω): 20 fps, 0 lost, RSSI ~−30 dBm on the bench; full magenta came out at 76,0,76 under `BUDGET=128`. Runs well on the 420 mAh LiPo both with and without the 1000 µF cap (user, by eye, 2026-12-16; never fitted with the 330 Ω). Without the cap, full-cap strobe and fast color snaps (red/green/blue/black) also look clean (user, 2026-12-16). Not yet checked without it: low-end fades and the 5 V rail on a scope. Above `BUDGET=128` keep the cap (bigger current pulses), though the Lite stays at 128.
- **Setting the zone (BOOT button):** within 15 s of power-up or reset, hold BOOT for 2 s until the 3W LED glows dim white. Let go, then tap BOOT once per zone (1–16). Each tap flashes white, and after a pause the puck blinks the count back in red. Hold BOOT 2 s to save: the LED turns solid green; let go and it flashes green three times, then the puck restarts and plays its new zone code. Zone 13 is NON-DMX mode and blinks blue. Holding without any taps, or 60 s without a press, cancels and keeps the old zone. The zone survives power-off, and normally reflashing too (it lives in the last flash sector, outside the sketch). Don't hold BOOT while plugging in or pressing reset: that enters the bootloader. **Tested 2026-12-16** on the first Lite - breadboard: entry, taps, blink-back, save (solid green, then three green flashes after release) and restart into the new zone all work.
- **Battery monitoring: left out** (decided 2026-12-16). No A0 divider and no `BATT=1`: the LiPo's protection circuit stops over-discharge (cuts off at ~3.0 V), and the Feather's charger works without it. The cost: no low-battery warning (the boost holds the LED bright until the cell cuts off, then the puck goes dark at once), no battery level in ping replies, and no sag limit. If a LiPo setting is added (to-do below), the divider can come back as an optional step: 1 M from BAT to A0, 1 M + 100 nF from A0 to GND (wired to BAT without a switch it draws only ~2 µA).
- [ ] LiPo battery setting for `BATT=1` (noted 2026-12-16): low-battery thresholds for one LiPo cell (about 4.2 V full, 3.6 V low, 3.3 V critical, under the cell's 3.0 V protection cutoff) in place of the 3×AA NiMH/alkaline ones, and a sag limit tuned for the cell; then an optional battery-monitoring step for the Lite guide.
- **Lite - perma** (Adafruit Perma-Proto 1/2 board, #1609): the same circuit soldered. Circuit Designer diagram v1 (2026-12-16): `reference/circuit-designer_NeoPuck_Lite_perma_v1/` (`NeoPuck_Lite-perma_v1@3x.png`, parts list in `-parts.csv`, project in `.acdc.json`, netlist in `.bundle.json`). Feather headers in rows B and H (rows A, I, J left for wiring; USB and BOOT reachable), MiniBoost in columns 22–25, top + rail = 5 V, both − rails ground. D5 (J14) straight to NeoRGB SIG (drawn before the move to A1: redraw on A1); BAT (J5) → MiniBoost Vin (I25); off switch in row A, columns 20–22: common (A21) to ground, the other pin (A20) on the EN net with Feather EN (J6) and MiniBoost EN (I22). The 1000 µF cap (columns 27/29) is drawn in; it's optional at `BUDGET=128` (no-cap tests above), so decide before soldering. Checked against its netlist 2026-12-16; same JST receptacle port-name question as the breadboard diagram. Built 2026-12-17 on a Feather Doubler instead (v2 diagram pending, on A1): flashed with `EXTLED=1 LEDPIN=A1 ZONE_BTN=1 SHIM=1 RGB=1 BUDGET=128 tools/flash.sh liteperma firmware/tests/zone_puck` (role `liteperma`); 20 fps, 0 lost, RSSI about −51 dBm on the bench, LED follows the console.
- **Lite - carrier** (custom PCB): the same circuit on a custom board; not designed yet.

## NeoPuck Pro - carrier: Xiao or QT Py RP2040 + breakouts (design spec, draft 2026-12-05)

A 2-layer round carrier board that turns the Pro - breadboard into a neat, repeatable test puck (called "the carrier" within this section; files keep the name `hardware/carrier/`): the RFM69 breakout and MiniBoost plug in as modules (hand-soldered), JLCPCB places the small parts and can also place the Xiao (C9900177322, or hand-solder it), and the 3W LED and three AA cells mount directly on the board. A stepping stone before the Pro - integrated PCB (bare RP2040 + radio module). KiCad 10.0.6, the same version used for viewing (install path in `hardware/carrier/kicad_env.py`; `hardware/carrier/kpy <script>` runs a script under KiCad's Python). The board is generated by scripts: `gen_schematic.py` → `gen_footprints.py` → `kpy gen_board.py` → `kpy route.py import puck-carrier.ses` (re-route with Freerouting when placement changes) → `kpy variant.py`. Close KiCad before regenerating: an open session writes its in-memory project back over the new one.

Files: `hardware/carrier/` (schematic generated by `gen_schematic.py` from its netlist; `puck-carrier.pdf` = current schematic; footprints from `gen_footprints.py` into `puck-carrier.pretty/`; `footprints-1to1.pdf` = 1:1 check print). Workflow: (1) this spec, reviewed → (2) schematic + ERC → (3) footprints, 1:1 print checked against real parts → (4) outline + placement → (5) routing (Freerouting or by hand), DRC → (6) JLCPCB Gerbers, BOM, placement files.

### Decisions

- **Round, 97 mm** (2026-12-06: the 89 mm layout below plus a **4 mm border** for enclosure clearance; parts not moved except the slide switch SW1, which stays at the edge, and the three M3 enclosure holes, moved out 4 mm on the same bearings to ~3.9 mm of board outside each hole; a 16 mm wide notch in the edge in front of the XIAO's USB-C lets a cable's plug body in). **89 mm** was set by the AA holders: MYOUNG BH-AA-A5BJ012, the sturdy ones). 78 mm fit, but with the holders touching; 89 mm (2026-12-05) gives a 2.4 mm gap between holders (19 mm rows), room for the LED wire strain relief outside the holder ends, and 4.5 mm between the LED and the RFM69 so the LED screw heads clear it. 2 layers, 1.6 mm, JLCPCB. **M3 mounting holes** for an enclosure.
- **Top:** Xiao RP2040 soldered flat on its castellated pads (USB-C facing out, about 6 mm in from the edge since the 4 mm border, reached through a 16 mm notch in the edge), RFM69 breakout and MiniBoost on SMD pin headers, 3W LED in the center, JLCPCB-placed SMD parts.
- **Bottom:** three single-AA holders, wired in series by copper pours (no wires: also removes the ~2 Ω bench wiring loss measured 2026-12-05). Polarity marked on the silkscreen.
- **Not on the board:** INA260 (test only). Cut jumpers and test pads let one be wired in (below). NeoRGB shim gone: firmware builds with `SHIM=0` (default).
- **3W LED:** center top, held by M3 screws through its two corner holes into **SMT M3 standoffs (1.5 mm) placed by JLCPCB on the top side**: the screws go in from the top and nothing sticks out the bottom, where the battery holders sit, so the LED can be fitted or removed with the holders in place. M3×4 screws: 1.6 mm LED board + 1.5 mm standoff + 1.6 mm PCB = 4.7 mm, so a 4 mm screw ends inside the PCB (longer ones would hit a holder). A 1.5 mm thermal gap pad fills the space under the LED board. on an exposed copper pad with thermal tape, stitched by vias to pours on both layers to spread heat. No cutout (the middle cell sits underneath, so it wouldn't vent). Its end pads can't take through-hole pins, so it keeps its own wire leads (JST connector cut off), soldered to **3 pads** on the PCB (+5V, DI, GND), 0.9 mm holes at 4.6 mm, each with a 2.6 mm feed-through strain-relief hole 12.6 mm away: the wire goes down the relief hole, along the bottom outside the holder ends, and up into its pad. Its DO-end leads are clipped off.
- **Switches on the top** (moved from the bottom 2026-12-06, so JLCPCB places them in the one-sided assembly): the slide switch SW1 at the left edge, past the end of the top holder, worked from the side of the enclosure; the zone switch SW2 at the lower left near the edge (about 8 o'clock, between the BT2 and BT1 pin rows), set from the top with a small screwdriver (on the bottom it was set with the battery cover open: for the final puck, where it goes depends on the enclosure). The SDA/SCL cut jumpers JP2/JP3 stay on the bottom, under the XIAO. (Two-sided assembly, with the switches on the bottom, quoted $110 vs $45 one-sided for 5 boards.)
- **Two controller variants, one design** (2026-12-06): `variant.py xiao` or `variant.py qtpy` (KiCad's Python) writes the board, DRC report, Gerbers and drill files to `fab/<variant>/` (git-ignored; zip ready for the order).
  - **xiao:** the Seeed XIAO RP2040 soldered flat on its pads; JLCPCB can place it.
  - **qtpy:** the same pads, each with a 1.0 mm plated hole where an **Adafruit QT Py RP2040** on 0.1" headers lands (rows 15.24 mm apart, per Adafruit's board file). The QT Py can't sit flat like the XIAO: its RP2040 is on the underside, and SW2 is under the module. Fitted on headers, it isn't on the JLCPCB BOM.
  - **Same pinout by position** (QT Py A0..TX / 5V..RX = XIAO D0..D6 / 5V..D7): battery sense GPIO 29 (ADC), zone bits 28/24/25/5, RF IRQ/CS 27/26, LED data 20 (PIO), SPI0 on 6/4/3. Firmware needs the QT Py pin map (`flash.sh` role `qtpuck`).
  - **How:** the routing keeps the bottom copper behind both XIAO pad columns empty (keepouts in `gen_board.py`), so the qtpy variant only swaps footprint M1 for `XIAO-RP2040-SMD_QTPy-Holes`; tracks, vias and pours are identical. The top silk "TOP" line gets the variant name.
  - **Watch:** QT Py pins 6–9 (SCL, TX / RX, SCK) come through under the top battery holder. Clip those pins flush on the bottom before fitting the holder.
- **3W LED centered; RFM69 on SMD headers** (2026-12-06): the LED is in the middle of the board. The RFM69 breakout sits below it, turned so its antenna corner is at the bottom edge, 1.5 mm clear of the LED's screw heads (they stand higher than the breakout's underside). It stands on **SMD staggered pin headers** (1×9 and 1×5, 2.54 mm, KiCad's `PinHeader_..._SMD` land pattern), so nothing goes through the board and BT1 can cover that area. Solder the headers to the carrier first, then the breakout onto them. Any staggered SMD header fits either way round (odd pin counts): LCSC part to pick with the BOM. The LED's standoff holes now fall on the BT1/BT3 edges (bottom silk crosses them, clipped in the Gerbers; the M3×4 screws end inside the board).
- **MiniBoost on an SMD header** (2026-12-06): the header runs across the board just above BT3, with the module's body over BT3 (holders are on the other side). Nothing goes through the board. The MiniBoost covers one BT3 screw hole from the top; the holders are held by their soldered pins.
- **Antenna:** wire or Adafruit's uFL pigtail on the RFM69 breakout. Its antenna corner at the board edge, no copper pour under or near it.

### Power path

```
AA1 ─ AA2 ─ AA3 (series, bottom pours)
 (+) PACK+ ──► Q1 power switch (P-MOSFET, gate via SW1) ──► VBAT_SW ──► JP1 (cut jumper, INA260 point) ──► VBOOST_IN ──► MiniBoost Vin
                                                              │                                              MiniBoost En: tied to Vin (or left; pulled up 100k on the board)
                                                              └─► R1/R2 1M/1M divider ─► A0 (+100 nF)          MiniBoost 5V ──► 5V_LED
 (−) GND
5V_LED ──┬──► 3W LED +5V (DI end) ── C1 1000 µF ── U1 74AHCT1G125 VCC (+100 nF)
         └──► D1 Schottky ─►|── VSYS ──► Xiao 5V pad, RFM69 VIN
USB (Xiao) ──► Xiao 5V pad (Xiao's own diode: USB can't back-feed 5V_LED; D1 stops VSYS feeding 5V_LED)
```

- **Power switch: P-MOSFETs switched by a small slide switch, with reverse-pack protection** (decided). JLCPCB's slide switches are rated ≤ 1 A at 6 V, too little margin for 400–550 mA battery current. Switching the MiniBoost **En** pin instead would work, but the board's 100k En pull-up to Vin then draws ~48 µA from the pack whenever the switch is off (~0.4 Ah a year). A P-MOSFET high-side switch (gate pulled to its source by 1M, SW1 pulls the gate to GND = on) draws **nothing** when off, ~4.5 µA when on, and adds only ~30–70 mΩ. Two P-MOSFETs back to back (common source, common gate) also block a reversed pack: reversed, the gate sits above the sources and both stay off. Part to pick (e.g. AO3401A class, low Vgs(th) so they're fully on at 2.7 V); two discrete SOT-23s or one dual SOT-23-6.
- **Battery divider after the switch:** no drain in storage. 1M/1M with 100 nF on A0 (fresh alkaline 4.8 V → 2.4 V).
- **MiniBoost output is 5.2 V** (732k/100k feedback; read 5.03 V on the bench under load).
- **Simulated (2026-12-08, `hardware/carrier/sim/`):** with NiMH at the show cap (450), the boost doesn't stall down to the cutoff unless the battery path exceeds ~0.77 Ω, versus ~0.15 Ω estimated for the carrier. Half-used or low alkalines still stall at cap 450, so they still need the sag limit or a lower cap. The switch drops ~57 mV at 0.6 A from 2.7 V and blocks a reversed pack. A0 lags the pack with a 50 ms time constant. The model reproduces the breadboard freeze (rail stuck at ~2.9–3.0 V).

### Xiao RP2040 pin use (the 11 edge pads, all used)

| Xiao pad | GPIO | Net | Goes to |
| --- | --- | --- | --- |
| D0/A0 | 26 | VBAT_SENSE | R1/R2 divider midpoint, 100 nF to GND |
| D1/A1 | 27 | ZONE_Bx | SW2 rotary code bit (internal pull-up) |
| D2/A2 | 28 | RF_IRQ | RFM69 G0 |
| D3/A3 | 29 | RF_CS | RFM69 CS |
| D4/SDA | 6 | ZONE_Bx / SDA | SW2 code bit via **cut jumper JP2**; test pad SDA |
| D5/SCL | 7 | ZONE_Bx / SCL | SW2 code bit via **cut jumper JP3**; test pad SCL |
| D6/TX | 0 | LED_DATA_3V | U1 74AHCT1G125 input A |
| D7/RX | 1 | ZONE_Bx | SW2 code bit |
| D8 / D9 / D10 | 2 / 4 / 3 | RF_SCK / RF_MISO / RF_MOSI | RFM69 SCK / MISO / MOSI |
| 5V | — | VSYS | D1 cathode, RFM69 VIN |
| GND | — | GND | |
| 3V3 | — | 3V3 | test pad (INA260 Vcc when testing) |

- Which code bit (1/2/4/8) lands on which pin is set at layout for the easiest routing; firmware maps it. Bits read low when closed (common to GND), so the code is inverted in firmware.
- **Bottom pads** (SWDIO, SWCLK, RUN, GND, VIN, GND in Seeed's footprint): not used. Remove them from the footprint and keep vias and exposed copper out from under that area.
- Status light: the Xiao's on-board NeoPixel (GPIO12, power GPIO11), as on the breadboard.

**Future option: standalone (non-DMX) modes and a user button** (noted 2026-12-07, nothing built). Modes chosen on the puck itself, for use without a console or bridge: fixed colors (red, orange, …), rainbow fade, breathe, blink. They run on the puck like the DMX effects and stay under the same power cap and sag limit.
- **Selecting a mode:** a button next to SW2. For example, a short press steps through the modes, a long press returns to DMX, and the choice is saved in flash so it survives power-off. A button also helps OTA arming (see the OTA section below) and pre-show checks (e.g. show the battery level).
- **No free pin today:** all 11 Xiao pads are used. Options: (a) read the Xiao's own BOOT button in firmware (`BOOTSEL` in the Philhower core); this needs no pin, but the button is on the module and may be hard to reach in an enclosure. (b) Free a pin by polling the RFM69's IRQ flags over SPI instead of wiring G0 (RF_IRQ), then use D2 for the button. (c) Use a bigger module with more pins.
- **Tie-in:** what a puck does when powered on with no bridge (on the list for 2026-12-07). A standalone mode could be what it falls back to.
- **Started 2026-12-15:** zone switch position C is reserved as NON-DMX mode on the Pro - carrier (QT Py), see `protocol.md` (zone switch). For now it only blinks 13 times in blue and ignores DMX; modes, colors and speeds will come from the bridge first, an on-puck control later.

### RFM69 breakout (#3070)

Bottom 9-pin header (2.54 mm): VIN → VSYS, GND, EN → n/c (pulled up on the breakout), G0 → D2, SCK → D8, MISO → D9, MOSI → D10, CS → D3, **RST → GND** (no spare pin; tied low = run, as on the breadboard). Top 5-pin header (G1–G5): soldered to unconnected pads for mechanical support. No mounting holes on the breakout.

### 3W LED (#4544)

Left end: +5V, DI, GND. Right end: +5V, DO, GND. The board ships with JST-SM leads on both ends; cut the DI-end connector off and solder the 3 wires to PCB pads: +5V → 5V_LED, DI ← R3 330 Ω ← U1 output Y, GND → GND (strain-relief holes next to the pads). DO-end leads: **clipped off the LED entirely** (decided 2026-12-06; no pads for them). Chaining a second LED later would need pads added back. **Measured 2026-12-05: board 35 × 25 mm aluminum, 2 × 3 mm holes on diagonal corners (lower left, upper right); hole edges 0.3 mm from the top/bottom edges and 2 mm from the left/right edges, so centers 1.8 mm from top/bottom and 3.5 mm from left/right: 28.0 mm apart horizontally, 21.4 mm vertically.** The PCB gets **4 holes** (all four corners at those positions) so the LED can be mounted either way round: M3 screws + nuts (or nylon), thermal tape between the LED board and the PCB's copper pad. M3 heads (~5.5 mm) overhang the LED board edge: keep parts clear around the holes.

**Future option: a NeoPixel strip on the same pads** (noted 2026-12-06, nothing built). A standard 5 V strip (WS2812B / SK6812 RGB) can replace the 3W LED on the 5V_LED / DI / GND pads with no hardware change: same 800 kHz protocol, and U1 + R3 + C1 already suit it. Limits:

- **Power:** the MiniBoost sets the ceiling (~1.4 A on fresh NiMH, ~0.8 A at 3 V in); a strip pixel is ~60 mA at full white, so uncapped ~12 pixels is the safe maximum on a tired pack. Under the ~1 W firmware budget the strip shares that budget across its pixels (fine for 20–30 pixels at moderate brightness). Power traces are 0.8 mm, good for well over 1 A.
- **Brownouts:** the boost also feeds the XIAO, so the firmware cap must cover the whole strip or a surge can reset the puck.
- **Strip type:** 5 V only (12 V WS2811 strips won't run). RGBW (SK6812 RGBW) needs a 4-byte firmware change.
- **Wiring:** keep the DIN-end lead under ~1 m; inject power at the far end of a long strip.
- **Firmware needed:** a pixel-count build setting, GRB order (build without `RGB=1`), the power cap applied to the strip's total, and all pixels showing the zone color at first (per-pixel effects later).

### Test points and INA260 provision

| Point | Net | Use |
| --- | --- | --- |
| TP_VIN+ / TP_VIN− (2.54 mm holes either side of JP1) | VBAT_SW / VBOOST_IN | **Cut JP1** and wire an INA260's Vin+/Vin− here: battery-side current, as on the bench (2026-12-05). Re-bridge JP1 with solder to undo |
| TP_SDA, TP_SCL, TP_3V3, TP_GND | | INA260 I2C. **Cut JP2/JP3** so the rotary switch doesn't load SDA/SCL; zone then comes from the firmware (`ZONE=`) |
| J3 (2-pin 0.1" header, top, by BT3's + end) | PACK+ / GND | **Bench power instead of the AA cells**, 3–5 V (the MiniBoost takes up to 5.5 V): goes through the power switch and the reverse-polarity FETs like the pack. Never with cells fitted at the same time (it would back-feed them). Pin 1 (+) doubles as the PACK test point |
| TP_5V | 5V_LED | boost output |
| TP_VSYS | VSYS | Xiao/radio supply after D1 |
| TP_DATA | LED data after U1/R3 | scope the WS2811 signal |
| TP_DO | LED DO | chain / check data out |

JP1–JP3: KiCad "solder jumper, bridged" footprints (a thin trace across two pads: cut to open, solder to close). JP1 carries the full battery current: make its bridge wide (≥ 1 mm).

### Parts (JLCPCB-placed unless noted)

LCSC numbers looked up 2026-12-05 in JLCPCB's parts library; stock moves. Ext = Extended part (~$3 loading fee each).

| Ref | Part | LCSC | Lib | Notes |
| --- | --- | --- | --- | --- |
| U1 | TI SN74AHCT1G125DBVR, SOT-23-5 | C7484 | Ext | 3.3 → 5 V LED data. OE to GND. 2nd source Nexperia 74AHCT1G125GV (C12494) |
| C2 | 100 nF 0603 X7R | C14663 | Basic | U1 decoupling (also C3 on A0) |
| D1 | MDD SS14, SMA (40 V 1 A) | C2480 | Basic | 5V_LED → VSYS. SS34 (C8678, Basic) for lower drop |
| C1 | 1000 µF 10 V Al-electrolytic, 8 × 10.5 mm | C2904875 | Ext | Close to the LED. Compact option: 470 µF 10 V polymer, 6.3 × 7.7 mm (C46550459) |
| SW1 | SHOU HAN MSK12C02, SMD right-angle slide, edge | C431540 | Ext | 50 mA: only switches the MOSFET gate |
| Q1, Q2 | AOS AO3415A P-MOSFET ×2, back to back, SOT-23 | C133233 | Ext | 53 mΩ max at Vgs −2.5 V (65 mΩ at −1.8 V), −20 V; ≤ ~64 mV drop for the pair at 0.6 A. Basic fallback: AO3401A (C15127, 85 mΩ at −2.5 V). No good dual P-ch in stock |
| R4 | 1M 0603 1% | C22935 | Basic | Q1/Q2 gate pull-up to source |
| SW2 | SM Switch SKAR-16S, 16-pos hex rotary, real code, SMD 7.4 × 7.4 mm | C2841467 | Ext | Screwdriver top. Pads: 4 / C / 1 and 2 / C / 8, both C to GND. Alt: Diptronics RM3AF-16R-V (C501584, bigger) |
| R1, R2 | 1M 0603 1% | C22935 | Basic | Battery divider |
| R3 | 330 Ω 0603 | C23138 | Basic | LED data series resistor |
| C3 | 100 nF 0603 | C14663 | Basic | A0 filter |
| C4 | 10 µF 0603 X5R 10 V | C19702 | Basic | Optional, VSYS bulk near the Xiao/radio |
| BT1–BT3 | MYOUNG BH-AA-A5BJ012 single-AA holder, through-hole (hand-soldered, or soldered by JLC as through-hole) | C5290180 | | Screw/rivet holes; see below. Pin pads are plated slots (x 26.0–27.65) that also take a **Keystone 2460** (Digi-Key 36-2460-ND, 57 × 16.9 × 13.9 mm, pins 52.0 mm apart on the same centerline, + at the same end), held by its soldered pins. Its pins are 12.7 mm long: **solder the holders first and trim the pins flush on the top**, since BT3's − pin comes up under the MiniBoost. 3D: Keystone's own STEP is the footprint's visible model (MYOUNG's hidden) |
| M1 | Xiao RP2040, castellated, SMD-14P (Seeed 102010428) | C22184628 | Ext | In stock at JLCPCB 2026-12-06 (135, ~$7.35), orderable; the same LCSC number can be bought loose from LCSC. (An older listing, C9900177322, is discontinued: don't use it.) Test boards use the QT Py-hole variant with M1 hand-fitted (a QT Py on headers also fits). First run (2026-12-06): XIAOs soldered flat, bought from Digi-Key (1597-102010428-ND: $4.90 list, ~$9.24 with US tariffs, vs ~$7.40 loose from LCSC), so nothing is ordered from LCSC and no duty is billed on delivery. A `-lcsc-loose.csv` is written only if a part is ever moved back to LCSC. Seeed `XIAO-RP2040-SMD` footprint |
| M2 | Adafruit RFM69HCW breakout #3070 (hand-soldered onto SMD headers) | — | | |
| J4, J5, J6 | XKB X6511WVS SMD staggered headers, 2.5 mm body, 6 mm pins: 1×9 **X6511WVS-09H-C60D48R2** (J4, under M2), 1×5 **-05H-C60D48R2** (J5, M2 G1–G5), 1×4 **-04H-C60D48R2** (J6, under M3) | C2883766, C2883762, C2883761 | Ext | JLC-placed. Pads of the M2/M3 footprints, not footprints of their own: `jlc_bom.py` adds their BOM/CPL lines. **R2 type** = pin 1's tail on the side our footprints put pad 1 (datasheet, checked 2026-12-06); the 1×4 must be R2 or Vin/En swap (the R1 1×4, C2883801, is out of stock anyway). Stock 2026-12-06: 653 / 1743 / 4983 |
| M3 | Adafruit MiniBoost #4654 (hand-soldered onto an SMD header) | — | | Header Vin, GND, 5V, En |
| LED1 | Adafruit 3W NeoPixel #4544 (wires to pads, M3 screws) | — | | |
| H4–H7 | Sinhoo SMTSO3015CTJ SMT M3 standoff, 1.5 mm | C2915632 | Ext | LED mounts. Sinhoo drawing: flange Ø5.56 × 1.50 mm above the board, shank Ø4.09 × 1.53 mm in the Ø4.2 mm hole (ends just inside the 1.6 mm board), M3×0.5 through. EasyEDA's 3D model is ~4 mm tall (wrong); `gen_models.py` makes one from the drawing. M3×4 screws |
| H1–H3 | M3 enclosure holes (plated or not) | — | | |

**AA holder choice** (sets the board size):

| Holder | Size | Mounting | Board needed |
| --- | --- | --- | --- |
| MYOUNG BH-AA-A1AJ020 (C5290181) | 56.3 × 16.75 × 13.8 mm, pins 51.55 mm apart | 2 × 2.5 mm holes (probably floor mounting, unconfirmed) | **~76 mm** |
| MYOUNG BH-AA-A5BJ012 (C5290180) | 60 × 16.6 × 15.1 mm, pins 55.3 mm apart, locating peg | 2 × 3.3 mm screw/rivet holes, 41 mm apart: sturdiest | **~78 mm** (89 mm chosen for spacing) |

### Ordering test boards (JLCPCB)

`./kpy variant.py qtpy` writes everything to `hardware/carrier/fab/qtpy/`: `puck-carrier-qtpy-gerbers.zip` (PCB), `puck-carrier-qtpy-jlc-bom.csv` and `-jlc-cpl.csv` (assembly), `-hand-fit.csv` (every part to fit by hand) `-jlc-{bom,cpl}-tht.csv` (option: JLC also solders the three through-hole MYOUNG holders on the bottom), and `-other-parts.csv` (everything else, with quantities for `BOARDS` boards, default 5, as a Digi-Key BOM Manager upload: the XIAO RP2040, the Adafruit modules, Keystone 2460 AA holders to hand-solder (skip them with the `-tht` set), plus M3 screws, antenna wire and cells).

- Decided 2026-12-06 for the first run of 5: **QT Py-hole variant, one-sided assembly.** JLC places every SMD part, all on the top since SW1/SW2 moved there (2026-12-06), and the J4–J6 headers. Hand-fit: M1–M3, the LED, and the AA holders (through-hole, bottom): either JLC's MYOUNG holders soldered by JLC (`-tht` set) or Keystone 2460s from Digi-Key soldered by hand.
- PCB: 2 layers, 1.6 mm, 97 mm round, HASL (lead-free) is fine. Assembly: top side only.
- **JLC quotes, 5 assembled boards (2026-12-06), before shipping and fees, no loose parts:** one-sided **$45**; two-sided (SW1/SW2 placed on the bottom) **$110**. A second assembly side costs ~$65 per order (setup, stencil), so the switches moved to the top instead. **Re-quote with SW1/SW2 on top (one-sided, holders hand-soldered): $61.20** for 5 boards before shipping (was $40–45 without the switches: their parts, ~$1.80/board, plus two more Extended-part fees). **97 mm board** (4 mm border, USB-C notch): **$61.26**, effectively unchanged. `-tht` set (JLC also solders the bottom holders): **$133.34**, ~$72 more, about the same as the earlier two-sided premium: JLC prices bottom-side through-hole as a second side. Not worth it: hand-solder the holders (Keystone 2460 from Digi-Key, ~$20–30 for 15, or the MYOUNG from LCSC).
- **Full first run, 5 boards, before shipping (2026-12-06, switches and holders from LCSC, before the switches moved to the top): $180.02 = $36.00/board.** JLCPCB one-sided $40; LCSC loose $53.02 (5 XIAO RP2040 $37.02, 15 AA holders $7, 5 zone switches $8.50, 5 slide switches $0.50); Digi-Key $87 (5 RFM69HCW $49.75, 5 MiniBoost $19.75, 5 3W NeoPixel $17.50). Shipping: JLCPCB $30, Digi-Key $9, LCSC TBD; US import duty may be charged on the LCSC parcel.
- **Ordered (as of 2026-12-08):** JLC assembled boards (97 mm, QT Py variant, one-sided); AA holders from Digi-Key. **On hand:** QT Py RP2040s, RFM69 modules, 3W LEDs, MiniBoosts, NiMH cells.
- **Actual cost, first run (boards arrived 2026-12-14):** JLCPCB **$121.76 all-in** for 5 assembled boards (shipping, tax and tariffs included, vs the $61.26 quote before shipping) = **$24.35/board**. Per Pro - carrier prototype puck: board $24.35 + QT Py RP2040 $9.95 + RFM69HCW breakout $9.95 + MiniBoost $3.95 + 3W NeoPixel $3.50 + 3 AA holders $6.01 = **$57.71**, before shipping on the Adafruit parts, NiMH cells, headers, M3 screws and nuts, antenna wire and the printed case. AA holders (Keystone 2460, Digi-Key): 15 at $1.18 = $17.70 + tariff $1.74 + shipping $8.49 + sales tax $2.14 = **$30.07 all-in**, $2.00 each.
- In JLC's placement preview, check the polarity of C1 (+ pad), D1 (cathode band), U1/Q1/Q2 (pin 1) and J6 (pin 1 = Vin). CPL rotations are KiCad's plus `ROT_FIX` in `jlc_bom.py`, for parts whose JLC model sits at a different 0° (U1, Q1, Q2: +180°, checked in JLC's preview 2026-12-06). Bottom-side parts get 180° − KiCad's angle: found from SW1/SW2 when they were on the bottom; check the holders' polarity in the preview of the `-tht` set.

### Module data (sources)

- **Xiao RP2040:** 17.8 × 21.0 mm, USB-C overhangs ~1.4 mm. 2 × 7 castellated pads at 2.54 mm. Footprint `XIAO-RP2040-SMD` from Seeed's [OPL_Kicad_Library](https://github.com/Seeed-Studio/OPL_Kicad_Library) (`Seeed Studio XIAO Series Library/`).
- **RFM69HCW breakout #3070:** 25.40 × 29.21 mm. Bottom header 9 pins at Y 2.54 (pin 1 X 2.286): VIN, GND, EN, G0, SCK, MISO, MOSI, CS, RST. Top header 5 pins at Y 27.94: G1–G5. ANT pad at (21.336, 24.511); edge uFL/SMA at the top-right corner. From [Adafruit-RFM-LoRa-Radio-Breakout-PCB](https://github.com/adafruit/Adafruit-RFM-LoRa-Radio-Breakout-PCB).
- **MiniBoost #4654:** 11.43 × 17.78 mm. Header at Y 2.54: Vin 1.905, GND 4.445, 5V 6.985, En 9.525. Hole 2.5 mm at (2.54, 15.24). En pulled up 100k to Vin. From [Adafruit-TPS61023-PCB](https://github.com/adafruit/Adafruit-TPS61023-PCB).
- **3W NeoPixel #4544:** measured 35 × 25 mm (the maker's [datasheet](https://cdn-shop.adafruit.com/product-files/4544/4544_P032001MA3SF.pdf) says 32 × 25 × 1.6 mm with 3.5 mm holes), 3 mm holes centered 3.5 mm from the sides and 1.8 mm from the top/bottom, 3 pads per end (wired leads).

### Open items

- [x] 3W LED board measured: 35 × 25 mm, holes 28.0 × 21.4 mm apart (2026-12-05).
- [x] AA holder: BH-AA-A5BJ012, 89 mm board (2026-12-05; 78 mm was the minimum).
- [x] Power switch: back-to-back P-MOSFETs (switch + reverse-pack protection), AO3415A (2026-12-05).
- [x] Enclosure mounting holes: M3 (2026-12-05). How many and where: at layout.
- [x] JLCPCB Extended parts: fine, JLCPCB places them (the ~$3 fee is per part per order, not per board) (2026-12-05).
- [x] LED screws reachable with the battery holders fitted: SMT standoffs on top, M3×4 (2026-12-05).
- [x] Battery holder polarity: + is the peg end (pad 1), from LCSC photos and drawing (2026-12-05); confirm on a sample.
- [ ] Firmware for this board: rotary switch read (4 bits, inverted), battery sense on A0 (1M/1M divider), `SHIM=0`.
- [ ] Gamma and temporal dithering for the 7-pixel Jewel version (noted 2026-12-16): the dimmer curve and dithering were tuned on the 3W NeoPixel; check low-end fades and color mixes on the Jewel (carrier3, `PIXELS=7 ORDER=GRBW`), which also mixes colors differently from the 3W (side-by-side videos 2026-12-16).
- [ ] 3D-printed actuator for the slide power switch SW1 (noted 2026-12-16), so it can be worked through the case.
- [ ] Status NeoPixel light leak (noted 2026-12-16, for discussion): the QT Py's green 1 Hz "good link" blip is distracting through the case on the current Pro - carrier puck. Look at covering it so it only shows from the USB port end: e.g. a printed shroud or light pipe in the case, or opaque tape/paint over the LED's top. Firmware fallbacks if needed: `STATUS=n` already sets its brightness (default 5); it could also stay dark once the link is good, or show only for the first minute after boot.
- [ ] Case for the Feather bridge (noted 2026-12-16): Feather RP2040 RFM69 + 3.5" TFT FeatherWing, Unit DMX on Grove, external antenna. Draft v1 (2026-12-17): `hardware/bridge/case/` (Rhino/Grasshopper, same method as the carrier case: `bridge_case_geom.py`, `make_bridge_case_gh.py`, `export_bridge_case.py`). One-piece shell (bezel + walls, printed face down) and a bottom plate with 4x M3 x 8 socket/pan-head screws (counterbored, no countersinks) into nuts slid into corner bosses; TFT on four posts with 4x M2.5 x 6 thread-forming screws. USB-C on the left wall; flexing Reset tab and Enable slider (separate part) on the right wall; XLR keyhole in the back wall, SMA (#851) in the same wall beside the XLR latch slot, above the Unit DMX (default `SMA_X 32.42`; the low spot toward the USB-C side is `SMA_X -20`, `SMA_H 9`); SD and STEMMA QT closed. Unit DMX lies flat on the plate, bolted down through its Lego holes with 2x M3 x 14 + nuts (printed pegs would be fragile). It sits in a cradle on the plate (L-shaped rails, 7 mm tall, along both long sides, open in the middle at the Grove end). The XLR keyhole is closed below the opening (the latch is at the top); its latch slot is 12 mm wide and reaches 2.5 mm above the Unit DMX (`LATCH_TOP`) so the latch can move when pressed. Screws and nuts are modeled as reference (the `hardware` output; layer `bridge_hardware` in the export). Fasteners (McMaster, STEP models in `reference/`): plate screws 4x 91290A113 (M3 x 8 black-oxide socket head), Unit DMX screws 2x 91290A600 (M3 x 14), 6x 90593A001 M3 hex nuts (5.5 AF, 2.4 thick), TFT screws 4x 96817A265 (M2.5 x 6 thread-forming for thin plastic, 4.25 mm head). About 93 x 78 x 52 mm. Not printed yet: print `bridge_case_fit_test_reset_enable.stl` + `bridge_case_slider.stl` first. Enable lever measured: 1.5 mm wide, 1 mm above the switch body. Still from drawings only: the Unit DMX's XLR height (15.7 mm).

### Idea: Raspberry Pi Pico in place of the Xiao, LED raised on standoffs (noted 2026-12-09, not designed)

Same 97 mm round carrier. The Pico sits under the 3W LED, and the LED is raised on taller standoffs to clear it.

- **Fits:** the Pico is 51 × 21 mm (Xiao 17.8 × 21). It solders flat on its castellated edges, and its parts stand ~1 mm tall, so 5–6 mm standoffs clear it with some air. Battery holders stay on the bottom as now. Not checked against the layout yet.
- **Heat is the main risk.** Today the LED sits on a thermal pad over a stitched copper pour, which is its heatsink. On tall standoffs it has only its own 35 × 25 mm aluminum board in air: a rough estimate is a 50–60 °C rise at a steady 1 W, more in an enclosure or costume, and it heats the Pico below. Flashes and fades are fine; long full-white holds are the concern. Fixes: metal standoffs into a copper pour (a little), a small heatsink or spreader on the LED, a lower power cap, or an enclosure vent above it.
- **Still needs the RFM69 breakout** (the Pico has no radio); only the Xiao/QT Py is swapped.
- **Pins:** plenty. That ends the "no free pin" problem: RFM69 RST, a button and the rotary switch get their own pins.
- **Power:** VSYS takes 1.8–5.5 V (MiniBoost 5 V or straight from the pack); the LED still needs the MiniBoost.
- **Assembly:** JLC can't place a Pico, so it's hand soldered on every board. Its USB connector on the short end needs edge access (like the Xiao's notch).
- **LED leads** come down from the raised LED to the pads; the strain-relief routing changes.
- **A new carrier layout**, not a drop-in. The boards on order are the QT Py variant.

## NeoPuck Pro - integrated: bare RP2040 + RFM69HCW module (design draft, 2026-12-09)

A side exercise, **separate from the Pro - carrier** (`hardware/carrier/` is untouched; the carrier boards are what gets tested first). Files: `hardware/puck-integrated/`. Same scripted flow as the carrier: `gen_schematic.py` (netlist = source of truth, ERC clean) → `kpy gen_board.py` (placement) → `kpy route.py export/import` with Freerouting. `puck-integrated.pdf` = current schematic.

**What changes vs. the Pro - carrier:** no XIAO / QT Py and no Adafruit breakouts. Everything is parts on the board except the radio, which stays a module (the bare HopeRF RFM69HCW, without Adafruit's breakout around it). It meets the "Real puck PCB: requirements for OTA updates" list below.

**What stays the same:** 97 mm round, the same three AA holders on the bottom, 3W LED mount (SMT standoffs + exposed heat pad), slide switch and back-to-back P-FET power switch, zone switch, LED wire pads, 74AHCT1G125 + 330 Ω + 1000 µF, INA260 cut jumper and test row, enclosure holes. So it drops into the same enclosure.

**Future option: a second 3W LED for spheres** (noted 2026-12-18, nothing designed). Inside a sphere, the 97 mm board and its AA holders shade everything below the LED, so the lower half of the sphere stays dark. A second #4544, chained from the first one's DO and facing down, would light it. A good diffuser alone won't fix the board's shadow.
- **Electrically easy:** the #4544 is chainable (DO → the next LED's DI, same 5V_LED and GND). The board needs a set of DO pads again: the DO leads are clipped today (see "3W LED" above). A short data wire needs no second buffer.
- **Where it sits:** under the AA holders, facing down, on a bracket or standoffs (part of the sphere mount), or at the end of a short lead. Heat sinking is the same question as on the raised-LED Pico idea: it loses the PCB copper as a heatsink.
- **Power: split the cap, don't double it.** Today the firmware applies `POWER_BUDGET` to *each* pixel (`PIXELS=2` would double the draw). Two LEDs at today's `BUDGET=600` (~2.1 W each) is ~4.2 W, above what the MiniBoost delivers on a tired pack (~0.8 A at 3 V in, see the strip note under the Pro - carrier). The firmware needs the cap applied to the total, so each LED gets half: same runtime, the same light spread over the whole sphere. More total light means more boost current, more sag and shorter runtime.
- **Heat:** two LEDs at half power each run cooler than one at full power, which helps in a closed sphere. **The orb case may still need vent holes and a heatsink on the second LED** (noted 2026-12-21): the second LED has no PCB copper under it, only its own 35 × 25 mm aluminum board, and the sphere is closed. To check with a heat run once there's a sphere to test in.
- **Firmware:** `PIXELS=2 TOTAL=1` (added 2026-12-21): both LEDs show the zone color, and `TOTAL=1` splits `BUDGET` between them. Or **`AUTO2=1`** (with `BATT=1`): one build for both, the puck finds one or two LEDs each time the pack comes up (a short yellow flash on the second LED, measured as a pack dip) and splits `BUDGET` accordingly; 6 of 6 right on carrier 4 (`test-plan.md`). Later, maybe a separate top/bottom color.
- **Tested 2026-12-21 on Pro - carrier board 4** (second LED plugged into the first one's DO leads, `BUDGET=600 PIXELS=2 TOTAL=1`): works, 20 fps, no sag cuts (`test-plan.md`). Heat and evenness in a sphere not checked yet.
- **Open: how a puck should know it has two LEDs** (2026-12-21, not decided). `AUTO2=1` works on the bench, but auto-detection getting it wrong during a show is the worry: a single-LED puck read as two gets half the cap and looks dimmer than the pucks around it. (The other mistake, two read as one, doubles the draw until the sag limit steps in.) Alkaline cells (smaller dip?) are not tested yet. Options:
  - **Solder jumper on the PCB** (sphere builds close it): set once at build, can't be misread. Needs a spare GPIO: the Pro - integrated has spares, the Pro - carrier (QT Py) has none.
  - **Set from the bridge:** a per-puck command over the two-way radio (as set color works today), saved in the puck's flash. No hardware change; each orb is set once.
  - **A reserved DMX channel** (offsets 6–8 of the zone footprint): controlled from the console, but per zone, not per puck, so a zone that mixes orbs and single-LED pucks can't use it.
  - **Keep auto-detection, but run it once and save it** (e.g. in a setup step), not at every power-on, so a show-time misread can't happen.
- **If a two-LED puck runs the one-LED cap** (e.g. a misread, or the wrong build; estimated 2026-12-21 for `BUDGET=600`). Nothing breaks: the sag limit protects the boost. But on white-heavy looks:
  - **Only mixed colors change.** Pure red, green or blue at 255 costs 255, under both 300 and 600, so primaries look the same either way. White, pastels and yellow are where it differs.
  - **Twice the draw:** full white is ~214 per channel on each LED instead of ~115, ~4.2 W from the pack instead of ~2.1 W, ~1.1–1.2 A instead of ~0.6 A, ~0.75 A out of the MiniBoost.
  - **MiniBoost near its limit:** fine on fresh cells (~1.4 A available at 5 V), at the edge on a tired pack (~0.8 A at 3 V in). 1.2 A through the ~0.45 Ω battery path plus the cells drops the pack over 0.5 V: near the sag limit's 15% on fresh NiMH, past it on alkaline or a tired pack. The sag limit then trims the ceiling, so the boost doesn't stall and the puck doesn't reset.
  - **Brightness then follows the battery:** a two-LED puck on tired alkalines looks dimmer than one on fresh NiMH. That is the same consistency problem as a misread, from the other side.
  - **Small brownout risk:** the sag limit learns its ceiling, and the first bright cue after power-on overshoots for ~0.1 s. A black-to-full-white snap on a weak pack could still brown out and reset the puck.
  - **About half the runtime** on bright mixed looks. Carrier 1's estimate was ~2–2.5 h of held full white at 600 on 2000 mAh Eneloops, so ~1–1.25 h here.
  - **About twice the heat in the sphere** (~4 W). Each LED draws what a single puck at 600 does, and the second LED has no PCB heatsink. The boost, its inductor and the battery path carry twice the current.
  - **Wiring is fine:** ~0.4 A at 5 V for the second LED through the first LED's board and JST lead.
  - So use the split cap whenever two LEDs are fitted. That makes how the puck finds out (above) the key choice.
- **Build flag, not a second board:** the same PCB with the DO pads fitted, the second LED fitted only for sphere builds.

### Blocks

| Block | Parts | Replaces |
| --- | --- | --- |
| MCU | RP2040 (QFN-56), 12 MHz crystal (20 pF load, 33 pF caps, 1k in XOUT), 1 µF on VREG_VIN / VREG_VOUT, 100 nF per IOVDD and DVDD pin; Raspberry Pi's minimal design | XIAO RP2040 |
| Flash | W25Q16JVSSIQ, 2 MB SOIC-8 208 mil (the Pico's flash; changed from 8 MB 2026-12-15). Room for the ~82 KB program, an OTA image in LittleFS and settings; the W25Q32/64 fit the same footprint if more is ever needed | XIAO's 2 MB |
| Boot / reset | BOOT button (QSPI_SS to GND through 1k; also readable in firmware as BOOTSEL), RESET button (RUN to GND; was the MODE button until 2026-12-15) and RUN pad, 10k pull-up. Hold BOOT, tap RESET = USB bootloader without unplugging | XIAO buttons |
| USB | USB-C (HRO TYPE-C-31-M-12) at the board edge, 5.1k CC pull-downs, 27 Ω series, USBLC6-2SC6 ESD. Flashing and serial; powers the logic only | XIAO's USB-C |
| Boost | TPS61023 (the MiniBoost's chip), 1 µH 4×4 mm, 2 × 10 µF in, 2 × 22 µF out, FB 750k/100k = 5.06 V, EN tied to VIN | MiniBoost breakout |
| Logic supply | VSYS = 5V_LED or USB VBUS through two SS14 Schottkys → ME6211 3.3 V LDO (500 mA) | XIAO regulator + D1 |
| Radio | DreamLNK DL-RFM69HC-915M (an RFM69HCW clone: same pinout, 16 × 16 mm, 2 × 8 castellated pads, 2 mm pitch; HopeRF's RFM69HCW fits the same footprint), 3.3 V logic straight to the RP2040 (no level shifters), RESET on a GPIO (active high), antenna: a 78 mm wire soldered in a hole (U.FL dropped 2026-12-15) | Adafruit #3070 breakout |
| User | green status LED. No MODE button (dropped 2026-12-15 for RESET): BOOT doubles as a user button in firmware (BOOTSEL) for standalone modes / OTA arming | (no free pins on the XIAO) |
| Test / jig | SWDIO, SWCLK, RUN, TX, RX, GND pogo pads; INA260 row as the carrier; 5V, VSYS, DATA, 3V3 test points | |

### RP2040 pin use (plenty spare)

| GPIO | Net | | GPIO | Net |
| --- | --- | --- | --- | --- |
| 0 / 1 | UART TX / RX (pogo pads) | | 16 | RF_MISO (SPI0 RX) |
| 2–5 | zone bits 1 / 2 / 4 / 8 (internal pull-ups) | | 17 | RF_CS |
| 6 / 7 | SDA / SCL (INA260 test row; I2C1) | | 18 | RF_SCK |
| 22 | LED data → 74AHCT1G125 (PIO) | | 19 | RF_MOSI (SPI0 TX) |
| 23 | free (was MODE) | | 20 | RF_RST |
| 25 | status LED | | 21 | RF_IRQ (DIO0) |
| 26 (ADC0) | battery sense (1M/1M after the switch) | | 8–15, 24, 27–29 | free |

Firmware needs a board variant (pin map above, 2 MB flash (W25Q16JV, the Pico's: its standard boot2 works), 12 MHz crystal: the Philhower core's generic RP2040 board with these settings, or a custom variant).

### Layout (top view)

- **Top band above the LED:** USB-C at the top edge (no notch needed: the receptacle sits on the edge), the RP2040 just below it, flash upper left, crystal under the QFN; power switch, battery sense, INA cut jumper and test row upper left (as the carrier); TPS61023 upper right where the MiniBoost was; LDO and the VSYS diodes between. 9 GND vias under the QFN's exposed pad.
- **Below the LED:** the RFM69HCW module (centered), antenna wire hole toward the bottom edge (no pour around it), pogo row lower left.
- **Sides:** as the carrier (zone switch lower left, LED pads and data buffer right, 1000 µF lower right).
- Net classes: battery path 0.8 mm; boost loop and 5V_LED 0.45 mm (reaches the SOT-563 pins); VSYS / VBUS 0.4 mm; default 0.2 mm / 0.15 mm clearance (fits the 0.4 mm-pitch QFN, within JLC's standard 0.127 mm).

### Parts and sourcing (checked 2026-12-09 against JLC's library via a mirror; confirm in JLC's BOM tool at order time)

| Part | LCSC | Lib | Notes |
| --- | --- | --- | --- |
| RP2040 | C2040 | Ext | $0.76 @100, 71k in stock |
| W25Q16JVSSIQ | C82317 | Ext | 2 MB, **$0.74 @200** (2026-12-15). Was the 8 MB W25Q64JVSSIQ (C179171 / C2904572, $1.42 @200 now); W25Q32JVSSIQ (C179173 / C82344, ~$1.08–1.21 @200) on the same footprint |
| 12 MHz X322512MSB4SI | C9002 | Basic | 20 pF load |
| TPS61023DRLR | C919459 | Ext | $0.16 @150 |
| 1 µH Changjiang FHD4020S-1R0MT | C602028 | Ext | 4 × 4 mm, 23 mΩ; **check Isat ≥ 3 A in the datasheet** |
| ME6211C33M5G-N | C82942 | Ext | |
| USB-C HRO TYPE-C-31-M-12 | C165948 | Ext | |
| USBLC6-2SC6 | C7519 | Ext | low stock (2.6k): recheck |
| TS-1187A tact switch ×2 | C318884 | Basic | |
| green LED 0603 KT-0603G | C12624 | Ext | the old Basic one (C72043) is out of stock |
| 750k 1% / 100k / 27 Ω / 5.1k / 10k / 1k 0603 | C23240 / C25803 / C25190 / C23186 / C25804 / C21190 | Basic or Preferred | 732k (MiniBoost value) is out of stock: 750k gives 5.06 V |
| 33 pF C0G 0603 | C1663 | | **not checked yet** |
| 1 µF / 10 µF 0603, 22 µF 0805 | C15849 / C19702 / C45783 | Basic | |
| **DreamLNK DL-RFM69HC-915M** | C2844478 | Ext | **$2.72 @10+, 250 in stock** (2026-12-15); JLC can place it. Chosen over HopeRF's RFM69HCW-915S2R (C5189430): out of stock at LCSC (its $0.19 listing price isn't real), and Digi-Key / Mouser only sell it on Adafruit or SparkFun breakouts; HopeRF direct is the other source. See "Radio module: DreamLNK DL-RFM69HC" below |

Everything else is the carrier's (AO3415A, SS14, 74AHCT1G125, SKAR-16S, MSK12C02, 1000 µF, SMT standoffs, holders).

### Status and open items

- [x] Schematic generated, ERC clean (0 violations); netlist checked net by net.
- [x] Footprints: KiCad library parts, plus a custom 16 × 16 mm RFM69HCW / DL-RFM69HC footprint (KiCad's `HOPERF_RFM69HW` is the older 20 × 16 mm RFM69HW). Pads 3.1 × 1.2 mm on 2.0 mm pitch, from 6.4 to 9.5 mm off center (2026-12-15; were 2.5 × 1.0 from 7.0 mm, which just missed the DL module's holes). **Check against a real module.**
- [x] Placement: no courtyard overlaps except the 2.54 mm test-point row (as the carrier).
- [x] Autorouted draft (Freerouting, kept as `puck-integrated.ses`): every signal routed; RF_ANT laid by `route.py` (Freerouting won't enter the antenna keepout). Locked pre-routes in `gen_board.py`: 9 GND vias under the QFN pad, and TESTEN (GND) run from the exposed pad out to a via, because tracks can box in the copper under the chip. `route.py import` now also checks that the GND pours are one connected piece and adds joining vias where it can.
- [x] Re-routed 2026-12-15 (U.FL dropped, MODE → RESET): Freerouting, best of 3 runs, kept as `puck-integrated.ses`. DRC: **0 unconnected, no electrical errors**; left are silk warnings and the test-row courtyards (as the carrier). The old USB-area problems are gone (ground in one piece, no CC2 neck, no thin XOUT). `route.py import` now also widens vias Freerouting lays with a 0.05 mm ring.
- [ ] **Look over by hand in KiCad before any order:**
  - USB: D+ and D− each pass through two vias between the connector and the 27 Ω resistors. Fine for full-speed USB (12 Mbps), but tidier routed on one layer.
  - Crystal loop short; QFN fan-out and decoupling (cap to pin distance) by eye: Freerouting doesn't know what a decoupling cap is for.
  - Look over the QFN fan-out and decoupling (cap to pin distance) by eye; Freerouting doesn't know what a decoupling cap is for.
  - A few labels hidden for lack of room (small passives); silk over the holder outlines (as the carrier).
  - Freerouting results vary run to run: a run with more passes, or with keepouts under the QFN / USB area, routed worse (8–9 unrouted). Hand routing this small area beats more autorouter runs.
- [ ] Inductor Isat, 33 pF part.
- [ ] DL-RFM69HC: buy ~5 and test one on the Xiao breadboard (wires to its pads, no level shifter) with `zone_puck`: radio start OK (version register 0x24), 0 lost, RSSI like the Adafruit breakout at the same spot; caliper the hole positions against the footprint.
- [ ] Antenna: with the module at the bottom edge the 78 mm wire leaves the board as on the carrier (no U.FL option any more).

**First flash (no bootloader to install):** the RP2040's USB bootloader is in its mask ROM, not in the flash, so a new board needs nothing installed first. With the flash blank, the chip finds no program and starts that bootloader by itself: plug in USB and it shows up as `RPI-RP2` (or to `picotool`), and `tools/flash.sh` loads the firmware like any other board. Later, to get back to it: hold BOOT and tap RESET (or hold BOOT while plugging in). The SWD pogo pads (SWDIO, SWCLK, RUN, GND) are the other way in, with a debug probe (e.g. a Pico running debugprobe), if USB is damaged. JLC can also program boards during assembly for a fee, not worth it at this size.
- [ ] Firmware board variant (pins above).

### Radio module: DreamLNK DL-RFM69HC (checked 2026-12-15)

Datasheet (LCSC C2844478) and LCSC's land pattern (`reference/C2844478_foot.jpg`):

- **Pinout identical to the RFM69HCW:** 1 GND, 2 MISO, 3 MOSI, 4 SCK, 5 NSS, 6 RESET, 7 DIO5, 8 GND, 9 ANT, 10 GND, 11 DIO3, 12 DIO4, 13 3.3V, 14 DIO0, 15 DIO1, 16 DIO2. 16 × 16 × 1.8 mm, 2.0 mm pitch, first pad 1 mm from the edge; holes 13.6 mm apart, center to center.
- **Chip:** "Semtech SX1231 based"; the photo shows HopeRF's RF69 chip, as on the RFM69HCW. RadioLib and our settings (100 kbps FSK, fixed 52-byte frames, sync word, whitening, CRC; 66-byte FIFO) should work unchanged. Not confirmed: the version register (our firmware expects 0x24).
- **Power:** PA_BOOST output, −18 to +16.5/+17 dBm (RFM69HCW: +20); we send at 13 dBm. 95 mA at +17 dBm, 16 mA receive. Don't use RadioLib's +20 dBm mode with it.
- **Names:** HopeRF's suffixes: H = high power (PA_BOOST), C = their later compact version, W = RFM12B-compatible pinout. "DL-RFM69HC" is DreamLNK's own name, so the datasheet, not the name, is what shows it's compatible.
- **Building the radio from the SX1231 chip instead:** not cheaper (SX1231H $3.55 @100 on LCSC, 8 in stock, plus a 32 MHz crystal and ~15 matching parts) and a much bigger job (RF matching and layout, network-analyzer tuning, likely several spins, range risk). The module stays.

**Cost per puck at 200 (2026-12-15 update, LCSC prices, before shipping, tax and tariffs):** board ~$6 (on-board parts ~$4.70 with the 2 MB flash at $0.74 and the SKAR-16S at ~$1.03 @200 (its $1.70 was the small-quantity price), PCB + assembly ~$1–1.5), radio DL-RFM69HC $2.72 (placed by JLC), three MYOUNG BH-AA-A5BJ012 holders $1.13 ($0.38 each, C5290180; hand-soldered, so no JLC through-hole fee; the footprint also takes the Keystone 2460 at ~$2.00 each all-in from Digi-Key), 3W NeoPixel $3.50: **~$13–14 per puck**. The first carrier run's JLC total came to about double its pre-shipping quote, so allow for shipping, tax and tariffs on top. Cheaper hex rotary switches (ES07MH-16RBZ, C50395976, $0.61) would save ~$0.40 more but need a new footprint from their datasheet; not done.

**JLCPCB quotes (2026-12-16, from `hardware/puck-integrated/fab/`; before shipping, tariffs and tax):**

| | 5 boards (Economic PCBA) | 200 boards, panelized (Standard PCBA) |
| --- | --- | --- |
| PCB | $3.30 | $217.75 ($178.80 board, $16.90 finish, $13 film, $8 engineering, $1.05 file check) |
| Components (31 BOM lines, radio included) | $47.25 | $1,428.81 |
| Setup, stencil, feeders, Extended-part fees, packaging | $56.14 (Extended-part fee $46.35) | $83.25 |
| SMT assembly (+ nitrogen reflow on the 5) | $3.35 | $84.45 |
| **Total** | **$110.04 = $22.01 / board** | **$1,814.26 = $9.07 / board** |

Per puck at 200: board $9.07 + 3W NeoPixel $3.50 + three MYOUNG holders $1.13 = **~$13.70 before shipping and duty**.

**All-in for 200 boards (JLC checkout estimate, 2026-12-16):** $1,814.26 + shipping $199.93 + customs duties and taxes $635.00 (~35% of the order) + duty and tax disbursement fee $15.80 = **$2,665.07** (JLC's total; within $0.08 of the sum). **$13.33 per board all-in**, about 1.47× the quote (the 5-board carrier run was ~2×). With the NeoPixel and holders (list prices, their own shipping not included): **~$18 per puck**.

**Same 200 with JLC also soldering the three AA holders (`HOLDERS=1 ./kpy fab.py`, holder placement and polarity checked in JLC's preview 2026-12-16):** merchandise $2,063.68 + shipping $258.23 + duties and taxes $722.30 + disbursement fee $18.06 = **$3,062.27 ($15.31 per board)**, $397.20 more than the hand-soldered order. The holders' shipping (+$58.30) and duty (+$87.30) would mostly be paid anyway if bought separately.

**Order as configured (2026-12-16): holders fitted, lead-free HASL, flying probe test: $3,100.89 all-in ($15.50 per board, ~$19 per puck with the NeoPixel).** Merchandise $2,091.75 + shipping $258.72 + duties and taxes $732.12 + disbursement fee $18.30. Itemized:

| | |
| --- | --- |
| PCB: board $147.60, surface finish $14.80, film $10.80, engineering $8.00, file check $1.05 | $182.25 |
| Components (32 lines, 600 holders included: ~$206, ~$0.34 each) | $1,634.89 |
| Setup fee (both sides; $25.75 for top only) | $51.50 |
| Stencil $8.27, feeders $48.05, packaging $1.06 | $57.38 |
| SMT assembly | $84.45 |
| Holder fitting: manual assembly $19.83, hand-soldering labor $3.61, assembly fixture $24.81 | $48.25 |
| Flying probe test (assembled boards; JLC refunds boards that fail it) | $33.03 |
| **Merchandise** | **$2,091.75** |

**JLC fitting the holders costs ~$74** (the $48.25 above plus the second side's $25.75 setup), about $0.37 a board. An earlier estimate of ~$24 here was wrong: it assumed list price for the holders and missed a PCB price change between quotes. Still worth it for 1,200 joints. The **flying probe test** ($0.17 a board) checks joints AOI can't see (the RP2040's QFN pads, the radio's pads, USB-C); it doesn't test function, so each board still gets a firmware bench check. Skipped: stencil and fixture storage ($5 each for 3 months; only pays off on an identical reorder in that time). Before ordering: fill in JLC's product description (customs). Silkscreen (2026-12-16): radio labels now say DL-RFM69HC; "TOP", "BOTTOM" and the JLCJLCJLCJLC order-number placeholder removed (ordered with "Remove Mark"). Finish: **lead-free HASL** (decided 2026-12-16). JLC's Eco OSP would save only $20.36 on this order ($3,041.91), and OSP pads lose solderability after reflow and over months, which hurts the hand-soldered LED wires, antenna wire and bench header, and test-point probing. Prototype puck at 5: ~$26.64 before shipping, vs. $57.71 all-in for a Pro - carrier prototype. Order files: `./kpy fab.py` (every part's placement checked in JLC's preview 2026-12-16).

**Earlier estimate (2026-12-09, parts at JLC/LCSC prices, before shipping and duty):** on-board parts ~$7 (RP2040 $0.76, 8 MB flash $2.42 (4 MB: ~$1.70), zone switch $1.70, USB-C, ESD, boost, LDO, crystal, buttons, passives, the carrier's FETs / buffer / switches / cap / standoffs), PCB + assembly ~$1–1.5 (more joints than the carrier), so **~$8.5 per board**, plus the RFM69HCW module (a few dollars bare vs. $9.95 for the breakout) and the 3W LED and holders as now. Against the carrier at 200 (~$7.75 board + RFM69 breakout + MiniBoost ≈ $21.65), roughly **$8–9 less per puck, ~$1,700 over 200**, and no hand-soldered modules except the radio.

**Future option: 19 or 20 on-board 5050 NeoPixels instead of the 3W LED** (placement studies 2026-12-22, nothing routed; `hardware/puck-integrated/variants_20px.py`, renders and boards in `variants_20px/`). Seven 5050s give about a third of the 3W LED's light (Jewel test, `test-plan.md` 2026-12-09); about 20 at the same total power should come close, if a 5050 turns watts into light about as well (not measured). JLC places them, so no LED to hand-wire; rough cost at 150 pucks ~$17.60–18.70 each all-in vs ~$19.35 with the 3W LED.
- Each pixel (WS2812B 5050 + 100 nF 0402) needs a ~7.1 × 7.3 mm cell. With the 3W LED, its standoffs and wire pads gone, the free band between the electronics and the radio holds 20 as a grid or staggered rows (studies A–D).
- **Preferred so far: H (with I's pogo row), 19 pixels in rings, centered on the board:** 1 + 6 (r 8.6 mm) + 12 (r 16.1 mm), every LED turned radially (found by search as the tightest ring). The outer 12 are evenly spaced every 30 degrees for chases, with gaps at 3 and 9 o'clock where the AA holders' screw holes are. To make room: radio (with its caps, antenna wire pad and keepout) moved to the bottom edge (also gets the antenna wire straight off the board and the radio away from the boost and clock); RP2040 turned 90 degrees counter-clockwise so the crystal sits right beside XIN/XOUT and the QSPI side faces the flash; BOOT/RESET to the right edge (where the 3W wire pads were); status LED beside the USB-C mouth (seen through the case's USB opening; the opening may need ~1 mm more width, or use a side-firing LED); SWD/UART/RUN pads moved left, away from the radio, as through-hole pads on 2.54 mm (pogo from top or bottom).
- A 6 + 14 ring (no center) doesn't fit: its outer ring always lands on a holder screw hole. Concentric rings of 20 don't fit off-center either without moving the radio.
- If built: the power cap must be recalibrated in measured mW across all pixels (`BUDGET` is in 3W-LED units; 20 at full white is ~1.2 A at 5 V, over the boost), standby drain is ~1 mA per dark pixel (a FET to cut their 5 V when dark is worth one part), and one update of 19–20 pixels takes ~0.6 ms (check against the 1 kHz dithering).
- **LED OUT pads for a two-sided orb** (J4, layout H): 5V / DO / GND through-hole pads on 2.54 mm, lower right under the maker text (moved up 1 mm). DO is the last pixel's data out (net `/LED_DOUT`), so a second 19-pixel board facing the other way chains on: a 1×3 header, a JST lead or soldered wires. 5V is `5V_LED`, the same net that feeds the on-board LEDs. Two rings share the one boost, so the firmware cap must cover all 38 pixels.
- **Layout I = H with a pogo-clip row (chosen 2026-12-23):** one straight 1×6 row on 2.54 mm through-hole pads at the upper left, turned to run tangent to the edge (pad centers 3.9 mm in), for a 1×6 pogo probe clip (Adafruit #5433, 25 mm reach) coming in from the edge: **VBUS, D+, D−, GND, BOOT, RUN**. D+/D− tap the connector side of the ESD chip; BOOT is the button side of R13 (the jig grounds it like the button). One clip powers a bare board, puts it in the bootloader (hold BOOT, pulse RUN) even with dead firmware, flashes it with `picotool` and reads its USB serial, so it's also the arrival-test jig (test firmware checks radio version and reception, each pixel, A0, zone switch, boost). SWD (SWDIO, SWCLK, GND) is three small SMD pads right beside the RP2040's SWD pins, for wired debugging only; TX/RX dropped (USB serial replaces them). The INA260 row is split: VIN+ / VIN− beside JP1 (they carry the pack current when it's cut), its logic pads (GND, 3V3, SDA, SCL) a turned row at the lower left, labeled underneath, clear of the puck-number box (which H's pogo row ran through). On the back, the nearest AA holder corner is ~3.3 mm from the clip row. Placement only: the schematic (`gen_schematic.py`) still has TX/RX and lacks the clip pads.
- **Routed board: `hardware/puck-integrated-19/`** (2026-12-23; the 3W board in `hardware/puck-integrated/` is unchanged). Same generator scripts as the 3W board: `python3 gen_schematic.py`, `./kpy gen_board.py`, `./kpy route.py import puck-integrated-19.ses`, `./kpy fab.py`. Placement = layout I (positions copied from the study), with the chain reordered so it runs center → inner ring → outer ring and **ends at the lower right beside J4**. Parts: 19 × OPSCO SK6812-B (LCSC C5380881, black body, ~$0.09, 3,812 in stock 2026-12-23; WS2812B-compatible: GRB 800 kHz, 12 mA per color, reset > 200 µs, VDD 3.7–5.5 V; datasheet in `reference/`). Its pins are numbered from GND (1 GND, 2 DIN, 3 VDD, 4 DOUT) but sit at the same corners as the WS2812B footprint, so the footprint is unchanged. **Why this part:** JLC's BOM tool marks any "Standard Only" part, and one such part moves the whole board from Economic to Standard PCBA (the 5-board quote was $329 that way). The XINGLIGHT XL-5050RGBC-WS2812B (C2843785, ~$0.05) and the Worldsemi WS2812B-B/T-V6 (C55629353) were both Standard Only in the BOM tool (JLC lists them MSL 5 / 5a; the V6's part page says "Economic and Standard", but the BOM tool disagrees), and the original WS2812B-B/T (C2761795) is discontinued. The SK6812-B, the MEIHUA MHP5050ICRGBCT (C7470854) and the Gui Guang GL-5050RGB05HC-2812B (C56625732, RGB order per its datasheet) all cleared Economic. At 200 boards the order is Standard anyway, so the cheaper XINGLIGHT part could come back for production (its rotation was checked in JLC's preview) + 100 nF 0402 (C1525) each, J4 LED OUT, the clip row (TP18–TP23), SWD pads (TP11, TP12, TP16); TX/RX pads and the 3W LED's pads, standoffs and heat pad gone. JLC places everything on the top (97 placements, radio included); hand-fit: holders, J3, J4, antenna wire. `fab.py` writes two order sets in `fab/`: **holders hand-soldered** (`-jlc-bom/-jlc-cpl`, one-sided, plus `-lcsc-cart.csv`: the MYOUNG holders C5290180 for `BOARDS` boards, default 5, as a separate LCSC order, since JLC won't ship loose parts with an assembly order) and **holders soldered by JLC** (`-holders-jlc-bom/-holders-jlc-cpl`, 100 placements; JLC prices bottom-side through-hole like a second side, ~$72 more for 5 Pro - carrier boards in the 2026-12-06 quotes).
  - **Pin map differs from the 3W board** (the QFN is turned, so its GPIO0–11 side faces the LEDs and radio): radio on **SPI1, GPIO8 MISO, 9 CS, 10 SCK, 11 MOSI, RST GPIO12, IRQ GPIO13**; LED data **GPIO14**; I2C0 (INA260) **GPIO0 SDA / 1 SCL**; zone GPIO2–5, status LED 25, battery ADC GPIO26 as before; no UART. Firmware needs its own pin map for this board.
  - Status: ERC 0; DRC 0 errors and 0 unconnected, warnings only of the kinds the 3W board accepts (test-pad courtyards, silk), plus the outer pixels' "1" marks touching inner outlines and J4's outline moved off the silk. The boost's switch node and feedback reuse the 3W board's routing (same parts, same places), locked; two router spots are fixed after import (`route.py local_fixes`). A small GND pour patch between the RP2040 and the top pixels (ground for C18, C115 and LED14) is boxed in by tracks: it is joined to the main ground through vias and a 0.2 mm GND track, not as one piece with the main pour as on the 3W board. Accepted as is: closing the gap would mean moving the RF_MOSI via or the 3V3 track past C19, which no small change does. The power switch's 3D model is shifted 1.55 mm toward the edge (`offset 0 -1.55 0`) so its pins and pegs sit on the pads; the 3W board and the Pro - carrier footprints still show it 1.55 mm inboard in KiCad's 3D view. That's only the view: JLC places from the CPL, and the carrier prototypes came out right. Every new or moved part's rotation was checked in JLC's placement preview on 2026-12-23: the pixels (the SK6812-B's model needs no rotation fix; the two earlier pixel parts' models needed 270°), U2, U7, Y1, BOOT/RESET and the status LED. JLC's BOM tool warns that the SK6812-B's processing is "difficult": the order is reviewed and may get an added fee for an advanced PCBA option (likely baking: the part is MSL 5a). **JLC checkout, 5 boards (2026-12-23), Economic PCBA, holders hand-soldered (`-jlc-bom/-jlc-cpl`):** merchandise $115.99 + shipping $36.16 + customs duties and taxes $40.61 + disbursement fee $4.44 = **$197.20 all-in, $39.44 per board**, before the review of the SK6812-B and any fee it adds. Merchandise is $5.95 more than the 3W board's $110.04 quote (2026-12-16) and about a third of the $329 Standard PCBA quote with the XINGLIGHT pixels. All-in it comes to about 1.7× the merchandise. **AA holders for the 5 boards (15, 2026-12-23):** Mouser, Keystone 2460, **$27.47 all-in** ($1.83 each), cheapest of three checked: Digi-Key $30.07 (the carrier run's order) and LCSC $48.22 for the MYOUNG C5290180 ($7.34 of parts, $38.24 shipping, $3 handling: LCSC only pays off when the shipping is shared with a bigger order). **With the holders: $224.67 for 5 boards, $44.93 per board**, before the antenna wire, cells and case.
- **INA260 hookup kept** (decided 2026-12-22): it's how the 19-pixel power cap and runtime would be measured. Revisit for the production run.
- **Production programming:** a blank RP2040 starts in its USB bootloader, so the first flash can go over USB-C with `picotool` (a powered hub and a script can do several at once, plus a quick radio/LED check). The SWD pads (with RUN, and TX/RX for the log) are the fallback and suit a pogo jig; later updates over the radio (OTA). A Tag-Connect TC2030 footprint is a common alternative for production SWD.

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
| Lite: 1×LiPo 500 mAh (#1578) | ~2.5 h at `BUDGET=128` (its cap; ~1 W is over the cell's standard rating) | — (over the cell's rating) |
| Lite: 1×LiPo 420 mAh (#4236) | ~2.2 h at `BUDGET=128` (its cap; ~1 W is over the cell's standard rating) | — (over the cell's rating) |

Costume pucks: keep skin-contact surfaces below ~40–43 °C over 3 h; LED faces outward.

### Planned: doze while no bridge is heard (noted 2026-12-08, not implemented)

When there's no bridge, a puck currently waits dark with the radio listening all the time and the RP2040 at full speed. Pucks switched on long before a show, or left on by mistake, drain while waiting. Plan, cheapest first:

1. **Underclock and sleep between packets** (already in the firmware plan): RP2040 at ~48 MHz, sleeping until the RFM69 raises G0 (RF_IRQ) for a packet. No added delay, so it saves power during the show too.
2. **Switch the radio on and off after a few minutes with no bridge:** sleep the radio ~1 s, then listen ~60 ms (the bridge sends a packet every 25 ms, so one listen catches it). Radio draw drops to ~5%. Cost: up to ~1 s to wake when the bridge comes up, which is fine before a show. Any packet returns the puck to full listening at once.
3. **RFM69 Listen Mode:** the radio does step 2 by itself and wakes the RP2040 only when it hears a packet, so the processor can sleep too. Saves the most; fiddliest to get working.

**Measure first** (Pro - breadboard (QT Py), INA260 log): pack current while waiting with no bridge, and while dark with the bridge on. The boost, LED driver and Xiao regulator draw doesn't go away with any of the steps above. If it is most of the total, doze saves less than it looks like, and the answer for long waits is the power switch. Compare with the 3×AA capacity to see how long a waiting puck lasts, then decide which step is worth it.

## RF notes

- If the production's Multiverse/SHoW Baby gear is on 900 MHz (e.g. 5907 card) rather than 2.4 GHz, the 915 MHz pucks share its band — coordinate with the RF coordinator / City Theatrical.
- FCC: continuous data at 902–928 MHz → low power (Part 15.249) or hopping/wideband (15.247). Test at low power first.

### Fallback radio if RFM69 supply dries up: RFM95 in FSK mode (not tested)

Noted 2026-12-06. Not planned: stay on the RFM69 while it's available.

- **It can carry our link.** The RFM95's chip (SX1276) has an FSK modem next to LoRa, up to 300 kbps. Our link uses 100 kbps FSK with 50 kHz deviation, a 55-byte fixed-length frame, a 4-byte sync word, whitening and CRC; the SX1276 supports all of these. FIFO 64 bytes, up to +20 dBm, receive current about 11–12 mA vs ~16 mA on the RFM69. LoRa mode itself is far too slow for 20 Hz cues.
- **Bridge:** a Feather RP2040 RFM95 should work: same Feather design with the other module, so the board's pin definitions work unchanged.
- **Pro - carrier PCB:** the RFM95 breakout should drop onto M2, but check its pinout first. #3070 comes from Adafruit's shared RFM69/LoRa breakout design (Module data, above), so it should have the same layout and header pinout.
- **Firmware:** `PuckProtocol` is written around RadioLib's `RF69` class. It would need a second, `SX1276::beginFSK()` version of setup with the same settings; some setting values (RX bandwidth, power) differ between the chips. The frame layout, DMX map and effects code don't change.
- **Don't mix the two chips in a show.** An RFM95 bridge talking to RFM69 pucks (or the reverse) is plausible if every setting matches, but the two packet engines aren't documented as guaranteed compatible, and whitening or CRC details may differ. Switch every board at once, or bench-test the mix thoroughly first.
