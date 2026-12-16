# NeoPuck Pro - carrier case -- parametric geometry (Rhino 9, CPython)
#
# This file is the body of the Grasshopper "Python 3 Script" component that make_carrier_case_gh.py builds,
# and export_carrier_case.py runs it directly too (same pattern as retro_metro/case).
# Inputs: number sliders named after the P("NAME", default) parameters below.
# Outputs: out (text report), ring, base_cap, top_cap, diffuser, fit_test, boards (reference).
#
# Four printed parts:
#   ring      short open cylinder; the board sits on three tabs (H1-H3, M3 screw from the top into a trapped nut);
#             male thread at both ends; slots for SW1 and (optional) USB-C; groove inside for the antenna wire
#   base_cap  screws onto the bottom thread, covers the AA holders
#   top_cap   screws onto the top thread; its flange clamps the diffuser's rim against the ring's top end
#   diffuser  disc the ring's diameter; flat, or plano-convex (flat underside, domed top) with DOME > 0.
#             With DIFF_HOLE > 0 it is a retaining ring instead: a sheet of diffusion filter (FILTER_T thick, cut
#             to the ring's outside, which doubles as the cutting template) is pinched between it and the cap flange
#
# Coordinates (mm): origin at the board center, top view as in KiCad (X right, Y up = KiCad -Y), Z up,
# Z = 0 at the underside of the PCB (the board sits on the tabs at Z = 0). Board facts are from
# hardware/carrier/gen_board.py and the populated 3D export (export_3d.py), 2026-12-14.
from __future__ import print_function, division
import math


def P(name, default):
    v = globals().get(name)
    return float(default if v is None else v)


# ============================================================== fixed data (the board)
R_BOARD = 48.5                     # 97 mm round
PCB_T = 1.6
R_HOLE = R_BOARD - 5.5             # enclosure holes H1-H3: M3, on these bearings (gen_board.py hole_at)


def _hole(kx, ky):
    a = math.atan2(-ky, kx)        # KiCad Y down -> our Y up
    return (R_HOLE * math.cos(a), R_HOLE * math.sin(a))


HOLES = [_hole(34.0, -18.5), _hole(20.4, 31.5), _hole(-37.0, -5.0)]
SW1_DEG = 156.0                    # slide switch lever: r 44.5..47.5, 0.8..1.5 mm above the board top
SW1_Z = PCB_T + 1.15
USB_DEG = 90.0                     # USB-C of the QT Py / XIAO, at the board's notch
ANT_DEG = -74.0                    # RFM69 ANT pad, (9.9, -34.8), ~4.2 mm above the board top
TOP_PARTS_H = 11.1                 # tallest part above the board top on the model (MiniBoost on its header)
BOTTOM_PARTS_D = 14.3              # AA holders below the board's underside (model; cells may stand a little lower)

