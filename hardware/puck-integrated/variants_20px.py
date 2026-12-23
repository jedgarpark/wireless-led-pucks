#!/usr/bin/env python3
"""NeoPuck Pro - integrated, 20-pixel placement studies (not routed): ./kpy variants_20px.py [name ...]

Each study starts from puck-integrated.kicad_pcb, takes off the 3W LED (LED1), its standoffs (H4-H7), its wire pads
(J2), the heat pad and the LED keepouts, strips all tracks and vias (pours left unfilled), and places 20 WS2812B-class
5050 NeoPixels (LED1-LED20, chained in the order listed) each with a 100 nF 0402 cap (C101-C120). Nothing else moves.
Every new part's courtyard is checked against every other part's courtyard, the AA holders' through-hole pads and
screw holes (which come through to the top), and the board edge. Writes variants_20px/<name>.kicad_pcb and a top
render <name>.png. The main board file is never written.
"""
import math, os, subprocess, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kicad_env import KICAD_CLI, KICAD_FP  # noqa: E402

OX, OY = 100.0, 100.0
R_BOARD = 48.5
EDGE = 0.5                      # courtyard to board edge
GAP = 0.1                       # courtyard to courtyard
OUT = os.path.join(HERE, "variants_20px")
LED_FP = ("LED_SMD", "LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm")
CAP_FP = ("Capacitor_SMD", "C_0402_1005Metric")
CAP_OFF = 3.85                  # cap center from the LED center (LED's local -y side, i.e. "above" at rot 0)
REMOVE = {"LED1", "H4", "H5", "H6", "H7", "J2"}
YC = 2.0                        # middle of the free band (electronics above to y -14.4, radio below from y 18.5)


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))


# ------------------------------------------------------------------ the designs: list of (x, y, rot_deg, cap_side)
# cap_side: +1 = cap on the LED's local -y side (above at rot 0), -1 = below. rot turns LED and cap together.
def grid(nx, ny, px, py, yc=YC, cap_rows=None):
    pts = []
    for j in range(ny):
        y = yc + (j - (ny - 1) / 2.0) * py
        xs = [(i - (nx - 1) / 2.0) * px for i in range(nx)]
        if j % 2:
            xs = xs[::-1]                              # serpentine chain order
        side = (cap_rows or {}).get(j, 1)
        pts += [(x, y, 0, side) for x in xs]
    return pts


def rows(counts, px, py, yc=YC, cap_rows=None):
    """Staggered rows (honeycomb-ish): counts per row, top to bottom."""
    pts = []
    n = len(counts)
    for j, c in enumerate(counts):
        y = yc + (j - (n - 1) / 2.0) * py
        xs = [(i - (c - 1) / 2.0) * px for i in range(c)]
        if j % 2:
            xs = xs[::-1]
        side = (cap_rows or {}).get(j, 1)
        pts += [(x, y, 0, side) for x in xs]
    return pts


def ring(n, r, yc=YC, phase=0.0, mode="radial"):
    """n LEDs on a circle. radial: each LED's long side (7.0) along the radius, so the narrow side (5.6) faces its
    neighbours and the cap sits beside it (tightest rings, found by search); tangential: long side along the ring,
    cap outward."""
    pts = []
    for k in range(n):
        a = phase + 360.0 * k / n
        x, y = r * math.cos(math.radians(a)), yc + r * math.sin(math.radians(a))
        pts.append((x, y, a, 1) if mode == "radial" else (x, y, a + 90.0, 1))
    return pts


def rows_at(spec, px):
    """Rows (count, y) centered on x = 0, serpentine order."""
    pts = []
    for j, (c, y) in enumerate(spec):
        xs = [(i - (c - 1) / 2.0) * px for i in range(c)]
        pts += [(x, y, 0, 1) for x in (xs[::-1] if j % 2 else xs)]
    return pts


# Limits (LED 7.0 x 5.6 mm courtyard + its cap above: a 7.1 x 7.3 mm cell): the free band runs from under the
# electronics (LED row with caps at y >= -9.9 below C13/Y1) to above the radio (y <= 15.6 over U7); the AA holders'
# screw holes at x = +/-20.5, y = 0 / +/-19 keep LED centers within |x| <= 14.9 on rows that reach those heights.
YM = 2.85                      # middle of that band

