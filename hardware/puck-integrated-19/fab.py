#!/usr/bin/env python3
"""JLCPCB order files for the NeoPuck Pro - integrated 19-pixel board: ./kpy fab.py

Writes fab/: a copy of the board (zones refilled), DRC report, Gerbers + drill files and their zip (upload to JLC's
PCB quote), and the assembly files (upload with "PCB Assembly", top side):
  puck-integrated-19-jlc-bom.csv / -jlc-cpl.csv   every top-side part with an LCSC field (the radio and the
                                                  19 WS2812B included)
  puck-integrated-19-hand-fit.csv                 parts JLC doesn't place (AA holders, antenna wire, headers)
  puck-integrated-19-lcsc-cart.csv                the hand-fit parts that have an LCSC number (the AA holders),
                                                  for BOARDS boards (default 5): upload to LCSC's BOM tool. JLC
                                                  won't ship loose parts with an assembly order (customs), so the
                                                  holders you solder yourself come as a separate LCSC order.
and the variant in which JLC solders the three AA holders too (through-hole, bottom; Gerbers unchanged):
  puck-integrated-19-holders-jlc-bom.csv / -holders-jlc-cpl.csv / -holders-hand-fit.csv
Same layers, drill and CPL conventions as hardware/carrier/variant.py + jlc_bom.py.

CPL: mm, X = page x, Y = -page y. Rotation = KiCad's (top side), plus ROT_FIX where JLC's library model has another
zero angle (found for the carrier's SOT-23 parts). Parts not yet checked in JLC's placement preview are listed in
CHECK: look at each one's pin 1 / polarity there before ordering. The rotation doesn't change the price.
"""
import csv, os, shutil, subprocess, zipfile
import pcbnew
HOLDER_REFS = ("BT1", "BT2", "BT3")
from kicad_env import KICAD_CLI

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "puck-integrated-19.kicad_pcb")
PRO = os.path.join(HERE, "puck-integrated-19.kicad_pro")
OUT = os.path.join(HERE, "fab")
BASE = "puck-integrated-19"
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
ACCEPTED_DRC = ("courtyards_overlap",     # test-pad rows at 2.54 mm (clip row, INA260 logic row, VIN+/VIN-)
                "silk_over_copper",       # holder outlines across pads: the Gerbers clip silk at pads
                "silk_edge_clearance",    # holder outlines past the round edge (bottom silk)
                "silk_overlap",           # outer pixels' "1" pin marks touch the inner pixels' outlines (cosmetic)
                "lib_footprint_mismatch") # J4: its header outline moved off the silk on purpose (gen_board.py)
ROT_FIX = {"U1": 180, "Q1": 180, "Q2": 180,   # as the carrier (SOT-23 / SOT-23-5, checked in JLC's preview 2026-12-06)
           # found in JLC's preview for this board 2026-12-16 ("rotate 90 clockwise" = -90 in JLC's CCW angles)
           "U3": 270, "U4": 180, "U5": 270, "U6": 270, "U7": 270,
           # Pixels: no fix for the SK6812-B (C5380881), confirmed in JLC's preview 2026-12-23. With the old 270 fix its "VDD"
           # label one corner clockwise of the silk "1" (and its pin-1/GND triangle one corner clockwise of the GND pad),
           # so 270 + 90 = 0. (The XL-5050RGBC-WS2812B C2843785 and WS2812B-B/T C2761795 models needed 270: put it back
           # if the pixel changes again.)
           }
# Parts whose JLC model is centered on its pads, not on KiCad's footprint origin: the CPL gives the pads' bounding-box
# center. J1 (HRO TYPE-C-31-M-12): KiCad's origin sits 1.5 mm toward the mouth, so JLC showed it hanging off the edge.
PAD_CENTER = {"J1"}
# Checked in JLC's preview 2026-12-23: LED1-LED19 (SK6812-B, no rotation fix), U2, U7, Y1, SW3/SW4, D3. Add any part
# that moves or is new here until it has been looked at.
CHECK = ""
HAND = {  # not placed by JLC: what goes there
    "BT1": "AA holder (MYOUNG BH-AA-A5BJ012, LCSC C5290180, or Keystone 2460), hand-soldered on the bottom",
    "BT2": "AA holder, as BT1", "BT3": "AA holder, as BT1",
    "J4": "optional 1x3 0.1 in header or wires: LED OUT to a second 19-pixel ring (two-sided orb)",
    "J3": "optional 1x2 0.1 in header: bench power 3-5 V",
    "TP17": "78 mm antenna wire (~22 AWG solid), soldered in the hole",
}


def mm(v):
    return round(pcbnew.ToMM(v), 4)


