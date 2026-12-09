# Wireless DMX LED Pucks — BOM & Build Plan

Nov 28, 2026 · @JP

## Overview

> **Current direction (Dec 2, 2026):** the active plan is the 915 MHz RFM69 design. Start with the "First prototype: Feather RP2040 RFM69" section at the end. The ESP32-C3 / ESP-NOW sections below are kept as the fallback design.

Build 200 battery-powered RGB LED receivers on a custom ESP32-C3 board, controlled over ESP-NOW from a DMX/Art-Net bridge, at roughly $5 per unit including batteries.

| Target | Spec |
| --- | --- |
| Quantity | 200 units + 10 spares |
| Runtime | 3 h minimum (design estimate 8–10 h on alkaline) |
| Power | 2×AA, alkaline or NiMH |
| Radio | ESP-NOW broadcast, Long Range (LR) mode, 2.4 GHz |
| Light | 2× RGB LEDs (WS2812B-2020) |
| Firmware | Arduino (ESP32 core) |
| Control | Zone-based: every unit runs the same binary, zone ID stored in flash |
| Unit cost target | \~$4.20–7.70 with batteries, most builds near $5 |

## Architecture and power

Two AA cells feed a 5 V boost converter that powers the LEDs directly; an LDO drops 5 V to 3.3 V for the ESP32-C3, and a buffer level-shifts the LED data line.

**Power path:** 2×AA (3.0 V fresh → \~1.8 V depleted) → slide switch → bulk cap → 5 V boost → LEDs + LDO → 3.3 V → ESP32-C3.

- **Boost must start and run down to \~0.9 V input.** Common MT3608-class parts need \~2 V and quit with half the battery left. Use a TPS61023 or equivalent rated for \~1 A switch current.
- **5 V rail for LEDs.** WS2812 blue dies need \~3 V+, so a 3.3 V rail gives dim, shifted blues and whites.
- **Level shifter on LED data.** 3.3 V logic is marginal against a 5 V NeoPixel's input threshold; a 74AHCT1G125 fixes it for \~$0.05.
- **Bulk capacitance.** 220–470 µF low-ESR on the boost input absorbs the ESP32's \~300 mA transmit spikes, which otherwise sag tired cells and cause resets.
- **Hard off switch.** A boost converter left enabled slowly drains cells in storage.
- **Battery sense.** A resistor divider from the pack to an ADC pin, so units can report voltage to the bridge.

**Current budget (estimate):** ESP32-C3 receive \~80–90 mA, 2 LEDs \~40 mA at one full channel each, total \~120–150 mA at 3.3–5 V. Two alkaline AAs hold roughly 4–6 Wh at this drain against \~1.5 Wh needed for 3 h.

## Bill of materials

The board costs about $3.70–6.90 per unit at 200 units, before batteries and enclosure. Prices are approximate LCSC/JLCPCB-style pricing from memory, not quotes; verify part numbers and stock before ordering.

