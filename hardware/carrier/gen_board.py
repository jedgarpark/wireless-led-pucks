#!/usr/bin/env python3
"""Place the carrier PCB (KiCad 10): outline, footprints, nets, pours. Routing is a later step.

Run with KiCad's bundled Python (it has pcbnew):  hardware/carrier/kpy gen_board.py   (KiCad path: kicad_env.py)

Netlist comes from gen_schematic.PARTS (pin number = pad number for every part here).
Coordinates: mm, board center = (0, 0), +y down, top view. Board 97 mm round: the 89 mm layout plus a 4 mm
border for enclosure clearance (2026-12-06; only the edge-mounted power switch and the enclosure holes moved out with the edge),
with a notch in front of the XIAO's USB-C.

Layout (see docs/hardware.md, "Carrier PCB"):
- Bottom: 3 x AA holders lying along x (rows y = -19 / 0 / +19). Their pins (x = +/-27.65) and
  screw holes (x = +/-20.5) come through to the top, so the central band |x| < 18.5 is kept for the
  raised modules; small parts go around them.
- Top, central band: XIAO at the top edge (USB-C at the edge), 3W LED (35 x 25) in the middle on
  4 SMT standoffs, RFM69 breakout at the bottom (signal header in the gap between two holders), antenna toward the edge.
- Top, so JLCPCB places them in a one-sided assembly: slide switch at the left edge (worked from the side), zone
  switch at the lower left near the edge, between two holder pin rows (set from the top with a small screwdriver).
- Bottom, besides the holders: only the SDA/SCL cut jumpers (copper, nothing to place).
- MiniBoost upper right, header just above the top holder; power FETs, battery sense and INA260 points upper left; LED wire pads
  with strain relief at the right edge (the wires run under the board past the holder ends).
"""
import math, os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gen_schematic import PARTS, sym_uuid  # noqa: E402

from kicad_env import KICAD_CLI, KICAD_FP
OX, OY = 100.0, 100.0            # board center on the KiCad page
R_BOARD = 48.5             # 97 mm: 89 mm layout + 4 mm border (parts placed for 44.5)

def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))

def edge_angle(x, y):
    """Rotation for an edge-mounted part whose actuator is +y in its footprint, pointing outward at (x, y)."""
    phi = math.degrees(math.atan2(y, x))
    return 90 - phi

# Battery holders: row y, which side pad 1 (+, the peg end) is on, top view. Series chain GND-BT1-BT2-BT3-PACK+:
#   BT3 (top row): + left = PACK+ near the switch; - right -> BT2 + right (CELL23)
#   BT2 (middle):  + right, - left -> BT1 + left (CELL12)
#   BT1 (bottom):  + left, - right = GND
# Rows 19 mm apart: 2.4 mm between holders. Through-board obstacles this leaves on the top side: pins at
# x = +/-27.65 and screw holes at x = +/-20.5 on each row, and the holder pegs at (-27.65, -11.9),
# (27.65, -7.1), (-27.65, 26.1). The bottom is free outside |x| > 30 (holder ends): the LED wire strain
# reliefs run their wires there.
ROW = 19.0
HOLDERS = {"BT3": (-ROW, "left"), "BT2": (0.0, "right"), "BT1": (ROW, "left")}

LED_CY = 0.0                      # 3W LED board (35 x 25, y -12.5..12.5): centered on the board
LED_HX, LED_HY = 14.0, 10.7       # its M3 holes (28.0 x 21.4 pattern)

