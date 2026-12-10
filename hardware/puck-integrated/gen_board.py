#!/usr/bin/env python3
"""Place the integrated puck PCB (KiCad 10): outline, footprints, nets, pours. Routing: route.py (Freerouting).

Run with KiCad's bundled Python (it has pcbnew):  hardware/puck-integrated/kpy gen_board.py

A separate design from the carrier (hardware/carrier/ is not touched). Netlist from gen_schematic.PARTS via the
schematic's own netlist export. Coordinates: mm, board center = (0, 0), +y down, top view. 97 mm round, as the carrier,
so the enclosure, battery holders, 3W LED mount, zone switch, slide switch and LED wire pads all stay where they were.

Layout (see docs/hardware.md, "Integrated puck PCB"):
- Bottom: the same 3 x AA holders (rows y = -19 / 0 / +19). Their pins (x = +/-27.65) and screw holes (x = +/-20.5)
  come through to the top.
- Top, middle: 3W LED (35 x 25) on 4 SMT standoffs, exposed-copper heat pad under it, as on the carrier.
- Top band above the LED: USB-C at the top edge (no notch: the receptacle sits at the edge), RP2040 under it with the
  QSPI flash to the upper left and the crystal below, decoupling around the QFN; power switch FETs, battery sense, INA
  cut jumper and the INA260 test row upper left; TPS61023 boost upper right; LDO and the VSYS diodes between.
- Top band below the LED: the bare RFM69HCW module, its antenna (U.FL or a wire pad) toward the bottom edge, and the
  SWD / UART / RUN pogo row.
- Sides: zone switch lower left, LED wire pads + data buffer right, 1000 uF cap lower right (as on the carrier).
"""
import math, os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gen_schematic import PARTS, sym_uuid  # noqa: E402

from kicad_env import KICAD_CLI, KICAD_FP
OX, OY = 100.0, 100.0            # board center on the KiCad page
R_BOARD = 48.5                   # 97 mm, as the carrier
PROJECT = "puck-integrated"

def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))

def edge_angle(x, y):
    """Rotation for an edge-mounted part whose actuator is +y in its footprint, pointing outward at (x, y)."""
    phi = math.degrees(math.atan2(y, x))
    return 90 - phi

# Battery holders exactly as on the carrier: row y, which side pad 1 (+) is on, top view.
ROW = 19.0
HOLDERS = {"BT3": (-ROW, "left"), "BT2": (0.0, "right"), "BT1": (ROW, "left")}

LED_CY = 0.0
LED_HX, LED_HY = 14.0, 10.7       # 3W LED M3 holes (28.0 x 21.4 pattern)

