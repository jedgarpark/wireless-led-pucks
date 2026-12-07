#!/usr/bin/env python3
"""JLCPCB assembly files for one variant board: BOM + CPL (top side only), plus a list of the parts to hand-fit.

Run by variant.py on fab/<variant>/puck-carrier-<variant>.kicad_pcb (KiCad's Python: ./kpy jlc_bom.py <pcb>).

JLC places: every top-side footprint with an LCSC field that isn't excluded from the BOM / DNP, plus the SMD pin
headers under the two hand-fitted modules (J4, J5 under M2 RFM69; J6 under M3 MiniBoost). Those headers are pads of
the module footprints, not footprints of their own, so their BOM/CPL lines are made here from the pad positions.
Every SMD part is on the top (SW1 and SW2 moved there 2026-12-06), so the order is one-sided. The only bottom-side
parts are the three through-hole AA holders: hand-soldered by default (hand-fit file, LCSC numbers to order loose),
or soldered by JLC in the -tht BOM/CPL set (a through-hole charge, not a second SMT side). -other-parts.csv: the rest to buy (Adafruit modules, screws,
antenna wire, cells) for BOARDS boards, as a Digi-Key BOM Manager upload.

CPL coordinates: mm, X = page x, Y = -page y (the Gerbers' frame). Rotation: KiCad's (CCW) on top; on the bottom JLC
wants 180 - KiCad's angle (the angle before the footprint was flipped), found from SW1/SW2 in JLC's preview. JLC shows every part
in its placement preview before production: check the polarity marks listed in HAND_CHECK there.
"""
import csv, math, os, sys
import pcbnew

# SMD staggered headers, XKB X6511WVS-xxH-C60D48R2 (2.5 mm body, 6 mm pins). R2 = pin 1's solder tail on the +y
# side when the row runs +x (datasheet top view), which is how our footprints place pad 1: the even-count 1x4 MUST be
# R2 or Vin/En swap; for the odd-count headers either type fits, R2 for consistency.
HEADERS = [  # (designator, module ref, pad numbers in pin order, part, LCSC)
    ("J4", "M2", [str(i) for i in range(1, 10)], "X6511WVS-09H-C60D48R2", "C2883766"),    # RFM69 VIN..RST
    ("J5", "M2", [str(i) for i in range(10, 15)], "X6511WVS-05H-C60D48R2", "C2883762"),   # RFM69 G1..G5 (support)
    ("J6", "M3", ["1", "2", "3", "4"], "X6511WVS-04H-C60D48R2", "C2883761"),               # MiniBoost Vin GND 5V En
]
HAND = {  # hand-fitted parts and what to order
    "M1": "Seeed XIAO RP2040 (102010428, Digi-Key 1597-102010428-ND), soldered flat by hand",
    "M2": "Adafruit RFM69HCW breakout #3070 (915 MHz), soldered onto J4/J5",
    "M3": "Adafruit MiniBoost 5V #4654, soldered onto J6",
    "LED1": "Adafruit 3W NeoPixel #4544: wires to J2, M3x4 screws into H4-H7",
    "J2": "LED wires (5V, DI, GND)",
    "J3": "optional 1x2 0.1\" header: bench power 3-5 V",
}
BOARDS = int(os.environ.get("BOARDS", "5"))       # boards in the order: loose-part quantities (BOARDS=10 ./kpy ...)
LOOSE_EXTRA = {  # loose parts that aren't footprints with an LCSC field: per board, description
    # (none: the XIAO comes from Digi-Key, in OTHER; its LCSC number is C22184628 if ever wanted)
}
# Rotation added where JLC's library model has another zero angle. Found in JLC's placement preview (2026-12-06):
# the SOT-23 / SOT-23-5 parts came out 180 deg off.
ROT_FIX = {"U1": 180, "Q1": 180, "Q2": 180}
# Parts from neither JLC nor LCSC, as a Digi-Key BOM Manager upload (myLists → BOM Manager → upload; it matches on the
# Digi-Key or manufacturer part number). Adafruit's Digi-Key numbers don't follow its product ids (#3070 is
# 1528-1665-ND), so a number that BOM Manager rejects still
# matches on manufacturer + part number. The generic lines
# have no part number: pick one in BOM Manager or buy them anywhere.
ADA = "Adafruit Industries LLC"
OTHER = [  # (per board, description, manufacturer, manufacturer part number, Digi-Key part number, reference, note)
    (1, "XIAO RP2040", "Seeed Technology Co., Ltd", "102010428", "1597-102010428-ND", "M1",
     "Soldered flat on its pads by hand (castellated edge)"),
    (1, "RFM69HCW radio breakout, 915 MHz", ADA, "3070", "1528-1665-ND", "M2", "Soldered onto the J4/J5 SMD headers JLC places"),
    (1, "MiniBoost 5V @ 1A (TPS61023)", ADA, "4654", "1528-4654-ND", "M3", "Soldered onto the J6 SMD header JLC places"),
    (1, "3W NeoPixel RGB LED on aluminum board", ADA, "4544", "1528-4544-ND", "LED1",
     "Wired to J2 (5V, DI, GND) with its own leads; DO-end leads clipped"),
    (3, "AA holder, 1 cell, PC pins", "Keystone Electronics", "2460", "36-2460-ND", "BT1-BT3",
     "Hand-soldered on the bottom (its pins use the inner ends of the holder slots). SKIP if JLC solders the "
     "MYOUNG holders (-tht BOM/CPL)"),
    (4, "Screw, M3 x 4 mm", "", "", "", "H4-H7", "LED board into the SMT standoffs"),
    (1, "Antenna wire, solid core ~22 AWG, 78 mm", "", "", "", "M2 ANT", "Quarter-wave for 915 MHz; cut from any spool"),
    (2, "Header pin, 0.1 in, male (1x2)", "", "", "", "J3", "Optional: bench power 3-5 V"),
    (3, "AA cell, NiMH (alkaline also works)", "", "", "", "BT1-BT3", "Optional: batteries"),
]
HAND_CHECK = "C1 (+ pad), D1 (cathode band), U1 / Q1 / Q2 (pin 1), J6 (pin 1 = Vin; stagger must match the footprint)"