| Ref | Part | Example part | Qty | Unit cost (USD) | Notes |
| --- | --- | --- | --- | --- | --- |
| U1 | Wireless MCU module | ESP32-C3-MINI-1 (N4) | 1 | $1.80–2.50 | Pre-certified, onboard antenna; keep-out zone under antenna |
| U2 | 5 V boost converter | TPS61023 or equivalent | 1 | $0.30–0.70 | Must run from \~0.9 V input, \~1 A switch |
| L1 | Boost inductor | 1–2.2 µH, ≥1.5 A sat | 1 | $0.05–0.15 | Per boost datasheet |
| U3 | 3.3 V LDO | ME6211C33 or XC6220 | 1 | \~$0.05 | 500 mA, low quiescent |
| U4 | Level shifter | 74AHCT1G125 | 1 | \~$0.05 | 3.3 V data → 5 V LEDs |
| D1, D2 | RGB LED | WS2812B-2020 or SK6812 | 2 | $0.05–0.10 | 100 nF decoupling each |
| BT1 | 2×AA holder | Wired holder or SMT clips | 1 | $0.20–0.60 | Through-hole adds assembly cost |
| SW1 | Power switch | SPDT slide | 1 | $0.03–0.10 | Hard disconnect |
| SW2, SW3 | BOOT, RESET buttons | 3×4 mm tactile | 2 | \~$0.02 | Or test pads only |
| C1 | Bulk input cap | 220–470 µF low-ESR | 1 | $0.05–0.10 | Absorbs TX spikes |
| — | Passives | Caps, divider, pull-ups | \~15 | $0.10–0.20 total | 0402/0603 basic parts |
| J1 | USB-C (optional) | 16-pin receptacle | 1 | $0–0.20 | Programming only; or pogo pads for $0 |
| PCB | 2-layer board | \~30 × 40 mm, panelized | 1 | $0.25–0.40 |  |
| — | Assembly | Setup, stencil, fees, labor | — | $0.40–0.80 | Amortized over 200 |
| — | Shipping and tariffs |  | — | $0.25–0.75 | Check current US rates |
| **Board total** |  |  |  | **\~$3.70–6.90** |  |
| BAT | AA alkaline, bulk |  | 2 | $0.25–0.40 | Or NiMH, \~$2–2.50 each up front |
| ENC | 3D-printed enclosure |  | 1 | $0.50–1.50 | Filament only |

## PCB design notes

A 2-layer board around 30 × 40 mm, with the module antenna hanging off one edge and the battery wired in, keeps assembly simple and cheap.

