# NeoPuck bridge case -- parametric geometry (Rhino 9, CPython)
#
# This file is the body of the Grasshopper "Python 3 Script" component that make_bridge_case_gh.py builds,
# and export_bridge_case.py runs it directly too (same pattern as hardware/carrier/case).
# Inputs: number sliders named after the P("NAME", default) parameters below.
# Outputs: out (text report), shell, bottom, slider, fit_test, boards (reference), hardware (screws and nuts).
#
# The bridge: Adafruit 3.5" TFT FeatherWing V2 (#3651) with a FeatherWing Tripler (#3417) plugged into its Feather
# sockets by the Tripler's middle slot; Feather RP2040 RFM69 (#5712) on the Tripler's back slot, Grove + STEMMA QT
# FeatherWing (#5862) on its front slot (regular headers). M5Stack Unit DMX on the Grove wing's UART port (200 mm
# cable), XLR out the back wall. RFM69 antenna: uFL to SMA bulkhead (#851) in the back wall, right-angle GSM
# antenna (#1858) on it. USB-C power into the Feather. Wiring: reference/circuit-designer_NeoPuck_Bridge_v2/.
#
# Three printed parts:
#   shell    bezel + four walls, one piece, open at the bottom; printed face down. The TFT screws to four posts under
#            the bezel (M2.5 into its corner holes); window over the active area; USB-C opening (left wall),
#            flexing Reset button and Enable slider slot (right wall), XLR keyhole and SMA hole (back wall);
#            SD card and STEMMA QT stay closed. Four corner bosses at the bottom hold M3 nuts (slid in from inside)
#   bottom   floor plate with a locating lip; the Unit DMX bolts down through its Lego holes (2x M3 from below in
#            counterbores, nuts on the unit's face); 4x M3 screws up
#            into the shell's nuts
#   slider   Enable switch actuator: a stem out through the right wall, a plate inside that keeps it in, and a fork
#            on the switch's lever (the switch is top-actuated: its lever points into the case, below the board)
#
# Coordinates (mm): looking at the screen with the bridge UI upright (tft_bridge, setRotation(1)): X right, Y toward
# the back of the case (the UI's top), Z up out of the screen. Origin at the TFT circuit board's center, Z = 0 on its
# front (display) face. Board facts: Adafruit_CAD_Parts models (hardware/bridge/3d/), the Circuit Designer layout,
# and measurements on the built bridge (2026-12-17): 29.5 mm from the glass to the Feather's RFM module, 36.4 mm to
# the top of the Grove connectors; lit pixels 2.5 mm in from the glass's left/top/bottom edges, 8.5 mm from its right.
from __future__ import print_function, division
import math


def P(name, default):
    v = globals().get(name)
    return float(default if v is None else v)


# ============================================================== fixed data (the boards)
# TFT FeatherWing (#3651 V2 model frame: x across, y along, z up from the back; here X = -(y - 5.08), Y = -x, Z = -z)
TFT_X = (-42.67, 42.67)              # circuit board
TFT_Y = (-33.02, 33.02)
PCB_T = 1.57
GLASS_X = (-41.59, 42.41)            # display module
GLASS_Y = (-27.17, 27.17)
GLASS_T = 3.3
ACTIVE_X = (GLASS_X[0] + 2.5, GLASS_X[1] - 8.5)   # lit pixels (measured)
ACTIVE_Y = (GLASS_Y[0] + 2.5, GLASS_Y[1] - 2.5)
TFT_HOLES = [(sx * 40.13, sy * 30.48) for sx in (-1, 1) for sy in (-1, 1)]   # 3.0 mm, 2.54 in from each edge
RST_TIP_X = 43.48                    # Reset: edge-mount button, pressed toward -X; back side of the board
RST_Y, RST_Z = 19.05, -2.82
EN_X, EN_Y = 38.85, 10.16            # Enable: top-actuated slide switch on the back, lever slides along Y
EN_BODY_Z = -4.17                    # (the switch body's outer face; the model has no lever: see EN_LEVER_*)
SD_BOX = ((26.8, -20.2, -3.5), (42.1, -6.0, -1.5))       # microSD socket (closed off)
QT_BOX = ((36.9, -3.0, -4.6), (41.9, 3.0, -1.5))         # STEMMA QT (closed off)
# stack behind the TFT (Tripler slot pitch 24.13; Feather on +Y, Grove wing on -Y; same X span)
STACK_X = (-42.65, 8.15)
TRIPLER_Y = (-35.56, 35.56)
TRIPLER_Z = (-14.14, -12.57)
FEATHER_Y = (12.72, 35.58)
GROVE_Y = (-36.46, -11.76)
WING_PCB_Z = (-25.2, -23.63)         # measured: RFM module top at glass - 29.5 = -26.2
RFM_Z = -26.2
GROVE_TOP_Z = 3.3 - 36.4             # measured: top of the Grove connectors
USB_TIP_X = -43.83                   # Feather USB-C receptacle face
USB_Y, USB_ZC = 24.15, -26.35
# Unit DMX (M5Stack U183 drawing): 24 x 48 x 8.5 body, XLR housing makes it 32 deep, XLR out one end, Grove the other
UNIT_W, UNIT_L, UNIT_T, UNIT_D = 24.0, 48.0, 8.5, 32.0
UNIT_XLR_LEN = 20.0                  # XLR housing length along the unit (reference only)
LATCH_OUT = 3.6                      # push latch beyond the XLR face (51.6 - 48)
LEGO_FROM_END, LEGO_PITCH = 12.0, 16.0   # Lego holes: from the Grove end, apart
# fasteners (McMaster STEP models in reference/, measured): M3 socket head 91290A113 (x 8) / 91290A600 (x 14),
# M3 hex nut 90593A001, M2.5 x 6 thread-forming 96817A265
M3_HEAD_D, M3_HEAD_H, M3_D, M3_SOCKET = 5.5, 3.0, 3.0, 2.5
M3_NUT_AF, M3_NUT_T = 5.5, 2.4
M25_HEAD_D, M25_HEAD_H, M25_D, M25_L = 4.25, 1.9, 2.5, 6.0
PLATE_SCREW_L, UNIT_SCREW_L = 8.0, 14.0

