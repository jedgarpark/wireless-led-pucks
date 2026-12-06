# Wireless DMX LED Pucks

About 200 battery-powered RGB LED "pucks" for on-stage concert use: sewn into costumes, attached to props, or held as spheres. They are run from the lighting console over DMX, like any other fixture. Think DIY PixMob, but for performers on stage rather than the audience.

Status: bench prototype. Real DMX (ENTTEC → M5Stack Unit DMX → Feather bridge) now drives the pucks end to end: fades, strobe, two zones on two radio banks. Range walks pass on Feather RP2040 RFM69 boards and QT Py / Xiao RP2040 breadboard pucks (same chip as the planned puck PCB). The 3W LED, the rotary zone switch and the battery path are next. See [`docs/test-plan.md`](docs/test-plan.md).

## How it works

```
Lighting console ──► SHoW Baby (wireless DMX receiver)
                          │ DMX512 on XLR
                          ▼
                 M5Stack Unit DMX (isolated RS-485 → UART)
                          ▼
            BRIDGE: Feather RP2040 RFM69, 915 MHz
                          │ broadcast, two 52-byte bank frames, 20 Hz each
                          ▼
            PUCKS: Feather RP2040 RFM69 + 3W NeoPixel + 3×AA NiMH
```

- **16 zones**, each patched on the console as an 8-channel fixture: Dimmer, R, G, B, Strobe, 3 reserved (128 channels).
- The radio carries **cues, not animation**: the puck smooths fades between packets, applies a dimmer curve, and renders the strobe locally on a strobe clock shared by the bridge, so every puck flashes in sync.
- **Failsafe:** with no packets for 2 s, a puck holds its last look, then fades to dark over 1 s.
- Every puck runs the same firmware; its zone comes from a 16-position rotary switch (hard-coded at build time until the switch is wired).

## Repo layout

| Path | What |
| --- | --- |
| [`docs/protocol.md`](docs/protocol.md) | DMX channel map, radio settings, frame format. Source of truth for code |
| [`docs/hardware.md`](docs/hardware.md) | Parts, wiring, power, gotchas |
| [`docs/test-plan.md`](docs/test-plan.md) | Bench tests in order, pass criteria, results |
| [`docs/plan.md`](docs/plan.md) | BOM and build plan (export of the live plan doc) |
| `firmware/libraries/PuckProtocol/` | Shared radio settings, DMX map and frame code for bridge and pucks |
| `firmware/tests/` | Bench test sketches (`dmx_bridge` + `zone_puck` are the current pair; `fx_bridge` plays a canned sequence without DMX) |
| `fixtures/` | Console fixture profile (GDTF, `JEP_Productions@RGB_NeoPuck_8ch.gdtf`); rebuild with `tools/build_gdtf.sh` |
| `tools/flash.sh` | Build and flash a sketch to a board by role |
| `reference/` | Earlier ESP-NOW bridge, for reference only |

## Building and flashing

Requires `arduino-cli` with the Earle Philhower RP2040 core (Feather, QT Py RP2040; Adafruit SAMD core only for the older QT Py M0), [RadioLib](https://github.com/jgromes/RadioLib) v8, and Adafruit NeoPixel. RP2040 uploads also need `picotool`.

```sh
tools/flash.sh bridge firmware/tests/dmx_bridge    # bridge Feather (real DMX in)
tools/flash.sh puck   firmware/tests/zone_puck     # Feather puck, zone 1
ZONE=10 tools/flash.sh qtpuck firmware/tests/zone_puck   # QT Py RP2040 puck, zone 10
```

`flash.sh` finds each board by its USB serial number; edit the serials at the top of the script for your own boards, or pass a serial port instead of a role.

## Radio

RFM69 FSK at 915 MHz, 100 kbps, data whitening, no acks or mesh. Coverage comes from more wired bridges, not relaying. Why RFM69 instead of ESP-NOW or LoRa: see [`docs/plan.md`](docs/plan.md).

## License

MIT (see [`LICENSE`](LICENSE)), for the firmware, scripts, PCB design and docs. Third-party files keep their own terms: the vendor 3D models in `hardware/carrier/3d/` (Seeed XIAO RP2040, Adafruit MiniBoost, and the EasyEDA models for the AA holder and switches) and the libraries the firmware builds against.