# Radio to the bottom edge (corners 1 mm inside it), its caps and antenna wire pad with it; the SWD/UART/RUN pogo
# row to the lower left, between the AA holder pins and the radio. Frees y -14.4 .. 29 in the middle for rings.
RADIO_Y = 37.5
RADIO_DOWN = {"U7": (0.0, RADIO_Y, 0), "C25": (12.6, RADIO_Y - 1.6, 0), "C26": (12.6, RADIO_Y + 0.4, 0),
              "TP17": (13.8, RADIO_Y + 5.8, 0)}
RADIO_DOWN.update({"TP%d" % (11 + k): (-27.0 + 3.0 * k, 33.0, 0) for k in range(6)})   # 3 mm: 2 mm pads
ANT_KEEPOUT_DOWN = [(10.8, RADIO_Y + 3.0), (18.0, RADIO_Y + 3.0), (18.0, R_BOARD + 1.0), (10.8, R_BOARD + 1.0)]
# Centered rings: the outer ring reaches y -19.8, so the parts below the RP2040 move out of its way.
CENTERED_MOVES = dict(RADIO_DOWN)
CENTERED_MOVES.update({
    "SW3": (35.0, -3.6, 0), "SW4": (35.0, 3.6, 0),            # BOOT / RESET: right edge, where the 3W wire pads were
    "Y1": (-11.5, -25.5, 0), "C12": (-15.0, -25.5, 90),        # crystal + its caps: left of the RP2040 (BOOT's spot)
    "C13": (-11.5, -21.6, 0), "R11": (-8.0, -24.5, 90),
    "C23": (5.2, -21.3, 90),                                   # beside C19 under the QFN
    "D3": (12.5, -24.0, 0), "R14": (12.5, -21.8, 0),           # status LED: RESET's old spot
})
# H: as G, but the RP2040 turned 90 degrees counter-clockwise so its crystal pins (XIN/XOUT, with SWD and RUN) face
# right and its USB/QSPI side faces the flash at the upper left; crystal group right beside XIN/XOUT; status LED at
# the USB-C mouth (seen through the case's USB opening); SWD/UART/RUN pads as through-hole pads (a pogo pin reaches
# them from either side) on 2.54 mm, moved left, away from the radio.
H_MOVES = dict(CENTERED_MOVES)
for k in ("Y1", "C12", "C13", "R11", "C23", "D3", "R14"):
    H_MOVES.pop(k)
H_MOVES.update({
    "U2": (0.0, -27.0, 90),
    "Y1": (9.6, -26.6, 90), "R11": (6.0, -27.6, 0),           # XOUT -> R11 -> crystal; XIN straight across
    "C12": (13.2, -27.6, 90), "C13": (13.2, -24.4, 90),        # load caps on the crystal's far side
    "C16": (5.5, -24.2, 90), "C17": (5.5, -30.6, 90),          # 3V3 caps on that side, opened up for the crystal
    "C23": (9.7, -22.3, 0),                                    # 1V1
    "D3": (6.4, -45.6, 90), "R14": (9.2, -45.0, 90),           # status LED right beside the USB-C receptacle
})
H_MOVES.update({"TP%d" % (11 + k): (-29.5 + 2.54 * k, 30.0, 0) for k in range(6)})
H_SWAP = {"TP%d" % (11 + k): ("TestPoint", "TestPoint_THTPad_D2.0mm_Drill1.0mm") for k in range(6)}
YR = 7.2                       # ring center: middle of y -14.4 .. 29
# 5V / DO / GND through-hole pads on 2.54 mm (a 1 x 3 header, JST or soldered wires) for a second 19-pixel ring on
# another board, for a two-sided orb: DO is the last pixel's data out. Lower right, under the moved maker text.
LED_OUT_PADS = dict(ref="J4", value="LED OUT", lib="Connector_PinHeader_2.54mm", fp="PinHeader_1x03_P2.54mm_Vertical",
                    x=23.46, y=30.6, rot=90, nets=("5V_LED", "/LED_DOUT", "GND"),
                    labels=[("5V", 23.46, 28.7, 0.9), ("DO", 26.0, 28.7, 0.9), ("GND", 28.54, 28.7, 0.9),
                            ("LED OUT", 26.0, 32.6, 0.9)])