# (x, y, rotation_deg, side). Module origins: XIAO = its lower-left corner; RFM69 / MiniBoost = pin 1.
PLACE = {
    "M1": (-8.9, -21.6, 0, "F"),            # XIAO: x -8.9..8.9, y -42.6..-21.6, USB-C lip at the top edge
    # RFM69 below the centered LED, turned 270 so its antenna corner is at the bottom edge (ANT pad ~(9.9, 34.8)):
    # module x -14.6..14.6, y 15.0..40.4 (1.5 mm clear of the LED's screw heads, which sit higher than the module's
    # underside); 9-pin header (signals) a column at x -12.07, 5-pin (support) at x 13.34.
    # SMD headers: no holes, so the joints can sit over BT1 on the other side.
    "M2": (-12.065, 17.286, 270, "F"),
    # MiniBoost header across the board just above the top holder (y -28.8), body hanging over BT3 (it is on the
    # other side): x 19.0..30.4, y -31.3..-13.6
    "M3": (28.0, -28.8, 180, "F"),
    "H4": (-LED_HX, LED_CY - LED_HY, 0, "F"), "H5": (LED_HX, LED_CY - LED_HY, 0, "F"),
    "H6": (-LED_HX, LED_CY + LED_HY, 0, "F"), "H7": (LED_HX, LED_CY + LED_HY, 0, "F"),
    # enclosure holes: set below (hole_at), on their original bearings, out near the edge
    # 3W LED wire pads (DI end) with feed-through strain relief, past the right end of the holders: pads in a row
    # along x, relief holes 12.6 mm away; the wire runs under the board outside the holders. (DO-end leads: clipped.)
    "J2": (32.5, -5.3, 0, "F"),
    # upper left, beside the XIAO: switch at the edge (SW1, below), power FETs, gate pull-up, battery sense,
    # INA cut jumper and the INA260 hookup points (VIN+/VIN-, SDA/SCL, 3V3/GND)
    "Q1": (-26.5, -24.5, 0, "F"), "Q2": (-21.5, -24.5, 0, "F"), "R4": (-25.5, -28.0, 0, "F"),
    "R1": (-15.5, -24.0, 0, "F"), "R2": (-15.5, -26.0, 0, "F"), "C3": (-15.5, -28.0, 0, "F"),
    "JP1": (-21.0, -28.0, 0, "F"),
    "J3": (-31.5, -27.6, 0, "F"),      # bench power header (PACK+, GND; pin 1 is also the PACK test point), past BT3's end
    # INA260 hookup row, 2.54 mm pitch, in INA260 order: VIN+ VIN- GND 3V3 SDA SCL (labels vertical above)
    "TP1": (-24.0, -31.5, 0, "F"), "TP2": (-21.46, -31.5, 0, "F"), "TP10": (-18.92, -31.5, 0, "F"),
    "TP9": (-16.38, -31.5, 0, "F"), "TP7": (-13.84, -31.5, 0, "F"), "TP8": (-11.3, -31.5, 0, "F"),
    # Zone switch on TOP (JLC places it with the rest), lower left near the edge (~8 o'clock), between the BT2 and
    # BT1 pin rows (their slots reach y +/-1.5 and 17.5..20.5): courtyard x -38.55..-27.45, y 7.85..16.15, r <= 41.8
    "SW2": (-33.0, 12.0, 0, "F"),
    # BOTTOM, under the XIAO between the two columns kept clear for the QT Py header holes (variant.py): the
    # SDA/SCL cut jumpers (zone bits 4 and 8), copper only
    "JP2": (3.0, -37.45, 0, "B"), "JP3": (-3.0, -37.45, 0, "B"),
    # above the MiniBoost: diode to VSYS, VSYS cap
    "D1": (15.0, -36.5, 0, "F"), "C4": (11.5, -40.0, 0, "F"), "TP5": (20.5, -35.5, 0, "F"),
    # right band: level shifter, its cap, data resistor, test points; 5 V bulk cap lower right
    "C1": (33.5, 13.8, 0, "F"),          # 5 V bulk cap, below the J2 relief holes
    "U1": (24.0, -10.3, 0, "F"), "C2": (24.0, -7.3, 0, "F"), "R3": (29.6, -10.5, 90, "F"),
    "TP6": (24.0, -4.0, 0, "F"), "TP4": (29.0, -3.8, 0, "F"),
}
# Enclosure holes: centers at r = R_BOARD - 5.5 (M3, 3.2 mm: ~3.9 mm of board outside the hole), on the bearings
# of the original 89 mm layout (roughly 90/130/140 deg apart). Moved out 4 mm with the border (2026-12-06).
R_HOLE = R_BOARD - 5.5
def hole_at(x, y):
    a = math.atan2(y, x)
    return (round(R_HOLE * math.cos(a), 3), round(R_HOLE * math.sin(a), 3), 0, "F")
PLACE.update({"H1": hole_at(34.0, -18.5), "H2": hole_at(20.4, 31.5), "H3": hole_at(-37.0, -5.0)})

# USB-C notch: the XIAO's USB-C (centered at x 0, module edge y -42.6) sits ~6 mm in from the 97 mm edge, so a
# cable's plug body would hit the board; a notch in front of it lets the plug in. Inner corners: the mill's radius.
NOTCH_W, NOTCH_Y = 16.0, -42.9          # 16 mm wide (room for chunky plug bodies), back to 0.3 mm short of the XIAO's edge
NOTCH_X = NOTCH_W / 2
NOTCH_EDGE_Y = -math.sqrt(R_BOARD ** 2 - NOTCH_X ** 2)

# Slide switch: TOP, at the left edge past the end of the top holder, worked from the side; it sits by the BT3 + pin
# (PACK+). (It was on the bottom, where the holder corners (r 40.6) limited it to about 200-212 deg.)
SW1_R, SW1_DEG = R_BOARD - 2.85, 205.0   # mounting tabs >= EDGE_CLEAR from the edge (actuator out past it)
SW1_AT = (SW1_R * math.cos(math.radians(SW1_DEG)), SW1_R * math.sin(math.radians(SW1_DEG)))