# (x, y, rotation_deg, side)
PLACE = {
    # ---- USB-C at the top edge, mouth outward (footprint mouth is +y: turned 180)
    "J1": (0.0, -44.8, 180, "F"),
    "U6": (1.6, -36.9, 0, "F"), "R9": (2.1, -33.4, 90, "F"), "R10": (3.7, -33.4, 90, "F"),
    "R7": (5.6, -37.4, 90, "F"), "R8": (-1.6, -36.4, 90, "F"),        # CC1 pad is on the right with the mouth up
    # ---- RP2040 + flash + crystal
    "U2": (0.0, -27.0, 0, "F"),
    "C14": (-5.5, -29.4, 90, "F"), "C15": (-5.5, -25.6, 90, "F"), "C16": (5.5, -24.6, 90, "F"), "C17": (5.5, -28.4, 90, "F"),
    "C18": (-2.6, -21.3, 0, "F"), "C19": (2.8, -21.3, 0, "F"), "C20": (-5.7, -21.9, 90, "F"),
    "C21": (7.9, -31.4, 0, "F"), "C22": (7.9, -33.2, 0, "F"), "C23": (3.6, -18.4, 0, "F"), "C24": (-3.4, -33.0, 90, "F"),
    "Y1": (-3.2, -18.0, 0, "F"), "C12": (-6.6, -18.0, 90, "F"), "C13": (-3.2, -15.2, 0, "F"), "R11": (0.4, -19.2, 90, "F"),
    "R12": (7.2, -22.4, 90, "F"),
    "U3": (-8.9, -36.4, 0, "F"), "C11": (-8.9, -40.6, 0, "F"), "R13": (-7.6, -31.6, 90, "F"),
    "SW3": (-12.6, -27.2, 0, "F"),          # BOOT
    "SW4": (13.0, -26.0, 0, "F"),           # MODE
    "D3": (9.6, -19.8, 0, "F"), "R14": (9.6, -17.6, 0, "F"),
    # ---- power switch, battery sense, INA cut + test row (upper left, as the carrier)
    "J3": (-31.5, -27.6, 0, "F"),
    "Q1": (-26.5, -24.5, 0, "F"), "Q2": (-21.5, -24.5, 0, "F"), "R4": (-25.5, -28.0, 0, "F"),
    "JP1": (-23.6, -31.6, 0, "F"),
    "R1": (-19.6, -30.4, 0, "F"), "R2": (-19.6, -32.2, 0, "F"), "C3": (-19.6, -34.0, 0, "F"),
    # INA260 hookup row, 2.54 mm pitch, in INA260 order: VIN+ VIN- GND 3V3 SDA SCL
    "TP1": (-27.9, -37.6, 0, "F"), "TP2": (-25.36, -37.6, 0, "F"), "TP10": (-22.82, -37.6, 0, "F"),
    "TP9": (-20.28, -37.6, 0, "F"), "TP7": (-17.74, -37.6, 0, "F"), "TP8": (-15.2, -37.6, 0, "F"),
    # ---- logic supply: VSYS diodes, LDO
    "D1": (11.2, -37.4, 0, "F"), "D2": (11.2, -41.0, 0, "F"), "U5": (16.0, -33.6, 0, "F"),
    "C4": (12.0, -33.8, 90, "F"), "C9": (16.0, -30.6, 0, "F"), "C10": (19.6, -33.6, 90, "F"), "TP5": (18.2, -38.6, 0, "F"),
    # ---- TPS61023 boost (upper right, where the MiniBoost was)
    "U4": (25.2, -28.6, 0, "F"), "C5": (21.8, -26.8, 90, "F"), "C6": (21.8, -30.0, 90, "F"), "L1": (25.2, -34.0, 0, "F"),
    "C7": (29.6, -25.4, 90, "F"), "C8": (29.6, -29.4, 90, "F"), "R5": (29.4, -32.4, 0, "F"), "R6": (29.4, -34.2, 0, "F"),
    "TP4": (33.0, -31.0, 0, "F"),
    # ---- radio module below the LED, antenna toward the bottom edge
    "U7": (0.0, 27.0, 0, "F"), "C25": (12.6, 25.4, 0, "F"), "C26": (12.6, 27.4, 0, "F"),
    "J4": (9.5, 38.8, 0, "F"), "TP17": (15.0, 40.0, 0, "F"),
    # SWD / UART / RUN pogo row (2.54 mm pitch)
    "TP11": (-16.5, 41.0, 0, "F"), "TP12": (-13.96, 41.0, 0, "F"), "TP13": (-11.42, 41.0, 0, "F"),
    "TP14": (-8.88, 41.0, 0, "F"), "TP15": (-6.34, 41.0, 0, "F"), "TP16": (-3.8, 41.0, 0, "F"),
    # ---- LED data + wire pads + bulk cap (as the carrier)
    "U1": (24.0, -10.3, 0, "F"), "C2": (24.0, -7.3, 0, "F"), "R3": (29.6, -10.5, 90, "F"), "TP6": (24.0, -4.0, 0, "F"),
    "J2": (32.5, -5.3, 0, "F"), "C1": (33.5, 13.8, 0, "F"),
    # ---- zone switch (as the carrier)
    "SW2": (-33.0, 12.0, 0, "F"),
    # ---- LED standoffs
    "H4": (-LED_HX, LED_CY - LED_HY, 0, "F"), "H5": (LED_HX, LED_CY - LED_HY, 0, "F"),
    "H6": (-LED_HX, LED_CY + LED_HY, 0, "F"), "H7": (LED_HX, LED_CY + LED_HY, 0, "F"),
}
R_HOLE = R_BOARD - 5.5
def hole_at(x, y):
    a = math.atan2(y, x)
    return (round(R_HOLE * math.cos(a), 3), round(R_HOLE * math.sin(a), 3), 0, "F")