def mm(v):
    return round(pcbnew.ToMM(v), 4)


def header_line(board, des, ref, pads, part, lcsc):
    fp = board.FindFootprintByReference(ref)
    pp = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
    pts = [(pcbnew.ToMM(pp[n].x), -pcbnew.ToMM(pp[n].y)) for n in pads]       # y up
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2                    # bounding-box centre = header centre
    last = pts[2 * ((len(pts) - 1) // 2)]                                        # last pin on pin 1's side
    dx, dy = last[0] - pts[0][0], last[1] - pts[0][1]
    rot = math.degrees(math.atan2(dy, dx))                                       # row direction, pin 1 -> pin n
    # R2 at 0 deg (y up): pin 1's offset from the row is -y. Rotate that by rot and compare with the real pad 1.
    ox, oy = math.sin(math.radians(rot)), -math.cos(math.radians(rot))
    off = (pts[0][0] - cx) * ox + (pts[0][1] - cy) * oy
    if off < 0:                                                                  # pad 1 on the other side
        if len(pads) % 2 == 0:
            raise SystemExit(f"{des}: footprint stagger is the R1 style; an R2 header would swap pins")
        rot += 180                                                               # odd count: same pads turned round
    return dict(des=des, val=part, fp=f"SMD staggered header 1x{len(pads)} P2.54", lcsc=lcsc,
                x=round(cx, 4), y=round(cy, 4), rot=round(rot % 360, 2), side="Top")


def write_jlc(out, base, suffix, place):
    groups = {}
    for p in place:
        groups.setdefault((p["lcsc"], p["val"], p["fp"]), []).append(p["des"])
    with open(os.path.join(out, f"{base}-jlc-bom{suffix}.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (lcsc, val, fpn), des in sorted(groups.items(), key=lambda g: g[1][0]):
            w.writerow([val, ",".join(des), fpn, lcsc])
    with open(os.path.join(out, f"{base}-jlc-cpl{suffix}.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for p in sorted(place, key=lambda p: p["des"]):
            w.writerow([p["des"], f'{p["x"]:.4f}mm', f'{p["y"]:.4f}mm', p["side"], p["rot"]])
    sides = sorted({p["side"] for p in place})
    print(f"JLC{suffix or ' (one-sided)'}: {len(place)} placements in {len(groups)} BOM lines, {'+'.join(sides)}"
          + (f"; through-hole: {', '.join(p['des'] for p in place if p.get('tht'))}" if any(p.get('tht') for p in place) else ""))


def main(pcb):
    board = pcbnew.LoadBoard(pcb)
    out = os.path.dirname(os.path.abspath(pcb))
    base = os.path.splitext(os.path.basename(pcb))[0]
    place, hand, bottom = [], [], []
    for fp in sorted(board.GetFootprints(), key=lambda f: (f.GetReference()[0], len(f.GetReference()), f.GetReference())):
        ref = fp.GetReference()
        lcsc = next((f.GetText() for f in fp.GetFields() if f.GetName() == "LCSC"), "").strip()
        side = "Bottom" if fp.IsFlipped() else "Top"
        if ref in HAND:
            hand.append((ref, fp.GetValue(), HAND[ref], ""))
            continue
        if not lcsc:
            continue                                   # test points, jumpers, plain holes: copper only
        pos = fp.GetPosition()
        line = dict(des=ref, val=fp.GetValue(), fp=fp.GetFPID().GetLibItemName().wx_str(), lcsc=lcsc,
                    x=mm(pos.x), y=-mm(pos.y), rot=round(((180 - fp.GetOrientationDegrees() if side == "Bottom" else
                                                           fp.GetOrientationDegrees()) + ROT_FIX.get(ref, 0)) % 360, 2),
                    side=side, tht=bool(fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE))
        if fp.IsExcludedFromBOM() or fp.IsDNP() or side == "Bottom":
            hand.append((ref, fp.GetValue(), fp.GetFPID().GetLibItemName().wx_str(), lcsc))
            if side == "Bottom" and not (fp.IsExcludedFromBOM() or fp.IsDNP()):
                bottom.append(line)
            continue
        place.append(line)
    place += [header_line(board, *h) for h in HEADERS]

    if any(not p["tht"] for p in bottom):
        raise SystemExit(f"bottom SMD parts would make it a two-sided assembly: {[p['des'] for p in bottom if not p['tht']]}")
    write_jlc(out, base, "", place)
    write_jlc(out, base, "-tht", place + bottom)        # option: JLC also solders the through-hole AA holders
    with open(os.path.join(out, f"{base}-hand-fit.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Value", "Part / note", "LCSC (order loose)"])
        for row in hand:
            w.writerow(row)
    # Loose parts to order from LCSC (same part numbers as JLC), for BOARDS boards: upload to LCSC's BOM tool.
    loose = {}
    for ref, val, note, lcsc in hand:
        if lcsc and not ref.startswith("BT"):     # AA holders: JLC (-tht set) or Keystone 2460 from Digi-Key
            q, desc, refs = loose.get(lcsc, (0, f"{val} ({note})", []))
            loose[lcsc] = (q + 1, desc, refs + [ref])
    for lcsc, (per, desc) in LOOSE_EXTRA.items():
        loose.setdefault(lcsc, (per, desc, []))
    lpath = os.path.join(out, f"{base}-lcsc-loose.csv")
    if not loose:                                  # nothing to buy from LCSC: no file
        if os.path.exists(lpath):
            os.remove(lpath)
    else:
        with open(lpath, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["LCSC Part Number", "Quantity", "Per board", "Designator", "Description"])
            for lcsc, (per, desc, refs) in loose.items():
                w.writerow([lcsc, per * BOARDS, per, ",".join(refs), desc])
    # Everything else to buy (Digi-Key BOM Manager format), for BOARDS boards
    with open(os.path.join(out, f"{base}-other-parts.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Digi-Key Part Number", "Manufacturer", "Manufacturer Part Number", "Quantity",
                    "Customer Reference", "Description", "Note"])
        for per, desc, mfr, mpn, dk, ref, note in OTHER:
            w.writerow([dk, mfr, mpn, per * BOARDS, ref, desc, f"{per} per board. {note}"])
    print(f"hand-fit (one-sided order) {len(hand)}: "
          f"{', '.join(r[0] for r in hand)}")
    print(f"  check polarity in JLC's placement preview: {HAND_CHECK}")


if __name__ == "__main__":
    main(sys.argv[1])