# ============================================================== parameters
CLR = P("CLR", 0.4)                  # board edge to the ring's inside wall
WALL = P("WALL", 2.4)                # ring wall, inside to thread root
PITCH = P("PITCH", 3.0)              # thread pitch (45 degree flanks: print-friendly both ways up)
TH_DEPTH = P("TH_DEPTH", 1.0)        # thread depth
TURNS = P("TURNS", 1.5)              # thread turns at each end
TH_CLR = P("TH_CLR", 0.3)            # radial clearance, male to female (also gives axial play on 45 deg flanks)
TH_AX_CLR = P("TH_AX_CLR", 0.1)      # extra axial play: the female tooth is this much thinner each side
LED_GAP = P("LED_GAP", 23.0)         # board top to the diffuser's underside (the ring's top end)
DIFF_T = P("DIFF_T", 1.6)            # diffuser thickness (rim, and the flat disc)
DOME = P("DOME", 0.0)                # 0 = flat disc; > 0 = domed top this much higher at the center (flat underside)
DIFF_HOLE = P("DIFF_HOLE", 88.93)    # hole in the diffuser: 0 = solid disc; up to CAP_OPENING = filter retaining ring
FILTER_T = P("FILTER_T", 0.05)       # diffusion filter sheet between the retaining ring and the cap flange (0 = none)
CAP_OPENING = P("CAP_OPENING", 88.93)   # window in the top cap (diameter)
CAP_T = P("CAP_T", 2.0)              # top cap flange thickness
CAP_WALL = P("CAP_WALL", 2.2)        # cap skirt wall outside the thread teeth
GRIP = P("GRIP", 0)                 # grip ribs around each cap (0 = smooth)
GRIP_A = P("GRIP_A", 0.5)            # rib height (half the peak-to-valley)
OPEN_CHAMFER = P("OPEN_CHAMFER", 1.0)  # 45 deg chamfer on the window's outer edge
TOP_FILLET = P("TOP_FILLET", 0.0)    # round on the top cap's top outer edge (0 = sharp; limited to keep the wall whole)
BELOW = P("BELOW", 16.5)             # board underside to the base cap's floor (holders + the cells' overhang)
FLOOR = P("FLOOR", 2.0)
BASE_FILLET = P("BASE_FILLET", 0.0)  # round on the base cap's bottom outer edge (0 = sharp; limited likewise)
TAB_W = P("TAB_W", 10.0)             # tab width (tangential)
TAB_SKIN = P("TAB_SKIN", 1.2)        # plastic between the board and the nut
TAB_REACH = P("TAB_REACH", 5.0)      # tab reaches this far inside the hole center
SCREW_D = P("SCREW_D", 3.4)          # M3 clearance
NUT_AF = P("NUT_AF", 5.8)            # M3 nut 5.5 across flats + clearance
USB_SLOT = P("USB_SLOT", 1)          # 1 = opening for USB-C; 2 = notch open to the ring top (unscrew the top cap to
                                     # plug in: lets LED_GAP go lower than the slot allows); 0 = none
USB_W = P("USB_W", 13.0)
USB_H = P("USB_H", 7.5)
USB_Z = P("USB_Z", 10.5)             # USB-C center above the board top (QT Py on socket headers: measure)
SW1_W = P("SW1_W", 11.88)              # SW1 access slot
SW1_H = P("SW1_H", 5.14)
ANT_Z = P("ANT_Z", 4.5)              # antenna groove center above the board top
ANT_ARC = P("ANT_ARC", 90.0)         # groove length in degrees, clockwise from the ANT pad's bearing
ANT_W = P("ANT_W", 1.3)              # groove height (wire diameter + play)
ANT_D = P("ANT_D", 1.0)              # groove depth into the wall

OVERLAP = 0.3

# ============================================================== derived
RI = R_BOARD + CLR                   # ring inside
RO = RI + WALL                       # ring thread root (outside)
RC = RO + TH_DEPTH                   # male crest
CREST = max(0.2, (PITCH - 2 * TH_DEPTH) / 2.0)   # crest flat: male + female teeth fill one pitch
BASE_W = CREST + 2 * TH_DEPTH                    # tooth width at its root
TH_LEN = TURNS * PITCH + BASE_W                  # axial length of a thread zone
BORE = RC + TH_CLR                   # cap bore (female root)
CAP_R = BORE + CAP_WALL              # cap outside (mean, before grip ribs)
Z_SEAT = PCB_T + LED_GAP             # ring top end = diffuser underside
TOP_TH = (Z_SEAT - 0.5 - TH_LEN, Z_SEAT - 0.5)
R_TAB_IN = R_HOLE - TAB_REACH
R_TAB_OUT = RI + OVERLAP + 0.5      # tab's outer end, buried in the wall
WEDGE_D = 3.0 + (R_TAB_OUT - R_TAB_IN)   # tab depth at its outer end (45 degree underside)
Z_RB = -WEDGE_D - 0.5                # ring bottom end
BOT_TH = (Z_RB + 0.5, Z_RB + 0.5 + TH_LEN)
Z_FLOOR_TOP = -BELOW
Z_BOT = Z_FLOOR_TOP - FLOOR
Z_FLANGE = Z_SEAT + DIFF_T + FILTER_T   # top cap flange underside (clamps the diffuser, or the filter on the retaining ring)
Z_DIFF_TOP = Z_SEAT + DIFF_T
Z_TOP = Z_FLANGE + CAP_T
R_OPEN = min(CAP_OPENING / 2.0, RO - 3.0)
R_DIFF = RO - 0.3                    # passes the cap's female teeth (crest at RO + TH_CLR)
R_DHOLE = max(0.0, min(DIFF_HOLE / 2.0, R_OPEN))   # never wider than the cap window: the flange must overlap it
USB_ZC = PCB_T + USB_Z