# I: as H, but one pogo-clip row at the upper left, near the USB-C, in a straight row turned to run tangent to the
# edge (a 1 x 6, 2.54 mm pogo clip such as Adafruit #5433 comes in from the edge, reach 25 mm): VBUS, D+, D- (on the
# connector side of the ESD chip), GND, BOOT (the button side of R13, so the jig can force the bootloader) and RUN.
# One clip powers a bare board, resets it, puts it in the bootloader, flashes it and reads its USB serial. SWD
# (SWDIO, SWCLK, GND) stays as small SMD pads right beside the RP2040's SWD pins, for wired debugging only; TX/RX
# dropped (USB serial replaces them). The INA260 row is split: VIN+ / VIN- beside JP1 (they carry the pack current
# when it's cut), its logic pads (GND, 3V3, SDA, SCL) to the lower left, clear of the puck-number box.
def tangent_row(n, phi_deg, r, pitch=2.54):
    """n pad centers in a straight row tangent to the circle r at screen angle phi (y down), in order of increasing
    phi, plus the KiCad orientation that turns a footprint's local +x along the row."""
    f = math.radians(phi_deg)
    cx, cy = r * math.cos(f), r * math.sin(f)
    dx, dy = -math.sin(f), math.cos(f)
    pts = [(round(cx + (k - (n - 1) / 2.0) * pitch * dx, 3), round(cy + (k - (n - 1) / 2.0) * pitch * dy, 3))
           for k in range(n)]
    return pts, (270.0 - phi_deg) % 360.0
I_R = 44.6                    # pad centers: 3.9 mm in from the edge
I_CLIP_PHI = 240.0
_clip, I_CLIP_ROT = tangent_row(6, I_CLIP_PHI, I_R)
I_MOVES = dict(H_MOVES)
I_MOVES.update({"TP11": (12.6, -20.4, 0), "TP12": (14.8, -20.4, 0), "TP16": (17.0, -20.4, 0)})   # SWD, small SMD
I_MOVES.update({"TP1": (-15.6, -31.0, 0), "TP2": (-15.6, -28.0, 0)})                  # VIN+ / VIN- beside JP1
_ina, I_INA_ROT = tangent_row(4, 140.0, I_R)        # INA260 logic: lower left, clear of the puck-number box
I_MOVES.update({ref: (x, y, I_INA_ROT) for ref, (x, y) in zip(("TP8", "TP7", "TP9", "TP10"), _ina)})
_inward = (-math.cos(math.radians(140.0)) * 2.3, -math.sin(math.radians(140.0)) * 2.3)
I_CLIP = [dict(ref="TP%d" % (18 + k), value=v, net=n, x=x, y=y, rot=I_CLIP_ROT)
          for k, ((x, y), (v, n)) in enumerate(zip(_clip, [("VBUS", "VBUS"), ("D+", "/USB_DP_C"), ("D-", "/USB_DM_C"),
                                                           ("GND", "GND"), ("BOOT", "/BOOT_R"), ("RUN", "/RUN")]))]
I_SILK = {   # bottom-side INA labels: (text, old x) -> new (x, y)
    ("VIN+", -27.9): (-15.6, -33.0), ("VIN-", -25.36): (-15.6, -26.0),
    ("INA260: cut JP1 (top)", -21.5): (-15.6, -36.4),
}
I_SILK.update({(t, ox): (x + _inward[0], y + _inward[1]) for (t, ox), (x, y) in
               zip((("SCL", -15.2), ("SDA", -17.74), ("3V3", -20.28), ("GND", -22.82)), _ina)})

