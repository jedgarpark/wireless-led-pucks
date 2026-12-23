# Run inside Rhino 9 (rhinocode script /path/to/export_extension.py). NeoPuck Pro - carrier case: extension tube.
#
# A tube that screws onto the ring's top thread (female, as the top cap) and carries a copy of that thread at its
# own top, so the top cap and diffuser screw on there unchanged: the diffuser moves EXT further from the LED.
# Same wall as the ring (inside RI, so the diffuser rim seats on its top end just as on the ring's). Prints upside
# down (male end on the bed), no supports: the step out to the skirt is a 45 degree chamfer.
#
# Thread and wall settings come from carrier_case_geom.py (its defaults, or the values in GH_VALUES below, taken
# from the Grasshopper sliders). Writes case/out/carrier_case_extension_<mm>mm.stl for each length in LENGTHS and a
# log, extension_log.txt. Nothing is baked into the Rhino document.
from __future__ import print_function
import math
import os
import struct
import traceback

import Rhino.Geometry as rg

HERE = "/Volumes/EXPRESS_2TB_HD/code/neopuck/wireless-led-pucks/hardware/carrier/case"
OUT = os.path.join(HERE, "out")
LENGTHS = (25.4, 50.8, 76.2)    # 1, 2 and 3 inches
SKIRT_UP = 1.5                  # skirt (CAP_R) continues this far above the ring's top end before the chamfer
GH_VALUES = {}                  # e.g. {"LED_GAP": 13}: slider values that differ from the geom defaults
LOG = []


def load_geom():
    ns = {"_NO_AUTORUN": True, "__name__": "carrier_case_geom"}
    ns.update(GH_VALUES)
    with open(os.path.join(HERE, "carrier_case_geom.py")) as f:
        exec(compile(f.read(), "carrier_case_geom.py", "exec"), ns)
    return ns


tol = 0.01
Z = rg.Vector3d.ZAxis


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


def poly(pts):
    pts = [rg.Point3d(*p) for p in pts]
    return rg.Polyline(pts + [pts[0]]).ToNurbsCurve()


def revolve(rz):
    crv = poly([(r, 0.0, z) for r, z in rz])
    rs = rg.RevSurface.Create(crv, rg.Line(rg.Point3d(0, 0, 0), rg.Point3d(0, 0, 1)), 0.0, 2 * math.pi)
    return solidify(rg.Brep.CreateFromRevSurface(rs, True, True))


def at(deg, r, z):
    a = math.radians(deg)
    return (r * math.cos(a), r * math.sin(a), z)


def thread(g, z0, r_base, base_w, crest, outward):
    """Same helix as carrier_case_geom.thread (right-hand, ends ramped)."""
    depth, turns, pitch, overlap = g["TH_DEPTH"], g["TURNS"], g["PITCH"], g["OVERLAP"]
    n = max(8, int(round(turns * 40)))
    sgn = 1.0 if outward else -1.0
    total = turns * 360.0
    secs = []
    for i in range(n + 1):
        deg = total * i / n
        ramp = min(1.0, 0.25 + 0.75 * min(deg, total - deg) / 40.0)
        d = depth * ramp
        zc = z0 + base_w / 2.0 + pitch * deg / 360.0
        hb, hc = base_w / 2.0, max(crest / 2.0, base_w / 2.0 - d)
        rz = [(r_base - sgn * overlap, zc - hb), (r_base, zc - hb), (r_base + sgn * d, zc - hc),
              (r_base + sgn * d, zc + hc), (r_base, zc + hb), (r_base - sgn * overlap, zc + hb)]
        secs.append(poly([at(deg, r, z) for r, z in rz]))
    b = rg.Brep.CreateFromLoft(secs, rg.Point3d.Unset, rg.Point3d.Unset, rg.LoftType.Normal, False)
    return solidify(b[0]) if b else None


def union(parts):
    r = rg.Brep.CreateBooleanUnion([p for p in parts if p is not None], tol)
    return max(r, key=lambda b: b.GetVolume()) if r else None


def overlap_vol(a, b, dz=0.0):
    bb = b.DuplicateBrep()
    bb.Transform(rg.Transform.Translation(0, 0, dz))
    r = rg.Brep.CreateBooleanIntersection(a, bb, tol)
    return sum(x.GetVolume() for x in r) if r else 0.0