def _seg_dist(p, a, b):
    ax, az = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * az) / (ax * ax + az * az or 1e-9)))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * az)


def fit_fillet(want, r_edge, z_edge, down, inner, margin=0.8):
    """Largest fillet <= want on the outer edge (r_edge, z_edge) whose arc stays margin clear of the part's inside
    surface (inner: (r, z) polyline in the profile). down: the arc runs down from a top edge (else up)."""
    f = max(0.0, want)
    while f > 0.05:
        cr, cz = r_edge - f, (z_edge - f) if down else (z_edge + f)
        arc = [(cr + f * math.sin(math.radians(a)), cz + (1 if down else -1) * f * math.cos(math.radians(a)))
               for a in range(0, 91, 5)]
        if min(_seg_dist(p, inner[i], inner[i + 1]) for p in arc for i in range(len(inner) - 1)) >= margin:
            return f
        f -= 0.05
    return 0.0
ANT_ZC = PCB_T + ANT_Z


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

    def loft_solid(curves, straight=True):
        lt = rg.LoftType.Straight if straight else rg.LoftType.Normal
        breps = rg.Brep.CreateFromLoft(curves, rg.Point3d.Unset, rg.Point3d.Unset, lt, False)
        return solidify(breps[0]) if breps else None

    def poly(pts):
        pts = [rg.Point3d(*p) for p in pts]
        return rg.Polyline(pts + [pts[0]]).ToNurbsCurve()

    def revolve(rz, a0=0.0, a1=360.0):
        """Closed (r, z) profile turned about the Z axis (a0..a1 degrees)."""
        crv = poly([(r, 0.0, z) for r, z in rz])
        rs = rg.RevSurface.Create(crv, rg.Line(rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 1)),
                                  math.radians(a0), math.radians(a1))
        return solidify(rg.Brep.CreateFromRevSurface(rs, True, True))

    def cyl(x, y, r, za, zb):
        return rg.Cylinder(rg.Circle(rg.Plane(rg.Point3d(x, y, za), Z), r), zb - za).ToBrep(True, True)

    def at(deg, r, t, z):
        a = math.radians(deg)
        return (r * math.cos(a) - t * math.sin(a), r * math.sin(a) + t * math.cos(a), z)

    def radial_block(deg, rz, w):
        """(r, z) profile at bearing deg, extruded w wide across the bearing."""
        return loft_solid([poly([at(deg, r, -w / 2.0, z) for r, z in rz]),
                           poly([at(deg, r, w / 2.0, z) for r, z in rz])])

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

    def wall_slot(deg, w, h, zc, r_corner, r_in, r_out):
        """Rounded-rectangle hole through the wall at bearing deg."""
        a = math.radians(deg)
        rad, tan = rg.Vector3d(math.cos(a), math.sin(a), 0), rg.Vector3d(-math.sin(a), math.cos(a), 0)
        pl = lambda r: rg.Plane(rg.Point3d(r * math.cos(a), r * math.sin(a), zc), tan, Z)
        return loft_solid([rrect(pl(r_in), w, h, r_corner), rrect(pl(r_out), w, h, r_corner)])

    def thread(z0, r_base, depth, base_w, crest, outward, turns):
        """Helical tooth (right-hand), lofted through profile sections. outward: male (teeth stand out from
        r_base); else female (teeth stand in from r_base). The tooth is embedded OVERLAP into its wall.
        The first and last 40 degrees ramp up from a quarter of the depth, so the ends don't snag."""
        n = max(8, int(round(turns * 40)))
        sgn = 1.0 if outward else -1.0
        total = turns * 360.0
        secs = []
        for i in range(n + 1):
            deg = total * i / n
            ramp = min(1.0, 0.25 + 0.75 * min(deg, total - deg) / 40.0)
            d = depth * ramp
            zc = z0 + base_w / 2.0 + PITCH * deg / 360.0
            hb, hc = base_w / 2.0, max(crest / 2.0, base_w / 2.0 - d)
            rz = [(r_base - sgn * OVERLAP, zc - hb), (r_base, zc - hb), (r_base + sgn * d, zc - hc),
                  (r_base + sgn * d, zc + hc), (r_base, zc + hb), (r_base - sgn * OVERLAP, zc + hb)]
            secs.append(poly([at(deg, r, 0.0, z) for r, z in rz]))
        return loft_solid(secs, straight=False)

    def union(parts):
        parts = [p for p in parts if p is not None]
        r = rg.Brep.CreateBooleanUnion(parts, tol)
        if not r:
            return None, False
        return max(r, key=lambda b: b.GetVolume()), True

    def diff(a, cutters, problems, label):
        for name, c in cutters:
            if c is None:
                problems.append("%s: no %s cutter" % (label, name))
                continue
            r = rg.Brep.CreateBooleanDifference(a, c, tol)
            if not r:
                problems.append("%s: cut %s failed" % (label, name))
                continue
            a = max(r, key=lambda b: b.GetVolume())
        return a

    def lobed_tube(r_mean, za, zb):
        n = int(round(GRIP))
        if n < 3 or GRIP_A <= 0:
            return cyl(0, 0, r_mean, za, zb)
        k = n * 8
        pts = []
        for i in range(k):
            a = 2 * math.pi * i / k
            r = r_mean + GRIP_A * math.cos(n * a)
            pts.append(rg.Point3d(r * math.cos(a), r * math.sin(a), za))
        crv = rg.NurbsCurve.Create(True, 3, pts)      # periodic cubic through the rib control points: smooth, closed
        face = rg.Brep.CreatePlanarBreps(crv, tol)[0].Faces[0]   # extruded face: capped solid
        path = rg.LineCurve(rg.Point3d(0, 0, za), rg.Point3d(0, 0, zb))
        return solidify(face.CreateExtrusion(path, True))

    def fillet_cutter(f, r_edge, z_edge, down):
        """Ring that rounds the outer edge (r_edge, z_edge) with radius f: what lies outside the quarter circle."""
        s = 1.0 if down else -1.0
        cr, cz = r_edge - f, z_edge - s * f
        far = r_edge + GRIP_A + 3.0                      # past the grip ribs too (they are rounded on the same profile)
        a, b = rg.Point3d(cr, 0, z_edge + s), rg.Point3d(cr, 0, z_edge)
        m = rg.Point3d(cr + f * math.sqrt(0.5), 0, cz + s * f * math.sqrt(0.5))
        c, d, e = rg.Point3d(r_edge, 0, cz), rg.Point3d(far, 0, cz), rg.Point3d(far, 0, z_edge + s)
        segs = [rg.Line(a, b).ToNurbsCurve(), rg.Arc(b, m, c).ToNurbsCurve(), rg.Line(c, d).ToNurbsCurve(),
                rg.Line(d, e).ToNurbsCurve(), rg.Line(e, a).ToNurbsCurve()]
        prof = rg.Curve.JoinCurves(segs, tol)[0]
        rs = rg.RevSurface.Create(prof, rg.Line(rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 1)))
        return solidify(rg.Brep.CreateFromRevSurface(rs, True, True))

    problems, report = [], []
    female_base = BASE_W - 2 * TH_AX_CLR
    female_crest = max(0.1, CREST - 2 * TH_AX_CLR)

    # ---------------------------------------------------------- ring
    ring = revolve([(RI, Z_RB), (RO, Z_RB), (RO, Z_SEAT), (RI, Z_SEAT)])
    adds = [thread(TOP_TH[0], RO, TH_DEPTH, BASE_W, CREST, True, TURNS),
            thread(BOT_TH[0], RO, TH_DEPTH, BASE_W, CREST, True, TURNS)]
    tab_cuts = []
    for i, (hx, hy) in enumerate(HOLES):
        deg = math.degrees(math.atan2(hy, hx))
        r_out = R_TAB_OUT
        adds.append(radial_block(deg, [(R_TAB_IN, 0.0), (r_out, 0.0), (r_out, -3.0 - (r_out - R_TAB_IN)),
                                       (R_TAB_IN, -3.0)], TAB_W))
        tab_cuts.append(("H%d screw" % (i + 1), cyl(hx, hy, SCREW_D / 2.0, -TAB_SKIN - 0.01, 2.0)))
        # hex channel from below: the nut slides up to TAB_SKIN under the board, a corner pointing at the center
        rc = NUT_AF / math.sqrt(3)
        hexz = lambda z: poly([(hx + rc * math.cos(math.radians(deg + 60 * k)),
                                hy + rc * math.sin(math.radians(deg + 60 * k)), z) for k in range(6)])
        tab_cuts.append(("H%d nut" % (i + 1), loft_solid([hexz(-WEDGE_D - 2.0), hexz(-TAB_SKIN)])))
    ring, ok = union([ring] + adds)
    if not ok:
        problems.append("ring: union of threads/tabs failed")
    cuts = list(tab_cuts)
    cuts.append(("SW1 slot", wall_slot(SW1_DEG, SW1_W, SW1_H, SW1_Z, 1.0, RI - 1.0, RC + 1.0)))
    if USB_SLOT >= 1.5:   # notch: from the slot's bottom edge up through the ring's top end (and its thread)
        z_lo, z_hi = USB_ZC - USB_H / 2.0, Z_SEAT + 3.0
        cuts.append(("USB notch", wall_slot(USB_DEG, USB_W, z_hi - z_lo, (z_lo + z_hi) / 2.0, 2.0, RI - 1.0, RC + 1.0)))
    elif USB_SLOT >= 0.5:
        cuts.append(("USB slot", wall_slot(USB_DEG, USB_W, USB_H, USB_ZC, 2.0, RI - 1.0, RC + 1.0)))
    cuts.append(("antenna groove", revolve([(RI - 0.5, ANT_ZC - ANT_W / 2.0), (RI + ANT_D, ANT_ZC - ANT_W / 2.0),
                                            (RI + ANT_D, ANT_ZC + ANT_W / 2.0), (RI - 0.5, ANT_ZC + ANT_W / 2.0)],
                                           ANT_DEG - ANT_ARC, ANT_DEG + 4.0)))
    ring = diff(ring, cuts, problems, "ring") if ring is not None else None

    # ---------------------------------------------------------- base cap
    base = lobed_tube(CAP_R, Z_BOT, BOT_TH[1] + 0.5)
    void = revolve([(0.0, Z_FLOOR_TOP), (RI - 1.5, Z_FLOOR_TOP), (RI - 1.5, Z_RB), (BORE, Z_RB),
                    (BORE, BOT_TH[1] + 1.5), (0.0, BOT_TH[1] + 1.5)])
    base = diff(base, [("inside", void)], problems, "base cap")
    f_base = fit_fillet(BASE_FILLET, CAP_R, Z_BOT, False,
                        [(0.0, Z_FLOOR_TOP), (RI - 1.5, Z_FLOOR_TOP), (RI - 1.5, Z_RB), (BORE, Z_RB), (BORE, BOT_TH[1])])
    if base is not None and f_base > 0.05:
        base = diff(base, [("bottom fillet", fillet_cutter(f_base, CAP_R, Z_BOT, False))], problems, "base cap")
    if base is not None:
        base, ok = union([base, thread(BOT_TH[0] - PITCH / 2.0 + TH_AX_CLR, BORE, TH_DEPTH, female_base, female_crest, False, TURNS)])
        if not ok:
            problems.append("base cap: thread union failed")

    # ---------------------------------------------------------- top cap
    top = lobed_tube(CAP_R, TOP_TH[0] - 0.5, Z_TOP)
    ch = max(0.0, min(OPEN_CHAMFER, CAP_T - 0.4))
    void = revolve([(0.0, TOP_TH[0] - 1.5), (BORE, TOP_TH[0] - 1.5), (BORE, Z_FLANGE), (R_OPEN, Z_FLANGE),
                    (R_OPEN, Z_TOP - ch), (R_OPEN + ch + 1.0, Z_TOP + 1.0), (0.0, Z_TOP + 1.0)])
    top = diff(top, [("inside", void)], problems, "top cap")
    f_top = fit_fillet(TOP_FILLET, CAP_R, Z_TOP, True, [(BORE, TOP_TH[0]), (BORE, Z_FLANGE), (R_OPEN, Z_FLANGE)])
    if top is not None and f_top > 0.05:
        top = diff(top, [("top fillet", fillet_cutter(f_top, CAP_R, Z_TOP, True))], problems, "top cap")
    if top is not None:
        top, ok = union([top, thread(TOP_TH[0] + PITCH / 2.0 + TH_AX_CLR, BORE, TH_DEPTH, female_base, female_crest, False, TURNS)])
        if not ok:
            problems.append("top cap: thread union failed")

    # ---------------------------------------------------------- diffuser (flat underside, optional domed top)
    r_dome = R_OPEN - 0.3
    if R_DHOLE > 0.05:
        diffuser = revolve([(R_DHOLE, Z_SEAT), (R_DIFF, Z_SEAT), (R_DIFF, Z_DIFF_TOP), (R_DHOLE, Z_DIFF_TOP)])
    elif DOME <= 0.05:
        diffuser = revolve([(0.0, Z_SEAT), (R_DIFF, Z_SEAT), (R_DIFF, Z_DIFF_TOP), (0.0, Z_DIFF_TOP)])
    else:
        seg = [rg.Line(rg.Point3d(0, 0, Z_SEAT), rg.Point3d(R_DIFF, 0, Z_SEAT)).ToNurbsCurve(),
               rg.Line(rg.Point3d(R_DIFF, 0, Z_SEAT), rg.Point3d(R_DIFF, 0, Z_DIFF_TOP)).ToNurbsCurve(),
               rg.Line(rg.Point3d(R_DIFF, 0, Z_DIFF_TOP), rg.Point3d(r_dome, 0, Z_DIFF_TOP)).ToNurbsCurve(),
               rg.Arc(rg.Point3d(0, 0, Z_DIFF_TOP + DOME), X, rg.Point3d(r_dome, 0, Z_DIFF_TOP)).ToNurbsCurve(),
               rg.Line(rg.Point3d(0, 0, Z_DIFF_TOP + DOME), rg.Point3d(0, 0, Z_SEAT)).ToNurbsCurve()]
        seg[3].Reverse()
        prof = rg.Curve.JoinCurves(seg, tol)[0]
        rs = rg.RevSurface.Create(prof, rg.Line(rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 1)))
        diffuser = solidify(rg.Brep.CreateFromRevSurface(rs, True, True))

    # ---------------------------------------------------------- fit test: the ring's top thread + the top cap
    fit = None
    if ring is not None:
        clip = rg.Box(rg.BoundingBox(rg.Point3d(-80, -80, TOP_TH[0] - 1.5), rg.Point3d(80, 80, Z_SEAT + 1))).ToBrep()
        r = rg.Brep.CreateBooleanIntersection(ring, clip, tol)
        if r:
            fit = max(r, key=lambda b: b.GetVolume())

    # ---------------------------------------------------------- reference
    board = cyl(0, 0, R_BOARD, 0.0, PCB_T)
    refs = [("board", board),
            ("top_parts_envelope", cyl(0, 0, R_BOARD - 4.0, PCB_T, PCB_T + TOP_PARTS_H)),
            ("bottom_parts_envelope", cyl(0, 0, R_BOARD - 6.0, -BOTTOM_PARTS_D, 0.0))]

    finals = {"Ring": ring, "BaseCap": base, "TopCap": top, "Diffuser": diffuser}
    # assembled interference (the female teeth sit half a pitch from the male ones, in the male groove)
    # (parts that touch face to face are moved 0.05 apart first: coplanar contact upsets the boolean;
    # the threads have ~0.3 mm of axial play, so this can't hide a thread clash)
    for a, b, dz in (("Ring", "TopCap", 0.0), ("Ring", "BaseCap", -0.05), ("Diffuser", "TopCap", 0.05),
                     ("Diffuser", "Ring", 0.0)):
        if finals[a] is None or finals[b] is None:
            continue
        bb = finals[b].DuplicateBrep()
        bb.Transform(rg.Transform.Translation(0, 0, dz))
        r = rg.Brep.CreateBooleanIntersection(finals[a], bb, tol)
        v = sum(x.GetVolume() for x in r) if r else 0.0
        report.append("interference %s / %s: %s" % (a, b, "none" if v < 0.01 else "%.2f mm3" % v))
    for k, v in finals.items():
        report.append("%s: %s" % (k, "OK" if v is not None and v.IsSolid else "PROBLEM"))
    report += problems
    ribs = int(round(GRIP)) >= 3 and GRIP_A > 0
    report.append("outside: %.1f mm across the caps (%s), %.1f mm tall (%.1f to %.1f)"
                  % (2 * CAP_R, "%d grip ribs +/-%.1f" % (int(round(GRIP)), GRIP_A) if ribs else "smooth",
                     Z_TOP - Z_BOT, Z_BOT, Z_TOP))
    report.append("ring: inside %.1f, thread root %.1f / crest %.1f; zones %.1f..%.1f and %.1f..%.1f mm"
                  % (2 * RI, 2 * RO, 2 * RC, BOT_TH[0], BOT_TH[1], TOP_TH[0], TOP_TH[1]))
    report.append("thread: pitch %.1f, depth %.1f, crest %.2f, %.1f turns, radial clearance %.2f"
                  % (PITCH, TH_DEPTH, CREST, TURNS, TH_CLR))
    if R_DHOLE > 0.05:
        report.append("diffuser: retaining ring %.1f mm across (cut the filter to this), %.1f mm hole, %.1f thick, "
                      "+ %.2f filter under the cap flange (flange overlap %.1f mm)%s"
                      % (2 * R_DIFF, 2 * R_DHOLE, DIFF_T, FILTER_T, R_DIFF - R_OPEN,
                         "; DOME ignored with a hole" if DOME > 0.05 else ""))
    else:
        report.append("diffuser: %.1f mm across, %.1f thick%s" % (2 * R_DIFF, DIFF_T,
                                                                ", dome +%.1f" % DOME if DOME > 0.05 else ""))
    report.append("diffuser underside %.1f mm above the board top, %.1f above the tallest part"
                  % (LED_GAP, LED_GAP - TOP_PARTS_H))
    report.append("window: %.1f mm (cap flange %.1f thick)" % (2 * R_OPEN, CAP_T))
    for label, want, got in (("top cap top edge", TOP_FILLET, f_top), ("base cap bottom edge", BASE_FILLET, f_base)):
        if want > 0.05:
            report.append("fillet, %s: %.1f mm%s" % (label, got, "" if got >= want - 0.05 else
                          " (asked %.1f: limited so the wall stays at least 0.8 thick)" % want))
    if LED_GAP - TOP_PARTS_H < 1.0:
        report.append("WARNING: diffuser within 1 mm of the tallest part (QT Py on sockets may be taller: check)")
    if 0.5 <= USB_SLOT < 1.5 and USB_ZC + USB_H / 2.0 > TOP_TH[0] - 0.5:
        report.append("WARNING: USB slot reaches the top thread zone / cap skirt (raise LED_GAP, lower USB_Z, "
                      "or USB_SLOT 2 = notch)")
    report.append("base: floor %.1f mm under the board (%.1f below the holders)" % (BELOW, BELOW - BOTTOM_PARTS_D))
    report.append("tabs: M3 from the top, nut in a hex channel from below; screw length >= %.1f (M3 x 6 or x 8)"
                  % (PCB_T + TAB_SKIN + 2.4))
    report.append("antenna groove: %.0f deg (%.0f mm of wire) at %.1f mm above the board top"
                  % (ANT_ARC, math.radians(ANT_ARC) * (RI + ANT_D / 2.0), ANT_Z))
    report.append("USB slot: %s" % ("notch open to the ring top (unscrew the top cap to plug in)" if USB_SLOT >= 1.5
                                    else "open" if USB_SLOT >= 0.5 else "none"))
    return finals, fit, refs, report


try:
    import Rhino  # noqa: F401
    _IN_RHINO = True
except ImportError:
    _IN_RHINO = False

if _IN_RHINO and not globals().get("_NO_AUTORUN"):
    _f, fit_test, _refs, _report = make_geometry()
    ring, base_cap, top_cap, diffuser = _f["Ring"], _f["BaseCap"], _f["TopCap"], _f["Diffuser"]
    fit_test = [fit_test, top_cap]
    boards = [_b for _, _b in _refs]
    for _line in _report:
        print(_line)
