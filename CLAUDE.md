# Wireless DMX LED Pucks

~200 battery-powered RGB LED "pucks" for on-stage concert use (sewn into costumes, attached to props, held as spheres), controlled from the lighting console over DMX. Think DIY PixMob, but for performers on stage rather than the audience.

## System overview

```
Lighting console ──► SHoW Baby (wireless DMX, City Theatrical) set as receiver
                          │ DMX512 on XLR
                          ▼
                 M5Stack Unit DMX (isolated RS-485, Grove UART)
                          │ UART
                          ▼
            BRIDGE: Feather RP2040 RFM69 (915 MHz), external antenna
                          │ RFM69 broadcast, 55-byte frame, 15–20 Hz
                          ▼
            PUCKS: RP2040 + RFM69 + 3W NeoPixel + 3×AA NiMH (NeoPuck Pro)
```

- On the bench, ENTTEC EMU on a Mac → ENTTEC DMX USB Pro stands in for the console + SHoW Baby (QLC+ also works).
- Every puck runs the same firmware. Its zone (1–16) comes from a 16-position rotary switch.
- **Puck design names** (`docs/hardware.md`, "Puck designs"): **NeoPuck Pro** = 3×AA + MiniBoost, the show puck, as *Pro - breadboard (QT Py / Xiao / Feather)*, *Pro - carrier* (`hardware/carrier/`), *Pro - integrated* (`hardware/puck-integrated/`). **NeoPuck Lite** = Feather RP2040 RFM69 + one LiPo, a simpler Learn Guide build, as *Lite - breadboard*, *Lite - carrier*, *Lite - perma* (Perma-Proto). Always name the line with the stage ("Pro - carrier", not "the carrier"). Build flags stay hardware facts, not design names.
- The radio carries **cues, not animation frames**: effects (flash/strobe/fade) run on the puck.

## Key decisions (don't relitigate without reason)

- **Radio: RFM69 FSK at 915 MHz**, not ESP-NOW/Wi-Fi (2.4 GHz is congested at concerts and absorbed by bodies) and not LoRa modulation (far too slow for ~20 Hz cues). ESP-NOW is the documented fallback.
- **Input: DMX512 only** from the SHoW Baby. No sACN/Art-Net needed.
- **One broadcast frame for all zones**, resent continuously; no acks, no mesh. Coverage comes from more wired bridges, not relaying.
- **DMX map:** see `docs/protocol.md` (16 zones × 8-channel footprint: Dimmer, R, G, B, Strobe, 3 reserved; radio sends two banks of 8 zones).
- **LED:** Adafruit 3W NeoPixel (WS2811, #4544), held to a ~1 W power budget in firmware (estimated power of R+G+B ≤ one full channel, from a measured per-channel curve; see `docs/protocol.md`), not a flat 1/3 scale.
- **Power:** 3×AA NiMH → MiniBoost 5V (TPS61023). Alkaline must also work.

## Firmware plan

- Target: Arduino, Earle Philhower RP2040 core. CircuitPython (`adafruit_rfm69`) is fine for quick experiments.
- Bridge DMX input: Pico-DMX (PIO) or a UART-based DMX receiver on the Unit DMX's RX line.
- Radio: **RadioLib** (v8; chosen over RadioHead for free PHY tuning, no forced header, MIT). Shared settings + frame layout live in `firmware/libraries/PuckProtocol`. Frame must stay ≤ 64 bytes (RFM69 FIFO).
- Build/flash: `tools/flash.sh <bridge|puck|qtpuck> <sketch-dir>` finds each board by USB serial, passes `--libraries firmware/libraries`, and sets the puck zone per role (`-DPUCK_ZONE`: puck = 1, qtpuck = 2; `puck` = second Feather (Feather test puck, or Pro - breadboard (Feather) / Lite with `EXTLED=1`), `qtpuck` = Pro - breadboard (QT Py), `xiaopuck` = Pro - breadboard (Xiao), `qtpuckm0` = the earlier QT Py M0) until the rotary switch is wired. RP2040 boards are loaded with a 1200-baud touch + `picotool`, not the UF2 drive: macOS's disk service can wedge and leave boards stuck in the bootloader. Bench tests live in `firmware/tests/`.
- Use the board's own pin definitions for the RFM69 (CS/RST/IRQ) per Adafruit's Feather RP2040 RFM69 guide — don't guess pin numbers.
- Puck essentials: decode own zone, local effects, master dimmer, **hard brightness/current cap**, failsafe (hold then fade to dark after ~2 s without frames), battery telemetry on ping, low-battery warning that knows NiMH vs. alkaline.
- **Planned: OTA firmware updates** over the RFM69 (signed images, broadcast in maintenance mode, installed by the RP2040 core's OTA loader). Keep the puck PCB OTA-capable: see `docs/protocol.md` and `docs/hardware.md`.
- Power tuning on pucks: underclock RP2040 (~48 MHz), idle between packets, turn off the onboard status NeoPixel.

## Docs

- `docs/protocol.md` — DMX channel map and RFM69 frame format (source of truth for code).
- `docs/hardware.md` — parts, wiring, connectors, power, gotchas.
- `docs/test-plan.md` — bench tests in order, with pass criteria.
- `docs/plan.md` — full BOM & build plan, exported from the live plan doc (Export → Markdown). The live doc is the source of truth for costs and schedule; the three docs above are the source of truth for code.
- `reference/juggling-balls-espnow-bridge.py` — earlier CircuitPython ESP-NOW bridge, for reference only.

Live plan doc: https://claude.ai/artifact/LjKdZPBV5xyujstVkCHfB1

Repo: https://github.com/jedgarpark/wireless-led-pucks (public since 2026-12-06, MIT license, branch `main`)
