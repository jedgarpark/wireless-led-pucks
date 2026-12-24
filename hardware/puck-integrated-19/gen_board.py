#!/usr/bin/env python3
"""Place the NeoPuck Pro - integrated 19-pixel PCB (KiCad 10): outline, footprints, nets, pours. Routing: route.py.

Run with KiCad's bundled Python (it has pcbnew):  hardware/puck-integrated-19/kpy gen_board.py

The 19-pixel version of hardware/puck-integrated/ (not touched). Placement = layout I of the placement studies
(hardware/puck-integrated/variants_20px.py): 19 WS2812B in rings centered on the board, radio at the bottom edge, the
RP2040 turned for the crystal, BOOT/RESET at the right edge, one pogo-clip row at the upper left. Netlist from
gen_schematic.PARTS via the schematic's own netlist export. Coordinates: mm, board center = (0, 0), +y down, top view.
97 mm round, as the carrier and the 3W board, so the enclosure, holders, zone switch and slide switch fit as before.
The notes below are the 3W board's; positions now come from PLACE.

Layout (see docs/hardware.md, "Integrated puck PCB"):
- Bottom: the same 3 x AA holders (rows y = -19 / 0 / +19). Their pins (x = +/-27.65) and screw holes (x = +/-20.5)
  come through to the top.
- Top, middle: 3W LED (35 x 25) on 4 SMT standoffs, exposed-copper heat pad under it, as on the carrier.
- Top band above the LED: USB-C at the top edge (no notch: the receptacle sits at the edge), RP2040 under it with the
  QSPI flash to the upper left and the crystal below, decoupling around the QFN; power switch FETs, battery sense, INA
  cut jumper and the INA260 test row upper left; TPS61023 boost upper right; LDO and the VSYS diodes between.
- Top band below the LED: the bare radio module (DreamLNK DL-RFM69HC), its antenna wire hole toward the bottom edge, and the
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
PROJECT = "puck-integrated-19"

def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))

def edge_angle(x, y):
    """Rotation for an edge-mounted part whose actuator is +y in its footprint, pointing outward at (x, y)."""
    phi = math.degrees(math.atan2(y, x))
    return 90 - phi

# Battery holders exactly as on the carrier: row y, which side pad 1 (+) is on, top view.
ROW = 19.0
HOLDERS = {"BT3": (-ROW, "left"), "BT2": (0.0, "right"), "BT1": (ROW, "left")}

PLACE = {  # layout I (hardware/puck-integrated/variants_20px.py I_rings_19_pogo_top), as placed there
    "C1": (33.5, 13.8, 0.0, "F"),
    "C2": (24.0, -7.3, 0.0, "F"),
    "C3": (-19.6, -34.0, 0.0, "F"),
    "C4": (12.0, -33.8, 90.0, "F"),
    "C5": (21.8, -26.8, 90.0, "F"),
    "C6": (21.8, -30.0, 90.0, "F"),
    "C7": (29.6, -25.4, 90.0, "F"),
    "C8": (29.6, -29.4, 90.0, "F"),
    "C9": (16.0, -30.6, 0.0, "F"),
    "C10": (19.6, -33.6, 90.0, "F"),
    "C11": (-8.9, -40.6, 0.0, "F"),
    "C12": (13.2, -27.6, 90.0, "F"),
    "C13": (13.2, -24.4, 90.0, "F"),
    "C14": (-5.5, -29.4, 90.0, "F"),
    "C15": (-5.5, -25.6, 90.0, "F"),
    "C16": (5.5, -24.2, 90.0, "F"),
    "C17": (5.5, -30.6, 90.0, "F"),
    "C18": (-2.6, -21.3, 0.0, "F"),
    "C19": (2.8, -21.3, 0.0, "F"),
    "C20": (-5.7, -21.9, 90.0, "F"),
    "C21": (7.9, -31.4, 0.0, "F"),
    "C22": (7.9, -33.2, 0.0, "F"),
    "C23": (9.7, -22.3, 0.0, "F"),
    "C24": (-3.4, -33.0, 90.0, "F"),
    "C25": (12.6, 35.9, 0.0, "F"),
    "C26": (12.6, 37.9, 0.0, "F"),
    "D1": (11.2, -37.4, 0.0, "F"),
    "D2": (11.2, -41.0, 0.0, "F"),
    "D3": (6.4, -45.6, 90.0, "F"),
    "H1": (37.771, -20.552, 0.0, "F"),
    "H2": (23.374, 36.092, 0.0, "F"),
    "H3": (-42.613, -5.758, 0.0, "F"),
    "J1": (0.0, -44.8, 180.0, "F"),
    "J3": (-31.5, -27.6, 0.0, "F"),
    "J4": (23.46, 30.6, 90.0, "F"),
    "JP1": (-23.6, -31.6, 0.0, "F"),
    "L1": (25.2, -34.0, 0.0, "F"),
    "Q1": (-26.5, -24.5, 0.0, "F"),
    "Q2": (-21.5, -24.5, 0.0, "F"),
    "R1": (-19.6, -30.4, 0.0, "F"),
    "R2": (-19.6, -32.2, 0.0, "F"),
    "R3": (29.6, -10.5, 90.0, "F"),
    "R4": (-25.5, -28.0, 0.0, "F"),
    "R5": (29.4, -32.4, 0.0, "F"),
    "R6": (29.4, -34.2, 0.0, "F"),
    "R7": (5.6, -37.4, 90.0, "F"),
    "R8": (-1.6, -36.4, 90.0, "F"),
    "R9": (2.1, -33.4, 90.0, "F"),
    "R10": (3.7, -33.4, 90.0, "F"),
    "R11": (6.0, -27.6, 0.0, "F"),
    "R12": (7.2, -22.4, 90.0, "F"),
    "R13": (-7.6, -31.6, 90.0, "F"),
    "R14": (9.2, -45.0, 90.0, "F"),
    "SW2": (-33.0, 12.0, 0.0, "F"),
    "SW3": (35.0, -3.6, 0.0, "F"),
    "SW4": (35.0, 3.6, 0.0, "F"),
    "TP1": (-15.6, -31.0, 0.0, "F"),
    "TP2": (-15.6, -28.0, 0.0, "F"),
    "TP4": (33.0, -31.0, 0.0, "F"),
    "TP5": (18.2, -38.6, 0.0, "F"),
    "TP6": (24.0, -4.0, 0.0, "F"),
    "TP7": (-33.349, 29.641, 130.0, "F"),
    "TP8": (-31.717, 31.587, 130.0, "F"),
    "TP9": (-34.982, 27.695, 130.0, "F"),
    "TP10": (-36.615, 25.75, 130.0, "F"),
    "TP11": (12.6, -20.4, 0.0, "F"),
    "TP12": (14.8, -20.4, 0.0, "F"),
    "TP16": (17.0, -20.4, 0.0, "F"),
    "TP17": (13.8, 43.3, 0.0, "F"),
    "TP18": (-27.799, -35.45, 30.0, "F"),
    "TP19": (-25.6, -36.72, 30.0, "F"),
    "TP20": (-23.4, -37.99, 30.0, "F"),
    "TP21": (-21.2, -39.26, 30.0, "F"),
    "TP22": (-19.0, -40.53, 30.0, "F"),
    "TP23": (-16.801, -41.8, 30.0, "F"),
    "U1": (24.0, -10.3, 0.0, "F"),
    "U2": (0.0, -27.0, 90.0, "F"),
    "U3": (-8.9, -36.4, 0.0, "F"),
    "U4": (25.2, -28.6, 0.0, "F"),
    "U5": (16.0, -33.6, 0.0, "F"),
    "U6": (1.6, -36.9, 0.0, "F"),
    "U7": (0.0, 37.5, 0.0, "F"),
    "Y1": (9.6, -26.6, 90.0, "F"),
    # 19 pixels, chain order: center, inner ring from 4 o'clock round, outer ring ending at the lower right (by J4)
    "LED1": (0.0, 0.0, 0.0, "F"), "C101": (0.0, -3.85, 0.0, "F"),
    "LED2": (-4.3, 7.448, -120.0, "F"), "C102": (-0.966, 9.373, -120.0, "F"),
    "LED3": (-8.6, 0.0, 180.0, "F"), "C103": (-8.6, 3.85, 180.0, "F"),
    "LED4": (-4.3, -7.448, 120.0, "F"), "C104": (-7.634, -5.523, 120.0, "F"),
    "LED5": (4.3, -7.448, 60.0, "F"), "C105": (0.966, -9.373, 60.0, "F"),
    "LED6": (8.6, 0.0, 0.0, "F"), "C106": (8.6, -3.85, 0.0, "F"),
    "LED7": (4.3, 7.448, -60.0, "F"), "C107": (7.634, 5.523, -60.0, "F"),
    "LED8": (4.167, 15.551, -75.0, "F"), "C108": (7.886, 14.555, -75.0, "F"),
    "LED9": (-4.167, 15.551, -105.0, "F"), "C109": (-0.448, 16.548, -105.0, "F"),
    "LED10": (-11.384, 11.384, -135.0, "F"), "C110": (-8.662, 14.107, -135.0, "F"),
    "LED11": (-15.551, 4.167, -165.0, "F"), "C111": (-14.555, 7.886, -165.0, "F"),
    "LED12": (-15.551, -4.167, 165.0, "F"), "C112": (-16.548, -0.448, 165.0, "F"),
    "LED13": (-11.384, -11.384, 135.0, "F"), "C113": (-14.107, -8.662, 135.0, "F"),
    "LED14": (-4.167, -15.551, 105.0, "F"), "C114": (-7.886, -14.555, 105.0, "F"),
    "LED15": (4.167, -15.551, 75.0, "F"), "C115": (0.448, -16.548, 75.0, "F"),
    "LED16": (11.384, -11.384, 45.0, "F"), "C116": (8.662, -14.107, 45.0, "F"),
    "LED17": (15.551, -4.167, 15.0, "F"), "C117": (14.555, -7.886, 15.0, "F"),
    "LED18": (15.551, 4.167, -15.0, "F"), "C118": (16.548, 0.448, -15.0, "F"),
    "LED19": (11.384, 11.384, -45.0, "F"), "C119": (14.107, 8.662, -45.0, "F"),
}

SW1_R, SW1_DEG = R_BOARD - 2.85, 205.0
SW1_AT = (SW1_R * math.cos(math.radians(SW1_DEG)), SW1_R * math.sin(math.radians(SW1_DEG)))

EDGE_CLEAR = 0.5

# antenna wire pad: no pour around it or under the wire's first few mm
RADIO_Y = 37.5
ANT_KEEPOUT = [(10.8, RADIO_Y + 3.0), (18.0, RADIO_Y + 3.0), (18.0, R_BOARD + 1.0), (10.8, R_BOARD + 1.0)]

def schematic_nets():
    """{(ref, pad): net name} from the schematic's own netlist, so board nets match it exactly."""
    import re, subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "n.net")
        subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", out, os.path.join(HERE, PROJECT + ".kicad_sch")],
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
    path = os.path.join(HERE, PROJECT + ".kicad_pro")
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
        {"filename": PROJECT + ".kicad_sch", "name": PROJECT,
         "uuid": "00000000-0000-0000-0000-000000000000"}]
    # The rest of the file is KiCad's own defaults (schematic, ERC, ...), committed as KiCad 10 saves
    # them and kept as loaded; written the way KiCad writes it (trailing newline) so opening KiCad
    # leaves the file unchanged.
    with open(path, "w") as f:
        f.write(json.dumps(d, indent=2) + "\n")