def make_extension(g, ext):
    RI, RO, BORE, CAP_R, Zs = g["RI"], g["RO"], g["BORE"], g["CAP_R"], g["Z_SEAT"]
    z0 = g["TOP_TH"][0] - 0.5                     # skirt bottom: as the top cap's
    zc = Zs + SKIRT_UP
    body = revolve([(BORE, z0), (CAP_R, z0), (CAP_R, zc), (RO, zc + (CAP_R - RO)),
                    (RO, Zs + ext), (RI, Zs + ext), (RI, Zs), (BORE, Zs)])
    fb = g["BASE_W"] - 2 * g["TH_AX_CLR"]
    fc = max(0.1, g["CREST"] - 2 * g["TH_AX_CLR"])
    female = thread(g, g["TOP_TH"][0] + g["PITCH"] / 2.0 + g["TH_AX_CLR"], BORE, fb, fc, False)
    male = thread(g, g["TOP_TH"][0] + ext, RO, g["BASE_W"], g["CREST"], True)
    return union([body, female, male])


def to_mesh(brep):
    mp = rg.MeshingParameters.QualityRenderMesh
    mp.Tolerance = 0.01
    mp.MaximumEdgeLength = 0
    mp.RefineAngle = 0.0
    m = rg.Mesh()
    for p in rg.Mesh.CreateFromBrep(brep, mp):
        m.Append(p)
    m.Faces.ConvertQuadsToTriangles()
    m.Normals.ComputeNormals()
    m.Compact()
    return m


def write_stl(mesh, path, name):
    v = mesh.Vertices
    with open(path, "wb") as fh:
        fh.write(name.encode("ascii")[:80].ljust(80, b" "))
        fh.write(struct.pack("<I", mesh.Faces.Count))
        for i in range(mesh.Faces.Count):
            f = mesh.Faces[i]
            a, b, c = v[f.A], v[f.B], v[f.C]
            n = rg.Vector3d.CrossProduct(rg.Vector3d(b - a), rg.Vector3d(c - a))
            n.Unitize()
            fh.write(struct.pack("<12fH", n.X, n.Y, n.Z, a.X, a.Y, a.Z, b.X, b.Y, b.Z, c.X, c.Y, c.Z, 0))
    return mesh.Faces.Count


def main():
    g = load_geom()
    finals, _fit, _refs, _rep = g["make_geometry"]()
    ring, top = finals["Ring"], finals["TopCap"]
    for ext in LENGTHS:
        e = make_extension(g, ext)
        if e is None or not e.IsSolid:
            LOG.append("%.1f mm: PROBLEM building the tube" % ext)
            continue
        LOG.append("%.1f mm extension: solid, %.1f cm3; interference with ring %.2f mm3, with top cap moved up %.2f mm3"
                   % (ext, e.GetVolume() / 1000.0, overlap_vol(e, ring, -0.05), overlap_vol(e, top, ext + 0.05)))
        b = e.DuplicateBrep()                          # print pose: upside down, on the bed
        b.Transform(rg.Transform.Rotation(math.pi, rg.Vector3d.XAxis, rg.Point3d.Origin))
        bb = b.GetBoundingBox(True)
        b.Transform(rg.Transform.Translation(-(bb.Min.X + bb.Max.X) / 2.0, -(bb.Min.Y + bb.Max.Y) / 2.0, -bb.Min.Z))
        bb = b.GetBoundingBox(True)
        mm = int(round(ext))
        path = os.path.join(OUT, "carrier_case_extension_%dmm.stl" % mm)
        n = write_stl(to_mesh(b), path, "extension_%dmm" % mm)
        LOG.append("  %s: %d triangles, %.1f x %.1f x %.1f mm" % (os.path.basename(path), n, bb.Max.X - bb.Min.X,
                                                                  bb.Max.Y - bb.Min.Y, bb.Max.Z - bb.Min.Z))


try:
    main()
except Exception:
    LOG.append(traceback.format_exc())
finally:
    with open(os.path.join(OUT, "extension_log.txt"), "w") as fh:
        fh.write("\n".join(LOG) + "\n")