PLACE.update({"H1": hole_at(34.0, -18.5), "H2": hole_at(20.4, 31.5), "H3": hole_at(-37.0, -5.0)})

SW1_R, SW1_DEG = R_BOARD - 2.85, 205.0
SW1_AT = (SW1_R * math.cos(math.radians(SW1_DEG)), SW1_R * math.sin(math.radians(SW1_DEG)))

EDGE_CLEAR = 0.5

# antenna wire pad: no pour around it or under the wire's first few mm
ANT_KEEPOUT = [(12.2, 37.0), (20.0, 37.0), (20.0, R_BOARD + 1.0), (12.2, R_BOARD + 1.0)]

def schematic_nets():
    """{(ref, pad): net name} from the schematic's own netlist, so board nets match it exactly."""
    import re, subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "n.net")
        subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", out, os.path.join(HERE, "puck-integrated.kicad_sch")],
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
    path = os.path.join(HERE, "puck-integrated.pretty") if lib == "puck-integrated" else os.path.join(KICAD_FP, lib + ".pretty")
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
                   nets=["PACK+", "CELL12", "CELL23", "SW_S", "VBAT_SW"]),
    # boost loop and LED supply: up to ~1.4 A peaks in, ~0.6 A out; narrower so it can reach the SOT-563 pins
    "Boost":  dict(track_width=0.45, clearance=0.15, via_diameter=0.8, via_drill=0.4, nets=["VBOOST_IN", "BST_SW", "5V_LED"]),
    "Supply": dict(track_width=0.4, clearance=0.2, via_diameter=0.6, via_drill=0.3, nets=["VSYS", "VBUS"]),
}

POWER_NETS = ("GND", "5V_LED", "VSYS", "3V3", "1V1", "VBUS")   # power symbols in the schematic: global names, no "/" prefix

def net_name(n):
    return n if n in POWER_NETS else "/" + n

def write_netclasses():
    import json, copy
    path = os.path.join(HERE, "puck-integrated.kicad_pro")
    d = json.load(open(path))
    ns = d.setdefault("net_settings", {})
    classes = ns.get("classes") or []
    default = next(c for c in classes if c["name"] == "Default")
    default.update(track_width=0.2, clearance=0.15, via_diameter=0.6, via_drill=0.3)   # fits the RP2040 QFN (0.4 mm pitch)
    out, patterns = [default], []
    for i, (name, cfg) in enumerate(NETCLASSES.items()):
        c = copy.deepcopy(default)
        c.update({k: v for k, v in cfg.items() if k != "nets"}, name=name, priority=i)
        out.append(c)
        patterns += [{"netclass": name, "pattern": net_name(n)} for n in cfg["nets"]]
    ns["classes"], ns["netclass_patterns"] = out, patterns
    # Holes inside another part's courtyard: here always a part on the other side (LED standoffs over the bottom
    # holders), which KiCad 10 flags by default. Off, as in KiCad 9.
    sev = d.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rule_severities", {})
    sev.update(pth_inside_courtyard="ignore", npth_inside_courtyard="ignore")
    # KiCad 10 lists the root schematic(s) here and fills an empty list in on open, re-saving the file.
    # Write the entry it would write, so opening the project leaves the file unchanged.
    d.setdefault("schematic", {})["top_level_sheets"] = [
        {"filename": "puck-integrated.kicad_sch", "name": "puck-integrated",
         "uuid": "00000000-0000-0000-0000-000000000000"}]
    # The rest of the file is KiCad's own defaults (schematic, ERC, ...), committed as KiCad 10 saves
    # them and kept as loaded; written the way KiCad writes it (trailing newline) so opening KiCad
    # leaves the file unchanged.
    with open(path, "w") as f:
        f.write(json.dumps(d, indent=2) + "\n")