EDGE_CLEAR = 0.5           # copper to board edge (as set in the .kicad_pro)

# XIAO pad columns (bottom copper of the QT Py-hole variant) plus 0.5 mm: pads 2.75 x 2 at x 0.835 / 17.0 and
# y -18.12..-2.88 in the footprint, which is placed at PLACE["M1"].
QTPY_KEEP = 0.5
def qtpy_columns():
    x = PLACE["M1"][0]
    return [(x + px - 1.375 - QTPY_KEEP, x + px + 1.375 + QTPY_KEEP) for px in (0.835, 17.0)]
QTPY_Y = (PLACE["M1"][1] - 18.12 - 1.0 - QTPY_KEEP, PLACE["M1"][1] - 2.88 + 1.0 + QTPY_KEEP)

def schematic_nets():
    """{(ref, pad): net name} from the schematic's own netlist, so board nets match it exactly."""
    import re, subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "n.net")
        subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", out, os.path.join(HERE, "puck-carrier.kicad_sch")],
                       check=True, capture_output=True)
        text = open(out).read()
    nets = {}
    text = text[text.index("(nets"):]             # KiCad 9 writes one line per node, KiCad 10 one per field
    starts = list(re.finditer(r'\(net\s+\(code\s+"?\d+"?\)\s+\(name\s+"([^"]*)"\)', text))
    for i, m in enumerate(starts):
        block = text[m.end():starts[i + 1].start() if i + 1 < len(starts) else len(text)]
        for node in re.finditer(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', block):
            nets[(node.group(1), node.group(2))] = m.group(1)
    if not nets:
        raise SystemExit("no nets parsed from the schematic netlist (format changed?)")
    return nets

def load(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(HERE, "puck-carrier.pretty") if lib == "puck-carrier" else os.path.join(KICAD_FP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit(f"footprint not found: {fpid}")
    return fp

def shape(board, kind, layer, width=0.1):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(kind)
    s.SetLayer(layer)
    s.SetWidth(pcbnew.FromMM(width))
    return s

def circle_poly(r, n=96):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]

def add_zone(board, net, layer, pts, priority=0, rule_area=False, name="", no_tracks=False, no_vias=False, no_pour=True, layers=("F", "B")):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    if rule_area:
        z.SetIsRuleArea(True)
        (getattr(z, "SetDoNotAllowZoneFills", None) or z.SetDoNotAllowCopperPour)(no_pour)
        z.SetDoNotAllowTracks(no_tracks)
        z.SetDoNotAllowVias(no_vias)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        if "F" in layers: ls.AddLayer(pcbnew.F_Cu)
        if "B" in layers: ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls)
    else:
        z.SetNet(net)
        z.SetMinThickness(pcbnew.FromMM(0.25))
        z.SetLocalClearance(pcbnew.FromMM(0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)   # solid to SMD pads, reliefs on through-hole
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)   # no floating copper
    z.SetAssignedPriority(priority)
    if name:
        z.SetZoneName(name)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
    board.Add(z)
    return z

# Net classes (written into the .kicad_pro, where KiCad keeps them). Widths: battery/boost/LED current up to ~0.6 A.
NETCLASSES = {
    "Power":  dict(track_width=0.8, clearance=0.25, via_diameter=0.8, via_drill=0.4,
                   nets=["GND", "PACK+", "CELL12", "CELL23", "SW_S", "VBAT_SW", "VBOOST_IN", "5V_LED"]),
    "Supply": dict(track_width=0.5, clearance=0.2, via_diameter=0.6, via_drill=0.3, nets=["VSYS", "3V3"]),
}

POWER_NETS = ("GND", "5V_LED", "VSYS", "3V3")   # power symbols in the schematic: global names, no "/" prefix

def net_name(n):
    return n if n in POWER_NETS else "/" + n

def write_netclasses():
    import json, copy
    path = os.path.join(HERE, "puck-carrier.kicad_pro")
    d = json.load(open(path))
    ns = d.setdefault("net_settings", {})
    classes = ns.get("classes") or []
    default = next(c for c in classes if c["name"] == "Default")
    default.update(track_width=0.25, clearance=0.2, via_diameter=0.6, via_drill=0.3)
    out, patterns = [default], []
    for i, (name, cfg) in enumerate(NETCLASSES.items()):
        c = copy.deepcopy(default)
        c.update({k: v for k, v in cfg.items() if k != "nets"}, name=name, priority=i)
        out.append(c)
        patterns += [{"netclass": name, "pattern": net_name(n)} for n in cfg["nets"]]
    ns["classes"], ns["netclass_patterns"] = out, patterns
    # Holes inside another part's courtyard: here always a part on the other side (LED standoffs and the
    # MiniBoost header over the bottom holders), which KiCad 10 flags by default. Off, as in KiCad 9.
    sev = d.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rule_severities", {})
    sev.update(pth_inside_courtyard="ignore", npth_inside_courtyard="ignore")
    # KiCad 10 lists the root schematic(s) here and fills an empty list in on open, re-saving the file.
    # Write the entry it would write, so opening the project leaves the file unchanged.
    d.setdefault("schematic", {})["top_level_sheets"] = [
        {"filename": "puck-carrier.kicad_sch", "name": "puck-carrier",
         "uuid": "00000000-0000-0000-0000-000000000000"}]
    # The rest of the file is KiCad's own defaults (schematic, ERC, ...), committed as KiCad 10 saves
    # them and kept as loaded; written the way KiCad writes it (trailing newline) so opening KiCad
    # leaves the file unchanged.
    with open(path, "w") as f:
        f.write(json.dumps(d, indent=2) + "\n")

# ---------------------------------------------------------------------------------------------
# Silkscreen

BRAND = ("JEP Productions", "NeoPuck v0.1 2026")
NO_LABEL = ("M", "H", "BT", "LED", "JP", "SW")   # modules carry pin labels; holes, holders need none; jumpers, switches have notes
SOLID_GND = ("TP10", "M2", "J3")                 # GND pins that get solid pour connections
INA_ROW = ("TP1", "TP2", "TP10", "TP9", "TP7", "TP8")
LABELS = [  # (text, x, y, side, size): board-level notes
    ("5V", 32.5, -7.9, "F", 0.8), ("DI", 37.1, -7.9, "F", 0.8), ("GND", 41.7, -7.9, "F", 0.8),   # J2 wire pads
    ("LED IN", 37.1, -10.0, "F", 0.8),
    ("ZONE", -33.0, 4.4, "F", 1.0), ("0-F = 1-16", -33.0, 6.2, "F", 0.8),      # above the dial (top)
    ("SCL", -3.0, -39.5, "B", 0.8), ("SDA", 3.0, -39.5, "B", 0.8),           # cut jumpers JP3 / JP2 (zone bits)           # rotary switch reads 0-15; zones are 1-16
    ("+", -29.4, -27.6, "F", 1.0), ("-", -29.4, -25.06, "F", 1.0), ("3-5V", -31.5, -23.1, "F", 0.8),  # J3 bench power
    ("MiniBoost", 24.5, -23.5, "F", 1.0), ("RFM69", 0.0, 22.0, "F", 1.2),    # inside the module outlines
    ("ANT: 78 mm wire", 7.0, 41.6, "F", 0.8),                 # 1/4 wave at 915 MHz, soldered to the breakout
    ("INA260: cut JP1", -15.5, -37.0, "F", 0.8),               # beside the INA test-point row
    ("#", -20.3, 30.9, "B", 1.0),                              # write-in puck number box (drawn below)
    ("JLCJLCJLCJLC", 0.0, 4.0, "B", 0.8),                      # tells JLC where to print its order number (under BT2)
]
BRAND_TOP = BRAND + ("TOP",)
BRAND_BOT = BRAND + ("BOTTOM", "3xAA NiMH or alkaline")
# Radio band note (bottom, behind the antenna corner: no copper, not under a holder). 915 MHz parts are for the
# Americas; 433 MHz regions need the 433 MHz RFM69HCW breakout, a longer 1/4-wave wire and FREQ_HZ in PuckProtocol.
RADIO_BOT = (("RADIO: RFM69HCW", 0.9), ("915 MHz, 78 mm ANT", 0.8), ("433 MHz regions:", 0.8),
             ("433 MHz module", 0.8), ("+ 165 mm ANT", 0.8), ("+ set FREQ_HZ", 0.8))
RADIO_AT = (10.0, 30.0, 1.6)                                    # x, first-line y, line pitch
NUMBER_BOX = (-19.0, 28.8, -28.0, 33.0)                        # bottom, below BT1: x0, y0, x1, y1

def text(board, s, x, y, side, size, thick=None, bold=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(V(x, y))
    t.SetLayer(pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    t.SetTextThickness(pcbnew.FromMM(thick or max(0.15, size * 0.15)))
    if side == "B":
        t.SetMirrored(True)
    board.Add(t)
    return t

def silkscreen(board):
    """Board notes, then every footprint's label placed by trying spots around the part until one is clear of
    pads, holes, silk and the other labels. Test points show their function (value) instead of TPn."""
    for i, line in enumerate(BRAND_TOP):
        text(board, line, 25.2, 22.4 + 2.2 * i, "F", 1.2 if i == 0 else 1.0)     # top: right of the RFM69
    for i, line in enumerate(BRAND_BOT):
        text(board, line, -8.0, 30.0 + 2.1 * i, "B", (1.2, 1.0, 0.9, 0.8)[i])    # bottom: below BT1
    for s_, x, y, side, size in LABELS:
        text(board, s_, x, y, side, size)
    for i, (line, size) in enumerate(RADIO_BOT):
        text(board, line, RADIO_AT[0], RADIO_AT[1] + RADIO_AT[2] * i, "B", size)

    def seg(x0, y0, x1, y1, layer, w=0.2):
        g = shape(board, pcbnew.SHAPE_T_SEGMENT, layer, w)
        g.SetStart(V(x0, y0)); g.SetEnd(V(x1, y1)); board.Add(g)

    # Battery polarity on top, beside each holder pin (holders are on the bottom; pad 1 is +).
    for ref in HOLDERS:
        for pad in board.FindFootprintByReference(ref).Pads():
            if pad.GetNumber() in ("1", "2"):
                x = pcbnew.ToMM(pad.GetPosition().x) - OX; y = pcbnew.ToMM(pad.GetPosition().y) - OY
                text(board, "+" if pad.GetNumber() == "1" else "-", x - math.copysign(3.3, x), y, "F", 1.4)   # inboard of the slot

    # Power switch ON arrow (top), inboard of SW1, parallel to the edge. The slider joins pin 2 (common) to the
    # pin on its own side, so ON (gate to GND, pin 1) is the actuator pushed toward pin 1.
    sw = board.FindFootprintByReference("SW1")
    pp = {p.GetNumber(): p.GetPosition() for p in sw.Pads() if p.GetNumber()}
    dx, dy = pcbnew.ToMM(pp["1"].x - pp["3"].x), pcbnew.ToMM(pp["1"].y - pp["3"].y)
    n = math.hypot(dx, dy); dx, dy = dx / n, dy / n
    cx, cy = SW1_AT[0] + 4.6 * math.cos(math.radians(SW1_DEG + 180)), SW1_AT[1] + 4.6 * math.sin(math.radians(SW1_DEG + 180))
    x0, y0, x1, y1 = cx - 1.8 * dx, cy - 1.8 * dy, cx + 1.8 * dx, cy + 1.8 * dy
    seg(x0, y0, x1, y1, pcbnew.F_SilkS)
    for a in (150, -150):
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        seg(x1, y1, x1 + 1.0 * (dx * c - dy * s_), y1 + 1.0 * (dx * s_ + dy * c), pcbnew.F_SilkS)
    text(board, "ON", x1 + 1.6 * dx - 0.9 * dy, y1 + 1.6 * dy + 0.9 * dx, "F", 1.0)

    bx0, by0, bx1, by1 = NUMBER_BOX
    for a, b, c, d in ((bx0, by0, bx1, by0), (bx1, by0, bx1, by1), (bx1, by1, bx0, by1), (bx0, by1, bx0, by0)):
        seg(a, b, c, d, pcbnew.B_SilkS, 0.2)

    def inflate(bb, mm):
        bb = pcbnew.BOX2I(bb.GetPosition(), bb.GetSize()); bb.Inflate(pcbnew.FromMM(mm)); return bb

    obstacles = {"F": [], "B": []}
    for fp in board.GetFootprints():
        side = "B" if fp.IsFlipped() else "F"
        for pad in fp.Pads():
            sides = ("F", "B") if pad.HasHole() else (side,)
            for sd in sides:
                obstacles[sd].append(inflate(pad.GetBoundingBox(), 0.25))
        for g in fp.GraphicalItems():
            if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                obstacles["B" if g.GetLayer() == pcbnew.B_SilkS else "F"].append(inflate(g.GetBoundingBox(), 0.15))
    for d in board.GetDrawings():
        if d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            obstacles["B" if d.GetLayer() == pcbnew.B_SilkS else "F"].append(inflate(d.GetBoundingBox(), 0.15))

    for x0, x1 in qtpy_columns():                 # bottom pads of the QT Py-hole variant (variant.py)
        obstacles["B"].append(pcbnew.BOX2I(V(x0, QTPY_Y[0]), pcbnew.VECTOR2I(pcbnew.FromMM(x1 - x0), pcbnew.FromMM(QTPY_Y[1] - QTPY_Y[0]))))

    def free(bb, side):
        for corner in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()),
                       (bb.GetLeft(), bb.GetBottom()), (bb.GetRight(), bb.GetBottom())):
            if math.hypot(pcbnew.ToMM(corner[0]) - OX, pcbnew.ToMM(corner[1]) - OY) > R_BOARD - 0.8:
                return False
        return not any(bb.Intersects(o) for o in obstacles[side])

    unplaced = []
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        ref = fp.GetReference()
        side = "B" if fp.IsFlipped() else "F"
        silk, fab = (pcbnew.B_SilkS, pcbnew.B_Fab) if side == "B" else (pcbnew.F_SilkS, pcbnew.F_Fab)
        reff, valf = fp.Reference(), fp.Value()
        valf.SetLayer(fab)
        if ref.startswith(NO_LABEL):
            reff.SetVisible(False)
            continue
        label = reff
        if ref.startswith("TP"):                      # show the function, not the number
            reff.SetVisible(False); valf.SetLayer(silk); valf.SetVisible(True); label = valf
        label.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.8), pcbnew.FromMM(0.8)))
        label.SetTextThickness(pcbnew.FromMM(0.15))
        label.SetTextAngleDegrees(0)
        label.SetKeepUpright(True)
        if ref in INA_ROW:                            # fixed: vertical label straight above the pad
            label.SetTextAngleDegrees(90)
            pos = fp.GetPosition()
            label.SetPosition(pcbnew.VECTOR2I(pos.x, pos.y - pcbnew.FromMM(1.2) - label.GetBoundingBox().GetHeight() // 2))
            obstacles[side].append(inflate(label.GetBoundingBox(), 0.1))
            continue
        xs, ys = [], []
        for p in fp.Pads():
            q = p.GetBoundingBox()
            xs += [q.GetLeft(), q.GetRight()]; ys += [q.GetTop(), q.GetBottom()]
        c = pcbnew.VECTOR2I((min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2)
        hw, hh = pcbnew.ToMM(max(xs) - min(xs)) / 2, pcbnew.ToMM(max(ys) - min(ys)) / 2
        cands = []
        for gap in (0.4, 0.9, 1.6, 2.4):
            cands += [(0, 0, -(hh + gap + 0.4)), (0, 0, hh + gap + 0.4), (0, -(hw + gap + 1.2), 0), (0, hw + gap + 1.2, 0),
                      (0, -(hw + gap + 1.0), -(hh + gap)), (0, hw + gap + 1.0, -(hh + gap)),
                      (0, -(hw + gap + 1.0), hh + gap), (0, hw + gap + 1.0, hh + gap)]
        for gap in (0.4, 0.9, 1.6):                   # tight spots: vertical label beside the part
            cands += [(90, -(hw + gap + 0.5), 0), (90, hw + gap + 0.5, 0)]
        for ang, dx, dy in cands:
            label.SetTextAngleDegrees(ang)
            label.SetPosition(pcbnew.VECTOR2I(c.x + pcbnew.FromMM(dx), c.y + pcbnew.FromMM(dy)))
            bb = inflate(label.GetBoundingBox(), 0.1)
            if free(bb, side):
                obstacles[side].append(bb)
                break
        else:
            unplaced.append(ref)
            label.SetVisible(False)
    if unplaced:
        print("labels hidden (no clear spot):", ", ".join(unplaced))

def main():
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    ds.m_TrackMinWidth = pcbnew.FromMM(0.15)
    ds.m_MinClearance = pcbnew.FromMM(0.15)
    ds.m_ViasMinSize = pcbnew.FromMM(0.5)
    ds.m_MinThroughDrill = pcbnew.FromMM(0.3)
    ds.m_CopperEdgeClearance = pcbnew.FromMM(EDGE_CLEAR)
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetTrackWidth(pcbnew.FromMM(0.25)); nc.SetClearance(pcbnew.FromMM(0.2))
    nc.SetViaDiameter(pcbnew.FromMM(0.6)); nc.SetViaDrill(pcbnew.FromMM(0.3))

    padnet = schematic_nets()
    for name in sorted(set(padnet.values())):
        board.Add(pcbnew.NETINFO_ITEM(board, name))

    for ref, (lib, sym), value, fpid, lcsc, pinnets, _pos in PARTS:
        if ref.startswith("#"):
            continue
        fp = load(fpid)
        fp.SetReference(ref)
        fp.SetValue(value)
        if ref.startswith(("TP", "JP", "J")) or (ref.startswith("H") and not lcsc):
            fp.SetExcludedFromBOM(True)               # as the schematic symbol (gen_schematic.py, in_bom)
        if lcsc:                                      # part number for the JLCPCB BOM: a hidden field
            fp.SetField("LCSC", lcsc)
            f = next(x for x in fp.GetFields() if x.GetName() == "LCSC")
            f.SetVisible(False); f.SetLayer(pcbnew.B_Fab if PLACE.get(ref, (0, 0, 0, "F"))[3] == "B" else pcbnew.F_Fab)
        fp.SetFPID(pcbnew.LIB_ID(*fpid.split(":")))
        fp.SetPath(pcbnew.KIID_PATH("/" + sym_uuid(ref)))
        fp.SetSheetname("/"); fp.SetSheetfile("puck-carrier.kicad_sch")
        board.Add(fp)
        if ref in HOLDERS:
            y, plus = HOLDERS[ref]
            # Footprint pad 1 (+) is at -x. On the bottom (flipped left-right) it lands at +x for rotation 0.
            fp.SetPosition(V(0, y))
            fp.Flip(V(0, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientationDegrees(180 if plus == "right" else 0)   # flipped: rotation 0 puts pad 1 at -x
        elif ref == "SW1":
            x, y = SW1_AT
            fp.SetPosition(V(x, y)); fp.SetOrientationDegrees(edge_angle(x, y))   # top: actuator out at (x, y)
        else:
            if ref not in PLACE:
                raise SystemExit(f"no placement for {ref}")
            x, y, rot, side = PLACE[ref]
            fp.SetPosition(V(x, y)); fp.SetOrientationDegrees(rot)
            if side == "B":
                fp.Flip(V(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        for pad in fp.Pads():
            n = padnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(board.FindNet(n))
        if ref in SOLID_GND:                          # thermal spokes get starved by nearby tracks: solid instead
            fp.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)


    # the 3W NeoPixel itself, for the 3D view only (board-only footprint: no pads, not in BOM / placement)
    led = load("puck-carrier:Adafruit_NeoPixel_3W_4544_3D")
    led.SetReference("LED1"); led.SetValue("3W NeoPixel #4544")
    led.Reference().SetVisible(False); led.Value().SetVisible(False)
    led.SetFPID(pcbnew.LIB_ID("puck-carrier", "Adafruit_NeoPixel_3W_4544_3D"))
    led.SetPosition(V(0, LED_CY))
    board.Add(led)

    # outline: circle with the USB-C notch at the top (arc the long way round + three straight sides)
    e = shape(board, pcbnew.SHAPE_T_ARC, pcbnew.Edge_Cuts, 0.1)
    e.SetArcGeometry(V(NOTCH_X, NOTCH_EDGE_Y), V(0, R_BOARD), V(-NOTCH_X, NOTCH_EDGE_Y)); board.Add(e)
    for (x1, y1), (x2, y2) in (((-NOTCH_X, NOTCH_EDGE_Y), (-NOTCH_X, NOTCH_Y)), ((-NOTCH_X, NOTCH_Y), (NOTCH_X, NOTCH_Y)),
                               ((NOTCH_X, NOTCH_Y), (NOTCH_X, NOTCH_EDGE_Y))):
        l = shape(board, pcbnew.SHAPE_T_SEGMENT, pcbnew.Edge_Cuts, 0.1)
        l.SetStart(V(x1, y1)); l.SetEnd(V(x2, y2)); board.Add(l)

    # 3W LED outline (35 x 25, center 0,-3.5) on silk + fab, and an exposed-copper (no mask) pad for thermal tape
    r = shape(board, pcbnew.SHAPE_T_RECT, pcbnew.F_Fab, 0.1)
    r.SetStart(V(-17.5, LED_CY - 12.5)); r.SetEnd(V(17.5, LED_CY + 12.5)); board.Add(r)
    for (x1, y1, x2, y2) in ((-10.0, -12.5, 10.0, -12.5), (-10.0, 12.5, 10.0, 12.5),
                             (-17.5, -6.5, -17.5, 6.5), (17.5, -6.5, 17.5, 6.5)):   # silk: edges between the standoffs
        l = shape(board, pcbnew.SHAPE_T_SEGMENT, pcbnew.F_SilkS, 0.15)
        l.SetStart(V(x1, LED_CY + y1)); l.SetEnd(V(x2, LED_CY + y2)); board.Add(l)
    m = shape(board, pcbnew.SHAPE_T_RECT, pcbnew.F_Mask, 0)
    m.SetFilled(True); m.SetStart(V(-10.5, LED_CY - 8.5)); m.SetEnd(V(10.5, LED_CY + 8.5)); board.Add(m)
    t = pcbnew.PCB_TEXT(board)
    t.SetText("3W LED"); t.SetPosition(V(0, LED_CY + 10.8)); t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.2), pcbnew.FromMM(1.2))); t.SetTextThickness(pcbnew.FromMM(0.18))
    board.Add(t)

    silkscreen(board)

    # pours: GND on both layers (heat spreader under the LED too); antenna keepout
    gnd = board.FindNet("GND")
    ring = circle_poly(R_BOARD - 0.4)
    add_zone(board, gnd, pcbnew.F_Cu, ring, 0, name="GND_top")
    add_zone(board, gnd, pcbnew.B_Cu, ring, 0, name="GND_bottom")
    # RFM69 antenna corner (bottom right of the breakout, ANT pad near -8.9, 31.5): no pour, both layers
    add_zone(board, None, pcbnew.F_Cu, [(3.0, 25.0), (17.0, 25.0), (17.0, R_BOARD + 1.0), (3.0, R_BOARD + 1.0)], rule_area=True, name="ANT_keepout")

    # pre-route: U1 pad 1 (OE, tied to GND) sits between its data pins, where the pour can't reach once routed:
    # a stub straight out past the pad row and a via to the bottom pour, locked so the router keeps it
    u1 = board.FindFootprintByReference("U1")
    p1 = next(p for p in u1.Pads() if p.GetNumber() == "1")
    q = p1.GetPosition(); c = u1.GetPosition()
    vy = q.y - pcbnew.FromMM(1.5) if q.y < c.y else q.y + pcbnew.FromMM(1.5)
    end = pcbnew.VECTOR2I(q.x, vy)
    t = pcbnew.PCB_TRACK(board); t.SetStart(q); t.SetEnd(end); t.SetWidth(pcbnew.FromMM(0.3))
    t.SetLayer(pcbnew.F_Cu); t.SetNet(p1.GetNet()); t.SetLocked(True); board.Add(t)
    v = pcbnew.PCB_VIA(board); v.SetPosition(end); v.SetWidth(pcbnew.FromMM(0.6)); v.SetDrill(pcbnew.FromMM(0.3))
    v.SetNet(p1.GetNet()); v.SetLocked(True); board.Add(v)

    # routing keepouts (top copper only, the pours still fill them):
    # - under the 3W LED's exposed-copper heat pad (no mask there): no tracks, no vias
    m = 1.0
    add_zone(board, None, pcbnew.F_Cu, [(-10.5 - m, LED_CY - 8.5 - m), (10.5 + m, LED_CY - 8.5 - m),
             (10.5 + m, LED_CY + 8.5 + m), (-10.5 - m, LED_CY + 8.5 + m)], rule_area=True, name="LED_pad_keepout",
             no_tracks=True, no_vias=True, no_pour=False, layers=("F",))
    # - under the XIAO between its pad rows (its own bottom test pads): no tracks on top, no vias
    xa, xb, ya, yb = PLACE["M1"][0] + 2.6, PLACE["M1"][0] + 17.8 - 2.6, PLACE["M1"][1] - 21.0, PLACE["M1"][1]
    add_zone(board, None, pcbnew.F_Cu, [(xa, ya), (xb, ya), (xb, yb), (xa, yb)], rule_area=True, name="XIAO_keepout",
             no_tracks=True, no_vias=True, no_pour=False, layers=("F",))
    # - bottom copper behind the XIAO pad columns: nothing at all, so the "qtpy" variant (variant.py) can give
    #   those pads plated holes and bottom copper without touching any track, via or pour. Same routing for both.
    for x0, x1 in qtpy_columns():
        add_zone(board, None, pcbnew.B_Cu, [(x0, QTPY_Y[0]), (x1, QTPY_Y[0]), (x1, QTPY_Y[1]), (x0, QTPY_Y[1])],
                 rule_area=True, name="QTPY_holes_keepout", no_tracks=True, no_vias=True, no_pour=True, layers=("B",))

    # - a ring along the edge, both layers: no tracks or vias within EDGE_CLEAR + 0.15 mm of the edge (Freerouting
    #   doesn't take the board's edge clearance from the DSN)
    z = add_zone(board, None, pcbnew.F_Cu, circle_poly(R_BOARD + 1.0), rule_area=True, name="edge_keepout",
                 no_tracks=True, no_vias=True, no_pour=False)
    ol = z.Outline(); ol.NewHole()
    for x, y in circle_poly(R_BOARD - EDGE_CLEAR - 0.15):
        ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y), 0, 0)

    # - around the USB-C notch, both layers: no tracks or vias near its edges (same reason)
    c = EDGE_CLEAR + 0.15
    add_zone(board, None, pcbnew.F_Cu, [(-NOTCH_X - c, -R_BOARD - 1.0), (NOTCH_X + c, -R_BOARD - 1.0),
             (NOTCH_X + c, NOTCH_Y + c), (-NOTCH_X - c, NOTCH_Y + c)], rule_area=True, name="notch_keepout",
             no_tracks=True, no_vias=True, no_pour=False)

    out = os.path.join(HERE, "puck-carrier.kicad_pcb")
    board.Save(out)
    write_netclasses()
    print("saved", out, "footprints:", len(board.GetFootprints()))

if __name__ == "__main__":
    main()