# ============================================================== parameters
CLR = P("CLR", 0.4)                  # boards to the inside walls
WALL = P("WALL", 2.4)
CORNER_R = P("CORNER_R", 5.0)        # outside vertical edges
TOP_T = P("TOP_T", 2.0)              # bezel over the glass
GLASS_GAP = P("GLASS_GAP", 0.3)      # bezel underside to the glass (the board rests on the posts, not the touch panel)
WIN_MARGIN = P("WIN_MARGIN", 0.5)    # window beyond the lit pixels, each side
WIN_CHAMFER = P("WIN_CHAMFER", 1.2)  # 45 degree chamfer on the window's top edge
POST_D = P("POST_D", 5.5)            # TFT posts
PILOT_D = P("PILOT_D", 2.2)          # M2.5 thread-forming pilot
GROVE_BEND = P("GROVE_BEND", 10.0)   # Grove connector top to the floor: room for the plug and the cable's bend
PLATE_T = P("PLATE_T", 4.0)          # bottom plate (thick enough to sink the screw heads)
LIP_H = P("LIP_H", 2.0)              # bottom plate's locating lip, inside the walls
LIP_W = P("LIP_W", 1.6)
LIP_CLR = P("LIP_CLR", 0.3)
BOSS_R = P("BOSS_R", 4.5)            # corner bosses (M3 nut): square columns 2 x BOSS_R
BOSS_H = P("BOSS_H", 8.0)
NUT_AF = P("NUT_AF", 5.8)            # M3 nut 5.5 across flats + clearance
NUT_T = P("NUT_T", 2.6)
NUT_Z = P("NUT_Z", 3.0)              # nut pocket starts this far above the boss bottom
SCREW_D = P("SCREW_D", 3.4)
CB_D = P("CB_D", 6.4)                # counterbore for M3 socket / pan heads (5.5 mm)
CB_DEPTH = P("CB_DEPTH", 3.0)        # head height: flush with the bottom
USB_W = P("USB_W", 13.0)             # USB-C opening (plug overmold)
USB_H = P("USB_H", 7.5)
UNIT_X = P("UNIT_X", 21.0)           # Unit DMX center (X)
XLR_D = P("XLR_D", 22.0)             # XLR opening (the plug barrel is ~19.5)
XLR_Z = P("XLR_Z", 15.7)             # XLR center above the unit's flat back (on the floor)
LATCH_W = P("LATCH_W", 12.0)         # slot for the push latch, from the XLR opening up (the latch is at the top)
LATCH_TOP = P("LATCH_TOP", 2.5)      # slot top above the Unit DMX's top: room for the latch to move when pressed
CRADLE_H = P("CRADLE_H", 7.0)        # Unit DMX cradle on the bottom plate: L-shaped rails along both long sides,
CRADLE_W = P("CRADLE_W", 4.4)        # each with a foot round the Grove-end corner (middle left open for the plug)
CRADLE_CLR = P("CRADLE_CLR", 0.25)   # unit to the rails
CRADLE_FOOT = P("CRADLE_FOOT", 6.3)  # foot reaches this far in under the unit's Grove end
CRADLE_FOOT_T = P("CRADLE_FOOT_T", 3.1)
CRADLE_BACK = P("CRADLE_BACK", 5.2)  # rails stop this far short of the XLR face
SMA_X = P("SMA_X", 32.42)            # SMA bulkhead in the back wall, hex inside, washer + nut outside. Default: beside
SMA_H = P("SMA_H", 36.8)             # the XLR latch slot, above the Unit DMX. Center height above the floor.
                                     # (Low, toward the USB-C side under the Feather: SMA_X -20, SMA_H 9)
SMA_D = P("SMA_D", 6.6)              # 1/4-36 thread
SMA_FLAT = P("SMA_FLAT", 6.0)        # flats on the thread (5.8): stops it turning
RST_TAB_L = P("RST_TAB_L", 11.0)     # Reset: flexing tab cut in the right wall, hinged toward the back
RST_TAB_H = P("RST_TAB_H", 5.0)
RST_SLOT = P("RST_SLOT", 0.6)
RST_TAB_T = P("RST_TAB_T", 1.2)      # tab thinned to this
RST_GAP = P("RST_GAP", 0.2)          # nub to the button at rest
RST_NUB_D = P("RST_NUB_D", 3.0)
EN_LEVER_H = P("EN_LEVER_H", 1.0)    # Enable lever: height out of the switch body (measured)
EN_LEVER_W = P("EN_LEVER_W", 1.5)    # its width along Y (measured)
EN_STEM = P("EN_STEM", 3.0)          # slider stem (square)
EN_TRAVEL = P("EN_TRAVEL", 1.5)      # slot play beyond the stem (the switch's throw + a little)
EN_KNOB = P("EN_KNOB", 1.5)          # stem beyond the wall
EN_PLATE_T = P("EN_PLATE_T", 1.0)
EN_ARM_T = P("EN_ARM_T", 1.2)

