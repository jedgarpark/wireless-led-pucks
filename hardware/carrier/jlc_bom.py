#!/usr/bin/env python3
"""JLCPCB assembly files for one variant board: BOM + CPL (top side only), plus a list of the parts to hand-fit.

Run by variant.py on fab/<variant>/puck-carrier-<variant>.kicad_pcb (KiCad's Python: ./kpy jlc_bom.py <pcb>).

JLC places: every top-side footprint with an LCSC field that isn't excluded from the BOM / DNP, plus the SMD pin
headers under the two hand-fitted modules (J4, J5 under M2 RFM69; J6 under M3 MiniBoost). Those headers are pads of
the module footprints, not footprints of their own, so their BOM/CPL lines are made here from the pad positions.
Bottom-side parts (SW1, SW2, the AA holders) are hand-soldered: listed in the hand-fit file with LCSC numbers so
they can be ordered loose. Keeps the order one-sided. For comparison quotes, -2side files add the bottom SMD switches
and -2side-tht files also the through-hole AA holders.

CPL coordinates: mm, X = page x, Y = -page y (the Gerbers' frame), rotation = KiCad's (CCW). JLC shows every part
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
    "M1": "QT Py RP2040 (Adafruit #4900) on 0.1\" headers, or XIAO RP2040 soldered flat (LCSC C22184628)",
    "M2": "Adafruit RFM69HCW breakout #3070 (915 MHz), soldered onto J4/J5",
    "M3": "Adafruit MiniBoost 5V #4654, soldered onto J6",
    "LED1": "Adafruit 3W NeoPixel #4544: wires to J2, M3x4 screws into H4-H7",
    "J2": "LED wires (5V, DI, GND)",
    "J3": "optional 1x2 0.1\" header: bench power 3-5 V",
}
BOARDS = int(os.environ.get("BOARDS", "5"))       # boards in the order: loose-part quantities (BOARDS=10 ./kpy ...)
LOOSE_EXTRA = {  # loose parts that aren't footprints with an LCSC field: per board, description
    "C22184628": (1, "Seeed XIAO RP2040 102010428, M1: OPTIONAL, only if fitting XIAOs instead of QT Pys"),
}
# Rotation added to KiCad's angle where JLC's library model has another zero angle. Found in JLC's placement preview
# (2026-12-06 order): the SOT-23 / SOT-23-5 parts came out 180 deg off; on the bottom (two-sided sets), SW2 180 deg
# and SW1 +50 deg (JLC's viewer shows bottom-side rotation mirrored: a turn that looks clockwise there is +).
ROT_FIX = {"U1": 180, "Q1": 180, "Q2": 180, "SW1": 50, "SW2": 180}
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
                    x=mm(pos.x), y=-mm(pos.y), rot=round((fp.GetOrientationDegrees() + ROT_FIX.get(ref, 0)) % 360, 2),
                    side=side, tht=bool(fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE))
        if fp.IsExcludedFromBOM() or fp.IsDNP() or side == "Bottom":
            hand.append((ref, fp.GetValue(), fp.GetFPID().GetLibItemName().wx_str(), lcsc))
            if side == "Bottom" and not (fp.IsExcludedFromBOM() or fp.IsDNP()):
                bottom.append(line)
            continue
        place.append(line)
    place += [header_line(board, *h) for h in HEADERS]

    write_jlc(out, base, "", place)
    # Comparison quotes: JLC also places the bottom SMD parts (SW1, SW2), and optionally fits the through-hole AA
    # holders. Bottom-side rotations are KiCad's as seen from the top: check them in JLC's preview like the top ones.
    smd_b = [p for p in bottom if not p["tht"]]
    write_jlc(out, base, "-2side", place + smd_b)
    write_jlc(out, base, "-2side-tht", place + bottom)
    with open(os.path.join(out, f"{base}-hand-fit.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Value", "Part / note", "LCSC (order loose)"])
        for row in hand:
            w.writerow(row)
    # Loose parts to order from LCSC (same part numbers as JLC), for BOARDS boards: upload to LCSC's BOM tool.
    loose = {}
    for ref, val, note, lcsc in hand:
        if lcsc:
            q, desc, refs = loose.get(lcsc, (0, f"{val} ({note})", []))
            loose[lcsc] = (q + 1, desc, refs + [ref])
    for lcsc, (per, desc) in LOOSE_EXTRA.items():
        loose.setdefault(lcsc, (per, desc, []))
    with open(os.path.join(out, f"{base}-lcsc-loose.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["LCSC Part Number", "Quantity", "Per board", "Designator", "Description"])
        for lcsc, (per, desc, refs) in loose.items():
            w.writerow([lcsc, per * BOARDS, per, ",".join(refs), desc])
    print(f"hand-fit (one-sided order) {len(hand)}: "
          f"{', '.join(r[0] for r in hand)}")
    print(f"  check polarity in JLC's placement preview: {HAND_CHECK}")


if __name__ == "__main__":
    main(sys.argv[1])