- **Antenna placement.** Put the ESP32-C3-MINI-1 antenna at a board edge, with copper keep-out on both layers per Espressif's module datasheet. Keep the AA cells and their leads away from the antenna end.
- **Ground plane.** Solid ground pour on the bottom layer; stitch vias around the boost converter.
- **Boost layout.** Keep the switching loop (input cap, inductor, switch pin, output cap) tight, per the boost IC datasheet's reference layout.
- **Strapping pins.** Follow the module datasheet for GPIO2, GPIO8 and GPIO9 boot states; GPIO9 is the BOOT button.
- **Programming access.** Expose 5 V/GND, USB D+/D− (the C3's native USB-Serial-JTAG on GPIO18/19), EN and GPIO9 on a pogo-pin footprint, so a jig can flash and test units without a connector.
- **Battery sense.** Divider (e.g. 100 k / 100 k) from the switched battery node to an ADC1 pin, with a 100 nF cap.
- **LEDs.** Place both LEDs where the enclosure diffuses them; 100 nF on each LED's supply pin.
- **Fiducials and panelization.** Add fiducials and a panel of \~10 boards with mouse bites for JLCPCB assembly.
- **Optional charging pads.** If NiMH is planned, leave pads for a future charger rather than adding cost now.

## Firmware plan

One Arduino binary runs on every receiver; the bridge broadcasts one frame holding all zones several times a second, and each unit picks out its own zone.

**Bridge (ESP32-S3 Feather w.FL, external antenna)**

- Input: DMX512 via MAX485 and the esp\_dmx library, or Art-Net/sACN over Wi-Fi/Ethernet.
- Channel map: 4 channels per zone (mode, R, G, B), 16 zones = 64 channels, plus a master dimmer channel.
- Output: ESP-NOW broadcast at 25–40 Hz, resent continuously so missed packets don't matter.
- Long Range mode on: `esp_wifi_set_protocol(WIFI_IF_STA, WIFI_PROTOCOL_LR)`; maximum TX power.

**Frame format (draft)**

| Bytes | Field |
| --- | --- |
| 1 | Magic/version |
| 1 | Sequence number |
| 1 | Command (show, assign zone, ping, enter OTA) |
| 1 | Master dimmer |
| 64 | 16 zones × (mode, R, G, B) |

**Receiver (ESP32-C3)**

- Zone ID stored in NVS with the `Preferences` library; assigned over the air by a bridge command, or by holding BOOT at power-up to cycle zones.
- Local effects: the mode byte selects solid, flash, strobe or fade, run on the receiver so the radio carries cues, not animation frames.
- Failsafe: fade to dark (or a default color) if no frame arrives for 2 s.
- Brightness cap around 50% to stretch runtime; master dimmer scales on top.
- Battery telemetry: report voltage and zone ID on a ping command, staggered by MAC address to avoid collisions.
- Updates: a maintenance command makes units join a known Wi-Fi network and pull firmware via HTTP OTA, avoiding a custom ESP-NOW OTA protocol.

**Tools**

- Arduino ESP32 core, FastLED or Adafruit\_NeoPixel, esp\_dmx (bridge).
- A test sketch that cycles colors and prints battery voltage over USB-Serial-JTAG, used on the flashing jig.

## Build plan

Five phases take the design from breadboard to 200 tested units in roughly 8–11 weeks, gated by a 10-unit prototype run.

1. **Breadboard proof (1–2 weeks).** An ESP32-C3 dev board, a boost breakout from 2×AA, and two NeoPixels. Confirm LR-mode range, current draw (measure with an INA260 or PPK2) and runtime on real alkalines.
2. **Schematic and layout (1–2 weeks).** KiCad design, design review against module and boost datasheets, panelized gerbers and BOM/CPL files for JLCPCB.
3. **Prototype run, 10 units (2–3 weeks including shipping).** Test range, runtime, brownout behavior on depleted cells, enclosure fit and LED diffusion.
   - Gate: 3 h+ runtime on alkaline, no resets below 2.0 V pack voltage, range meets the venue.
4. **Fixes and jig (1 week).** Revise the board; build a pogo-pin flashing and test jig; finalize firmware and zone-assignment process.
5. **Production, 210 units (3 weeks including shipping).** Order 200 + 10 spares. Flash and test every unit on the jig, assign zones, label units by zone, print enclosures.

**Event-day kit:** bridge, spare units, spare AAs, a zone map, and a laptop with the OTA image.

## Budget for 200 units

The whole project lands around $1,200–2,300, with the 210-board production run about two-thirds of it. All figures are approximate.

| Item | Estimate (USD) |
| --- | --- |
| Production boards, 210 units (200 + 10 spares) | $780–1,450 |
| AA alkalines, 420 cells | $105–170 |
| Enclosures, 210 (filament) | $105–315 |
| Prototype run, 10 boards | $100–200 |
| Bridge: ESP32-S3 Feather w.FL, antenna, MAX485, DMX jack | $35–60 |
| Flashing/test jig (pogo pins, printed fixture) | $30–60 |
| Breadboard parts and dev boards | $40–80 |
| **Total** | **\~$1,200–2,330** |

Recurring per event: about $105–170 in alkalines, or a one-time \~$800–1,000 for 420 NiMH cells, which pays off after 6–8 events.

## Risks and open questions

The biggest risks are radio range in a dense crowd and brownouts on depleted cells; both get tested before production.

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Crowd absorbs 2.4 GHz | Units at the back miss cues | LR mode, bridge antenna mounted high, continuous resend; add a second bridge if needed |
| Brownouts late in discharge | Random resets in hour 3 | Low-voltage boost, bulk cap, brightness cap; test at 2.0 V pack voltage |
| Boost IC sourcing | Redesign or delay | Pick a part with stock at LCSC; list a pin-compatible alternate |
| Tariffs and shipping | Cost overrun | Check current rates before ordering; budget 10–15% contingency |
| Assembly defects | Short on units | 10 spares; jig-test every board |
| FCC/regulatory if units are sold or given away | Compliance exposure | Pre-certified module covers the radio; product still needs Part 15B review |

**Open questions**

- [x] Form factor: decided — pucks sewn into costumes, attached to props, or held as spheres (see the sub-GHz puck design).
- [x] Zones: decided — 16 zones × RGB on DMX ch 1–48, plus master/effect/speed on 49–51, set per puck by a 16-position rotary switch.
- [x] DMX input: decided — hardwired DMX512 from a SHoW Baby set as receiver, into an M5Stack Unit DMX; no sACN/Art-Net needed.
- [x] Batteries: decided — 3×AA NiMH, with alkaline as a supported fallback.
- [ ] Venue size and line of sight, to set the range test target.
- [ ] Addressing: zones for the show (rotary switch). Per-puck IDs (the RP2040 flash's unique ID) planned for the bridge menu: identify a puck, read its battery, set a standalone mode. Needs the puck → bridge reply channel; not designed yet.

## Alternative design: sub-GHz RFM69 puck

A 915 MHz RFM69 puck running on 2×AAA suits stage use better than the ESP32-C3 plan: the band is far quieter at concerts, it gets through bodies and costumes better, and it draws about a third of the current. Cost is similar, about $4.50–8.50 per board.

### Form factor

One puck design serves three uses; only the outer shell changes.

| Use | Shell | Notes |
| --- | --- | --- |
| Sewn into costume | Puck \~55 mm × \~18 mm, TPU or PLA with 4 sewing eyelets | Removable for washing; twist-lock lid for battery access |
| Attached to props | Same puck with screw bosses or a flat back for VHB/hook-and-loop |  |
| Handheld sphere | Puck snaps inside two printed diffuser hemispheres | Footprint for up to 4 LEDs for brighter, even glow |

The ESP32-C3 plan's 2×AA pack is too bulky for a costume puck; 2×AAA side by side (\~21 × 44 mm) fits behind a \~45 mm round PCB.

### Architecture

Same power topology as the main plan, with a lighter load: 2×AAA → slide switch → bulk cap → 5 V boost → LEDs + LDO → 3.3 V → MCU and RFM69.

- **Radio:** RFM69HCW 915 MHz module, GFSK at \~50–100 kbps. Receive \~16 mA; telemetry sent rarely at reduced power.
- **MCU:** ATmega328PB at 8 MHz, the proven Moteino-style pairing with mature Arduino libraries. Cost-down alternate: CH32V203 (Arduino core available, more flash and RAM, cheaper).
- **Antenna:** quarter-wave wire, \~78 mm at 915 MHz, coiled around the puck rim inside the shell, away from the batteries. Bodies detune and absorb it, so test sewn into a worn costume.
- **Programming:** no USB; UART/ISP pogo pads on the back for the flashing jig.
- **Current estimate:** \~25–55 mA average (LEDs dominate), giving roughly 6–10 h on 2×AAA alkaline.

### Bill of materials (per puck, 200 units)

Prices are approximate, from memory, not quotes.

| Ref | Part | Example part | Qty | Unit cost (USD) | Notes |
| --- | --- | --- | --- | --- | --- |
| U1 | Sub-GHz transceiver | RFM69HCW, 915 MHz | 1 | $2.00–3.00 | Largest cost item |
| U2 | MCU | ATmega328PB-AU (alt: CH32V203) | 1 | $1.00–1.40 (alt $0.40–0.60) | Internal 8 MHz oscillator, no crystal |
| U3 + L1 | 5 V boost + inductor | TPS61023 or equivalent | 1 | $0.35–0.85 | Runs down to \~0.9 V input |
| U4 | 3.3 V LDO | ME6211C33 | 1 | \~$0.05 |  |
| U5 | Level shifter | 74AHCT1G125 | 1 | \~$0.05 | LED data line |
| D1–D4 | RGB LED | WS2812B-2020 | 2–4 | $0.05–0.10 each | 4 for spheres |
| BT1 | 2×AAA holder | SMT clips or wired holder | 1 | $0.20–0.50 |  |
| SW1 | Power switch | SPDT slide | 1 | $0.03–0.10 |  |
| ANT | Antenna | 78 mm wire or 915 MHz spring | 1 | $0.02–0.10 |  |
| — | Bulk cap, passives | 220 µF + 0402/0603 parts | \~15 | $0.15–0.30 total |  |
| PCB | 2-layer round board | \~45 mm, panelized | 1 | $0.25–0.45 |  |
| — | Assembly | Setup, stencil, fees, labor | — | $0.40–0.80 | Amortized over 200 |
| — | Shipping and tariffs |  | — | $0.25–0.75 |  |
| **Board total** |  |  |  | **\~$4.50–8.50** | \~$0.70 less with CH32V203 |
| BAT | AAA alkaline, bulk |  | 2 | $0.20–0.35 |  |
| ENC | Puck shell | TPU or PLA | 1 | $0.50–1.00 | Sphere diffuser +$1–3 |

### Bridge and firmware

- **Bridge:** an RFM69 Feather (915 MHz) with an external uFL/SMA antenna mounted high near the stage, plus MAX485 for DMX512 input (Pico-DMX PIO library on RP2040).
- **Library:** LowPowerLab RFM69 or RadioLib.
- **Frame:** a 55-byte, 16-zone RGB packet (see Zone selector section), sized to fit common RFM69 library limits; \~5 ms on air at 100 kbps, sent at 15–20 Hz.
- **Receivers:** zone ID in EEPROM, local effects, failsafe hold or fade on signal loss, battery telemetry on ping with random backoff.
- **Updates:** no wireless updates; reflash on the pogo jig, \~30 s per unit or \~2 h for all 200.

**RFM69 frame format (early draft, superseded by the 16-zone RGB frame in the Zone selector section)**

Common RFM69 libraries cap payloads at about 60–61 bytes (RadioHead 60, LowPowerLab 61), so the 68-byte ESP-NOW frame is too big for one packet. This 60-byte layout fits both libraries.

| Byte | Field |
| --- | --- |
| 0 | Magic/version |
| 1 | Sequence number |
| 2 | Command (high nibble: page; low nibble: show, assign zone, ping, enter maintenance) |
| 3 | Master dimmer |
| 4–59 | 14 zones × (mode, R, G, B) |

- **More than 14 zones:** send a second packet with page = 1 for zones 15–28; pucks ignore pages that don't hold their zone. Two pages still total only \~12 ms of airtime per update.
- **Packing colors tighter is an option:** 5-6-5 RGB at 2 bytes per zone plus a shared mode byte would fit \~25 zones in one packet, at the cost of color resolution.
- **The ESP-NOW design keeps its 68-byte frame,** since ESP-NOW allows up to 250 bytes per packet.

### Regulatory (US)

Continuous data at 902–928 MHz is allowed either at low power (FCC Part 15.249) or at higher power with frequency hopping or wideband modulation (Part 15.247). Plan to test range at low power first; if it falls short, add a hop sequence that receivers follow. 433 MHz is a poor fit, because its rules target intermittent remote-control signals rather than continuous broadcast. Not legal advice; check the current rules before building.

### Budget for 210 pucks

| Item | Estimate (USD) |
| --- | --- |
| Production boards, 210 | $945–1,785 |
| AAA alkalines, 420 cells | $85–150 |
| Puck shells, 210 | $105–210 |
| Prototype run, 10 boards | $120–250 |
| Bridge: RFM69 Feather, antenna, MAX485, DMX jack | $40–70 |
| Flashing/test jig | $30–60 |
| Dev boards and breadboard parts | $50–100 |
| **Total** | **\~$1,375–2,625** |

Sphere diffusers are extra, at $1–3 each, depending on how many units become spheres.

### Compared with the ESP32-C3 plan

|  | ESP32-C3, 2×AA | RFM69 puck, 2×AAA |
| --- | --- | --- |
| Board cost | \~$3.70–6.90 | \~$4.50–8.50 |
| Average current | \~120–150 mA | \~25–55 mA |
| Runtime (alkaline) | \~8–10 h | \~6–10 h |
| Fits a costume puck | No | Yes |
| Concert band congestion | High (2.4 GHz) | Low (915 MHz) |
| Wireless firmware updates | Yes | No |
| Engineering effort | Low | Medium |

## First prototype: Feather RP2040 RFM69

The first build uses the Adafruit Feather RP2040 RFM69 (915 MHz) for both the bridge and the pucks, to prove the sub-GHz design at a real rehearsal before committing to custom boards.

### Bridge

| Part | Notes |
| --- | --- |
| Feather RP2040 RFM69 Packet Radio, 915 MHz | Pico-DMX for DMX input; CircuitPython `adafruit_rfm69` for quick tests |
| uFL SMT Antenna Connector | Soldered to the Feather's uFL footprint; remove any wire antenna first |
| SMA to uFL adapter cable (#851) | Panel-mount **SMA** (not RP-SMA) end on the enclosure wall |
| Antenna: Right-angle Mini GSM/Cellular Quad-Band, 2 dBi, SMA plug | Covers 915 MHz; compact, permanent pick. Great Scott Gadgets ANT700 is the adjustable option for testing |
| DMX input: M5Stack Unit DMX | Isolated (5 kVrms), Grove UART to the Feather; XLR-3 female only, so use an XLR-5 male to XLR-3 male cable from the SHoW Baby. SparkFun ESP32 DMX to LED Shield is the Feather-footprint fallback; M5Stack DMX Base is out of stock |
| DMX source | SHoW Baby (or Multiverse Receiver Card) set as receiver; on the bench, an ENTTEC DMX USB Pro (70304, ordered) driven by ENTTEC EMU on the Mac (QLC+ also works), connected via a straight-through XLR5 male to XLR3 male cable into the Unit DMX (120 Ω termination on). The Pro's male XLR5 input can later capture the SHoW Baby's output |

Antenna notes: don't use the 900 MHz Antenna Kit (#3340, RP-SMA, discontinued) or the ANT500 (too long for 915 MHz). Strain-relieve the uFL cable, leave it connected, and mount the antenna on a metal lid or plate for a ground plane.

### Pucks

- **Board:** Feather RP2040 RFM69, with a 78 mm quarter-wave wire antenna on the antenna pad, coiled as it would sit in the shell.
- **Power tuning:** underclock to \~48 MHz, idle between packets, and turn off the onboard status NeoPixel.
- **Smaller alternate:** QT Py SAMD21 + RFM69HCW breakout + LiPo Charger BFF, with a 74AHCT1G125 level shifter for the NeoPixels. Lowest power and smallest, at the cost of more hand wiring.
- **Test gear:** INA260 inline on the battery for real current numbers; an OLED FeatherWing on one puck for RSSI and missed-frame readout.

### First bench test

**A. DMX into the bridge**

1. ENTTEC EMU on the Mac → ENTTEC DMX USB Pro, with the 8-channel GDTF fixture patched 16 times from address 1. (QLC+ also works: enable the ENTTEC's output on Universe 1 in Inputs/Outputs. No drivers needed on macOS; don't install FTDI VCP drivers.)
2. ENTTEC output (female XLR5) → straight-through XLR5 male to XLR3 male cable → Unit DMX (female XLR3), termination switch on → Grove UART → Feather RP2040 RFM69.
3. Pass: the Feather prints channels 1–3 and 49–51 over serial and they track the console (EMU).

**B. One 3W NeoPixel on a Feather RP2040 RFM69**

| Need | Part |
| --- | --- |
| LED power | 5V 2A supply (#276) + DC jack to screw terminal adapter (#368); not the Feather's 3.3V pin |
| Data level shift | 74AHCT125 (#1787), powered from the same 5V, OE tied to ground |
| LED connection | JST SM 3-pin cable set (#1663) |
| Protection | \~1000 µF across LED 5V/GND; \~330 Ω in the data line |
| Measurement | INA260 inline on the LED supply |

- Common ground between supply, Feather and LED.
- Cap brightness from the first upload (e.g. `setBrightness(85)`, \~1/3); stick the LED to scrap aluminum with thermal tape.
- WS2811 color order varies: if red shows green, switch between `NEO_GRB` and `NEO_RGB`.
- Then swap the 5V supply for 3×AA NiMH + MiniBoost to check brightness and runtime on the real power path.

**C. End to end:** bridge sends the 55-byte frame over RFM69; a puck Feather decodes its zone (from the rotary switch, or a hard-coded zone until the switch is wired) and drives the 3W NeoPixel.

### Runtime estimate, 400 mAh LiPo

NeoPixels run directly from the LiPo; \~85% of capacity is usable. Estimates, to be confirmed with the INA260.

| LED load | Feather RP2040 (default clock) | Feather RP2040 (tuned) | QT Py SAMD21 + RFM69 |
| --- | --- | --- | --- |
| 2 LEDs, one channel full | \~4 h | \~4.9 h | \~5.1 h |
| 2 LEDs at \~50% | \~5.4 h | \~6.8 h | \~7.4 h |
| 2 LEDs, full white | \~2.1 h | \~2.3 h | \~2.3 h |

Both clear a 3-hour show at normal brightness. White-heavy looks need a larger LiPo or a firmware brightness cap.

### Puck LED and power (decided)

All pucks are one size: costume, prop and handheld pucks share the same board and shell, sized for the handheld.

- **LED:** Adafruit Ultra Bright 3W Chainable NeoPixel (#4544), capped at \~33% in firmware (\~1 W). Roughly 3–5× the brightness of a standard NeoPixel, with headroom for brief brighter cues.
- **Power:** 3×AA NiMH + MiniBoost 5V (TPS61023). An 18650 + MiniBoost is the sealed, rechargeable alternative; 4×AA needs a 5V buck-boost instead of the MiniBoost.
- **Firmware cap:** use FastLED `setMaxPowerInVoltsAndMilliamps()` or equivalent, so a full-white cue can't brown out cells or overheat a worn puck.

| Battery | Runtime at \~1 W cap | Runtime at full 3 W |
| --- | --- | --- |
| 3×AA NiMH (\~2,000 mAh) | \~4.5–5 h | \~1.5–1.8 h |
| 3×AA alkaline | \~3.5–4.5 h | \~1 h, dimming as cells sag |
| 1×18650 (\~3,000 mAh) | \~6–7 h | \~2 h |
| 4×AA NiMH + 5V buck-boost | \~6–7 h | \~2–2.5 h |

Estimates; confirm with the INA260 on a prototype running real cues.

**Heat (costume pucks):** keep any surface touching skin below \~40–43 °C over a 3-hour run. Put the LED's aluminum board on the outward face, with batteries and electronics between it and the body, and add vents or a thin aluminum spreader if testing shows it running warm.

**Alkaline vs. NiMH in the same puck**

|  | NiMH | Alkaline |
| --- | --- | --- |
| Behavior at \~300–600 mA | Holds voltage; delivers most of its rated capacity | Sags; delivers well under its rated capacity |
| Voltage over a run | Flat \~1.2 V per cell, then a sharp drop at the end | Starts \~1.5–1.6 V, slopes down steadily |
| Brightness late in a show | Steady until near empty | Can dim on full-white cues as cells sag |
| Cost | \~$2–2.50/cell up front, reusable hundreds of times | \~$0.25–0.40/cell, single use |

- **Alkaline is a safe fallback** at the \~1 W cap: about 20% less runtime, still above 3 hours with fresh cells.
- **Never mix chemistries, or old and new cells,** in one puck.
- **Avoid lithium AA primaries in 3-cell pucks:** three fresh cells read \~5.4 V, at the edge of the MiniBoost's input limit.
- **Low-battery warnings must know the chemistry.** 3.3 V on a 3-cell pack is nearly empty for NiMH but has life left for alkaline. Use a per-unit chemistry setting, or warn conservatively on voltage under load, and report it in battery telemetry.

### Zone selector, power switch and status LED

Every puck gets a 16-position zone selector, a power switch and a tiny status LED, all reachable from the battery compartment.

**Zone selector**

- **Part:** SUNGMUN TDR-16(LG), LCSC [C51025660](https://www.lcsc.com/product-detail/C51025660.html): 16-position rotary coded switch, through-hole, shaftless (screwdriver slot), positive code, 10,000-cycle life, \~$0.83. Confirm pinout and code table in its datasheet before layout.
- **Placement:** inside the battery compartment, so it can't be bumped during a show.
- **Wiring:** 4 code outputs to 4 GPIOs with internal pull-ups, common to ground. Reading this way inverts the bits, so invert in software.
- **Mapping:** position 0–F = zone 1–16. Zone *n* listens to DMX channels 3*n*−2 to 3*n* (R, G, B): zone 1 = ch 1–3, zone 2 = ch 4–6 … zone 16 = ch 46–48.
- **When it's read:** at power-up, and again every few seconds so a change takes effect without a power cycle. On boot, blink the status LED to show the zone (e.g. long blinks for tens, short for ones).

**DMX map and RF frame**

| DMX channels | Function |
| --- | --- |
| 1–48 | 16 zones × R, G, B |
| 49 | Master dimmer (all pucks) |
| 50 | Effect mode (solid, flash, strobe, fade) |
| 51 | Effect speed |

The bridge packs these into one RFM69 packet: 4 header bytes + 48 zone bytes + 3 global bytes = 55 bytes, inside the 60-byte library limit. This replaces the 14-zone, 4-bytes-per-zone draft frame above. Effects run on the pucks; the radio carries cues, not animation frames.

**Power switch**

- Hard-disconnect slide switch in the battery line, mounted where it can be reached without opening the puck.
- **Current rating matters:** the 3W NeoPixel and boost converter can pull \~1–1.5 A from 3×AA on bright cues, which exceeds common miniature slide switches (often 0.3–0.5 A). Use a switch rated ≥2 A, or a small slide switch driving a P-MOSFET load switch.

**Power / status LED**

- 0402 or 0603 LED behind a pinhole or light pipe, at \~0.5–1 mA (a large series resistor) so it's barely visible from the audience and costs almost no runtime.
- Suggested patterns: zone readout at boot, slow heartbeat = receiving frames, fast blink = no signal, double blink = low battery.
- Mount it on the battery-compartment side or rear face, not the light-emitting face, and add a firmware option to keep it dark during shows.

### Stage RF coordination

- **Pick the puck band opposite the production's Multiverse band.** If their SHoW Baby or Multiverse gear is 2.4 GHz (e.g. 5906 card), 915 MHz pucks stay out of its way; if it is the 900 MHz version (5907 card), revisit ESP-NOW or coordinate channels with City Theatrical.
- **Talk to the RF coordinator early;** scan at soundcheck and at doors.
- **Use only the power needed;** the stage is within \~30 m of the bridge.
- **Coverage via multiple wired bridges,** not mesh: Zigbee, Thread and BLE mesh add latency, jitter and airtime that hurt synchronized cues.

### Schedule: 30 prototypes to 200 custom boards

| Phase | Duration |
| --- | --- |
| Build 30 breakout prototypes on a carrier PCB | 2–3 weeks |
| Rehearsal testing | 1–3 weeks |
| Custom board design (can overlap testing) | 1–3 weeks |
| JLCPCB validation run, 5–10 boards | 1.5–2.5 weeks |
| Test and fix | 1–2 weeks (+2 if a second spin) |
| Production run, 200 boards | 1.5–3 weeks |
| Flash, test, assemble | \~1 week |
| **Total after prototypes** | **\~6–10 weeks** |

Biggest risk: parts not stocked at LCSC (RFM69HCW, boost IC). Check stock for every BOM line before finalizing, and pre-order scarce parts into the JLCPCB parts library.