# ============================================================== derived
X_IN = (USB_TIP_X - CLR, RST_TIP_X + CLR)
Y_IN = (GROVE_Y[0] - CLR, max(TRIPLER_Y[1], FEATHER_Y[1]) + CLR)
Z_IN_TOP = GLASS_T + GLASS_GAP       # bezel underside
Z_TOP = Z_IN_TOP + TOP_T
Z_FLOOR = GROVE_TOP_Z - GROVE_BEND   # floor plate's top = shell's bottom edge
Z_BOT = Z_FLOOR - PLATE_T
X_OUT = (X_IN[0] - WALL, X_IN[1] + WALL)
Y_OUT = (Y_IN[0] - WALL, Y_IN[1] + WALL)
CX, CY = (X_OUT[0] + X_OUT[1]) / 2.0, (Y_OUT[0] + Y_OUT[1]) / 2.0
BOSSES = [(X_IN[0] + BOSS_R, Y_IN[0] + BOSS_R), (X_IN[0] + BOSS_R, Y_IN[1] - BOSS_R),
          (X_IN[1] - BOSS_R, Y_IN[0] + BOSS_R), (X_IN[1] - BOSS_R, Y_IN[1] - BOSS_R)]
UNIT_Y = (Y_IN[1] - UNIT_L, Y_IN[1])          # XLR face against the back wall
UNIT_XS = (UNIT_X - UNIT_W / 2.0, UNIT_X + UNIT_W / 2.0)
LEGO = [(UNIT_X + s * LEGO_PITCH / 2.0, UNIT_Y[0] + LEGO_FROM_END) for s in (-1, 1)]
XLR_ZC = Z_FLOOR + XLR_Z
SMA_ZC = Z_FLOOR + SMA_H
# Enable slider (assembled, mid-travel)
EN_TIP_Z = EN_BODY_Z - EN_LEVER_H
EN_ARM_Z = (EN_TIP_Z - 0.3 - EN_ARM_T, EN_TIP_Z - 0.3)
EN_STEM_Z = (EN_ARM_Z[0] + 1.0, EN_ARM_Z[0] + 1.0 + EN_STEM)
EN_SLOT_Y = EN_STEM + EN_TRAVEL + 0.4
EN_SLOT_Z = (EN_STEM_Z[0] - 0.2, EN_STEM_Z[1] + 0.2)
EN_PLATE_X = (X_IN[1] - 0.1 - EN_PLATE_T, X_IN[1] - 0.1)
EN_PLATE_Y = EN_SLOT_Y + 2.0
EN_PLATE_Z = (EN_ARM_Z[0], EN_SLOT_Z[1] + 1.0)
# Reset tab
RST_TAB_Y = (RST_Y - 3.0, RST_Y - 3.0 + RST_TAB_L)  # free end .. hinge
RST_TAB_Z = (RST_Z - RST_TAB_H / 2.0, RST_Z + RST_TAB_H / 2.0)