def board_files():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    gerb = os.path.join(OUT, "gerbers")
    os.makedirs(gerb)
    pcb_out = os.path.join(OUT, BASE + ".kicad_pcb")
    board = pcbnew.LoadBoard(PCB)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    shutil.copy(PRO, os.path.join(OUT, BASE + ".kicad_pro"))
    with open(os.path.join(OUT, "fp-lib-table"), "w") as f:   # the project's library, seen from fab/
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "puck-integrated")(type "KiCad")'
                '(uri "${KIPRJMOD}/../puck-integrated.pretty")(options "")(descr ""))\n)\n')
    board.Save(pcb_out)

    drc = os.path.join(OUT, BASE + "-drc.txt")
    subprocess.run([KICAD_CLI, "pcb", "drc", "-o", drc, pcb_out], check=True, capture_output=True)
    kinds = [l.split("]")[0][1:] for l in open(drc) if l.startswith("[")]
    unconnected = next((l for l in open(drc) if "unconnected pads" in l), "").strip()
    subprocess.run([KICAD_CLI, "pcb", "export", "gerbers", "-o", gerb + "/", "--layers", LAYERS,
                    "--no-x2", "--subtract-soldermask", pcb_out], check=True, capture_output=True)
    subprocess.run([KICAD_CLI, "pcb", "export", "drill", "-o", gerb + "/", "--format", "excellon",
                    "--excellon-units", "mm", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2",
                    pcb_out], check=True, capture_output=True)
    zpath = os.path.join(OUT, BASE + "-gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gerb)):
            z.write(os.path.join(gerb, f), f)
    bad = sorted(set(k for k in kinds if k not in ACCEPTED_DRC))
    print(f"gerbers: {len(os.listdir(gerb))} files -> fab/{os.path.basename(zpath)}; DRC {len(kinds)} "
          f"({', '.join(sorted(set(kinds))) or 'none'}); {unconnected}")
    if bad:
        print(f"  !! DRC problems beyond the accepted ones: {bad} (see fab/{os.path.basename(drc)})")
    return pcb_out, not bad


def assembly_files(pcb_out, holders=False):
    """holders: JLC also fits BT1-BT3 (through-hole, body on the bottom); files get a -holders suffix."""
    tag = "-holders" if holders else ""
    hand_refs = {r: v for r, v in HAND.items() if not (holders and r in HOLDER_REFS)}
    board = pcbnew.LoadBoard(pcb_out)
    place, hand = [], []
    for fp in sorted(board.GetFootprints(), key=lambda f: (f.GetReference()[0], len(f.GetReference()), f.GetReference())):
        ref = fp.GetReference()
        lcsc = next((f.GetText() for f in fp.GetFields() if f.GetName() == "LCSC"), "").strip()
        if ref in hand_refs:
            hand.append((ref, fp.GetValue(), hand_refs[ref], lcsc))
            continue
        if not lcsc or fp.IsExcludedFromBOM() or fp.IsDNP():
            continue                                 # test points, jumpers, mounting holes: copper only
        side = "Bottom" if fp.IsFlipped() else "Top"
        if side == "Bottom" and ref not in HOLDER_REFS:
            raise SystemExit(f"{ref} is on the bottom: that would make it a two-sided assembly")
        pos = fp.GetPosition()
        if ref in PAD_CENTER:
            xs = [p.GetPosition().x for p in fp.Pads()]; ys = [p.GetPosition().y for p in fp.Pads()]
            pos = pcbnew.VECTOR2I((min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2)
        place.append(dict(des=ref, val=fp.GetValue(), fp=fp.GetFPID().GetLibItemName().wx_str(), lcsc=lcsc,
                          x=mm(pos.x), y=-mm(pos.y), side=side,   # bottom: 180 - KiCad's angle, as the carrier (hardware/carrier/jlc_bom.py)
                          rot=round(((180 - fp.GetOrientationDegrees() if side == "Bottom" else fp.GetOrientationDegrees())
                                     + ROT_FIX.get(ref, 0)) % 360, 2)))
    groups = {}   # one line per LCSC part, as JLC merges them (SW3 BOOT + SW4 RESET are the same switch)
    for p in place:
        key = next((k for k in groups if k[0] == p["lcsc"]), None) or (p["lcsc"], p["val"], p["fp"])
        if p["val"] not in key[1].split(" / "):
            groups[(key[0], key[1] + " / " + p["val"], key[2])] = groups.pop(key); key = (key[0], key[1] + " / " + p["val"], key[2])
        groups.setdefault(key, []).append(p["des"])
    with open(os.path.join(OUT, BASE + tag + "-jlc-bom.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (lcsc, val, fpn), des in sorted(groups.items(), key=lambda g: g[1][0]):
            w.writerow([val, ",".join(des), fpn, lcsc])
    with open(os.path.join(OUT, BASE + tag + "-jlc-cpl.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for p in sorted(place, key=lambda p: p["des"]):
            w.writerow([p["des"], f'{p["x"]:.4f}mm', f'{p["y"]:.4f}mm', p["side"], p["rot"]])
    with open(os.path.join(OUT, BASE + tag + "-hand-fit.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Value", "Part / note", "LCSC (order loose)"])
        w.writerows(hand)
    if not holders:
        boards = int(os.environ.get("BOARDS", "5"))
        cart = {}
        for ref, val, note, lcsc in hand:
            if lcsc:
                cart.setdefault(lcsc, []).append(ref)
        with open(os.path.join(OUT, BASE + "-lcsc-cart.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Quantity", "LCSC Part Number", "Designator", "Comment"])
            for lcsc, refs in sorted(cart.items()):
                w.writerow([len(refs) * boards, lcsc, ",".join(refs), f"{len(refs)} per board x {boards} boards"])
        print(f"  LCSC cart (hand-soldered parts, {boards} boards): "
              f"{', '.join(f'{len(r) * boards} x {l}' for l, r in sorted(cart.items())) or 'none'}")
    sides = "top + through-hole AA holders on the bottom" if holders else "one-sided, top"
    print(f"JLC{tag} ({sides}): {len(place)} placements in {len(groups)} BOM lines; hand-fit: "
          f"{', '.join(r[0] for r in hand)}")
    if CHECK:
        print(f"  check in JLC's placement preview: {CHECK}")


if __name__ == "__main__":
    pcb_out, ok = board_files()
    assembly_files(pcb_out)
    assembly_files(pcb_out, holders=True)
    print("  holders variant: BT1-BT3 sit where they did on the 3W board, checked in JLC's preview 2026-12-16 "
          "(pin 1 = + = peg end, centered)")
    raise SystemExit(0 if ok else 1)