DESIGNS = {
    "A_grid_tight": dict(pts=grid(5, 4, 7.2, 7.4, yc=YM),
                         note="5 x 4 block at the tightest pitch (7.2 x 7.4 mm): most compact, nearest a single source"),
    "B_grid_spread": dict(pts=grid(5, 4, 7.4, 8.4, yc=YM),
                          note="5 x 4 block opened up to the screw holes and the radio (7.4 x 8.4 mm): fills the band"),
    "C_honeycomb": dict(pts=rows_at([(4, -9.7), (5, -1.7), (6, 6.4), (5, 14.2)], 7.15),
                        note="staggered rows 4-5-6-5 (7.15 mm across): a rounder cluster; the 6-row runs between the "
                             "holder screw holes"),
    "E_rings_1_6_13": dict(pts=[(0.0, YR, 0, 1)] + ring(6, 8.6, yc=YR, phase=-90) + ring(13, 16.1, yc=YR, phase=-90),
                           moves=RADIO_DOWN, ant_keepout=ANT_KEEPOUT_DOWN,
                           note="radio moved to the bottom edge, pogo pads to the lower left; center + 6 + 13 in rings "
                                "(r 8.6 and 16.1 mm)"),
    "G_rings_centered_19": dict(pts=[(0.0, 0.0, 0, 1)] + ring(6, 8.6, yc=0.0, phase=-60) +
                                    ring(12, 16.1, yc=0.0, phase=-75),
                                moves=CENTERED_MOVES, ant_keepout=ANT_KEEPOUT_DOWN,
                                texts={"BOOT": (35.0, -7.6), "RESET": (35.0, 7.6)},
                                note="19 pixels centered on the board: center + 6 (r 8.6) + 12 (r 16.1, symmetric, "
                                     "gaps at 3 and 9 o'clock for the holder screw holes); radio at the bottom edge, "
                                     "BOOT/RESET to the right edge, crystal and status LED beside the RP2040"),
    "H_rings_centered_19_v2": dict(pts=[(0.0, 0.0, 0, 1)] + ring(6, 8.6, yc=0.0, phase=-60) +
                                       ring(12, 16.1, yc=0.0, phase=-75),
                                   moves=H_MOVES, swap=H_SWAP, ant_keepout=ANT_KEEPOUT_DOWN,
                                   texts={"BOOT": (35.0, -7.6), "RESET": (35.0, 7.6),
                                          "JEP Productions": (25.0, 23.6), "NeoPuck-i v0.1 2026": (25.0, 25.8)},
                                   adds=[LED_OUT_PADS], same_row=set(H_SWAP),
                                   note="G with the RP2040 turned 90 deg (crystal beside XIN/XOUT), status LED at the "
                                        "USB-C mouth, SWD/UART/RUN as through-hole pads on 2.54 mm, farther from the radio"),
    "I_rings_19_pogo_top": dict(pts=[(0.0, 0.0, 0, 1)] + ring(6, 8.6, yc=0.0, phase=-60) +
                                    ring(12, 16.1, yc=0.0, phase=-75),
                                moves=I_MOVES, ant_keepout=ANT_KEEPOUT_DOWN, remove={"TP13", "TP14", "TP15"},
                                texts={"BOOT": (35.0, -7.6), "RESET": (35.0, 7.6),
                                       "JEP Productions": (25.0, 23.6), "NeoPuck-i v0.1 2026": (25.0, 25.8)},
                                adds=[LED_OUT_PADS], pads=I_CLIP, silk_moves=I_SILK,
                                same_row={u["ref"] for u in I_CLIP} |
                                         {"TP1", "TP2", "TP7", "TP8", "TP9", "TP10", "TP11", "TP12", "TP16"},
                                note="H with one 1 x 6 pogo-clip row at the upper left, tangent to the edge (VBUS, "
                                     "D+, D-, GND, BOOT, RUN), SWD as small SMD pads beside the RP2040, TX/RX "
                                     "dropped, INA260 logic pads to the lower left, VIN+/VIN- beside JP1"),
    # (6 + 14 with no center pixel needs r 16.8: its outer ring reaches 20.5 mm from the center and always lands on
    #  one of the holder screw holes at (+/-20.5, 0), whichever way it's turned. Not kept.)
    "D_core_satellites": dict(pts=grid(4, 4, 7.3, 7.4, yc=YM) +
                              [(22.6, 9.5, 0, 1), (14.5, 21.6, 0, 1), (-14.5, 22.0, 0, 1), (-22.6, 9.5, 0, 1)],
                              note="4 x 4 core plus 4 outliers in the pockets beside the holder screw holes and the "
                                   "radio: widest spread"),
}


