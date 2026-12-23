# Test plan

Do these in order; each step isolates one new piece.

Tests 2–5 run on the **NeoPuck Pro** (3×AA), first the breadboard, then the carrier where noted. Puck design names: `hardware.md`, "Puck designs".

## 1. DMX into the bridge
- Setup: ENTTEC EMU (or QLC+) → ENTTEC DMX USB Pro → XLR5M/XLR3M cable → Unit DMX (termination on) → Grove UART → Feather RP2040 RFM69.
- In EMU: the 8-channel GDTF fixture (`fixtures/`; Dimmer, R, G, B, Strobe, 3 reserved; see `protocol.md`) patched 16 times from address 1. In QLC+: the same fixture, or Simple Desk sliders on ch 1–128.
- **Pass:** Feather prints zone 1 (ch 1–5) and zone 16 (ch 121–125) over serial; values track the sliders; no dropped or corrupt frames over several minutes.
- Firmware: `tools/flash.sh bridge firmware/tests/dmx_bridge`. The log prints DMX fps, slot count, break / framing-error / overrun counts and zones 1 and 16 twice a second. Status NeoPixel: blue = no DMX yet, green = DMX OK, yellow = lost (still sending the last look for 3 s), red = lost (not sending; pucks fade out on their own). Wiring: `hardware.md`, "DMX input".