# ---------------------------------------------------------------------------------------------
# Silkscreen

BRAND = ("JEP Productions", "NeoPuck-i v0.1 2026")
NO_LABEL = ("H", "BT", "LED", "JP", "SW2", "SW1", "J4")
NO_LABEL_REFS = {"C%d" % (101 + k) for k in range(19)}     # the pixels' caps: one beside each LED, labels would bury them
SOLID_GND = ("TP10", "TP16", "TP21", "J3", "U7", "J1")
CLIP_ROW = ["TP%d" % (18 + k) for k in range(6)]          # labels perpendicular to the turned row, alternating sides
INA_ROW = ()          # near the edge here: labels placed like the rest
LABELS = [  # (text, x, y, side, size): board-level notes
    ("5V", 23.46, 28.7, "F", 0.9), ("DO", 26.0, 28.7, "F", 0.9), ("GND", 28.54, 28.7, "F", 0.9),   # J4 LED OUT
    ("LED OUT", 26.0, 32.6, "F", 0.9),
    ("ZONE", -33.0, 4.4, "F", 1.0), ("0-F = 1-16", -33.0, 6.2, "F", 0.8),
    ("+", -29.4, -27.6, "F", 1.0), ("-", -29.4, -25.06, "F", 1.0), ("3-5V", -31.5, -23.1, "F", 0.8),
    ("DL-RFM69HC", 0.0, RADIO_Y, "F", 1.2),
    ("BOOT", 35.0, -7.6, "F", 0.8), ("RESET", 35.0, 7.6, "F", 0.8),
    ("#", -20.3, 30.9, "B", 1.0),
    # INA260 hookup, on the bottom (through-hole pads): VIN+ / VIN- beside JP1, the logic row at the lower left
    ("INA260: cut JP1 (top)", -15.6, -36.4, "B", 0.8), ("VIN+", -15.6, -33.0, "B", 0.8), ("VIN-", -15.6, -26.0, "B", 0.8),
    ("SCL", -29.955, 30.109, "B", 0.8),
    ("SDA", -31.587, 28.163, "B", 0.8),
    ("3V3", -33.220, 26.217, "B", 0.8),
    ("GND", -34.853, 24.272, "B", 0.8),
]
BRAND_TOP = BRAND
BRAND_TOP_AT = (25.0, 23.6)
BRAND_BOT = BRAND + ("3xAA NiMH or alkaline",)
RADIO_BOT = (("RADIO: DL-RFM69HC", 0.9), ("915 MHz, 78 mm ANT", 0.8), ("433 MHz regions:", 0.8),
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
        if ref.startswith(NO_LABEL) or ref in NO_LABEL_REFS:
            reff.SetVisible(False)
            continue
        label = reff
        if ref.startswith("TP"):                      # show the function, not the number
            reff.SetVisible(False); valf.SetLayer(silk); valf.SetVisible(True); label = valf
        label.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.8), pcbnew.FromMM(0.8)))
        label.SetTextThickness(pcbnew.FromMM(0.15))
        label.SetTextAngleDegrees(0)
        label.SetKeepUpright(True)
        if ref in CLIP_ROW:                           # fixed: off the row's side, turned with it, alternating
            rot = fp.GetOrientationDegrees()
            nx, ny = math.sin(math.radians(rot)), math.cos(math.radians(rot))     # normal to the row, toward the center
            d = 2.0 if CLIP_ROW.index(ref) % 2 else -2.0
            pos = fp.GetPosition()
            label.SetTextAngleDegrees(rot)
            label.SetPosition(pcbnew.VECTOR2I(pos.x + pcbnew.FromMM(d * nx), pos.y + pcbnew.FromMM(d * ny)))
            obstacles[side].append(inflate(label.GetBoundingBox(), 0.1))
            continue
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
        if ref == "J4":                               # no header outline: the board's own labels mark the pads
            for g in fp.GraphicalItems():             # (to a comment layer: Remove() breaks KiCad 10's Python wrappers)
                if g.GetLayer() == pcbnew.F_SilkS:
                    g.SetLayer(pcbnew.Cmts_User)

    # outline: plain circle (USB-C sits at the edge, no notch)
    e = shape(board, pcbnew.SHAPE_T_CIRCLE, pcbnew.Edge_Cuts, 0.1)
    e.SetCenter(V(0, 0)); e.SetEnd(V(R_BOARD, 0)); board.Add(e)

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

    # boost switch node and feedback: the 3W board's routing (same parts, same places), locked
    def lock_track(net, layer, pts, w):
        for a_, b_ in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board); t.SetStart(V(*a_)); t.SetEnd(V(*b_)); t.SetWidth(pcbnew.FromMM(w))
            t.SetLayer(layer); t.SetNet(board.FindNet(net)); t.SetLocked(True); board.Add(t)
    def lock_via(net, x, y, d, drill):
        v = pcbnew.PCB_VIA(board); v.SetPosition(V(x, y)); v.SetWidth(pcbnew.FromMM(d)); v.SetDrill(pcbnew.FromMM(drill))
        v.SetNet(board.FindNet(net)); v.SetLocked(True); board.Add(v)
    lock_track("/BST_SW", pcbnew.F_Cu, [(25.9125, -28.6), (26.8025, -28.6)], 0.3374)
    lock_track("/BST_SW", pcbnew.F_Cu, [(26.8025, -28.6), (26.8025, -28.065)], 0.45)
    lock_via("/BST_SW", 26.8025, -28.065, 0.8, 0.4)
    lock_track("/BST_SW", pcbnew.B_Cu, [(26.8025, -28.065), (26.7, -28.1675), (26.7, -34.0)], 0.45)
    lock_via("/BST_SW", 26.7, -34.0, 0.8, 0.4)
    lock_track("/BST_FB", pcbnew.F_Cu, [(24.4875, -29.1), (26.1925, -30.805), (28.04, -30.805), (27.8959, -30.9491),
                                        (27.8959, -33.5209), (28.575, -34.2), (30.225, -32.55), (30.225, -32.4)], 0.2)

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
    if abs(p19.x - cx) > abs(p19.y - cy):          # pin on the left or right side (the QFN is turned 90 degrees)
        sgn = 1 if p19.x > cx else -1
        inner = pcbnew.VECTOR2I(p19.x - sgn * pcbnew.FromMM(1.6), p19.y)
        outer = pcbnew.VECTOR2I(p19.x + sgn * pcbnew.FromMM(1.35), p19.y)
    else:
        sgn = 1 if p19.y > cy else -1
        inner = pcbnew.VECTOR2I(p19.x, p19.y - sgn * pcbnew.FromMM(1.6))
        outer = pcbnew.VECTOR2I(p19.x, p19.y + sgn * pcbnew.FromMM(1.35))
    for a_, b_ in ((inner, outer),):
        t = pcbnew.PCB_TRACK(board); t.SetStart(a_); t.SetEnd(b_)
        t.SetWidth(pcbnew.FromMM(0.2)); t.SetLayer(pcbnew.F_Cu); t.SetNet(gnd); t.SetLocked(True); board.Add(t)
    v = pcbnew.PCB_VIA(board); v.SetPosition(outer); v.SetWidth(pcbnew.FromMM(0.5)); v.SetDrill(pcbnew.FromMM(0.3))
    v.SetNet(gnd); v.SetLocked(True); board.Add(v)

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
