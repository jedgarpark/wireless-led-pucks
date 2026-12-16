# Protocol: DMX map and RFM69 frame

Status: draft v3 (8-channel zone footprint, two radio banks, shared strobe clock). Code is the place to settle details; update this file when it changes.

## DMX channel map

Each zone is patched on the console as one fixture with an **8-channel footprint**, the way pro LED fixtures are. 16 zones × 8 = 128 channels, starting at the bridge's start address (default 1).

Zone *n* starts at channel `start + 8(n−1)`: zone 1 = ch 1–8, zone 2 = ch 9–16, … zone 16 = ch 121–128.

| Offset | Function | Notes |
| --- | --- | --- |
| 1 | Dimmer | Intensity, kept separate from color. The puck applies a dimmer curve to it |
| 2 | Red | |
| 3 | Green | |
| 4 | Blue | |
| 5 | Strobe | 0–9 = no strobe (open); 10–255 = 1 → 20 Hz, linear. An open *range*, not just 0, because faders and console strobe-speed controls often don't land exactly on 0 (seen with ENTTEC EMU, 2026-12-04) |
| 6–8 | Reserved | Not transmitted. Fixed so new features don't require re-patching the console |

No built-in effect programs (chases, color fades, sound-active): fades and chases come from the console, the way concert fixtures are run. Strobe is on the puck because DMX (and our 20 Hz radio) can't produce a crisp, evenly timed strobe.

There is no global master channel: use the console's grand master.

Console fixture profile: `fixtures/JEP_Productions@RGB_NeoPuck_8ch.gdtf` (GDTF, imports into ENTTEC EMU and most consoles). Source is `fixtures/gdtf/description.xml`; rebuild with `tools/build_gdtf.sh` after changing the channel map here.

## Zone selection on the puck

- 16-position rotary coded switch (SUNGMUN TDR-16(LG), LCSC C51025660), 4 code bits.
- Bits to 4 GPIOs with internal pull-ups, common to GND → read value is inverted; invert in software.
- Switch position 0–F → zone 1–16.
- **Position C is reserved (2026-12-15, `zone_puck` with `ZONE_SW=1`): NON-DMX mode**, not zone 13. The puck blinks 13 times in blue at boot (DMX zones blink red), then stays dark and ignores show frames; the radio keeps receiving. It is the test position for bridge ↔ puck communication: later the bridge sends standalone modes, colors and speeds to it, and an on-puck control may pick a pattern too. D, E and F may become similar positions (built-in presets). Zone 13's DMX channels are still sent; no puck uses them while C is reserved.
- Read at boot and every few seconds; changes take effect without a power cycle.
- At boot, blink the status LED to show the zone (e.g. long blinks = tens, short = ones).

## RFM69 radio settings

Implemented in `firmware/libraries/PuckProtocol/src/PuckProtocol.h` (RadioLib). Bridge and pucks must match.

| Setting | Value |
| --- | --- |
| Frequency | 915.0 MHz |
| Modulation | FSK, 100 kbps, ±50 kHz deviation |
| RX bandwidth | 250 kHz (RadioLib double-sided value) |
| Preamble | 32 bits |
| Sync word | `4E 50 55 4B` ("NPUK") |
| Packet | Fixed length 52 bytes, CRC-16 on, no address filtering |
| Encoding | Data whitening. Required: without it, frames full of 0x00/0xFF (blackout, full white) were silently dropped (~1.5% loss on the bench, 0% with whitening) |
| TX power | High-power PA (RFM69HCW); 13 dBm on the bench, up to 20 dBm at shows |

Measured with the old 55-byte frame: ~6.1 ms per `transmit()` call (~5.2 ms of air time). The 52-byte frame is ~4.9 ms on air.

## RFM69 radio frame (bridge → pucks): two banks, 52 bytes each