## 2. 3W NeoPixel on a Feather (bench 5 V supply)
- Wiring per `hardware.md` (5 V supply, 74AHCT125, cap, resistor, common ground).
- **Pass:** stable color at capped brightness; correct color order; LED warm, not hot, after 10 minutes.
- Record current at several brightness levels with the INA260.
- Passed on battery power (MiniBoost 5 V), 2026-12-05; see Results.
- **Consider temporal dithering.** Check the bottom of slow (6 s) dimmer fades on the 3W LED. At 8 bits per channel, the last few levels step visibly (e.g. 2 → 3 → 4) and colors drift as each channel rounds separately; warm white at 4,3,2 isn't the same hue as 255,180,100. Seen on the on-board NeoPixel 2026-12-02, but acceptable there. If it shows on the 3W LED (likely, since it's much brighter), add temporal dithering in the puck render loop: alternate between neighbouring levels fast enough to read as the in-between value. Watch for interaction with the WS2811's own PWM rate (flicker, or banding on camera).
- **Low-level hold with dithering (to do).** Dithering was added (Results, 2026-12-05) and passed on fades, but a fade moves through each level quickly. A *steady* level is the worst case: the dither is first-order error feedback at 1 kHz, so a fraction *f* above a whole level repeats at about 1 kHz × min(*f*, 1 − *f*). That's 500 Hz at half a step, ~60 Hz at 1/16 and ~10 Hz at 0.01. Below level 1 it shows as brief blips of level 1 against black.
  - Setup: 3W LED, `BUDGET=255`, `LOWLOG=16`. Hold red, then warm white (255,180,100), at a fixed EMU dimmer that puts the brightest channel near **0.05, 0.3, 1.05 and 4.02** (the log's "exact" values; move the fader slowly and read the last line). Hold each for 30 s. Repeat a couple of the levels with `NODITHER=1` for comparison.
  - Watch by eye (direct and in peripheral vision, in a dark room), and through a phone camera at normal and slow-motion frame rates.
  - Scope the WS2811 output (the LED's channel pin, or the current through the LED) at a mid level to measure the chip's own PWM frequency. If it's below the 1 kHz render rate, the effective dither rate is the PWM rate, and the two may beat.
  - **Pass:** no visible flicker or camera banding at any held level. If it fails: limit fractional resolution near black (e.g. to 1/16, which keeps the slowest pattern near 60 Hz), and/or treat values below ~0.1 as 0. Then repeat the fade test to check that the bottom of the fade is still smooth.

## 3. Radio link, bridge → one puck
- Bridge packs the two 52-byte bank frames (`protocol.md`), each at 20 Hz.
- Puck uses a hard-coded zone first.
- **Pass:** puck color follows the console (EMU) for its zone; dimmer (with curve) and strobe work; failsafe fades to dark ~2 s after the bridge is unplugged.
- Passed with real DMX (long run and failsafe), 2026-12-04; see Results.
- Same `dmx_bridge` sketch: it broadcasts what it receives, so tests 1 and 3 run together with `zone_puck` on the pucks.
- Log sequence gaps → missed-frame rate.

## 4. Zone switch + status LED
- Read the rotary switch; boot blink shows zone (implemented in `zone_puck`, 2026-12-04): red blinks, count = zone (1–16, 150 ms on / 450 ms off, changed 2026-12-05 from ¼ s / ¼ s to make counting easier; zone 16 ≈ 11 s), played once at power-on; then dark until the first packet (dim red breathing until 2026-12-08; changed so pucks switched on before the bridge don't glow on stage). The status pixel stays solid red meanwhile. (A color-group + 1–4 blinks version was tried first; counting was preferred.)
- **Pass:** all 16 positions map to the right DMX channels; changing the switch takes effect within a few seconds without power cycling.

## 5. Battery power path
- Swap the bench supply for 3×AA NiMH → MiniBoost → LED + Feather.
- **Pass:** ≥3 h at the ~1 W cap with brightest planned cues; no brownout resets as cells drain. Repeat with alkaline.
- **On the Pro - carrier: tune the power limit (decide there, not on the breadboard):** the simulation (`hardware/carrier/sim/README.md`) predicts no stall with NiMH at cap 450 down to the cutoff, with the stall only on half-used or low alkaline. Check that prediction here, and measure the real path resistance (step 1) to replace its 0.15 Ω estimate.
  1. With the dimmer at full, measure the voltage drop at each stage: across the three cells (holder end tabs), at the sense point (A0 divider / INA260), and at the MiniBoost Vin. This shows how much is cells and how much is wiring.
  2. Find the stall point: raise brightness until the 5 V rail collapses, and note the pack voltage there, with NiMH and with alkaline.
  3. Choose the sag limit from that: a fixed voltage floor (3.3 V on the breadboard), a percentage below resting voltage (15% now; too strict for fresh NiMH, whose resting 1.40–1.45 V/cell drops to ~1.2 V under any load), or both. Or none, if the board never stalls at the chosen cap.
  4. Re-check the A0 divider's 100 nF (~50 ms lag) against how fast the limit has to react; 10 nF may be needed.
  5. Raise the power cap as far as heat and runtime allow.
  - **Pass: 100% is as bright as the puck can safely go, and brightness looks even from 0 to 100%.** Check by eye in 10% steps and with a light meter (or a phone light sensor). Then confirm or adjust the dimmer curve (gamma 2.2 now) to look even with the limit in place.
- **Reversed cells (to do):** fit one cell backward, then the whole pack backward, and check that nothing heats or draws current and that the puck works once the cells are turned round. Do this on the **Pro - carrier**, whose back-to-back P-MOSFETs are designed to block a reversed pack. The breadboard has no reverse protection, so skip it there unless protection is added (the MiniBoost would likely be damaged). A reversed bench supply on J3 is checked first, on the bare board (Pro - carrier bring-up, step A3).

## Pro - carrier bring-up (v0.1 boards, arrived 2026-12-14)

Before tests 3–5 run on the carrier. Check each board bare, then fit parts in power-flow order (holders → MiniBoost → QT Py → radio → LED), powering and measuring each stage before the next one depends on it. Nets, test points and parts: `hardware.md`, "NeoPuck Pro - carrier". Keep one board without modules, for measurements or rework if something in the layout is wrong.

### A. Bare board (no modules, no cells)

1. **Visual, under magnification.** U1, Q1, Q2 pin 1 (these got a +180° fix in `jlc_bom.py`: check first); D1 cathode band; C1 + side; J6 pin 1 = Vin (rotated, Vin and En swap); SW2 orientation; solder bridges on the SOT-23s and SW2; J4–J6 seated flat.
2. **Meter, unpowered:**
   - No shorts to GND on PACK+ (J3 pin 1), TP_VIN±, TP_5V, TP_VSYS, TP_3V3 (TP_5V reads as a rising resistance while C1 charges).
   - JP1, JP2, JP3 ~0 Ω across (bridged as shipped).
   - D1: diode test TP_5V → TP_VSYS ~0.2–0.3 V forward, open in reverse.
   - J4 (RFM69): RST pin 0 Ω to GND; VIN to VSYS; G0, CS, SCK, MISO, MOSI each to the right QT Py hole; EN to nothing.
   - J6 (MiniBoost): Vin to TP_VIN−, En to Vin, 5V to TP_5V.
   - Divider, SW1 on: A0 hole to J3+ ≈ 1 M, A0 to GND ≈ 1 M.
   - Holder pads in series through the bottom pours (BT1− to BT2+, …).
   - SW2, all 16 positions: the A1, RX, SDA, SCL holes go to GND in the switch's code (0 = all open, F = all grounded).
3. **Powered from J3** (bench supply, 3.6 V, 50 mA limit):
   - SW1 off: VBAT_SW = 0 V, current ~0.
   - SW1 on: VBAT_SW ≈ supply, A0 ≈ half, current a few µA (~4.5 µA expected).
   - Supply reversed (−3.6 V on J3 pin 1): no current, nothing warm.
   - 5 V on TP_5V (100 mA limit; C1 charges): VSYS ≈ 4.7–4.8 V. Jumper the QT Py TX hole to 3.3 V, then GND: TP_DATA follows at 5 V / 0 V (U1 works).
   - 5 V on TP_VSYS instead: TP_5V stays ~0 V (D1 blocks backward).
- **Pass:** all of the above. Fix placement or orientation faults now, before modules cover them.

### B. Assembly, testing after each step

1. **QT Py header strips, before the holders.** QT Py pins 6–9 come through under the top holder. Solder the strips into the carrier from the bottom and clip them flush; the QT Py goes on later, soldered from its own top. (Option: female socket headers, so the QT Py can be swapped on the test boards.)
2. **AA holders** (bottom). Trim their pins flush on the top: BT3's − pin is under the MiniBoost. With cells in: J3 pin 1 (PACK+, before the switch) reads the pack voltage in both SW1 positions. **SW1:** meter from GND (J3 pin 2 or TP_GND) to **TP_VIN+** (VBAT_SW, after Q1/Q2): on = within a few mV of J3 pin 1, off = ~0 V (the 1M/1M divider pulls it down; may take a second to settle). A0 hole: ~half the pack when on, ~0 V off. Never cells and a supply on J3 at the same time.
3. **MiniBoost** onto J6 (components up; the carrier's silk names match the module's). Then power it alone from J3:
   - **Setup:** cells out (J3 would back-feed them), QT Py out of its sockets (VSYS feeds its 5V pin), SW1 off. Bench supply 3.6 V, limit ~1 A, + to J3 pin 1, − to J3 pin 2. Optional: jumper the QT Py TX socket to GND so U1's input doesn't float.
   - **SW1 on:** supply current settles to a few mA or less (more than ~10 mA with nothing on 5V: switch off and look for a fault). TP_5V 5.0–5.2 V. TP_VSYS ~4.8–5.1 V (D1 drops little at this current). The LED's +5V pad = TP_5V. J4 VIN pin and the QT Py 5V socket = TP_VSYS; QT Py GND socket = 0 Ω to GND. Nothing warm.
   - **Input range:** step the supply 4.8 → 3.6 → 3.0 → 2.7 V (fresh alkaline down to the cutoff). TP_5V stays 5.0–5.2 V throughout. Never above 5.5 V.
   - **Load (optional):** 47 Ω, ≥ 1 W from TP_5V to GND (~105 mA, 0.55 W). TP_5V stays ≥ 4.9 V; note supply current at 3.6 V (~0.17–0.2 A at 80–90% efficiency).
   - **SW1 off:** TP_5V falls, but slowly: with no load C1 can hold charge for seconds. Don't treat 5V_LED as dead until it reads ~0.
   - **If it fails:** current at the limit and TP_5V ~0 = short on 5V_LED or the module fitted wrongly: off at once. TP_5V ≈ supply − ~0.3 V = not boosting: check En (pin 4) = Vin and the module's joints. Sits near 3 V and never comes up = the known boost stall (supply sagging under C1's inrush): raise the limit. TP_5V fine but VSYS 0 = D1 reversed or open.
4. **QT Py** onto the headers. Flash over USB: `ZONE_SW=1 BATT=1 RGB=1 BUDGET=32 tools/flash.sh carrier1 firmware/tests/zone_puck` (`CUTOFF=` only acts with an INA260) (SHIM stays 0: U1 replaces the NeoRGB). The firmware's QT Py pins already match the carrier (zone bits A1/RX/SDA/SCL, LED data on TX, battery on A0). Each carrier's QT Py gets its own role in `tools/flash.sh` (`carrier1` = board 1, added 2026-12-14); `qtpuck` is the breadboard QT Py.
   - **USB only first** (cells out, J3 unplugged, SW1 off): TP_VSYS ~4.7–5.0 V; TP_3V3 3.3 V; J4 VIN = TP_VSYS; TP_5V well below TP_VSYS (under ~1.5 V; ≥ 4.5 V = D1 shorted or reversed). TP_5V won't read 0: with the boost off, the 5V_LED rail's only load is the MiniBoost feedback divider (~830 kΩ), so C1 holds B3's charge for many minutes (τ ≈ 14 min) and ~1 µA of D1 reverse leakage holds it near 1 V (board 1: 1.08 V, 2026-12-14).
   - **Pass:** status light magenta (radio not found, expected); the log shows the right zone at all 16 SW2 positions (reset after each change); logged A0 battery voltage within ~30 mV of the meter at J3 pin 1.
5. **RFM69** onto J4 and J5, with the 78 mm antenna fitted before power-up. **Pass:** connects to the bridge; RSSI and packet loss like the breadboard puck at the same spot.
6. **3W LED last.** Wires down the strain-relief holes to their pads, thermal pad underneath, M3×4 screws into the standoffs. Start at `BUDGET=32` from J3, then on cells. **Pass:** correct colors from EMU, failsafe fade, nothing warm except the LED.

Then test 5 on the carrier: path resistance, sag limit, stepping up to the 450 cap, the A0-vs-INA260 check with JP1 cut (Results, 2026-12-08), and reversed cells.

## 6. Range and real-world RF
- Several pucks, bridge antenna mounted high. Walk the stage; sew one puck into a worn costume.
- Log RSSI and missed frames (OLED FeatherWing on one puck helps).
- Then repeat at a rehearsal with the SHoW Baby and all production wireless active.

## 7. Heat (costume pucks)
- Full-length run of the brightest cues, puck sewn into a costume.
- **Pass:** skin-side surface stays below ~40–43 °C.

## 8. Firmware update over the air (planned feature)
- Bridge broadcasts a signed puck image in maintenance mode (`protocol.md`).
- **Pass:** two or more pucks update together and report the new firmware version; a puck that misses chunks catches up on a later pass; an unsigned or corrupt image is rejected; pulling power mid-update doesn't brick the puck (it boots and finishes, or keeps the old firmware); show-mode pucks ignore update packets.

## Results

Bench tests use the on-board NeoPixel; the 3W LED and battery path aren't wired yet. Sketches are in `firmware/tests/`; flash with `tools/flash.sh <bridge|puck|qtpuck> <sketch>`.

Puck names (from 2026-12-12; `hardware.md`, "Puck designs"): results before then say "breadboard puck", "3W puck", "3W LED puck" or "QT Py / Xiao puck" for the **NeoPuck Pro - breadboard (QT Py / Xiao)**, "carrier PCB" for the **Pro - carrier**, "integrated puck" for the **Pro - integrated**, and "Feather puck" for the **Feather test puck** (on-board NeoPixel as the show light).

### 2026-12-02: bring-up and radio link (2× Feather RP2040 RFM69)

| Test | Sketch(es) | Result |
| --- | --- | --- |
| Toolchain + upload | `blink` | Pass |
| RFM69 responds over SPI (board's `PIN_RFM_*`) | `radio_version` | Pass: RegVersion 0x24, write/readback OK |
| Link, bench, 13 dBm | `radio_tx_bridge` / `radio_rx_puck` | Pass: 0 lost of 999 (both banks, 20 Hz each), RSSI ~−30 dBm, ~5.1 ms per `transmit()` |
| Solid colors | `color_bridge` / (old) `color_puck` | Pass after fix: ~1.5% silent loss on frames full of 0x00/0xFF until **data whitening** was enabled; then 0 lost |
| Console-style sequence (fades on dimmer, puck-timed strobe) | `fx_bridge` / `zone_puck` | Pass: 0 lost over a full cycle; dimmer curve 42→4, 127→54, 212→167, 255→255 |
| Failsafe recovery after 28 s outage | `zone_puck` (bridge reflashed) | Pass after fix: resumes immediately. Before the fix, outages over ~6.4 s made the puck ignore valid packets for up to another 6.4 s |

### 2026-12-02: range walks (preliminary, not test 6)

Setup: bridge on the workbench indoors, 13 dBm, 100 kbps. Both boards with Adafruit #1858 quad-band GSM uFL antennas; the puck's antenna rattles and may be faulty (not yet checked against a known-good antenna). Puck on LiPo, on-board NeoPixel.

| Walk | Firmware | Duration | Lost | Notes |
| --- | --- | --- | --- | --- |
| 1 | `color_bridge` / `color_puck` (55-byte frame) | ~8 min | 7 (0.07%), 0 CRC | Range "seemed excellent"; colors always changing |
| 2 | `fx_bridge` / `zone_puck` (2 banks) | ~7.5 min | 218 (2.4%), 0 CRC | Longer time at the sidewalk across the street. Totals only; the resync bug may have undercounted |
| 3 | same, with session stats | 2.3 min | 17 (0.6%), 0 CRC | Weakest RSSI **−102 dBm**, longest gap **200 ms**, no dropouts > 500 ms, 4 s below 18 packets/s |

Observations:
- The link holds through the building and out past ~50 ft (across the street) before cues start to miss.
- Losses cluster at the farthest point, worst when the walker's **body blocked the antenna**. At the edge (~−102 dBm, about the RFM69's limit at 100 kbps), the body's few dB is enough to drop packets.
- Even at the edge, misses were short hitches (≤ 200 ms), well inside the 2 s failsafe hold; never a blackout.
- No CRC errors on any walk: losses are weak signal, not interference or corruption.

Implications for test 6: plan coverage assuming the wearer's body is in the path. Consider bridges on more than one side of the stage (needs identical frames + sequence numbers from each bridge), puck antenna on the outer side of the costume, and margin from a high-mounted bridge antenna, a lower bitrate (~+3 dB at 50 kbps), or more TX power after checking FCC limits. Check the rattling puck antenna before test 6.

### 2026-12-02: QT Py M0 breadboard puck + two zones

Setup: QT Py M0 + RFM69HCW breakout (#3070) + one small NeoPixel on a breadboard, wired per `hardware.md`. Same `zone_puck` firmware as the Feather; zone set per board by `tools/flash.sh` (Feather `puck` = zone 1, QT Py M0 = zone 2; its flash role is now `qtpuckm0`, since `qtpuck` moved to the QT Py RP2040). Bridge running `fx_bridge` (46.5 s cycle including two 6 s slow fades): odd zones get color A, even zones color B, same timing.

| Test | Result |
| --- | --- |
| RFM69 responds over SPI (`radio_version`) | Pass: RegVersion 0x24, write/readback OK, same register values as the Feathers |
| `zone_puck` on the SAMD21, zone 1 | Pass: 20 packets/s, 0 lost over a full cycle; dimmer curve output matches the Feather (e.g. 214 → 94,0,170 on purple) |
| Two zones: QT Py on zone 2 | Pass: receives zone 2's palette (cyan, magenta, yellow, cool white, lime, red strobe, deep blue) with zone 1's timing; 20 packets/s, 0 lost in steady state |
| Strobe sync, both pucks powered (Feather on LiPo) | Pass: zones 1 and 2 strobe in sync visually (same bank; strobe phase resets on the same packet) |
| Different banks: QT Py on zone 10 (bank 1), Feather on zone 1 (bank 0) | Pass: QT Py decodes bank 1 (first puck to display it), 20 packets/s, 0 lost, even-zone palette |
| Strobe sync across banks, before fix | **Fail**: visibly out of sync. Each puck started its strobe on its own bank's packet, and banks go out 25 ms apart |
| Strobe sync across banks, with shared strobe clock (frame v3) | Pass: in sync visually. Bridge keeps one strobe phase per zone and stamps it in every packet; pucks follow it |
| Range walk, QT Py on USB power | Works, but **shorter range than the Feather**. Not logged (no battery to keep it powered while plugging back in). Repeat with logging; compare antenna (78 mm wire on the breakout?) and breadboard wiring |

Issues found:
- **SAMD `Serial.printf` truncates at ~80 characters** and drops the newline. `zone_puck` now logs through `logf()` with a 256-byte buffer on both boards.
- **Uploads leaving boards stuck in the bootloader** (QT Py twice, bridge twice). Cause: macOS's disk service (`diskarbitrationd`) wedged; `diskutil` hung, so bootloader drives (`QTPY_BOOT`, `RPI-RP2`) never mounted properly. Workaround: `tools/flash.sh` loads RP2040 boards with a 1200-baud touch + `picotool` (no drive mount); verified twice on the bridge. Restarting the disk service (`sudo killall diskarbitrationd`) fixed `diskutil`. If uploads start failing again, check `diskutil list` first: if it hangs, restart the service.


### 2026-12-03: QT Py RP2040 breadboard puck

Setup: QT Py RP2040 swapped into the QT Py M0's breadboard (same wiring, same RFM69HCW breakout #3070 and antenna), `zone_puck` on zone 2 (flash role `qtpuck`). Bridge running `fx_bridge` at 13 dBm.

| Test | Result |
| --- | --- |
| `zone_puck` on the RP2040 QT Py, zone 2 | Pass: 20 packets/s, 0 lost, RSSI ~−31 dBm on the bench; zone 2 colors on the shared timing |
| Range walk, large open area, line of sight | Pass: **~120 ft with no dropped messages** (by eye, not logged). Not directly comparable with the earlier walks (different place; those started indoors), but it shows the breakout + wire antenna can reach well past the M0's "shorter range" |
| Seeed Xiao RP2040 swapped into the same breadboard (role `xiaopuck`, zone 2, RST still tied to GND) | Pass on first flash: 20 packets/s, 0 lost of 240, RSSI ~−31 dBm; zone 2 colors and dimmer curve match the QT Py |
| Radio RST removed (pin budget) | Pass after fix: with RST **floating**, radio init failed every boot (RadioLib −16, SPI write failed: chip found but register writes didn't stick; status fast magenta). With RST **tied to GND** on the breadboard, init OK |

### 2026-12-04: real DMX into the bridge (tests 1 and 3)

Setup: ENTTEC EMU → ENTTEC DMX USB Pro → XLR5M/XLR3M → M5Stack Unit DMX (termination on) → Grove Shield for Particle Mesh (3V3 Grove power) → Feather RP2040 RFM69 running `dmx_bridge` (UART0 RX on GPIO1, own IRQ, break from the UART's BE flag). Pucks: Feather puck (zone 1) and Xiao puck (zone 2) on `zone_puck`.

| Test | Result |
| --- | --- |
| Test 1: DMX into the bridge | Pass: **40 frames/s, 512 slots**, one break per frame, 0 overruns, 0 alternate start codes; framing errors only from re-wiring (stayed at 260 afterwards). Zone 1 and zone 16 values track EMU |
| Test 3: bridge → pucks from real DMX | Pass: both pucks follow EMU. EMU fixtures were still 3-channel at the time, so zones didn't line up with the fixtures yet; re-patch as 8-channel fixtures (Dimmer, R, G, B, Strobe, 3 reserved) at 1, 9, 17, … 121 |

Issues found:
- **Grove Shield for Wio Lite doesn't power the Feather** (made for Wio Lite boards). Not used.
- **First Particle-shield cable put DMX on the Feather's TX pin**, despite the silkscreen and a continuity check. Found with a pin-level diagnostic now built into the `dmx_bridge` log (`lows rx=… tx=…`); moving the wire fixed it.
- Unit DMX runs fine on the shield's 3.3 V Grove power, at least on the bench.
- **Strobe wouldn't stop from ENTTEC EMU.** Logged channel 5 across several fixture-file versions: EMU's Strobe Mode button didn't change the channel (it locks the speed slider and blinks the preview); only the slider did. Once (cause unknown) the channel did return to 0 with the final file. Fixes: protocol strobe map changed to 0–9 open / 10–255 = 1–20 Hz (an open range, like manufacturer GDTFs), and the GDTF strobe channel rewritten in the industry pattern seen in ACME's LED-PAR100/200 GDTFs: Shutter1 logical channel, "Open" function 0–9 with an "Open" ChannelSet, "Strobe" function 10–255 = 1–20 Hz with slow/fast ChannelSets. EMU's own behavior is still unclear; not chased further. Real consoles (QLC+, grandMA, Eos) use the Open preset/function.

### 2026-12-04: tests 1 and 3 long run and failsafe

Same setup, EMU fixtures re-patched as 8-channel RGB NeoPuck fixtures (`fixtures/`), including zone 16 at address 121. Pucks: Xiao zone 1, Feather zone 2.

| Test | Result |
| --- | --- |
| Test 1: 10-minute run | **Pass.** ~24,000 DMX frames at ~40/s, 512 slots each, 0 framing errors, 0 overruns, 0 alternate start codes, 0 radio send errors. Zone 16 (ch 121–125) tracked EMU's dimmer, color and strobe |
| Test 3: 10-minute run | **Pass.** Each puck 11,980 packets, **0 lost**, 0 CRC errors, RSSI −29 to −33 dBm (bench distance) while faders, colors and strobe were moved |
| DMX unplugged (XLR out) | **Pass.** Bridge held the last look 3 s after the last frame (status yellow, then red), then stopped sending; pucks held ~2 s and faded to dark over ~1 s. Re-plugged: back at 40 fps within 0.5 s, pucks followed immediately. 386 framing errors, all in the instant the XLR went back in (contact bounce); those frames are dropped, 0 after |
| Bridge unplugged (USB) | **Pass.** Pucks held, then faded to dark; bridge rebooted and picked up DMX with 0 errors; pucks resumed |

Notes:
- The puck's `lost` counter counts an outage (bridge silent) as hundreds of lost packets (e.g. 328 after a ~16 s DMX pull), so the cumulative loss % includes deliberate outages. Cosmetic; real loss in the 10-minute run was 0. **Fixed** in `1889bdf` (2026-12-05): after a gap over 1 s the puck compares the sequence jump with the packets the bridge would have sent; if they don't match, the bridge was silent and the gap is logged as "bridge silent" instead of lost or a dropout. Checked with a 10 s DMX pull: 0 lost, 1 silence of ~8 s.
- The Xiao rebooted once mid-test: USB cable pulled by accident, not a fault.

### 2026-12-05: 3W NeoPixel on USB power (test 2, partial)

Setup: QT Py RP2040 + RFM69HCW breakout + NeoRGB #5888 (level shifter) + 3W NeoPixel #4544, INA260 high-side on the LED's 5 V feed (STEMMA QT, `Wire1`). **USB power only**: the LED runs from the QT Py's 5V pad (no bench supply). Wiring: `hardware.md`, "3W LED test puck". Firmware: `ZONE=2 SHIM=1 RGB=1 BUDGET=<cap> INA=<trip mA> tools/flash.sh qtpuck firmware/tests/zone_puck`, driven from EMU through the real DMX bridge.

- **Color order: the 3W LED is RGB** (`NEO_RGB`), not GRB like the small NeoPixels; found with `firmware/tests/color_order` (lights one data byte at a time). `zone_puck` builds with `RGB=1`.
- **Safety added to `zone_puck` (INA builds):** INA260 read every 10 ms; current above the trip (either polarity) latches the show LED off until reset; LED stays dark if the INA260 isn't found or stops answering. The power cap also applies to the boot blink code. INA260 set to average 64 × 588 µs (~75 ms): single samples jump with the WS2811's PWM (read 2–8 mA with the LED dark; 0 mA averaged).
- Cap stepped up on USB: red at cap 32 = 10 mA, cap 128 = 62 mA, cap 255 = 135 mA.

LED current at `BUDGET=255` (the ~1 W cap), dimmer 255:

| Color | Output after cap | LED current | Rail | Power |
| --- | --- | --- | --- | --- |
| Off | 0,0,0 | 0 mA | 4.58 V | 0 |
| Red | 255,0,0 | 135 mA | 4.28 V | 0.58 W |
| Green | 0,255,0 | 126 mA | 4.32 V | 0.55 W |
| Blue | 0,0,255 | 124 mA | 4.32 V | 0.54 W |
| White | 85,85,85 | 95 mA | 4.39 V | 0.42 W |
| Magenta | 128,0,128 | 110 mA | 4.36 V | 0.48 W |

- The cap works as designed: one channel gets full drive, mixes scale down with hue kept; white is lowest.
- On USB the LED tops out at ~0.55 W, not 1 W: the rail sags to ~4.3 V and the "255 ≈ 1 W" figure was an estimate. Re-measure on the 5 V bench supply / MiniBoost, where per-channel current should be higher.
- Current isn't linear in the drive value (red 32 → 10 mA, 128 → 62 mA, 255 → 135 mA); channels add (white 85×3 = 95 mA ≈ 3 × green 82 = 30 mA).
- Total USB draw at worst ~175 mA (LED + QT Py + radio): fine for a Mac port.
- Remaining for test 2: 10-minute heat run at full red, re-measure on a real 5 V supply. Both done on battery power, next section.

**Slow dimmer fade (no dithering).** EMU program: red, white, warm white (255,180,100), each fading 255 → 0 → 255 over ~6 s, `BUDGET=255`. Firmware logged every output change at level ≤ 16 (`LOWLOG=16`).

- **Seen:** all three visibly steppy at the bottom of the fade down and the start of the fade up. Hue held for red and white; **warm white turned pinkish** near black.
- **Logged:** the bottom 16 levels pass in ~1.4 s, one step every 50–200 ms; the last steps are the longest and the biggest relative jumps (2 → 1 halves the light, 1 → 0 is black; output 1 starts at dimmer ~25, off below ~15).
- **Pink warm white** = per-channel rounding. Output went 16,12,6 (R:G 1.3, as intended 1.4) → 4,2,1 (2.0) → 2,1,1 (2.0, red and blue heavy) → 1,1,0 → 1,0,0 → off.
- **Decision: add temporal dithering.** `zone_puck` `DITHER=1`: render at 1 kHz (was 200 Hz) and alternate each channel between neighbouring levels (first-order error feedback) so the average is the exact fractional value, including below level 1. Watch for camera shimmer at the very bottom (0 ↔ 1 switching), and compare with/without on the same program.
- **Dithered fade, same program:** smooth at the bottom of the fade down and the start of the fade up; **warm white no longer turns pink**; no visible shimmer, by eye or through a phone camera. Radio unaffected by the 1 kHz render: 4,660 packets, 0 lost.

### 2026-12-05: 3W LED puck on 3×AA + MiniBoost; power cap refit (test 2 passed, test 5 started)

Setup: the same QT Py RP2040 3W LED puck, now on its real power path: 3×AA (resting 4.12 V at the start) → INA260 on the **battery side** → MiniBoost #4654 → LED side (NeoRGB + 3W LED + 1000 µF); QT Py 5V pad fed from the boost through a Schottky diode; USB plugged in for the log. Wiring: `hardware.md`, "Battery version". MiniBoost EN left open: OUT = **5.03 V** (not the 5.2 V in the listing; fine for the LED and NeoRGB).

- **Bring-up:** `BUDGET=32 INA=600` first, then 128, then 255, with the console on full red. Battery-side draw at full red: cap 32 = 16 mA, 128 = 100 mA, 255 = 245 mA (3.55 V, 0.87 W). No trips, radio clean (RSSI −33 to −38 dBm, ~0 lost).
- **Pack sag:** ~4.0 V resting → 3.55 V at 245 mA, ~1.8 Ω in the path: mostly holder, switch and breadboard jumpers, not the cells. Use short, heavy wires from the pack to the boost on the real puck.
- **The old cap (R+G+B ≤ 255) let white draw less than a full color:** red/green/blue alone at 255 = 245/241/235 mA, white 85,85,85 = 188 mA.
- **First fix, a current curve fitted to single channels, overshot:** white went to 108 each = 291 mA (1.01 W). Mixed colors cost more pack current than the sum of their channels, because the current climbs as the pack sags under the total load.
- **Sweep** (`firmware/tests/cap_sweep`: 44 colors, held 1.5 s each, pack current and voltage from the INA260, logged as CSV; no radio, no faders). **Pack power adds across channels** (pack current doesn't), and each channel is close to linear above a small threshold: power ≈ k·(v − 17.7), with green and blue costing 0.934 and 0.917 of red. Fits every color with a channel ≥ 64 to within 4% (white, two-channel mixes, uneven mixes like 60,120,180). The bottom of the range (v ≈ 32) reads 15–20% above the model; the cap never acts there.
- **New cap in `zone_puck`:** the channel cost above, normalized so red at 255 = 255 (~925 mW from the pack). At `BUDGET=255` every color at full draws about the same: **white 101,101,101 = 261 mA / 919 mW vs. red 255 = 266 mA / 928 mW** (same pack, same minute). Yellow/magenta/cyan come out ~140–146 per channel (was 128), orange 255,128 → 185,93 (was 170,85). The cap now holds pack *power*, so pack current at the cap rises as the cells drain (~230 mA fresh, more near empty).
- **Heat run: passed.** ~14 min at full red (255,0,0): pack power steady at 908–920 mW, pack voltage 3.49 → 3.41 V as it drained (current 262 → 268 mA). LED (on its own aluminum board, as sold) only mildly warm; MiniBoost barely warm; NeoRGB cool. 19,139 packets, 1 lost, no dropouts. (One low reading at the end was from touching wiring to check heat.)
- **Runtime estimate (not measured):** ~2000 mAh NiMH ÷ ~250 mA ≈ 8 h at full brightness nonstop, well past test 5's 3 h. Measure it as part of test 5.
- Remaining for test 5: a full rundown at the cap on NiMH and on alkaline (brownouts as the cells drain, low-voltage behavior), with USB unplugged so the INA260 sees the QT Py and radio too.

### 2026-12-05: alkaline, 10 minutes at the cap (test 5, first look)

Same puck and wiring. New `zone_puck` options for battery tests (INA builds): the log counts **mAh / mWh drawn** since boot; `HOLD=255,0,0` holds a color at full dimmer and ignores DMX (radio still runs and logs), so long runs don't depend on the console; `CUTOFF=2700` turns the LED off (latched) once the pack stays below 2.7 V (0.9 V/cell) for 5 s. Build: `HOLD=255,0,0 CUTOFF=2700 ZONE=2 SHIM=1 RGB=1 BUDGET=255 INA=600 tools/flash.sh qtpuck firmware/tests/zone_puck`. USB stays plugged in for the log, so the QT Py and radio run from USB (pack reads ~1 mA with the LED dark): pack figures are the LED side only.

- **Old set, one cell dead (~1.0 V):** 3.50 → 2.70 V in 10 min (80 mV/min and speeding up), current 265 → 378 mA as the cap held ~0.93–1.02 W; only 56 mAh before the cutoff, which then turned the LED off as designed.
- **Fresh Energizer MAX (1.5, 1.5, 1.6 V open circuit), full red for 10.5 min:**

| Time | Pack | Current | Power | Drawn |
| --- | --- | --- | --- | --- |
| 0 | 4.12 V | 219 mA | 900 mW | 0 |
| 3 min | 4.04 V | 224 mA | 904 mW | 11 mAh |
| 6 min | 3.99 V | 228 mA | 907 mW | 22 mAh |
| 10.5 min | 3.92 V | 232 mA | 912 mW | 40 mAh, 159 mWh |

- Sag slowing (~30 mV in the first minute, ~14 mV/min by the end); power steady ~0.91 W; 0 packets lost.
- **Runtime estimate (from Energizer's typical capacity at this load, ~1.5 Ah/cell to 0.9 V, not measured):** ~4–5 h of continuous full red with good wiring, ~10–15% less once the QT Py and radio also run from the pack. Shows with mixed cues will run longer. 10 minutes uses < 5% of the pack, and the alkaline curve isn't linear, so this run can't be extrapolated.
- **Bench wiring costs runtime:** ~4.7 V open circuit vs. 4.11 V at 219 mA = ~2.7 Ω total, ~0.5 Ω of it the cells; the rest is holder, switch and jumpers. The 2.7 V cutoff (measured at the INA260) would trip with the cells still at ~1.05 V each. Shorten the pack wiring (and meter the drop across holder + switch under load) before a full rundown.
- **Bugs found and fixed in `zone_puck`:** (1) the cutoff fired while the battery switch was off (0 V read as empty): now ignores < 1 V. (2) The show LED wasn't resent while its color stayed the same, so an LED that powers up after the board (battery switched on with USB already powering the QT Py) kept its power-on state: dark, or lit after a cutoff. Colors are now resent every 100 ms. Likely also the unexplained 1 → 16 mA jump at the start of the battery bring-up above.

### 2026-12-05: higher cap for a 3-hour show (BUDGET 450, full white, alkaline)

Goal: **3 hours of a typical show**, not 3 hours of continuous full output. A show averages well under the cap (fades, blackouts, colors below full, strobes), so the cap can sit above the ~1 W used so far. Pure red, green or blue are already at 255 (the LED's max); a higher cap only brightens mixes. White per channel by budget (cost model, `protocol.md`): 255 → 101, 320 → 122, 383 → 143, 450 → 165, 510 → 184, 765 (no cap) → 255.

Run: `HOLD=255,255,255 CUTOFF=2700 ZONE=2 SHIM=1 RGB=1 BUDGET=450 INA=800 tools/flash.sh qtpuck firmware/tests/zone_puck`, on the same Energizer MAX cells after the 10-minute red run (~40 mAh used). Output 165,165,165 (~1.6× the light of white at cap 255). Trip raised to 800 mA for this test.

| Time | Pack | Current | Power | Drawn |
| --- | --- | --- | --- | --- |
| 0 | 3.69 V | 401 mA | 1.48 W | 0 |
| 2 min | 3.51 V | 444 mA | 1.56 W | 14 mAh |
| 5 min | 3.38 V | 475 mA | 1.61 W | 37 mAh |
| 8 min | 3.27 V | 505 mA | 1.65 W | 61 mAh |
| 10.7 min | 3.18 V | 528 mA | 1.67 W | 84 mAh, 285 mWh |

- No trip, no cutoff, 0 packets lost.
- Pack power rose ~13% at the same LED output as the pack voltage fell (higher current, lower boost efficiency).
- Sag ~110 mV in the first minute, ~35 mV/min by the end (vs. ~14 mV/min at 0.9 W). Much of it is the bench wiring: ~2 Ω drops ~1 V at 500 mA, so the cells sit near 4.2 V while the INA260 reads 3.2 V. On this rig, continuous full white would reach the 2.7 V cutoff within roughly another 15–20 min, with the cells far from empty.
- **Heat after 10.7 min:** LED (on its aluminum board) warm (was mildly warm at 0.9 W), MiniBoost barely warm, NeoRGB cool.
- **Proposed working cap: BUDGET 450 (~1.5–1.7 W peak from the pack) for typical shows**, on conditions: (1) short, heavy pack wiring on the real puck (essential at 400–550 mA); (2) the cap steps down as the pack nears empty, so a white-heavy show dims at the end instead of cutting out; (3) confirmed by a show-profile rundown (a looping cue mix averaging ~50% of the cap, unattended, cutoff as the stop) and by test 7 in a costume. Rough budget: a show averaging ~0.7–0.8 W + ~0.15 W board and radio on ~5 Wh of alkaline ≈ 5–6 h (estimate, not measured). Continuous full white at 450 is not a 3-hour load on alkaline.
- Not yet changed in `protocol.md`, which still describes the ~1 W cap; update it once the conditions above are met.

### 2026-12-06: MiniBoost En pull-up check (breadboard 3W puck)

The breadboard puck leaves the MiniBoost **En** pin open; the carrier PCB ties it to Vin. Measured En to GND with the pack switched on: **3.7 V**, the pack voltage. This confirms the breakout's on-board 100k pull-up to Vin: the boost is always on when powered, so the breadboard needs no change. The PCB's En–Vin tie is just insurance against a floating pin.

### 2026-12-06: cold boots on battery, USB unplugged (radio RST tied to GND)

The breadboard 3W puck (radio RST tied to GND, as on the carrier PCB) had only ever booted with USB attached. Switched on from the 3×AA pack with USB unplugged, many times: **it connected to the bridge every time** (no radio init failures). This confirms the RST-to-GND design for a cold start from the pack.

- Caveat: `zone_puck` waited up to 3 s for USB serial before starting the radio, which gave the radio plenty of time after power-up. Re-checked below with firmware that drops that wait.

### 2026-12-06: hardened radio start and recovery (breadboard 3W puck)

Because the radio has no reset line, `zone_puck` now:

- waits for the radio's power-on reset (about 15 ms);
- retries init with backoff (`puck::startRadio`), then every 0.5 s rather than hanging;
- skips the 3 s USB-serial wait when no computer is attached;
- re-initialises the radio once a second if it stops answering over SPI (`puck::radioAlive`), or after 10 s without packets.

Run: `ZONE_SW=1 CUTOFF=2700 SHIM=1 RGB=1 BUDGET=450 INA=800 tools/flash.sh qtpuck firmware/tests/zone_puck`.

- **Battery cold boots, USB unplugged** (no serial wait now): pass, every time.
- **Fast off-on flicks of the power switch:** pass, connects every time.
- **Recovery:** with the bridge unplugged for more than 10 s, then plugged back in, the puck re-initialised the radio and picked the bridge back up. **Pass.**
- Not yet tried: a nearly drained pack.

### 2026-12-06: freeze at full dimmer on battery = boost stall (breadboard 3W puck)

On battery only (USB unplugged), the 3W puck froze when the dimmer went to full: the LED stayed lit and the puck stopped responding until power-cycled. Cells: Energizer MAX alkaline, part-used (1.27 V each, pack 3.80 V at rest). Build: BUDGET 450, `zone_puck` with the INA260 on the battery side.

Re-run on USB (USB keeps the QT Py powered, so it can't freeze), zone at full white, dimmer stepped up. The log now records the lowest pack voltage each second. 5 V rail measured with a multimeter at the MiniBoost output:

| Dimmer | LED out (per channel) | Pack current | Pack voltage | 5 V rail |
| --- | --- | --- | --- | --- |
| 0 | 0 | 2 mA | 3.80 V | 5.0 V |
| 25% | 12 | 10 mA | 3.78 V | 5.0 V |
| 50% | 56 | 120 mA | 3.45 V | 4.9 V |
| 75% | 135 | 214 mA | 3.17 V | **3.0 V** |
| 100% | 165 | 225 mA | 3.10 V | **2.9 V** |

- **The pack wasn't empty** (3.80 V at rest, never near the 2.7 V cutoff). The path from the cells is weak: ~3 Ω (part-used cells + holder, switch and breadboard jumpers), so a 3.8 V pack can deliver at most ~1.2 W, less than full brightness at BUDGET 450 needs (~1.5 W+).
- **The boost stalls:** at 75% its output fell to about the pack voltage (3.0 V) and it stopped boosting. The pack current passes straight through to the LED: only ~0.7 W at full, where fresher cells gave ~1.6 W for the same white on 2026-12-05. It stays stalled while the LED keeps drawing, and only recovered when the dimmer went to 0.
- **On battery alone that is the freeze:** the QT Py runs from that rail through the Schottky (~2.6 V) and browns out; the 3W LED holds its last color, so the load never goes away until a power cycle.
- **Fixes:**
  1. Carrier PCB: short copper from the cells to the boost instead of jumpers (expected well under 1 Ω). Re-test this on the first board.
  2. Firmware **sag limit** (added to `zone_puck`): the LED is scaled down when the pack sags more than 15% below its resting voltage or below 3.0 V, so the boost never gets to the stall. It needs only the pack voltage: INA260 builds use it automatically; on the carrier, build with `BATT=1` (A0 divider). Logged once a second (`sag limit: ...`). 15% is set from these two runs on the breadboard; retune on the carrier.
  3. Firmware **watchdog** (RP2040): a hung loop resets the board after 4 s; boot blanks the LED first, which unloads the boost so it can restart. Logs `RESET BY WATCHDOG` at boot.
- **Carrier note:** the A0 divider is 1M/1M with 100 nF, a ~50 ms time constant. That may be too slow for the sag limit to catch a fast step; 10 nF (~5 ms) would be better. Check when tuning.
- **Re-test with the sag limit, fresh Eneloop NiMH** (1.4 V each, 4.28 V at rest), same dimmer steps on USB, zone color deep blue (0,81,255):

| Dimmer | Pack | Sag limit | 5 V rail |
| --- | --- | --- | --- |
| 0 | 4.28 V | 100% | 5.0 V |
| 25% | | | 4.9 V |
| 75% | 115 mA at 3.97 V | 100% (above the 3.64 V floor) | 4.8 V |
| 100% | 160–245 mA at 3.63–3.85 V | engaged: 66–93% | **4.6 V** |

  **Pass: no stall** (was 2.9 V at full on the part-used alkalines with no limit). At full the pack gave 0.6–0.9 W and the limit held it at the floor. Open: the limit's scale swung between ~66% and ~93% at full, which may be hunting (visible pulsing) or the fader moving; and the battery-only repeat at full (freeze or not).
- **Follow-ups the same evening:**
  - Jumps to full flashed bright, then dropped, as the limit cut in: the limit was a percentage that went back to 100% whenever the LED went dim. It's now a learned power ceiling, remembered between cues, cut once per 100 ms on shallow dips (a 1 mV dip had cut it 35%) and every 10 ms on deep ones. At full it then held steady (ceiling ~161–169, ~4% nudges every few seconds).
  - Battery only (USB unplugged) at full: **no freeze.**
  - On fresh NiMH the pack reached the floor at only ~130 mA (3.60 V). The resting reading (4.22 V) is the cells' fresh-charge voltage, which drops to ~1.2 V/cell under any load, so the 15% floor was too strict for NiMH. Decide on the carrier (test 5).
  - 100% looked only ~10% brighter than 75%: the cap and sag limit clipped **after** the dimmer curve, so a color over the limit hit it partway up the fader. Now the color at full dimmer is scaled to the limit **before** the curve: 100% = the brightest allowed, and the curve keeps its shape (`docs/protocol.md` updated). Not yet checked by eye.

### 2026-12-08: A0 battery reading vs INA260 (breadboard 3W puck)

Setup: QT Py 3W puck on fresh Eneloops, `BATT=1` plus the usual flags (`ZONE_SW=1 CUTOFF=2700 SHIM=1 RGB=1 BUDGET=450 INA=800`). Divider 1.2M/1.2M with 100 nF on A0, top at the INA260's VIN− (the node it measures). With both built in, the INA260 drives the sag limit and A0 is only logged beside it (`A0 battery: … | A0 - INA … mV`, once a second; A0 = 4 ADC reads averaged every 10 ms).

| Condition | Pack current | INA260 | A0 − INA (now) | A0 − INA (1 s min) |
| --- | --- | --- | --- | --- |
| Rest (two periods, ~60 s) | 1 mA | 4.16 V | +13 to +27 mV (typ +20) | −25 to +13 mV |
| Dimmer 25% (blue) | 4 mA | 4.156 V | +20 mV | −60 mV |
| 50% | 34 mA | 4.089 V | +35 mV | −175 mV |
| 75% | 98 mA | 3.948 V | flips between +70 and −155 mV | −175 mV |
| 100% (blue 255, PWM fully on) | 205 mA | 3.717 V | −140 mV, steady | −155 mV |
| Pack switched off, QT Py on USB | 0 | 0.34 → 0.28 V (input caps bleeding down) | +50 mV | |

- **At rest A0 is accurate:** ~0.5% high (+20 mV at 4.16 V), stable. Near 0 V it reads +50 mV high (ADC offset). ADC noise is about ±1 count (per-second minimum ~40 mV below the reading).
- **Under load A0 reads low, by an amount that doesn't scale with current:** −175 mV at 34 mA, the same as at 205 mA, and flipping between two values at 75%. Likely cause: a breadboard ground offset. The LED's PWM pulses its full channel current at any dimmer level, and the return current shifts the QT Py's GND relative to the divider's ground point. The ADC reads A0 against the QT Py's GND, and C3 can't filter that out. Not confirmed: moving R2/C3's ground to the QT Py's GND pad wasn't practical on the crowded breadboard.
- **For the carrier:** R1/R2/C3 sit ~7 mm left of the module (x −15.5, y −24 to −28), and both layers are solid GND pour. Half an amp across a few mΩ of pour is a few mV, so the offset should be small there. Repeat this comparison on the first carrier with an INA260 fitted (cut JP1); pass = A0 within ±30 mV of the INA260 at every dimmer level. Until then, A0 alone shouldn't drive the sag limit on the breadboard: it would see false sag up to ~170 mV.

### 2026-12-08: bridge with a 3.5" TFT FeatherWing (display sharing SPI with the radio)

Bridge Feather plugged into the TFT FeatherWing V2 (HX8357D), Unit DMX on jumper wires straight to the Feather/TFT headers (no Grove adapter; red wire on **3V3**, not USB 5 V), ENTTEC EMU sending at 40 fps. Firmware `firmware/tests/tft_bridge` (= `dmx_bridge` + screen): a status line, 16 zone tiles (color and dimmer), two buttons. Drawing is done in steps of ≤ 10 ms, only when the next radio send is more than 10 ms away. Pass: no late sends while the screen updates; DMX input error-free.

| Case | Result |
|---|---|
| Tiles redrawing with DMX changes | 0 late sends (> 3 ms) in ~5,000 |
| Full redraw, sliced (20 bands + tiles), 4× | 0 late sends; longest draw step 6.3 ms |
| Full redraw, blocking, 4× | 229 ms each; sending stopped ~210 ms (~8 sends, ~4 per bank) |
| DMX input throughout | fe=0, oe=0 |
| Touch, resistive V2 (TSC2007) | 4 of 4 targets hit (corner tiles, a button), no phantom touches |

- **Passed with sliced drawing.** A blocking redraw would freeze the pucks' look for ~0.2 s (they hold the last frame; failsafe starts at 2 s), so the bridge firmware draws in slices.
- First draw-step timing showed text was the slow part: GFX text with a background color drawn straight to the TFT took 14 ms for one status line. Drawing it into an off-screen canvas and sending that in one transfer cut it to ~6 ms. Two buttons drawn together took 19.5 ms, so they're drawn as separate steps.
- The **capacitive** wing (#5872, FT5336) gave phantom touches: many reports along one edge, up to 5 "fingers", with nobody touching, with loose bench wires near the glass. It worked otherwise (one held press read steady and mapped correctly with the fm-1_flasher calibration). Switched to the resistive wing.
- The #5872 first showed a plain white screen: its TCS/DC jumpers had been cut and rewired for another project. Re-bridged, it worked.
- Not explained: during 2 of the 4 blocking redraws the logged DMX rate read 26–28 fps for one 0.5 s interval, with no framing or overrun errors. Not seen with sliced drawing.
- **Touch calibration** (`firmware/tests/tft_touch_cal`): 9 crosshairs held ~0.7 s each, middle half of the samples averaged, affine least-squares fit. Result: x = 0.1296·ry − 31.4, y = 337.1 − 0.0899·rx (cross terms ~0, so no skew), **mean error 3.2 px, worst 5.0 px**. Adafruit's example numbers were up to ~30 px off at the right edge. The constants are in `tft_bridge` (`TSC_CAL`); rerun the sketch for another panel.
- Not done yet: the backlight on a pin, a real menu.


### 2026-12-09: 7-pixel RGBW Jewel in place of the 3W LED (is a 5050 cluster an option?)

Question: could a cluster of ordinary 5050 NeoPixels on the integrated puck PCB replace the 3W NeoPixel module? Setup: the breadboard 3W puck with the 3W LED swapped for a 7-pixel RGBW NeoPixel Jewel (SK6812 RGBW, after the NeoRGB shim, on the boosted 5 V), W channel always 0. New `zone_puck` options: `PIXELS=7` (identical pixels) and `ORDER=GRBW` (any Adafruit order; the strip is written as raw bytes so the 3-byte shim and 4-byte pixels mix). Build: `ZONE_SW=1 BATT=1 CUTOFF=2700 SHIM=1 ORDER=GRBW PIXELS=7 BUDGET=450 INA=800 tools/flash.sh qtpuck firmware/tests/zone_puck`. GRBW confirmed by eye. Pack figures are the LED side (USB powers the QT Py).

| Output | Pack | Current | Power | 3W LED, same output (2026-12-05) |
| --- | --- | --- | --- | --- |
| dark | 4.01 V | 9 mA | 35 mW | 1 mA, 5 mW (measured right after, same rig) |
| red 255 | 3.71 V | 90 mA | 335 mW | ~920 mW |
| white 165,165,165 (the cap at BUDGET 450) | 3.41 V | 164–168 mA | 560–580 mW | 1.48 W |

- **By eye, nowhere near as bright as the 3W LED** (user; no light meter reading).
- **The Jewel draws about a third of the 3W LED's power** for the same values (~300 mW above idle at full red vs. ~920 mW), so the brightness gap is mostly power: the 5050s simply can't take more. Matching would take roughly 3× the pixels (~20) at the same light per watt, and that efficiency wasn't measured.
- `BUDGET` is in 3W LED units, so it means nothing physical here: white stopped at 165 per channel (~0.57 W); the sag limit then trimmed it to ~151 (pack path ~3.5 Ω on today's wiring, higher than the ~1.8 Ω of 2026-12-05).
- **Idle cost:** 9 mA from the pack with all 7 pixels dark (boost quiescent + pixel standby).
- **Conclusion:** a 5050 cluster isn't a drop-in replacement. The integrated design keeps the 3W NeoPixel module; a bare high-power RGB LED with RP2040-driven current regulators (hardware.md, integrated puck) is the only component route to the same brightness, and needs its own heat test first.

### 2026-12-14: Pro - carrier v0.1, board 1 bring-up (steps A–B4)

- QT Py RP2040 (role `carrier1`) on short female socket headers, flashed `ZONE_SW=1 BATT=1 RGB=1 BUDGET=32`.
- **AA holders:** pack voltage at J3 pin 1; SW1 switches TP_VIN+ (on = pack, off = ~0 V). Pass.
- **MiniBoost (B3):** all checks passed (silk on the carrier matches the module's pin names).
- **QT Py on USB only (B4):** TP_VSYS and J4 VIN match; TP_5V 1.08 V (C1's charge left over from B3 and/or D1 leakage into the ~830 kΩ feedback divider; pass condition changed to "well below TP_VSYS"). Status light magenta, radio init FAIL (−2, chip not found) as expected without the RFM69.
- **SW2 sweep, all 16 positions:** codes 0–F → zones 1–16, bits A1 = 1, RX = 2, SDA = 4, SCL = 8. Pass.
- **RFM69 + 78 mm wire (B5):** radio init OK; with the bridge (`tft_bridge`, 13 dBm) ~40 ft away indoors: 20 fps, 0 lost once the bridge was up, RSSI −71 to −72 dBm (weakest −88), consistent with the 2026-12-02 indoor walks (edge ~−102 dBm). Pass.
- **A0 vs. meter, on AA cells (SW1 on, USB for the log):** TP_VIN+ 3.99 V on the meter, A0 logged 4.005 V: +15 mV. Pass (±30 mV). Sag limit sees rest 4.013 V, floor 3.411 V.
- **3W LED (B6):** lit, colors follow EMU, cap applied (in 255,127,0 → out 41,25,0), pack 3.96 V with no visible sag. Pass.
- **Radio with the LED fitted:** first boot after fitting it, 40 ft away: RSSI −84 to −88 dBm, 42% lost, gaps up to 7.5 s, 0 CRC errors. Then, dimmer 0 vs. full (LED at the 32 cap): next to the bridge, RSSI −30 dBm, 0 lost either way; back at 40 ft with the antenna straight, RSSI −67 to −77 dBm, dark 15 lost in 18 s (mostly one 9 fps second, RSSI dips to −82: likely movement nearby), lit 1 lost in 27 s. **The lit LED doesn't hurt reception** at this cap; the 42% was the antenna or the puck's position after fitting the LED. Repeat dark vs. lit at 40 ft at higher caps (test 5), where the boost and LED currents are larger.
- **Sag limit boot bug found and fixed (8e07be3):** on the carrier, A0 starts low after reset (RP2040 pull-down, then C3 recharging through the 1M/1M divider; first reading ~1.38 V), which the sag limit read as a deep sag, cutting the ceiling to 20 at every power-on. Fix: 300 ms settle after the pack reading comes up (`SAG_SETTLE_MS`), and no cuts while the LED is near dark (cost < 20). Tested on carrier1 at `BUDGET=128`: reset and SW1 off → on (USB attached) both keep the ceiling at 128; with `SAGFRAC=0.005` (floor ~20 mV below rest) the boot blink and a held full red cut it to ~45–55, holding the pack at the floor (3.903–3.910 V vs. 3.902 V), and 45 s dark made no cuts. Normal build at full red: pack 3.929 → 3.877 V, ceiling stays 128.
- Board 1 bring-up complete. Next: test 5 on the carrier (path resistance, sag limit, raise the cap toward 450; `SAGFRAC=` sets the allowed drop for tuning).

### 2026-12-14: Pro - carrier board 1, caps 255 and 450 at full white (test 5, first look)

Setup: carrier1 on AA NiMH (the bring-up cells, ~3.92 V resting), USB attached for the log, bridge next to the puck. `ZONE_SW=1 BATT=1 RGB=1 BUDGET=255`, then `450` (default sag limit: 15%, 3.0 V floor). Zone 1 full white, dimmer 255, held ~30 s each.

| Cap | Output | Pack at rest → under load | Drop | Sag limit | Boost | Radio |
| --- | --- | --- | --- | --- | --- | --- |
| 255 | 101,101,101 | ~3.92 → 3.805–3.812 V | ~115 mV (~3%) | no cuts (floor 3.324 V) | steady | 20 fps, 0 lost |
| 450 | 165,165,165 | 3.903 → 3.711–3.722 V | ~190 mV (~5%) | no cuts (floor 3.318 V) | steady, no stall | 20 fps, 0 lost |

- The drop scales with power: the whole battery path behaves like ~0.45 Ω, mostly the cells' internal resistance (vs. 1.8–3.5 Ω for the breadboard's wiring). On fresh NiMH this confirms the simulation: no stall at the show cap, with ~0.4 V to spare above the sag floor.
- `RESET BY WATCHDOG` printed at boot after every flash: picotool reboots the RP2040 through the watchdog, which the firmware's check can't tell from a hang. Not seen after a reset-button boot. Harmless; the check could use the SDK's `watchdog_enable_caused_reboot()` instead.
- Still to do on the carrier: 10+ min at 450 for heat; stall point as the pack drains and on alkaline; radio dark vs. lit at 40 ft at cap 450; dimmer evenness by eye in 10% steps.

### 2026-12-14/15: Pro - carrier board 1, left on overnight (unplanned runtime data point)

Setup: carrier1, `ZONE_SW=1 BATT=1 RGB=1 BUDGET=450`, on the same AA NiMH cells after the cap 255/450 tests (resting 3.903 V at the end of those). **USB unplugged**, so the pack ran everything: QT Py, RFM69 and LED, through the MiniBoost. Zone 1 left at dimmer 104, R 104, G 76, B 0: out **14,11,0**, under 5% brightness. Bridge (`tft_bridge`) up the whole time, from ~22:07.

- **Still running after ~10 h** (read 2026-12-15 08:20 with USB plugged back in): pack **3.625 V** (1.21 V/cell), resting 3.627 V, so the LED barely loads it. The sag limit never cut (ceiling 450, floor 3.083 V).
- Rough estimate, not measured: ~100 mA from the pack (QT Py + radio ~40–45 mA at 5 V, a little for the LED, boost losses), so ~1 Ah over 10 h, about half of a 2000 mAh Eneloop, which fits 1.21 V/cell.
- Restarted by hand at ~07:18 (uptime 3,700 s at the read). In the hour after that: 6.5% lost, 87 dropouts > 500 ms totaling 211 s, longest gap 12.8 s, 2 radio re-inits, weakest −84 dBm, all from walking around with the puck. Back to −31 dBm, 20 fps, 0 lost once it was set down.
- Not a runtime test (no timed start, no current measurement, LED nearly dark). Next: a timed run from freshly charged cells at a known LED level, logged until the puck goes dark.

### 2026-12-15: Pro - carrier board 1, cap 600 at full white (test 5)

Setup: carrier1 flashed `ZONE_SW=1 BATT=1 RGB=1 BUDGET=600` (default sag limit), on the same AA NiMH cells as the overnight run (about half used, 3.635 V resting). USB attached for the log, bridge next to the puck. Zone 1 full white, dimmer 255, logged 60 s, then left on with the case's top cap on and a 0.05 mm sheet of theatrical diffusion filter in place of a printed diffuser.

| Cap | Output | Share of the LED's max white | Pack at rest → under load | Drop | Sag limit | Radio |
| --- | --- | --- | --- | --- | --- | --- |
| 450 (2026-12-14, fresh cells) | 165,165,165 | ~62% | 3.903 → ~3.715 V | ~190 mV | no cuts | 20 fps, 0 lost |
| 600 (half-used cells) | 214,214,214 | ~83% | 3.635 → 3.375 → 3.346 V after 60 s | ~290 mV | no cuts (ceiling 600, floor 3.09 V) | 20 fps, 0 lost, −31 dBm |

- Estimated ~0.64 A / ~2.1 W from the pack (from the drop and the ~0.45 Ω battery path), as predicted (~2.2 W). About 0.25 V above the sag floor on half-used cells; the pack crept down ~30 mV over the minute.
- Pure red, green or blue at 255 is already the LED's maximum at any cap ≥ 255: the cap only trims mixed colors (white, pastels, yellow).
- Heat, by touch with the top cap on after a few minutes: warm, not hot. Not yet a full 10–15 minute heat run.
- Estimated runtime on held full white: ~3.5–4 h at cap 450 vs. ~2–2.5 h at 600 or no cap (2000 mAh Eneloops); real shows mix colors and dark, so much longer.
- Still to do: 10–15 min at 600 with the case closed (feel the LED board, QT Py and cap); stall point as the pack drains and on alkaline; radio at 40 ft at the higher cap.

### 2026-12-15: bridge ↔ puck two-way radio (first round trip and first command)

Setup: bridge Feather on `tft_bridge`, carrier1 on `zone_puck` (`ZONE_SW=1 BATT=1 RGB=1 BUDGET=600`) with SW2 on position C (NON-DMX mode), on the bench next to the bridge. Details and frame layouts: `protocol.md`.

- **Ping and reply:** the bridge pings once a second in place of one show frame; carrier1 answered every ping once it was up (30/30 in a 30 s log on the zone 13 page), the reply arriving ~6.4 ms after the ping. Ping heard at about −30 dBm, reply at about −26 dBm. The bridge kept 40 fps with no late sends; drawing the puck lines took at most 7.0 ms per step.
- **Zone page:** shows the pucks heard in that zone (ID, NON-DMX, battery, RSSI both ways, uptime, seconds since heard; red LOST after 5 s). Checked by eye: correct.
- **Set color:** zone page → PUCKS → pick the puck → tap a color: the LED changed and the bar showed `OK`. Tried by hand, not logged. The OFF button's label was garbled at first (narrower than its label canvas); fixed.

### 2026-12-15: Xiao breadboard puck solid red after moving the breadboard (RFM69 PLL not locking)

Symptom: after the breadboard was unplugged and moved, the Xiao puck (RFM69 breakout + small NeoPixel) showed **solid red** (no frames) with the bridge green and sending. Its log: radio start OK, re-initialized every 10 s, `total good=0 lost=0 crc=0 bad=0`. G0, antenna and wires looked fine.

Diagnostic build (`IRQPOLL=1 tools/flash.sh ...`, added for this: reads the radio's registers directly over SPI once a second):
- Live RSSI pinned at **−128 dBm** (the register's minimum; a working receiver shows a moving noise floor near −100 dBm).
- `OpMode 0x08 (FS)`, `ModeReady 0`, `PllLock 0`, `RxReady 0`: the radio was stuck on its way into receive, with the PLL never locking. Chip version 0x24 and the 915 MHz setting read back correctly, so SPI was fine.
- **Fix:** moved the RFM69 breakout down one breadboard row. Right after: `OpMode 0x10 (RX)`, `PllLock 1`, RSSI floor −98 dBm, 20 fps, 0 lost at about −71 dBm.

Lesson: a breadboard contact good enough for SPI can still be too poor for the radio's PLL and receiver (~16 mA), and the firmware can't tell: start "OK", no magenta, just silence. On a solid-red puck with the bridge sending, reseat the radio's VIN/GND (or the whole breakout) before suspecting G0 or the antenna, or run the `IRQPOLL=1` build: −128 dBm with `PllLock 0` points at power. The Xiao is back on its normal build (`ZONE_SW=1`), now the current firmware (answers pings and commands like carrier1).

### 2026-12-21: Pro - carrier board 4, two chained 3W LEDs (sphere variant, first look)

Why: in a sphere the board and AA holders shade the lower half from the one top LED (`docs/hardware.md`, Pro - integrated, "a second 3W LED for spheres"). Setup: carrier board 4 (new, role `carrier4`) built with the first LED's DO-end JST leads left on; a second #4544 plugged into them by its DI-end lead, so it takes 5 V, GND and data through the first LED's board. Flashed `ZONE_SW=1 BATT=1 RGB=1 BUDGET=600 PIXELS=2 TOTAL=1`: the new `TOTAL=1` splits `BUDGET` across the show pixels (300 each), so both LEDs together draw about what one LED draws at 600 (~2.1 W). Fresh NiMH, USB for the log, bridge nearby.

- **Works** (user, by eye): both LEDs follow the console together.
- Log, 191 s: 20 fps, 1 lost of 3,760, RSSI −31 dBm avg, no radio re-inits or resets. Pack 4.005 V at rest, lowest 3.94 V; sag ceiling held at 300 (no cuts, floor 3.40 V).
- Not yet checked: full white held for a heat run (the second LED has only its own aluminum board), black ↔ full white snaps and strobe logged, how even the light is inside a sphere, and the boost stall point as the pack drains.

### 2026-12-21: Pro - carrier board 4, finding one or two 3W LEDs at power-on (`AUTO2=1`)

New build option `AUTO2=1` (needs `BATT=1`): `BUDGET` is the puck's total, split across the 3W LEDs the puck finds when the pack comes up. WS2811s can't be read back, so the puck holds both LEDs dark until the A0 pack reading stops moving, reads it, lights only the **second** LED yellow (~140,140,0, the power of red 255) for 150 ms, then reads it dark again. A dip of ≥ 30 mV against the average of the two dark readings = two LEDs. Yellow so it can't be confused with the red zone-code blinks, which wait for the result. Flashed `ZONE_SW=1 BATT=1 RGB=1 BUDGET=600 AUTO2=1`; SW1 switched off and on with USB in for the log; fresh NiMH.

| Second LED | Dark → yellow → dark again | Dip | Result | Reading settled after |
| --- | --- | --- | --- | --- |
| Plugged in (3 tries) | 3.921 → 3.838 → 3.908 V, 3.919 → 3.828 → 3.904 V, 3.917 → 3.831 → 3.905 V | 76, 84, 80 mV | 2 found, cap 300 per LED | 600–700 ms |
| Unplugged (3 tries) | 3.921 → 3.921 → 3.922 V (and twice more alike) | 0–1 mV | 1 found, cap 600 | 600–700 ms |

- **Passes:** 6 of 6 right, with a wide margin either side of the 30 mV threshold.
- Two earlier versions failed, both read as one LED with two plugged in. (1) The LEDs were still lit from the show when SW1 came on, and the recovering pack rose during the test (−126 and −61 mV "dips"). Fix: the LEDs are held dark from pack-up, and the test compares against dark readings before and after. (2) A wrap bug (`now - autoT0` with `autoT0 = now | 1`) started the test the instant the pack came up, while A0's filter was still charging (3.25 → 3.77 → 3.90 V). Fix: the start time is set without the `| 1`, and the test waits for a steady reading.
- **To do: test on alkaline cells** (higher internal resistance than NiMH, so the dip differs), plus a tired pack and a cold power-up with USB unplugged.
- Not settled as the final method: see `docs/hardware.md` (Pro - integrated, "how a puck should know it has two LEDs": solder jumper, bridge setting or a DMX channel instead).

### 2026-12-21: Pro - carrier board 5 bring-up, solid red until the RFM69 was reflowed

New QT Py RP2040 (role `carrier5`, still running Adafruit's factory test program) on a newly built Pro - carrier board. Flashed `ZONE_SW=1 BATT=1 RGB=1 BUDGET=600 tools/flash.sh carrier5 firmware/tests/zone_puck`. It played its zone code (3), then the status light stayed **solid red** (no frames). The radio started "OK".

- Same failure as the Xiao breadboard puck on 2026-12-15. The `IRQPOLL=1` build showed `OpMode 0x08 (FS)`, `ModeReady 0`, `PllLock 0`, and live RSSI pinned at −128 dBm. Version 0x23 and the 915 MHz setting (`RegFrf E4C000`) read back fine, so SPI worked. Pack 3.93 V.
- **Fix:** the user reflowed the RFM69HCW module on the carrier. Right after: `OpMode 0x10 (RX)`, `PllLock 1`, RSSI floor about −100 dBm, 20 fps at −34 dBm. Back on the normal build: 20 fps, about −44 dBm, 1 lost of ~120.
- Lesson for carrier assembly: a radio module joint that passes SPI can still starve the PLL and receiver. A solid-red puck with the radio starting "OK" calls for an `IRQPOLL=1` check, then a reflow of the module (VIN/GND first).
- Flashing note: the board was already in BOOTSEL, and Homebrew's `picotool` (2.3.0) segfaulted reading it. The Arduino core's `pqt-picotool` (what `flash.sh` uses) worked.

### 2026-12-22: Pro - carrier board 3 (Jewel) solid red: radio receives but can't decode (fixed by a third reflow)

Symptom: solid red (no frames) with the bridge sending and a 3W puck on the same zone working. Radio start "OK".
- `IRQPOLL=1`: `OpMode 0x10 (RX)`, `ModeReady 1`, `PllLock 1`, version 0x23, 915 MHz set; RSSI peaks −64 dBm, but 0 interrupts, 0 packets found by polling, 0 CRC errors, `SyncMatch 0`. Unlike board 5 (2026-12-21), the radio does reach receive.
- Reflowing the module: no change.
- New test-only flags (`tools/flash.sh`, `PuckProtocol.h`): `RXBW=` (receive filter, Hz) and `FOFS=` (tune off 915 MHz, Hz). With the bridge a few cm away: RSSI −1 to −34 dBm, still nothing decoded at 250 or 500 kHz filter width, or at offsets 0, ±150 and ±300 kHz (±400 kHz covered). So not the antenna and not a crystal offset; at the time this looked like a faulty module.
- **Correction, same day: fixed by another reflow.** After the user reflowed it again (this module's third reflow, counting the two at its 2026-12-16 bring-up), the same `IRQPOLL=1` build received 20 frames/s: 1,960 packets, 0 lost, 0 CRC errors, RSSI about −35 dBm, longest gap 51 ms, no radio re-inits. So it was a joint, not the module: an open or intermittent pin can still let the radio reach receive, lock and read RSSI while nothing is decoded. Lesson: a reflow that changes nothing isn't proof the module is dead; reflow again (or swap the module onto a good board) before replacing it.
- Treat this module as suspect: three reflows suggest a marginal pad or a warped breakout. Watch it on long runs, flex/tap test it, and replace it if it drops again. The log also showed 29 of the 1,960 packets found by polling before the DIO0 interrupt handled them (no packets lost); compare with a known-good board before reading anything into it.

- Later the same day, after a 12-pixel ring was swapped onto it, the radio failed at start-up again: `radio init: FAIL (-16)` (RadioLib "SPI write failed": a register write doesn't read back), QT Py blinking magenta. Not firmware: the same 19-pixel build had been receiving minutes before. Most likely the same marginal joint, disturbed by handling. Next: check for stray solder or wire near the module, run with the ring unplugged, press on the module while powered; replace the breakout rather than reflow a fourth time.
- **2026-12-23: came back by itself.** With nothing changed, the same 19-pixel build connected normally the next morning, and power cycling and pressing on the module couldn't make it fail. So the fault is intermittent: a marginal joint (or the module) that opens when the board is warm or handled. Still to try: run it warm (e.g. a stretch at full white), then power-cycle. **Board 3 is retired from show use** (bench and test duty only), whatever that shows.

### 2026-12-22: 19 pixels on Pro - carrier board 3 (Jewel + 12 RGBW ring): sag, low-level stepping, dithering

Setup: the 7-pixel RGBW Jewel with a 12-pixel RGBW ring chained from its DOUT (as the Pro - integrated 19-pixel option), 3×NiMH, no radio (`firmware/tests/demo_fade`, `PIXELS=19`, no power cap, W sent 0). A WWA ring tried first looked very bright but isn't comparable: white phosphor LEDs make far more light per watt, and its 3-byte pixels were fed 4-byte GRBW data.

**Sag** (`demo_fade` now logs the A0 pack voltage once a second with that second's minimum): rest ~3.89 V; full red, green or blue ~3.79 V (−0.10 V); rainbow 3.70 V; full white 3.59 V (−0.30 V). Above the sag limiter's floor (~3.33 V for this pack) on fresh cells; a tired pack or alkalines would get close at full white. Still to do: the same demo on the 3W puck (`RGB=1 PIXELS=1 BUDGET=600`, board 4) on the same pack, and a meter in the pack line, to compare draw and set an equal-power cap.

**Flicker at the bottom of fades = stepping.** `firmware/tests/low_levels` holds raw levels 10 → 1 for 1 s each per color: each level is steady; the jumps between levels (3 → 2 → 1 → 0) are what shows. Not the pixels' PWM and not data errors.

**Dithering** (`demo_fade`, levels kept as fractions after a 2.6 gamma):
- Spatial (`DITHER=1`): the fraction spread as +1 on some pixels in a spread-out order. Smoother overall, but the pixels that change as the pattern shifts are visible ("dancing").
- Temporal (`DITHER=3`): every pixel the same; the fraction becomes how often a frame is one level up (accumulator per channel), with frames sent as fast as the pixels take them (~1,030 frames/s for 19). Looks good.
- Temporal, staggered (`DITHER=4`): the same, with each pixel's accumulator at a different phase, so the level-up frames are spread over the pixels. Looks good; preferred, since one pixel makes it plain temporal (also suits the 3W puck).
- `DITHER=5` (default) cycles temporal → staggered → plain, ~42 s each; serial names the mode.

For the show firmware, temporal dithering needs ~1 kHz pixel frames: send them by DMA, not a blocking `show()` (which would take ~60% of the CPU beside the radio).

**Watch for:** once dithering (temporal, staggered or spatial) goes into the show firmware and pucks are back receiving DMX, treat any odd behavior as possibly caused by it until ruled out: missed or late packets, radio re-inits, watchdog resets, sag-limit trips, timing jitter in strobe or effects, shimmer on camera (beating with the pixels' own PWM), or more current draw. First check: rebuild with dithering off and compare.