def make_geometry():
    import Rhino.Geometry as rg
    tol = 0.01
    X, Y, Z = rg.Vector3d.XAxis, rg.Vector3d.YAxis, rg.Vector3d.ZAxis

    def solidify(b):
        if b is None:
            return None
        if not b.IsSolid:
            c = b.CapPlanarHoles(tol)
            if c is not None:
                b = c
        if b.SolidOrientation == rg.BrepSolidOrientation.Inward:
            b.Flip()
        return b

    def loft_solid(curves):
        breps = rg.Brep.CreateFromLoft(curves, rg.Point3d.Unset, rg.Point3d.Unset, rg.LoftType.Straight, False)
        return solidify(breps[0]) if breps else None

    def poly(pts):
        pts = [rg.Point3d(*p) for p in pts]
        return rg.Polyline(pts + [pts[0]]).ToNurbsCurve()

    def box(a, b):
        lo = [min(a[i], b[i]) for i in range(3)]
        hi = [max(a[i], b[i]) for i in range(3)]
        return rg.Box(rg.BoundingBox(rg.Point3d(*lo), rg.Point3d(*hi))).ToBrep()

    def cyl(origin, axis, r, h):
        return rg.Cylinder(rg.Circle(rg.Plane(rg.Point3d(*origin), axis), r), h).ToBrep(True, True)

    def zcyl(x, y, r, za, zb):
        return cyl((x, y, za), Z, r, zb - za)

    def rrect(plane, w, h, r):
        r = max(0.0, min(r, w / 2.0 - 0.01, h / 2.0 - 0.01))
        u0, u1, v0, v1 = -w / 2.0, w / 2.0, -h / 2.0, h / 2.0
        Pt = plane.PointAt
        if r <= 1e-6:
            return rg.Polyline([Pt(u0, v0), Pt(u1, v0), Pt(u1, v1), Pt(u0, v1), Pt(u0, v0)]).ToNurbsCurve()
        c = r * math.cos(math.pi / 4)
        pc = rg.PolyCurve()
        pc.Append(rg.Line(Pt(u0 + r, v0), Pt(u1 - r, v0)))
        pc.Append(rg.Arc(Pt(u1 - r, v0), Pt(u1 - r + c, v0 + r - c), Pt(u1, v0 + r)))
        pc.Append(rg.Line(Pt(u1, v0 + r), Pt(u1, v1 - r)))
        pc.Append(rg.Arc(Pt(u1, v1 - r), Pt(u1 - r + c, v1 - r + c), Pt(u1 - r, v1)))
        pc.Append(rg.Line(Pt(u1 - r, v1), Pt(u0 + r, v1)))
        pc.Append(rg.Arc(Pt(u0 + r, v1), Pt(u0 + r - c, v1 - r + c), Pt(u0, v1 - r)))
        pc.Append(rg.Line(Pt(u0, v1 - r), Pt(u0, v0 + r)))
        pc.Append(rg.Arc(Pt(u0, v0 + r), Pt(u0 + r - c, v0 + r - c), Pt(u0 + r, v0)))
        return pc

    def rprism(xs, ys, za, zb, r):
        """Rounded-rectangle prism (vertical edges rounded r)."""
        pl = lambda z: rg.Plane(rg.Point3d((xs[0] + xs[1]) / 2.0, (ys[0] + ys[1]) / 2.0, z), X, Y)
        w, h = xs[1] - xs[0], ys[1] - ys[0]
        return loft_solid([rrect(pl(za), w, h, r), rrect(pl(zb), w, h, r)])

    def wall_hole(axis, center, w, h, r, depth):
        """Rounded-rectangle hole along X or Y through a wall. w across (Y or X), h in Z."""
        cx, cy, cz = center
        if axis == "x":
            pl = lambda d: rg.Plane(rg.Point3d(cx + d, cy, cz), Y, Z)
        else:
            pl = lambda d: rg.Plane(rg.Point3d(cx, cy + d, cz), X, Z)
        return loft_solid([rrect(pl(-depth / 2.0), w, h, r), rrect(pl(depth / 2.0), w, h, r)])

    def hexprism(x, y, af, za, zb):
        rc = af / math.sqrt(3)
        ring = lambda z: poly([(x + rc * math.cos(math.radians(60 * k)), y + rc * math.sin(math.radians(60 * k)), z)
                               for k in range(6)])
        return loft_solid([ring(za), ring(zb)])

    def vol(b):
        return abs(b.GetVolume())

    def union(parts):
        """Union one part at a time onto the first (all-at-once unions of overlapping pieces drop the main body)."""
        parts = [p for p in parts if p is not None]
        if not parts:
            return None, False
        a, ok = parts[0], True
        for p in parts[1:]:
            r = rg.Brep.CreateBooleanUnion([a, p], tol)
            if not r:
                ok = False
                continue
            a = max(r, key=vol)
        return a, ok

    def diff(a, cutters, problems, label):
        for name, c in cutters:
            if a is None:
                return None
            if c is None:
                problems.append("%s: no %s cutter" % (label, name))
                continue
            r = rg.Brep.CreateBooleanDifference(a, c, tol)
            if not r:
                problems.append("%s: cut %s failed" % (label, name))
                continue
            a = max(r, key=vol)
        return a

    problems, report = [], []

    # ---------------------------------------------------------- shell
    shell = rprism(X_OUT, Y_OUT, Z_FLOOR, Z_TOP, CORNER_R)
    cavity = rprism(X_IN, Y_IN, Z_FLOOR - 1.0, Z_IN_TOP, 1.0)
    keep = []                                      # corner bosses: square columns left out of the cavity
    for i, (bx, by) in enumerate(BOSSES):          # (a union at the open bottom edge's plane fails in Rhino)
        sx = 1.0 if bx > CX else -1.0
        sy = 1.0 if by > CY else -1.0
        keep.append(("boss %d" % (i + 1), box((bx - sx * BOSS_R, by - sy * BOSS_R, Z_FLOOR - 2.0),
                                              (bx + sx * (BOSS_R + 3.0), by + sy * (BOSS_R + 3.0), Z_FLOOR + BOSS_H))))
    cavity = diff(cavity, keep, problems, "cavity")
    shell = diff(shell, [("cavity", cavity)], problems, "shell")
    adds = []
    for hx, hy in TFT_HOLES:                       # posts from the bezel down to the board's front face
        adds.append(zcyl(hx, hy, POST_D / 2.0, 0.0, Z_IN_TOP + 0.2))
    shell, ok = union([shell] + adds)
    if not ok:
        problems.append("shell: union of posts/bosses failed")

    cuts = []
    wx0, wx1 = ACTIVE_X[0] - WIN_MARGIN, ACTIVE_X[1] + WIN_MARGIN
    wy0, wy1 = ACTIVE_Y[0] - WIN_MARGIN, ACTIVE_Y[1] + WIN_MARGIN
    ch = max(0.0, min(WIN_CHAMFER, TOP_T - 0.4))
    cuts.append(("window", rprism((wx0, wx1), (wy0, wy1), Z_IN_TOP - 0.5, Z_TOP + 0.5, 0.5)))
    if ch > 0.05:
        wpl = lambda z: rg.Plane(rg.Point3d((wx0 + wx1) / 2.0, (wy0 + wy1) / 2.0, z), X, Y)
        cuts.append(("window chamfer", loft_solid([rrect(wpl(Z_TOP - ch), wx1 - wx0, wy1 - wy0, 0.5),
                                                   rrect(wpl(Z_TOP + 0.5), wx1 - wx0 + 2 * (ch + 0.5),
                                                         wy1 - wy0 + 2 * (ch + 0.5), 0.5 + ch + 0.5)])))
    for i, (hx, hy) in enumerate(TFT_HOLES):
        cuts.append(("TFT pilot %d" % (i + 1), zcyl(hx, hy, PILOT_D / 2.0, -0.5, Z_TOP - 0.8)))
    for i, (bx, by) in enumerate(BOSSES):
        sx = 1.0 if bx > CX else -1.0
        cuts.append(("boss %d screw" % (i + 1), zcyl(bx, by, SCREW_D / 2.0, Z_FLOOR - 1.0, Z_FLOOR + BOSS_H + 1.0)))
        nz0, nz1 = Z_FLOOR + NUT_Z, Z_FLOOR + NUT_Z + NUT_T
        cuts.append(("boss %d nut" % (i + 1), hexprism(bx, by, NUT_AF, nz0, nz1)))
        cuts.append(("boss %d nut channel" % (i + 1),
                     box((bx, by - NUT_AF / 2.0, nz0), (bx - sx * (BOSS_R + 2.0), by + NUT_AF / 2.0, nz1))))
    # left wall: USB-C
    cuts.append(("USB", wall_hole("x", (X_IN[0] - WALL / 2.0, USB_Y, USB_ZC), USB_W, USB_H, 2.0, WALL + 2.0)))
    # back wall: XLR keyhole (round opening + latch slot above it), SMA double-D
    cuts.append(("XLR", cyl((UNIT_X, Y_IN[1] - 1.0, XLR_ZC), Y, XLR_D / 2.0, WALL + 2.0)))
    cuts.append(("XLR latch slot", box((UNIT_X - LATCH_W / 2.0, Y_IN[1] - 1.0, XLR_ZC),
                                       (UNIT_X + LATCH_W / 2.0, Y_OUT[1] + 1.0, Z_FLOOR + UNIT_D + LATCH_TOP))))
    sma = cyl((SMA_X, Y_IN[1] - 1.0, SMA_ZC), Y, SMA_D / 2.0, WALL + 2.0)
    r = rg.Brep.CreateBooleanIntersection(sma, box((SMA_X - SMA_FLAT / 2.0, Y_IN[1] - 2.0, SMA_ZC - 5.0),
                                                   (SMA_X + SMA_FLAT / 2.0, Y_OUT[1] + 2.0, SMA_ZC + 5.0)), tol)
    cuts.append(("SMA", max(r, key=vol) if r else sma))
    # right wall: Enable slider slot; Reset flexing tab (U slot, thinned from inside)
    cuts.append(("Enable slot", box((X_IN[1] - 1.0, EN_Y - EN_SLOT_Y / 2.0, EN_SLOT_Z[0]),
                                    (X_OUT[1] + 1.0, EN_Y + EN_SLOT_Y / 2.0, EN_SLOT_Z[1]))))
    ty0, ty1 = RST_TAB_Y
    tz0, tz1 = RST_TAB_Z
    s = RST_SLOT
    xa, xb = X_IN[1] - 1.0, X_OUT[1] + 1.0
    cuts.append(("Reset slot top", box((xa, ty0 - s, tz1), (xb, ty1, tz1 + s))))
    cuts.append(("Reset slot bottom", box((xa, ty0 - s, tz0 - s), (xb, ty1, tz0))))
    cuts.append(("Reset slot end", box((xa, ty0 - s, tz0 - s), (xb, ty0, tz1 + s))))
    cuts.append(("Reset tab thinning", box((xa, ty0 - s, tz0 - s), (X_OUT[1] - RST_TAB_T, ty1, tz1 + s))))
    shell = diff(shell, cuts, problems, "shell")
    nub_x0 = RST_TIP_X + RST_GAP
    nub = cyl((nub_x0, RST_Y, RST_Z), X, RST_NUB_D / 2.0, (X_OUT[1] - RST_TAB_T) - nub_x0 + 0.3)
    if shell is not None:
        shell, ok = union([shell, nub])
        if not ok:
            problems.append("shell: Reset nub union failed")

    # ---------------------------------------------------------- bottom plate
    bottom = rprism(X_OUT, Y_OUT, Z_BOT, Z_FLOOR, CORNER_R)
    # locating lip: straight bars inside the walls, stopping short of the corner bosses and the Unit DMX's XLR end
    lx0, lx1 = X_IN[0] + LIP_CLR, X_IN[1] - LIP_CLR
    ly0, ly1 = Y_IN[0] + LIP_CLR, Y_IN[1] - LIP_CLR
    za, zb = Z_FLOOR - 0.2, Z_FLOOR + LIP_H
    gx0, gx1 = X_IN[0] + 2 * BOSS_R + 0.5, X_IN[1] - 2 * BOSS_R - 0.5
    gy0, gy1 = Y_IN[0] + 2 * BOSS_R + 0.5, Y_IN[1] - 2 * BOSS_R - 0.5
    bars = [box((gx0, ly0, za), (gx1, ly0 + LIP_W, zb)),                         # front
            box((gx0, ly1 - LIP_W, za), (UNIT_XS[0] - 1.0, ly1, zb)),            # back, left of the unit
            box((UNIT_XS[1] + 1.0, ly1 - LIP_W, za), (gx1, ly1, zb)),            # back, right of the unit
            box((lx0, gy0, za), (lx0 + LIP_W, gy1, zb)),                         # left
            box((lx1 - LIP_W, gy0, za), (lx1, gy1, zb))]                         # right
    bars = [bb for bb, (u0, u1) in zip(bars, [(gx0, gx1), (gx0, UNIT_XS[0] - 1.0), (UNIT_XS[1] + 1.0, gx1),
                                               (gy0, gy1), (gy0, gy1)]) if u1 - u0 > 2.0]
    # Unit DMX cradle (after the user's mockup, 2026-12-17)
    cy0 = UNIT_Y[0] - CRADLE_CLR - CRADLE_FOOT_T
    for sgn, xe in ((-1, UNIT_XS[0] - CRADLE_CLR), (1, UNIT_XS[1] + CRADLE_CLR)):
        xo = xe + sgn * CRADLE_W
        y_end = UNIT_Y[1] - CRADLE_BACK
        for bx, by in BOSSES:                      # stop short of a corner boss in the rail's path
            if min(xe, xo) < bx + BOSS_R and max(xe, xo) > bx - BOSS_R and by > CY:
                y_end = min(y_end, by - BOSS_R - 0.5)
        bars.append(box((xe, cy0, Z_FLOOR - 0.2), (xo, y_end, Z_FLOOR + CRADLE_H)))
        bars.append(box((xo, cy0, Z_FLOOR - 0.2), (xe - sgn * (CRADLE_CLR + CRADLE_FOOT), cy0 + CRADLE_FOOT_T,
                                                    Z_FLOOR + CRADLE_H)))
    bottom, ok = union([bottom] + bars)
    if not ok:
        problems.append("bottom: union of lip failed")
    bcuts = []
    for i, (bx, by) in enumerate(BOSSES + LEGO):
        bcuts.append(("screw %d" % (i + 1), zcyl(bx, by, SCREW_D / 2.0, Z_BOT - 1.0, Z_FLOOR + 1.0)))
        bcuts.append(("counterbore %d" % (i + 1), zcyl(bx, by, CB_D / 2.0, Z_BOT - 1.0, Z_BOT + min(CB_DEPTH, PLATE_T - 0.8))))
    bottom = diff(bottom, bcuts, problems, "bottom")

    # ---------------------------------------------------------- Enable slider (assembled, mid-travel)
    sz0, sz1 = EN_STEM_Z
    parts = [box((EN_PLATE_X[0], EN_Y - EN_PLATE_Y / 2.0, EN_PLATE_Z[0]),
                 (EN_PLATE_X[1], EN_Y + EN_PLATE_Y / 2.0, EN_PLATE_Z[1])),
             box((EN_PLATE_X[1] - 0.2, EN_Y - EN_STEM / 2.0, sz0), (X_OUT[1] + EN_KNOB, EN_Y + EN_STEM / 2.0, sz1))]
    gap = EN_LEVER_W + 0.3
    prong = 0.9
    arm_x0 = EN_X - 1.5 - 1.2
    parts.append(box((arm_x0, EN_Y - gap / 2.0 - prong, EN_ARM_Z[0]),
                     (EN_PLATE_X[0] + 0.2, EN_Y + gap / 2.0 + prong, EN_ARM_Z[1])))
    for sgn in (-1, 1):
        y0 = EN_Y + sgn * gap / 2.0
        parts.append(box((arm_x0, min(y0, y0 + sgn * prong), EN_ARM_Z[1] - 0.2),
                         (EN_X + 1.5, max(y0, y0 + sgn * prong), EN_BODY_Z - 0.3)))
    slider, ok = union(parts)
    if not ok:
        problems.append("slider: union failed")

    # ---------------------------------------------------------- fit test: the right wall's Reset/Enable corner
    fit = None
    if shell is not None:
        clip = box((X_IN[1] - 8.0, EN_Y - EN_PLATE_Y / 2.0 - 3.0, -10.0), (X_OUT[1] + 1.0, 34.0, Z_TOP + 1.0))
        r = rg.Brep.CreateBooleanIntersection(shell, clip, tol)
        if r:
            fit = max(r, key=vol)

    # ---------------------------------------------------------- reference (boxes; export adds the TFT model)
    refs = [("tft_pcb", box((TFT_X[0], TFT_Y[0], -PCB_T), (TFT_X[1], TFT_Y[1], 0.0))),
            ("glass", box((GLASS_X[0], GLASS_Y[0], 0.0), (GLASS_X[1], GLASS_Y[1], GLASS_T))),
            ("reset", box((39.08, 15.42, -5.07), (RST_TIP_X, 22.67, -0.57))),
            ("enable_body", box((37.1, 6.56, EN_BODY_Z), (40.6, 13.76, -1.17))),
            ("enable_lever", box((EN_X - 0.75, EN_Y - EN_LEVER_W / 2.0, EN_TIP_Z), (EN_X + 0.75, EN_Y + EN_LEVER_W / 2.0, EN_BODY_Z))),
            ("sd", box(*SD_BOX)), ("stemma_qt", box(*QT_BOX)),
            ("tft_sockets", box((STACK_X[0] + 4.0, -12.0, TRIPLER_Z[1]), (STACK_X[1] - 4.0, 12.0, -PCB_T))),
            ("tripler", box((STACK_X[0], TRIPLER_Y[0], TRIPLER_Z[0]), (STACK_X[1], TRIPLER_Y[1], TRIPLER_Z[1]))),
            ("wing_sockets", box((STACK_X[0] + 4.0, -34.0, WING_PCB_Z[1]), (STACK_X[1] - 4.0, 34.0, TRIPLER_Z[0]))),
            ("feather", box((STACK_X[0], FEATHER_Y[0], RFM_Z), (STACK_X[1], FEATHER_Y[1], WING_PCB_Z[1]))),
            ("feather_jst", box((STACK_X[0] + 6.97, FEATHER_Y[0], WING_PCB_Z[0] - 4.8), (STACK_X[0] + 14.87, FEATHER_Y[1], WING_PCB_Z[0]))),
            ("feather_usb", box((USB_TIP_X, USB_Y - 4.5, USB_ZC - 2.1), (USB_TIP_X + 7.9, USB_Y + 4.5, USB_ZC + 2.1))),
            ("grove_wing", box((STACK_X[0], GROVE_Y[0], GROVE_TOP_Z), (STACK_X[1], GROVE_Y[1], WING_PCB_Z[1]))),
            ("unit_body", box((UNIT_XS[0], UNIT_Y[0], Z_FLOOR), (UNIT_XS[1], UNIT_Y[1], Z_FLOOR + UNIT_T))),
            ("unit_xlr", box((UNIT_XS[0], UNIT_Y[1] - UNIT_XLR_LEN, Z_FLOOR), (UNIT_XS[1], UNIT_Y[1], Z_FLOOR + UNIT_D - 2.0))),
            ("unit_latch", box((UNIT_X - 3.5, UNIT_Y[1] - 2.0, Z_FLOOR + UNIT_D - 6.0), (UNIT_X + 3.5, UNIT_Y[1] + LATCH_OUT, Z_FLOOR + UNIT_D))),
            ("sma_inside", cyl((SMA_X, Y_IN[1] - 9.0, SMA_ZC), Y, 4.0, 9.0))]

    # ---------------------------------------------------------- hardware (reference: screws and nuts as assembled)
    def socket_screw(x, y, z0, length):
        """M3 socket head, head bottom at z0, pointing up."""
        head = zcyl(x, y, M3_HEAD_D / 2.0, z0, z0 + M3_HEAD_H)
        sock = hexprism(x, y, M3_SOCKET, z0 - 0.5, z0 + 1.6)
        r = rg.Brep.CreateBooleanDifference(head, sock, tol)
        head = max(r, key=vol) if r else head
        return union([head, zcyl(x, y, M3_D / 2.0, z0 + M3_HEAD_H - 0.1, z0 + M3_HEAD_H + length)])[0]

    def nut(x, y, z0):
        n = hexprism(x, y, M3_NUT_AF, z0, z0 + M3_NUT_T)
        r = rg.Brep.CreateBooleanDifference(n, zcyl(x, y, M3_D / 2.0, z0 - 1.0, z0 + M3_NUT_T + 1.0), tol)
        return max(r, key=vol) if r else n

    head_z = Z_BOT + min(CB_DEPTH, PLATE_T - 0.8) - M3_HEAD_H     # head top at the counterbore's floor
    hardware = []
    for i, (bx, by) in enumerate(BOSSES):
        hardware.append(("plate_screw_%d" % (i + 1), socket_screw(bx, by, head_z, PLATE_SCREW_L)))
        hardware.append(("plate_nut_%d" % (i + 1), nut(bx, by, Z_FLOOR + NUT_Z + (NUT_T - M3_NUT_T) / 2.0)))
    for i, (lx, ly) in enumerate(LEGO):
        hardware.append(("unit_screw_%d" % (i + 1), socket_screw(lx, ly, head_z, UNIT_SCREW_L)))
        hardware.append(("unit_nut_%d" % (i + 1), nut(lx, ly, Z_FLOOR + UNIT_T)))
    for i, (hx, hy) in enumerate(TFT_HOLES):
        h0 = -PCB_T - M25_HEAD_H
        hardware.append(("tft_screw_%d" % (i + 1), union([zcyl(hx, hy, M25_HEAD_D / 2.0, h0, -PCB_T),
                                                          zcyl(hx, hy, M25_D / 2.0, -PCB_T - 0.1, -PCB_T + M25_L)])[0]))
    unit_tip = head_z + M3_HEAD_H + UNIT_SCREW_L - (Z_FLOOR + UNIT_T + M3_NUT_T)
    plate_tip = head_z + M3_HEAD_H + PLATE_SCREW_L - (Z_FLOOR + NUT_Z + NUT_T)

    finals = {"Shell": shell, "Bottom": bottom, "Slider": slider}
    # interference: each printed part against the boards (references shrunk 0.05 so face contact doesn't count)
    def shrunk(b):
        bb = b.GetBoundingBox(True)
        c = bb.Center
        sx, sy, sz = [max(0.01, (d - 0.1) / d) if d > 0.2 else 1.0
                      for d in (bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y, bb.Max.Z - bb.Min.Z)]
        d = b.DuplicateBrep()
        d.Transform(rg.Transform.Scale(rg.Plane(c, X, Y), sx, sy, sz))
        return d
    hits = []
    for pname, part in finals.items():
        if part is None:
            continue
        for rname, rb in refs:
            if (pname, rname) == ("Slider", "enable_lever"):
                continue   # the fork straddles the lever
            r = rg.Brep.CreateBooleanIntersection(part, shrunk(rb), tol)
            v = sum(x.GetVolume() for x in r) if r else 0.0
            if v > 0.01:
                hits.append("%s / %s: %.2f mm3" % (pname, rname, v))
    if shell is not None and slider is not None:
        r = rg.Brep.CreateBooleanIntersection(shell, slider, tol)
        v = sum(x.GetVolume() for x in r) if r else 0.0
        if v > 0.01:
            hits.append("Shell / Slider: %.2f mm3" % v)
    for hname, hb in hardware:                     # screws and nuts against the printed parts
        if hb is None:
            problems.append("hardware: no %s" % hname)
            continue
        for pname, part in finals.items():
            if part is None or (pname == "Shell" and hname.startswith("tft_screw")):
                continue   # the TFT screws thread into the posts' pilots
            hs = shrunk(hb)
            if "screw" in hname:                   # heads seat on the counterbore floors: lift off that contact
                hs.Transform(rg.Transform.Translation(0, 0, -0.1 if hname.startswith(("plate", "unit")) else 0.1))
            r = rg.Brep.CreateBooleanIntersection(part, hs, tol)
            v = sum(x.GetVolume() for x in r) if r else 0.0
            if v > 0.01:
                hits.append("%s / %s: %.2f mm3" % (pname, hname, v))
    report.append("interference: " + ("none" if not hits else "; ".join(hits)))
    for k, v in finals.items():
        report.append("%s: %s" % (k, "OK" if v is not None and v.IsSolid else "PROBLEM"))
    report += problems
    report.append("outside: %.1f x %.1f x %.1f mm (X %.1f..%.1f, Y %.1f..%.1f, Z %.1f..%.1f)"
                  % (X_OUT[1] - X_OUT[0], Y_OUT[1] - Y_OUT[0], Z_TOP - Z_BOT, X_OUT[0], X_OUT[1], Y_OUT[0],
                     Y_OUT[1], Z_BOT, Z_TOP))
    report.append("inside: %.1f x %.1f, %.1f deep from the bezel to the floor"
                  % (X_IN[1] - X_IN[0], Y_IN[1] - Y_IN[0], Z_IN_TOP - Z_FLOOR))
    report.append("window: %.1f x %.1f mm (lit area + %.1f each side), bezel %.1f over the glass, %.1f gap"
                  % (wx1 - wx0, wy1 - wy0, WIN_MARGIN, TOP_T, GLASS_GAP))
    report.append("TFT: 4x M2.5 x 6 thread-forming from the back into the posts (pilot %.1f, %.1f deep)"
                  % (PILOT_D, Z_TOP - 0.8))
    skin = PLATE_T - min(CB_DEPTH, PLATE_T - 0.8)
    report.append("closing: 4x M3 socket/pan head from below (counterbore %.1f x %.1f), nuts slid into the bosses from "
                  "inside; screw length %.1f-%.1f (M3 x 8)" % (CB_D, min(CB_DEPTH, PLATE_T - 0.8),
                                                               skin + NUT_Z + NUT_T + 0.3, skin + BOSS_H))
    report.append("floor %.1f below the Grove connectors; Unit DMX top %.1f, %.1f under the TFT board"
                  % (GROVE_BEND, Z_FLOOR + UNIT_D, -PCB_T - (Z_FLOOR + UNIT_D)))
    report.append("XLR: %.1f opening, center %.1f above the floor at X %.1f; latch slot %.1f wide above it, top %.1f "
                  "above the Unit DMX" % (XLR_D, XLR_Z, UNIT_X, LATCH_W, LATCH_TOP))
    report.append("screw ends: plate screws %.1f past their nuts, Unit DMX screws %.1f past theirs"
                  % (plate_tip, unit_tip))
    report.append("Unit DMX: 2x M3 socket/pan head up through the plate and its Lego holes (X %.1f / %.1f), nuts on "
                  "top; screw length >= %.1f (M3 x 14)" % (LEGO[0][0], LEGO[1][0], skin + UNIT_T + 2.4 + 0.5))
    report.append("SMA: X %.1f, %.1f above the floor (D hole %.1f / flats %.1f); hex body %.1f above the Unit DMX, %.1f "
                  "under the TFT board" % (SMA_X, SMA_H, SMA_D, SMA_FLAT, SMA_ZC - 4.0 - (Z_FLOOR + UNIT_D),
                                           -PCB_T - (SMA_ZC + 4.0)))
    report.append("Reset tab: %.1f x %.1f, %.1f thick, nub %.1f from the button" % (RST_TAB_L, RST_TAB_H, RST_TAB_T,
                                                                                 RST_GAP))
    report.append("Enable slider: stem %.1f in a %.1f slot (+/-%.2f travel), lever %.1f wide x %.1f high (measured)"
                  % (EN_STEM, EN_SLOT_Y, (EN_SLOT_Y - EN_STEM) / 2.0, EN_LEVER_W, EN_LEVER_H))
    return finals, fit, refs, report, hardware


try:
    import Rhino  # noqa: F401
    _IN_RHINO = True
except ImportError:
    _IN_RHINO = False

if _IN_RHINO and not globals().get("_NO_AUTORUN"):
    _f, fit_test, _refs, _report, _hw = make_geometry()
    shell, bottom, slider = _f["Shell"], _f["Bottom"], _f["Slider"]
    fit_test = [fit_test, slider]
    boards = [_b for _, _b in _refs]
    hardware = [_b for _, _b in _hw]
    for _line in _report:
        print(_line)