All 16 zones (16 × 5 = 80 bytes) don't fit in one packet (64-byte RFM69 FIFO, 4-byte header), so zones are split into **two banks of 8**. The bridge alternates bank 0 and bank 1, sending each at 20 Hz (40 packets/s total, ~20–25% air time). A puck uses only its own bank's packets.

| Bank | Zones |
| --- | --- |
| 0 | 1–8 |
| 1 | 9–16 |

Fixed-length packet, no library header. Must stay ≤ 64 bytes.

| Byte(s) | Field | Notes |
| --- | --- | --- |
| 0 | Magic | `0x50` |
| 1 | Version | `3` |
| 2 | Sequence | Per bank. Increments every packet of that bank; pucks drop duplicates / out-of-order |
| 3 | Command + bank | Low nibble: command (0 = show, 1 = ping, 2 = maintenance, 3 = reply: puck → bridge, 4 = command to one puck; both below). High nibble: bank (0–1; 0xF on replies and commands) |
| 4–43 | Zone data | 8 zones × 5 bytes (Dimmer, R, G, B, Strobe), a straight copy of offsets 1–5 of each zone's footprint. Zone slot = (zone − 1) mod 8 |
| 44–51 | Strobe phase | 8 zones × 1 byte: the bridge's strobe phase for that zone when the packet was sent, 0–255 = 0–1 cycle |

- Broadcast, no ack, resent continuously even if DMX hasn't changed.
- Multiple bridges may send the same packets; pucks de-duplicate by sequence number. (Multiple bridges will also need a shared strobe clock; not designed yet.)
- If reserved channels are used later, the same scheme extends to 4 banks of 4 zones.

## Puck → bridge telemetry (on ping)

**First round trip working (2026-12-15)**, `tft_bridge` + `zone_puck`, constants in `PuckProtocol.h`:

- **Ping:** once a second the bridge sends one of its show frames with command 1 (ping) instead of 0. It still carries that bank's zone data, so pucks on the new firmware use it as show data too (pucks on older firmware skip that one update). The bridge then listens until 2 ms before its next send slot (~17 ms), so show timing doesn't change.
- **Reply:** a puck that answers sends one reply right away (~6 ms on air, received by the bridge ~6.4 ms after the ping ends). Same radio settings and fixed 52-byte length as a show frame. Its bank nibble is 0xF, so show pucks never take it for show data; pucks on the new firmware count other pucks' replies separately.
- **Who answers, for now:** only NON-DMX pucks (zone switch position C), from a ping in either bank. One puck, so no collisions yet. For 200 pucks: replies need slots or a random backoff, and pings addressed to one puck or one zone (below).

Reply layout (multi-byte values little-endian; unused bytes 0):