# ---------------------------------------------------------------------------------------------
# Silkscreen

BRAND = ("JEP Productions", "NeoPuck-i v0.1 2026")
NO_LABEL = ("H", "BT", "LED", "JP", "SW2", "SW1")
SOLID_GND = ("TP10", "TP16", "J3", "U7", "J1")
INA_ROW = ()          # near the edge here: labels placed like the rest
LABELS = [  # (text, x, y, side, size): board-level notes
    ("5V", 32.5, -7.9, "F", 0.8), ("DI", 37.1, -7.9, "F", 0.8), ("GND", 41.7, -7.9, "F", 0.8),   # J2 wire pads
    ("LED IN", 37.1, -10.0, "F", 0.8),
    ("ZONE", -33.0, 4.4, "F", 1.0), ("0-F = 1-16", -33.0, 6.2, "F", 0.8),
    ("+", -29.4, -27.6, "F", 1.0), ("-", -29.4, -25.06, "F", 1.0), ("3-5V", -31.5, -23.1, "F", 0.8),
    ("RFM69HCW", 0.0, 27.0, "F", 1.2),
    ("INA260: cut JP1 (top)", -21.5, -40.6, "B", 0.8),
    ("BOOT", -12.6, -31.4, "F", 0.8), ("MODE", 13.0, -21.8, "F", 0.8),
    ("#", -20.3, 30.9, "B", 1.0),
    # INA260 row names on the bottom (the pads are through-hole), staggered: no room on top this close to the edge
    ("VIN+", -27.9, -35.4, "B", 0.8), ("VIN-", -25.36, -34.0, "B", 0.8), ("GND", -22.82, -35.4, "B", 0.8),
    ("3V3", -20.28, -34.0, "B", 0.8), ("SDA", -17.74, -35.4, "B", 0.8), ("SCL", -15.2, -34.0, "B", 0.8),
    ("JLCJLCJLCJLC", 0.0, 4.0, "B", 0.8),
]
BRAND_TOP = BRAND + ("TOP",)
BRAND_TOP_AT = (25.0, 24.6)
BRAND_BOT = BRAND + ("BOTTOM", "3xAA NiMH or alkaline")
RADIO_BOT = (("RADIO: RFM69HCW", 0.9), ("915 MHz, 78 mm ANT", 0.8), ("433 MHz regions:", 0.8),
             ("433 MHz module", 0.8), ("+ 165 mm ANT", 0.8), ("+ set FREQ_HZ", 0.8))