# ------------------------------------------------------------------ geometry helpers
def courtyard_polys(fp):
    """Convex outline(s) of a footprint's courtyard as lists of (x, y) mm in the board frame."""
    layer = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    out = []
    try:
        ps = fp.GetCourtyard(layer)
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            pts = [(pcbnew.ToMM(o.CPoint(k).x) - OX, pcbnew.ToMM(o.CPoint(k).y) - OY) for k in range(o.PointCount())]
            if len(pts) >= 3:
                out.append(hull(pts))
    except Exception:
        pass
    if not out:
        bb = fp.GetBoundingBox(False)
        x0, y0 = pcbnew.ToMM(bb.GetX()) - OX, pcbnew.ToMM(bb.GetY()) - OY
        x1, y1 = x0 + pcbnew.ToMM(bb.GetWidth()), y0 + pcbnew.ToMM(bb.GetHeight())
        out.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    return out


def hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def grow(poly, d):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    out = []
    for x, y in poly:
        r = math.hypot(x - cx, y - cy) or 1.0
        out.append((x + (x - cx) / r * d, y + (y - cy) / r * d))
    return out


def overlap(a, b):
    """Separating-axis test for two convex polygons."""
    for poly in (a, b):
        for i in range(len(poly)):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % len(poly)]
            nx, ny = y2 - y1, x1 - x2
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) <= min(pb) or max(pb) <= min(pa):
                return False
    return True


def circle(cx, cy, r, n=16):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


