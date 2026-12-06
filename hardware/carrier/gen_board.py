#!/usr/bin/env python3
"""Place the carrier PCB (KiCad 9): outline, footprints, nets, pours. Routing is a later step.

Run with KiCad's bundled Python (it has pcbnew):
  "/Volumes/EXPRESS_2TB_HD/apps/KiCad 9/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3" \
      hardware/carrier/gen_board.py

Netlist comes from gen_schematic.PARTS (pin number = pad number for every part here).
Coordinates: mm, board center = (0, 0), +y down, top view. Board 89 mm round.

Layout (see docs/hardware.md, "Carrier PCB"):
- Bottom: 3 x AA holders lying along x (rows y = -19 / 0 / +19). Their pins (x = +/-27.65) and
  screw holes (x = +/-20.5) come through to the top, so the central band |x| < 18.5 is kept for the
  raised modules; small parts go around them.
- Top, central band: XIAO at the top edge (USB-C at the edge), 3W LED (35 x 25) in the middle on
  4 SMT standoffs, RFM69 breakout at the bottom (signal header in the gap between two holders), antenna toward the edge.
- Bottom, besides the holders: slide switch at the left edge (worked from the side), zone switch and its
  SDA/SCL cut jumpers in the strip above the top holder (reached with the battery cover open).
- MiniBoost upper right, header just above the top holder; power FETs, battery sense and INA260 points upper left; LED wire pads
  with strain relief at the right edge (the wires run under the board past the holder ends).
"""
import math, os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gen_schematic import PARTS, sym_uuid  # noqa: E402

KICAD_CLI = "/Volumes/EXPRESS_2TB_HD/apps/KiCad 9/KiCad.app/Contents/MacOS/kicad-cli"
KICAD_FP = "/Volumes/EXPRESS_2TB_HD/apps/KiCad 9/KiCad.app/Contents/SharedSupport/footprints"
OX, OY = 100.0, 100.0            # board center on the KiCad page
R_BOARD = 44.5             # 89 mm (3.5 in)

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

LED_CY = -7.5                     # 3W LED board (35 x 25) center: 2 mm below the XIAO, its screws clear the RFM69
LED_HX, LED_HY = 14.0, 10.7       # its M3 holes (28.0 x 21.4 pattern)

# (x, y, rotation_deg, side). Module origins: XIAO = its lower-left corner; RFM69 / MiniBoost = pin 1.
PLACE = {
    "M1": (-8.9, -21.6, 0, "F"),            # XIAO: x -8.9..8.9, y -42.6..-21.6, USB-C lip at the top edge
    # RFM69 turned so its 9-pin header (all the signals) sits in the 2.4 mm gap between BT2 and BT1 (y 9.5) and the
    # 5-pin support header (G1-G5) below BT1 (y 34.9): no header joints under a holder. x -12.95..12.45,
    # y 6.96..36.17; antenna corner lower left (ANT pad -8.9, 31.5)
    "M2": (10.16, 9.5, 180, "F"),
    # MiniBoost header across the board just above the top holder (y -28.8), body hanging over BT3 (it is on the
    # other side): x 19.0..30.4, y -31.3..-13.6
    "M3": (28.0, -28.8, 180, "F"),
    "H4": (-LED_HX, LED_CY - LED_HY, 0, "F"), "H5": (LED_HX, LED_CY - LED_HY, 0, "F"),
    "H6": (-LED_HX, LED_CY + LED_HY, 0, "F"), "H7": (LED_HX, LED_CY + LED_HY, 0, "F"),
    # enclosure: hole centers at r <= 39 (>= 4 mm of board outside the hole), roughly 90/130/140 deg apart
    "H1": (34.0, -18.5, 0, "F"), "H2": (20.4, 31.5, 0, "F"), "H3": (-37.0, -5.0, 0, "F"),
    # 3W LED wire pads (DI end) with feed-through strain relief, past the right end of the holders: pads in a row
    # along x, relief holes 12.6 mm away; the wire runs under the board outside the holders. (DO-end leads: clipped.)
    "J2": (32.5, -5.3, 0, "F"),
    # upper left, beside the XIAO: switch at the edge (SW1, below), power FETs, gate pull-up, battery sense,
    # INA cut jumper and the INA260 hookup points (VIN+/VIN-, SDA/SCL, 3V3/GND)
    "Q1": (-26.5, -24.5, 0, "F"), "Q2": (-21.5, -24.5, 0, "F"), "R4": (-25.5, -28.5, 0, "F"),
    "R1": (-15.5, -24.0, 0, "F"), "R2": (-15.5, -26.0, 0, "F"), "C3": (-15.5, -28.0, 0, "F"),
    "JP1": (-21.0, -28.5, 0, "F"), "TP3": (-30.0, -29.0, 0, "F"),
    "TP1": (-21.5, -32.5, 0, "F"), "TP2": (-17.5, -32.5, 0, "F"), "TP7": (-13.5, -32.5, 0, "F"),
    "TP9": (-17.5, -36.5, 0, "F"), "TP8": (-13.5, -36.5, 0, "F"), "TP10": (-25.5, -32.5, 0, "F"),
    # BOTTOM, in the strip above the top holder (reachable with the battery cover open): zone switch, and
    # the SDA/SCL cut jumpers beside it
    "SW2": (0.0, -32.0, 0, "B"),
    "JP2": (-8.5, -31.0, 0, "B"), "JP3": (8.5, -31.0, 0, "B"),
    # above the MiniBoost: diode to VSYS, VSYS cap
    "D1": (15.0, -36.5, 0, "F"), "C4": (11.5, -40.0, 0, "F"), "TP5": (20.5, -35.5, 0, "F"),
    # right band: level shifter, its cap, data resistor, test points; 5 V bulk cap lower right
    "C1": (33.5, 13.8, 0, "F"),          # 5 V bulk cap, below the J2 relief holes
    "U1": (24.0, -10.3, 0, "F"), "C2": (24.0, -7.3, 0, "F"), "R3": (29.6, -10.5, 90, "F"),
    "TP6": (24.0, -4.0, 0, "F"), "TP4": (29.0, -3.8, 0, "F"),
}
# Slide switch: BOTTOM, at the left edge past the end of the top holder, worked from the side. Holder corners
# (r 40.6) limit it to about 200-212 deg; it sits by the BT3 + pin (PACK+).
SW1_R, SW1_DEG = 41.9, 205.0
SW1_AT = (SW1_R * math.cos(math.radians(SW1_DEG)), SW1_R * math.sin(math.radians(SW1_DEG)))