| Byte(s) | Field | Notes |
| --- | --- | --- |
| 0 | Magic | `0x50` |
| 1 | Version | `3` (same as show frames) |
| 2 | Sequence | The ping's sequence number, echoed |
| 3 | Command + bank | `0xF3`: command 3 (reply), bank nibble 0xF |
| 4–11 | Unique ID | RP2040 flash unique ID, 8 bytes. Same as the board's USB serial number (`DF63344893605034` = carrier1) |
| 12 | Zone | 1–16 |
| 13 | Switch code | Raw zone switch code 0–F; 0xFF = no switch (zone from the build) |
| 14 | Flags | Bit 0: NON-DMX mode. Bit 1: battery reading valid. Bit 2: ack of a command (seq = the command's). Bit 3: command refused |
| 15–16 | Battery | mV, from the A0 divider (`BATT=1` builds) |
| 17 | Ping RSSI | int8, dBm: the ping as the puck heard it |
| 18–21 | Uptime | Seconds since boot |
| 22–25 | Frames good | Show frames received in the puck's own bank since boot |
| 26–29 | Frames lost | Show frames lost in the puck's own bank since boot |
| 30 | Telemetry version | `1` |
| 31–51 | Reserved | 0 |

First result (2026-12-15, carrier1 on the bench next to the bridge, at 13 dBm both ways): every ping answered once the puck was up; ping heard at about −30 dBm, reply at about −26 dBm; the bridge kept 40 fps with no late sends.

**On the bridge screen (2026-12-15):** `tft_bridge` keeps a table of pucks heard (by unique ID, up to 16) and shows the pucks of the open zone on its zone page: count, ID, NON-DMX flag, battery; RSSI both ways, uptime, seconds since heard (red LOST after 5 s). 30 s on the zone 13 page: 30/30 pings answered, 40 fps, no late sends, longest draw step 7.0 ms.

Still to add: chemistry flag (NiMH / alkaline) and firmware version; slotted or backed-off replies for many pucks.

**Planned (noted 2026-12-15, not started): a roll call of every puck, not just NON-DMX ones.** So far only NON-DMX pucks answer pings, so a DMX zone's page shows "none heard" even with pucks in it, and the bridge shows its PUCKS button and the zone page's puck lines only on zones 13–16 (switch positions C–F). The plan: the ping names one zone (the open zone page's, or cycling 1–16), the pucks in that zone answer in time slots picked from their unique ID and only to some pings, so a dozen pucks don't collide, and a zone's roll call takes a few seconds while show frames keep going (the target zone needs a byte: frame one byte longer, every puck and the bridge reflashed once). The zone and PUCKS pages would then list every puck found in any zone with battery, signal both ways and seconds since heard (LOST after a few seconds), for a pre-show battery check; color swatches only for NON-DMX pucks, and later an identify (blink) button for DMX-zone pucks.

## Bridge → puck commands

**First command working (2026-12-15): set color**, addressed to one puck by unique ID. On the bridge: zone page → **PUCKS >** → tap a puck → tap a color swatch (red, orange, yellow, green, cyan, blue, magenta, white) or **OFF**. The message in the bottom bar shows `OK n ms`, `REFUSED: DMX zone` or `no answer`.

- **Sending:** a command takes the place of one show frame (that slot's bank isn't advanced, so the bank goes out in the next slot). The bridge then listens for the ack until 2 ms before its next send slot, and resends in the following slots until acked, up to 5 tries.
- **Ack:** the addressed puck answers with a normal reply (layout above) with the command's sequence number echoed and flag bit 2 (ack) set; bit 3 (refused) if it didn't apply it. A resend of a command already applied is applied again and acked again (harmless for set color).
- **Who applies it:** set color only acts on a puck in NON-DMX mode (zone switch position C): after its 13 blue boot blinks it shows the color, under the same power cap and sag limit as show output, until another color comes or it's switched off (not saved). A puck in a DMX zone acks with "refused". Other pucks ignore commands not addressed to them.

| Byte(s) | Field | Notes |
| --- | --- | --- |
| 0 | Magic | `0x50` |
| 1 | Version | `3` |
| 2 | Sequence | The bridge's command counter (its own, not a bank's); echoed in the ack |
| 3 | Command + bank | `0xF4`: command 4, bank nibble 0xF (so `frameValid()` rejects it: never show data) |
| 4–11 | Target ID | The puck's unique ID (from its replies) |
| 12 | Opcode | 1 = set color |
| 13–15 | Arguments | Set color: R, G, B (0–255; 0,0,0 = off) |
| 16–51 | Reserved | 0 |

First result (2026-12-15, carrier1 near the bridge): colors and OFF sent from the pucks page changed the LED and showed `OK` (tried by hand; tries and ack times not logged).

Next: identify (blink), commands addressed to a whole zone, standalone modes and speeds, and saving a puck's standalone color across power-off.

## Firmware updates over the air (planned)

Planned feature, not built yet. Pucks must be updatable over the RFM69 link, so 200 units don't each need USB or the pogo jig after the first flash.

- **Install side:** the RP2040 Arduino core's built-in OTA support. The new image is written as a file to a LittleFS partition in flash. On reboot, the core's small OTA loader copies it over the running program; a power cut mid-copy restarts the copy rather than bricking the puck. Images are **signed** (SHA-256 + RSA, the core's `Update.installSignature`), so a puck rejects firmware not signed with our key.
- **Transfer:** the bridge enters maintenance mode (command 2) and **broadcasts** the image in numbered chunks to all pucks at once. Each puck tracks missing chunks; the bridge repeats passes (or pucks request missing chunks on the telemetry back-channel). Size today: `zone_puck` ≈ 77 KB on RP2040 ≈ 1,600 chunks of ~48 bytes ≈ 10–15 s per pass at 100 kbps; under a minute for every puck, versus ~2 h on the pogo jig.
- **Rules:** accept an update only in maintenance mode, never while showing; require enough battery to finish; verify the whole image (signature) before installing; report the new firmware version in telemetry afterwards.
- **First flash** is still over USB (or the pogo jig): only firmware with OTA support can receive OTA.
- Chunk frame layout: not designed yet. It must fit the same 64-byte FIFO and use a different command so show-mode pucks ignore it.
- **QT Py M0 / SAMD21:** no ready-made OTA loader; would need a custom bootloader. Another point for RP2040 on the real puck.

## Puck behavior rules

- **Smoothing:** Dimmer and RGB glide linearly from the previous value to the new one over one frame interval (~50 ms), rendered at 1 kHz, so console fades don't step at the 20 Hz radio rate. Costs one frame of latency, like fixture "smoothing" modes. Strobe is not smoothed.
- **Dimmer curve:** output intensity = (dimmer / 255)^2.2, so fades look even to the eye. RGB set the color mix and are not curved.
- **Temporal dithering** (default on, test 2, 2026-12-05): 8-bit output stepped visibly at the bottom of slow fades on the 3W LED, and warm white turned pink as channels rounded separately. The puck renders at 1 kHz and alternates each channel between neighbouring levels (first-order error feedback), so the average is the exact value, down to below level 1. No visible shimmer by eye or on a phone camera. `NODITHER=1` builds without it.
- **Strobe:** flash on-time = 30 ms or half the period, whichever is shorter. The **bridge** keeps one phase accumulator per zone (reset to 0 when that zone's strobe goes from 0 to non-zero, so the first flash is immediate) and stamps the phase in every packet. The puck carries that phase forward on its own clock between packets. All pucks flash in sync regardless of bank; per-puck timing put banks 25 ms apart, which was visible.
- **Output** = RGB, scaled to the **hard power cap**, × curve(dimmer) × strobe gate × failsafe fade. The cap is applied to the color at full dimmer, before the curve, so 100% is the brightest the cap allows and the dimmer curve keeps its shape over the whole fader (clipping after the curve left the top of the fader dead for colors over the cap). The color's estimated power is held to a budget of one full channel (~1 W on the 3W LED: red at 255 ≈ 925 mW from the pack). If a color exceeds it, all three channels scale down together, so the hue is kept. Each channel's cost follows the measured power curve, **cost ≈ w·(v − 17.7)** for v above 17.7 (0 below), w = 1.0 red, 0.934 green, 0.917 blue, normalized so red at 255 = 255 (measured with `firmware/tests/cap_sweep`, 2026-12-05; plain R+G+B let white draw ~25% less than a full color). So every color at the cap draws about the same power: one channel at full, white ~101 per channel, two-channel colors ~140–146 each. Colors under the cap are unaffected. The curve belongs to this LED and supply; re-run the sweep if either changes.
- No packet for ~2 s → hold last state, then fade to dark over 1 s. Never flicker randomly.
- Low battery → status-LED double blink and flag in telemetry; threshold depends on chemistry (NiMH flat ~1.2 V/cell then cliff; alkaline slopes from ~1.5 V).