RADIO_AT = (10.0, 30.0, 1.6)
NUMBER_BOX = (-19.0, 28.8, -28.0, 33.0)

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
        text(board, line, BRAND_TOP_AT[0], BRAND_TOP_AT[1] + 2.2 * i, "F", 1.2 if i == 0 else 1.0)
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
    nc.SetTrackWidth(pcbnew.FromMM(0.2)); nc.SetClearance(pcbnew.FromMM(0.15))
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
        if not lcsc:
            fp.SetExcludedFromBOM(True)               # as the schematic symbol (in_bom = has an LCSC number)
        else:
            fp.SetField("LCSC", lcsc)
            f = next(x for x in fp.GetFields() if x.GetName() == "LCSC")
            f.SetVisible(False); f.SetLayer(pcbnew.F_Fab)
        fp.SetFPID(pcbnew.LIB_ID(*fpid.split(":")))
        fp.SetPath(pcbnew.KIID_PATH("/" + sym_uuid(ref)))
        fp.SetSheetname("/"); fp.SetSheetfile(PROJECT + ".kicad_sch")
        board.Add(fp)
        if ref in HOLDERS:
            y, plus = HOLDERS[ref]
            fp.SetPosition(V(0, y))
            fp.Flip(V(0, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientationDegrees(180 if plus == "right" else 0)
        elif ref == "SW1":
            x, y = SW1_AT
            fp.SetPosition(V(x, y)); fp.SetOrientationDegrees(edge_angle(x, y))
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
        if ref in SOLID_GND:
            fp.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

    # the 3W NeoPixel itself, for the 3D view only
    led = load("puck-integrated:Adafruit_NeoPixel_3W_4544_3D")
    led.SetReference("LED1"); led.SetValue("3W NeoPixel #4544")
    led.Reference().SetVisible(False); led.Value().SetVisible(False)
    led.SetFPID(pcbnew.LIB_ID("puck-integrated", "Adafruit_NeoPixel_3W_4544_3D"))
    led.SetPosition(V(0, LED_CY))
    board.Add(led)

    # outline: plain circle (USB-C sits at the edge, no notch)
    e = shape(board, pcbnew.SHAPE_T_CIRCLE, pcbnew.Edge_Cuts, 0.1)
    e.SetCenter(V(0, 0)); e.SetEnd(V(R_BOARD, 0)); board.Add(e)

    # 3W LED outline and exposed-copper heat pad (as the carrier)
    r = shape(board, pcbnew.SHAPE_T_RECT, pcbnew.F_Fab, 0.1)
    r.SetStart(V(-17.5, LED_CY - 12.5)); r.SetEnd(V(17.5, LED_CY + 12.5)); board.Add(r)
    for (x1, y1, x2, y2) in ((-10.0, -12.5, 10.0, -12.5), (-10.0, 12.5, 10.0, 12.5),
                             (-17.5, -6.5, -17.5, 6.5), (17.5, -6.5, 17.5, 6.5)):
        l = shape(board, pcbnew.SHAPE_T_SEGMENT, pcbnew.F_SilkS, 0.15)
        l.SetStart(V(x1, LED_CY + y1)); l.SetEnd(V(x2, LED_CY + y2)); board.Add(l)
    m = shape(board, pcbnew.SHAPE_T_RECT, pcbnew.F_Mask, 0)
    m.SetFilled(True); m.SetStart(V(-10.5, LED_CY - 8.5)); m.SetEnd(V(10.5, LED_CY + 8.5)); board.Add(m)
    t = pcbnew.PCB_TEXT(board)
    t.SetText("3W LED"); t.SetPosition(V(0, LED_CY + 10.8)); t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.2), pcbnew.FromMM(1.2))); t.SetTextThickness(pcbnew.FromMM(0.18))
    board.Add(t)

    silkscreen(board)

    # pours: GND on both layers; antenna wire keepout
    gnd = board.FindNet("GND")
    ring = circle_poly(R_BOARD - 0.4)
    add_zone(board, gnd, pcbnew.F_Cu, ring, 0, name="GND_top")
    add_zone(board, gnd, pcbnew.B_Cu, ring, 0, name="GND_bottom")
    add_zone(board, None, pcbnew.F_Cu, ANT_KEEPOUT, rule_area=True, name="ANT_keepout")

    # pre-route: U1 pad 1 (OE, tied to GND) between its data pins: stub + via to the bottom pour (as the carrier)
    u1 = board.FindFootprintByReference("U1")
    p1 = next(p for p in u1.Pads() if p.GetNumber() == "1")
    q = p1.GetPosition(); c = u1.GetPosition()
    vy = q.y - pcbnew.FromMM(1.5) if q.y < c.y else q.y + pcbnew.FromMM(1.5)
    end = pcbnew.VECTOR2I(q.x, vy)
    t = pcbnew.PCB_TRACK(board); t.SetStart(q); t.SetEnd(end); t.SetWidth(pcbnew.FromMM(0.3))
    t.SetLayer(pcbnew.F_Cu); t.SetNet(p1.GetNet()); t.SetLocked(True); board.Add(t)
    v = pcbnew.PCB_VIA(board); v.SetPosition(end); v.SetWidth(pcbnew.FromMM(0.6)); v.SetDrill(pcbnew.FromMM(0.3))
    v.SetNet(p1.GetNet()); v.SetLocked(True); board.Add(v)

    # RP2040 exposed pad: 3 x 3 GND vias to the bottom pour (locked, so the router keeps them)
    u2 = board.FindFootprintByReference("U2")
    cx, cy = u2.GetPosition().x, u2.GetPosition().y
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            v = pcbnew.PCB_VIA(board); v.SetPosition(pcbnew.VECTOR2I(cx + pcbnew.FromMM(1.0 * i), cy + pcbnew.FromMM(1.0 * j)))
            v.SetWidth(pcbnew.FromMM(0.5)); v.SetDrill(pcbnew.FromMM(0.3)); v.SetNet(gnd); v.SetLocked(True); board.Add(v)

    # RP2040 TESTEN (pin 19, GND), locked: a stub in to the exposed pad (the pour can't get between QFN pins) and on out
    # to a via, so the exposed pad reaches both planes even if tracks box in the copper under the chip
    p19 = next(p for p in u2.Pads() if p.GetNumber() == "19").GetPosition()
    sgn = 1 if p19.y > cy else -1
    inner = pcbnew.VECTOR2I(p19.x, p19.y - sgn * pcbnew.FromMM(1.6))
    outer = pcbnew.VECTOR2I(p19.x, p19.y + sgn * pcbnew.FromMM(1.35))
    for a_, b_ in ((inner, outer),):
        t = pcbnew.PCB_TRACK(board); t.SetStart(a_); t.SetEnd(b_)
        t.SetWidth(pcbnew.FromMM(0.2)); t.SetLayer(pcbnew.F_Cu); t.SetNet(gnd); t.SetLocked(True); board.Add(t)
    v = pcbnew.PCB_VIA(board); v.SetPosition(outer); v.SetWidth(pcbnew.FromMM(0.5)); v.SetDrill(pcbnew.FromMM(0.3))
    v.SetNet(gnd); v.SetLocked(True); board.Add(v)

    # routing keepouts (top copper; pours still fill): under the 3W LED's heat pad
    mm = 1.0
    add_zone(board, None, pcbnew.F_Cu, [(-10.5 - mm, LED_CY - 8.5 - mm), (10.5 + mm, LED_CY - 8.5 - mm),
             (10.5 + mm, LED_CY + 8.5 + mm), (-10.5 - mm, LED_CY + 8.5 + mm)], rule_area=True, name="LED_pad_keepout",
             no_tracks=True, no_vias=True, no_pour=False, layers=("F",))
    # LED standoff holes: no tracks or vias within 2.9 mm of the center, both layers (Freerouting ignores the board's
    # hole clearance; the standoff flange is 5.56 mm across on top)
    for h in ("H4", "H5", "H6", "H7"):
        hx, hy = PLACE[h][0], PLACE[h][1]
        add_zone(board, None, pcbnew.F_Cu, [(hx + x, hy + y) for x, y in circle_poly(2.9, 32)], rule_area=True,
                 name="standoff_keepout", no_tracks=True, no_vias=True, no_pour=False)
    # ring along the edge, both layers (Freerouting doesn't take the board's edge clearance from the DSN)
    z = add_zone(board, None, pcbnew.F_Cu, circle_poly(R_BOARD + 1.0), rule_area=True, name="edge_keepout",
                 no_tracks=True, no_vias=True, no_pour=False)
    ol = z.Outline(); ol.NewHole()
    for x, y in circle_poly(R_BOARD - EDGE_CLEAR - 0.15):
        ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y), 0, 0)

    out = os.path.join(HERE, PROJECT + ".kicad_pcb")
    board.Save(out)
    write_netclasses()
    print("saved", out, "footprints:", len(board.GetFootprints()))

if __name__ == "__main__":
    main()