# ------------------------------------------------------------------ build one design
def build(name, spec):
    board = pcbnew.LoadBoard(os.path.join(HERE, "puck-integrated.kicad_pcb"))
    # Collect everything to take off first, then Delete: in KiCad 10's Python, listing board items again after a
    # Remove() returns untyped objects.
    gone = list(board.GetTracks())
    gone += [fp for fp in board.GetFootprints() if fp.GetReference() in REMOVE | spec.get("remove", set())]
    zones = list(board.Zones())
    gone += [z for z in zones if z.GetZoneName() in ("LED_pad_keepout", "standoff_keepout")]
    for d in board.GetDrawings():          # the 3W LED's outline, heat pad and label (inside 36 x 26 mm); edge kept
        if d.GetLayer() == pcbnew.Edge_Cuts:
            continue
        bb = d.GetBoundingBox()
        x0, y0 = pcbnew.ToMM(bb.GetX()) - OX, pcbnew.ToMM(bb.GetY()) - OY
        x1, y1 = x0 + pcbnew.ToMM(bb.GetWidth()), y0 + pcbnew.ToMM(bb.GetHeight())
        if x0 >= -18.0 and x1 <= 18.0 and y0 >= -13.0 and y1 <= 13.0:
            gone.append(d)
        elif x0 >= 27.0 and y0 >= -13.0 and y1 <= -1.0:   # the wire pads' labels (LED IN / 5V / DI / GND)
            gone.append(d)
    for z in zones:
        if z.GetZoneName() not in ("LED_pad_keepout", "standoff_keepout"):
            z.UnFill()
    if spec.get("ant_keepout"):
        gone += [z for z in zones if z.GetZoneName() == "ANT_keepout"]
    for item in gone:
        board.Delete(item)
    if "U7" in spec.get("moves", {}):            # the radio's loose silkscreen label goes with it
        for d in board.GetDrawings():
            if hasattr(d, "GetText") and d.GetText() == "DL-RFM69HC":
                d.Move(pcbnew.VECTOR2I(0, pcbnew.FromMM(spec["moves"]["U7"][1] - 27.0)))
    for d in board.GetDrawings():                # loose silkscreen labels that follow moved parts
        if hasattr(d, "GetText") and d.GetText() in spec.get("texts", {}) and d.GetLayer() != pcbnew.B_SilkS:
            tx, ty = spec["texts"][d.GetText()]
            d.SetPosition(V(tx, ty))
    for old in [f for f in board.GetFootprints() if f.GetReference() in spec.get("swap", {})]:
        lib, fpname = spec["swap"][old.GetReference()]
        new = pcbnew.FootprintLoad(os.path.join(KICAD_FP, lib + ".pretty"), fpname)
        new.SetReference(old.GetReference()); new.SetValue(old.GetValue())
        new.SetPosition(old.GetPosition())
        nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
        for p in new.Pads():
            if p.GetNumber() in nets:
                p.SetNet(nets[p.GetNumber()])
        new.Value().SetLayer(pcbnew.F_SilkS); new.Value().SetVisible(True)    # the label (SWDIO, ...) on silk
        up = sorted(spec["swap"]).index(old.GetReference()) % 2 == 0    # labels alternate above / below the row
        new.Value().SetPos(new.GetPosition() + pcbnew.VECTOR2I(0, pcbnew.FromMM(-2.0 if up else 2.0)))
        new.Reference().SetVisible(False)
        board.Delete(old)
        board.Add(new)
    for a in spec.get("adds", []):              # new parts: through-hole pads with their nets and silk labels
        fp = pcbnew.FootprintLoad(os.path.join(KICAD_FP, a["lib"] + ".pretty"), a["fp"])
        fp.SetReference(a["ref"]); fp.SetValue(a["value"])
        fp.SetPosition(V(a["x"], a["y"])); fp.SetOrientationDegrees(a["rot"])
        fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        for g in fp.GraphicalItems():              # no header outline (to a comment layer: Remove() breaks KiCad 10's
            if g.GetLayer() == pcbnew.F_SilkS:     # Python wrappers): the pads' own labels mark them
                g.SetLayer(pcbnew.Cmts_User)
        board.Add(fp)
        for pad, netname in zip(sorted(fp.Pads(), key=lambda q: int(q.GetNumber())), a["nets"]):
            net = board.FindNet(netname)
            if net is None:
                net = pcbnew.NETINFO_ITEM(board, netname); board.Add(net)
            pad.SetNet(net)
        for text, tx, ty, size in a["labels"]:
            t = pcbnew.PCB_TEXT(board)
            t.SetText(text); t.SetLayer(pcbnew.F_SilkS); t.SetPosition(V(tx, ty))
            t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
            t.SetTextThickness(pcbnew.FromMM(size * 0.15))
            board.Add(t)
    for u in spec.get("pads", []):               # single through-hole pads in a turned row, labels like the swap's
        fp = pcbnew.FootprintLoad(os.path.join(KICAD_FP, "TestPoint.pretty"), "TestPoint_THTPad_D2.0mm_Drill1.0mm")
        fp.SetReference(u["ref"]); fp.SetValue(u["value"]); fp.SetPosition(V(u["x"], u["y"]))
        fp.Reference().SetVisible(False)
        fp.Value().SetLayer(pcbnew.F_SilkS); fp.Value().SetVisible(True)
        up = spec["pads"].index(u) % 2 == 0
        fp.Value().SetPos(fp.GetPosition() + pcbnew.VECTOR2I(0, pcbnew.FromMM(-2.0 if up else 2.0)))
        fp.SetOrientationDegrees(u["rot"])
        board.Add(fp)
        net = board.FindNet(u["net"])
        for p in fp.Pads():
            p.SetNet(net)
    for d in board.GetDrawings():                # bottom-side labels that follow moved parts, matched by text + old x
        if hasattr(d, "GetText") and d.GetLayer() == pcbnew.B_SilkS:
            for (text, ox), (nx, ny) in spec.get("silk_moves", {}).items():
                if d.GetText() == text and abs(pcbnew.ToMM(d.GetPosition().x) - OX - ox) < 0.05:
                    d.SetPosition(V(nx, ny))
    for fp in board.GetFootprints():
        mv = spec.get("moves", {}).get(fp.GetReference())
        if mv:
            fp.SetPosition(V(mv[0], mv[1])); fp.SetOrientationDegrees(mv[2])
    if spec.get("ant_keepout"):
        z = pcbnew.ZONE(board)
        z.SetLayer(pcbnew.F_Cu); z.SetIsRuleArea(True); z.SetZoneName("ANT_keepout")
        (getattr(z, "SetDoNotAllowZoneFills", None) or z.SetDoNotAllowCopperPour)(True)
        z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
        ol = z.Outline(); ol.NewOutline()
        for x, y in spec["ant_keepout"]:
            ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
        board.Add(z)

    # obstacles: every remaining footprint's courtyard (both sides only where they come through: holder pads/holes)
    obstacles = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if fp.IsFlipped():
            for p in fp.Pads():
                if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                    pos = p.GetPosition()
                    r = max(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) / 2.0 + 0.25
                    obstacles.append(("%s hole" % ref, circle(pcbnew.ToMM(pos.x) - OX, pcbnew.ToMM(pos.y) - OY, r)))
        else:
            for poly in courtyard_polys(fp):
                obstacles.append((ref, poly))

    led_lib = os.path.join(KICAD_FP, LED_FP[0] + ".pretty")
    cap_lib = os.path.join(KICAD_FP, CAP_FP[0] + ".pretty")
    placed, problems = [], []
    for i, (x, y, rot, side) in enumerate(spec["pts"]):
        led = pcbnew.FootprintLoad(led_lib, LED_FP[1])
        led.SetReference("LED%d" % (i + 1)); led.SetValue("WS2812B-B/T")
        led.SetPosition(V(x, y)); led.SetOrientationDegrees(-rot)   # KiCad: positive = counter-clockwise on screen
        led.Reference().SetVisible(False)                      # 40 labels would bury the layout
        board.Add(led)
        a = math.radians(rot)
        lx, ly = 0.0, -CAP_OFF * side                          # cap in the LED's local frame
        cx, cy = x + lx * math.cos(a) - ly * math.sin(a), y + lx * math.sin(a) + ly * math.cos(a)
        cap = pcbnew.FootprintLoad(cap_lib, CAP_FP[1])
        cap.SetReference("C%d" % (101 + i)); cap.SetValue("100nF")
        cap.SetPosition(V(cx, cy)); cap.SetOrientationDegrees(-rot)
        cap.Reference().SetVisible(False)
        board.Add(cap)
        for fp in (led, cap):
            for poly in courtyard_polys(fp):
                placed.append((fp.GetReference(), poly))

    moved = set(spec.get("moves", {})) | {a["ref"] for a in spec.get("adds", [])} | \
            {u["ref"] for u in spec.get("pads", [])}
    moved_polys = [(r, p) for r, p in obstacles if r in moved]
    for i, (ref, poly) in enumerate(moved_polys):
        far = max(math.hypot(px, py) for px, py in poly)
        if far > R_BOARD - EDGE:
            problems.append("%s (moved): %.2f mm past the edge clearance" % (ref, far - (R_BOARD - EDGE)))
        g = grow(poly, GAP)
        for oref, opoly in obstacles:
            row = spec.get("same_row", set())
            if ref in row and oref in row:
                continue
            if oref != ref and (oref not in moved or (oref, opoly) in moved_polys[i + 1:]) and overlap(g, opoly):
                problems.append("%s (moved) hits %s" % (ref, oref))
    for i, (ref, poly) in enumerate(placed):
        far = max(math.hypot(px, py) for px, py in poly)
        if far > R_BOARD - EDGE:
            problems.append("%s: %.2f mm past the edge clearance" % (ref, far - (R_BOARD - EDGE)))
        g = grow(poly, GAP)
        for oref, opoly in obstacles:
            if overlap(g, opoly):
                problems.append("%s hits %s" % (ref, oref))
        for oref, opoly in placed[i + 1:]:
            if oref != ref and overlap(g, opoly):
                problems.append("%s hits %s" % (ref, oref))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".kicad_pcb")
    board.Save(path)
    xs = [p[0] for p in spec["pts"]]; ys = [p[1] for p in spec["pts"]]
    span = "LED centers span %.1f x %.1f mm" % (max(xs) - min(xs), max(ys) - min(ys))
    return path, problems, span


def render(path):
    png = path[:-len(".kicad_pcb")] + ".png"
    subprocess.run([KICAD_CLI, "pcb", "render", "--side", "top", "--width", "1400", "--height", "1400",
                    "--quality", "high", "--background", "opaque", "--zoom", "1.0", "-o", png, path],
                   check=True, capture_output=True)
    return png


if __name__ == "__main__":
    names = sys.argv[1:] or list(DESIGNS)
    norender = os.environ.get("NORENDER")
    bad = 0
    for n in names:
        path, problems, span = build(n, DESIGNS[n])
        print("%s: %s; %s" % (n, DESIGNS[n]["note"], span))
        for p in sorted(set(problems)):
            print("   CLASH", p)
        bad += bool(problems)
        if not problems and not norender:
            print("   ->", render(path))
    sys.exit(1 if bad else 0)