def schematic_nets():
    """{(ref, pad): net name} from the schematic's own netlist, so board nets match it exactly."""
    import re, subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "n.net")
        subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", out, os.path.join(HERE, "puck-carrier.kicad_sch")],
                       check=True, capture_output=True)
        text = open(out).read()
    nets = {}
    for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)\)\s*(?=\(net |\)\s*\)\s*$)', text, re.S):
        for node in re.finditer(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', m.group(2)):
            nets[(node.group(1), node.group(2))] = m.group(1)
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
        z.SetDoNotAllowCopperPour(no_pour)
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
        patterns += [{"netclass": name, "pattern": "/" + n} for n in cfg["nets"]]
    ns["classes"], ns["netclass_patterns"] = out, patterns
    json.dump(d, open(path, "w"), indent=2)

def main():
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    ds.m_TrackMinWidth = pcbnew.FromMM(0.15)
    ds.m_MinClearance = pcbnew.FromMM(0.15)
    ds.m_ViasMinSize = pcbnew.FromMM(0.5)
    ds.m_MinThroughDrill = pcbnew.FromMM(0.3)
    ds.m_CopperEdgeClearance = pcbnew.FromMM(0.3)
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
            # bottom side: aim at the mirrored point, then flip, so the actuator points out at (x, y)
            fp.SetPosition(V(x, y)); fp.SetOrientationDegrees(edge_angle(-x, y))
            fp.Flip(V(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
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
        # values to the fab layer, small references, so the silkscreen stays readable
        fab = pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab
        fp.Value().SetLayer(fab)
        sz = 0.8 if not ref.startswith(("M", "BT")) else 1.0
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(sz), pcbnew.FromMM(sz)))
        fp.Reference().SetTextThickness(pcbnew.FromMM(0.12))

    # the 3W NeoPixel itself, for the 3D view only (board-only footprint: no pads, not in BOM / placement)
    led = load("puck-carrier:Adafruit_NeoPixel_3W_4544_3D")
    led.SetReference("LED1"); led.SetValue("3W NeoPixel #4544")
    led.Reference().SetVisible(False); led.Value().SetVisible(False)
    led.SetFPID(pcbnew.LIB_ID("puck-carrier", "Adafruit_NeoPixel_3W_4544_3D"))
    led.SetPosition(V(0, LED_CY))
    board.Add(led)

    # outline
    e = shape(board, pcbnew.SHAPE_T_CIRCLE, pcbnew.Edge_Cuts, 0.1)
    e.SetCenter(V(0, 0)); e.SetEnd(V(R_BOARD, 0)); board.Add(e)

    # 3W LED outline (35 x 25, center 0,-3.5) on silk + fab, and an exposed-copper (no mask) pad for thermal tape
    for layer, w in ((pcbnew.F_SilkS, 0.15), (pcbnew.F_Fab, 0.1)):
        r = shape(board, pcbnew.SHAPE_T_RECT, layer, w)
        r.SetStart(V(-17.5, LED_CY - 12.5)); r.SetEnd(V(17.5, LED_CY + 12.5)); board.Add(r)
    m = shape(board, pcbnew.SHAPE_T_RECT, pcbnew.F_Mask, 0)
    m.SetFilled(True); m.SetStart(V(-10.5, LED_CY - 8.5)); m.SetEnd(V(10.5, LED_CY + 8.5)); board.Add(m)
    t = pcbnew.PCB_TEXT(board)
    t.SetText("3W LED"); t.SetPosition(V(0, LED_CY + 10.5)); t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.2), pcbnew.FromMM(1.2))); t.SetTextThickness(pcbnew.FromMM(0.18))
    board.Add(t)

    # pours: GND on both layers (heat spreader under the LED too); antenna keepout
    gnd = board.FindNet("/GND")
    ring = circle_poly(R_BOARD - 0.4)
    add_zone(board, gnd, pcbnew.F_Cu, ring, 0, name="GND_top")
    add_zone(board, gnd, pcbnew.B_Cu, ring, 0, name="GND_bottom")
    # RFM69 antenna corner (bottom right of the breakout, ANT pad near -8.9, 31.5): no pour, both layers
    add_zone(board, None, pcbnew.F_Cu, [(-16.0, 25.0), (-2.0, 25.0), (-2.0, 45.0), (-16.0, 45.0)], rule_area=True, name="ANT_keepout")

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

    out = os.path.join(HERE, "puck-carrier.kicad_pcb")
    board.Save(out)
    write_netclasses()
    print("saved", out, "footprints:", len(board.GetFootprints()))

if __name__ == "__main__":
    main()
