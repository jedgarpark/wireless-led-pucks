# NeoPuck Pro - carrier: assembly steps

The build order for a Pro - carrier v0.1 board (JLC-assembled, QT Py variant), without the checks. For the tests to run after each step, see `test-plan.md`, "Pro - carrier bring-up", section B. Parts and board notes: `hardware.md`, "Pro - carrier".

1. **QT Py header strips.** Solder them into the carrier from the bottom and clip them flush. QT Py pins 6–9 end up under the top AA holder, so this has to come first. (Female sockets work too if you want the QT Py swappable.)
2. **AA holders (BT1–BT3) on the bottom.** Solder them, then trim every pin flush on the top: BT3's − pin sits under the MiniBoost.
3. **MiniBoost onto J6,** components up. The silk names on the carrier match the module's.
4. **QT Py onto the headers,** soldered from its own top. Flash it over USB, with the cells out:
   `ZONE_SW=1 BATT=1 RGB=1 BUDGET=600 tools/flash.sh carrierN firmware/tests/zone_puck`
   Each board's QT Py gets its own `carrierN` role in `tools/flash.sh` (matched by USB serial). A QT Py can also be flashed before it's soldered on: it blinks magenta until it has a radio.
5. **RFM69 onto J4 and J5.** Fit the 78 mm wire antenna before powering it up.
6. **3W LED last.** Run its wires down the strain-relief holes to their pads, put the thermal pad underneath, and fix it with M3×4 screws into the standoffs.
7. **Set SW2 and insert the cells.** SW2 sets the zone (0–F = zone 1–16; C = NON-DMX). Unplug USB, put in 3×AA and switch SW1 on. The puck blinks its zone, then the status light goes green once it hears the bridge.
8. **Case** (`hardware/carrier/case/`): screw the ring onto the board's M3 tabs and thread on the base cap. Lay the diffusion filter on the ring, then the retaining ring, then thread on the top cap.
