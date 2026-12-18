# Run inside Rhino 9 (ScriptEditor, or: rhinocode script /path/to/export_bridge_case.py).
# Builds the NeoPuck bridge case from bridge_case_geom.py with its default parameters, bakes it to layers (plus
# the TFT FeatherWing model and box stand-ins for the rest of the bridge as a reference), writes print-ready STLs
# and PNG previews to case/out/, and saves case/out/bridge_case.3dm. Log: case/out/export_log.txt.
from __future__ import print_function
import os
import re
import struct
import time
import traceback

import Rhino
import Rhino.Geometry as rg
import System


def _here():
    f = globals().get("__file__", "")
    if f.startswith("file://"):
        f = f[len("file://"):]
    d = os.path.dirname(os.path.abspath(f)) if f else ""
    return d if os.path.isfile(os.path.join(d, "bridge_case_geom.py")) else \
        "/Volumes/EXPRESS_2TB_HD/code/neopuck/wireless-led-pucks/hardware/bridge/case"


HERE = _here()
OUT = os.path.join(HERE, "out")
BOARD_STL = os.path.join(HERE, "..", "3d", "Adafruit_TFT_FeatherWing_3.5_V2_3651.stl")
LOG = []
MODE = "Arctic"
SECTION_X = 21.5
OUR_LAYERS = ("bridge_shell", "bridge_bottom", "bridge_slider", "bridge_fit_test", "bridge_reference",
              "bridge_reference_tft", "bridge_preview", "bridge_hardware")   # own names: the carrier export uses the plain ones


def log(*a):
    LOG.append(" ".join(str(x) for x in a))


def load_geom():
    ns = {"_NO_AUTORUN": True, "__name__": "bridge_case_geom"}
    with open(os.path.join(HERE, "bridge_case_geom.py")) as f:
        exec(compile(f.read(), "bridge_case_geom.py", "exec"), ns)
    return ns


def to_mesh(brep):
    mp = rg.MeshingParameters.QualityRenderMesh
    mp.Tolerance = 0.01
    mp.MaximumEdgeLength = 0
    mp.RefineAngle = 0.0
    m = rg.Mesh()
    for p in rg.Mesh.CreateFromBrep(brep, mp):
        m.Append(p)
    m.Normals.ComputeNormals()
    m.Compact()
    return m


def write_stl(mesh, path, name):
    mesh.Faces.ConvertQuadsToTriangles()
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


def print_pose(brep, flip):
    b = brep.DuplicateBrep()
    if flip:
        b.Transform(rg.Transform.Rotation(System.Math.PI, rg.Vector3d.XAxis, rg.Point3d.Origin))
    bb = b.GetBoundingBox(True)
    b.Transform(rg.Transform.Translation(-(bb.Min.X + bb.Max.X) / 2.0, -(bb.Min.Y + bb.Max.Y) / 2.0, -bb.Min.Z))
    return b


def layer(doc, name, rgb):
    idx = doc.Layers.FindByFullPath(name, -1)
    if idx < 0:
        L = Rhino.DocObjects.Layer()
        L.Name = name
        L.Color = System.Drawing.Color.FromArgb(*rgb)
        idx = doc.Layers.Add(L)
    for o in doc.Objects.FindByLayer(doc.Layers[idx]) or []:
        doc.Objects.Delete(o, True)
    doc.Layers[idx].IsVisible = True
    doc.Layers[idx].IsLocked = False
    return idx


def add(doc, geo, lidx, dz=0.0, mesh=False):
    a = Rhino.DocObjects.ObjectAttributes()
    a.LayerIndex = lidx
    if isinstance(geo, rg.Mesh):
        g = geo.DuplicateMesh()
        mesh = True
    else:
        g = to_mesh(geo) if mesh else geo.DuplicateBrep()
    if dz:
        g.Transform(rg.Transform.Translation(0, 0, dz))
    return doc.Objects.AddMesh(g, a) if mesh else doc.Objects.AddBrep(g, a)


def board_mesh():
    """The TFT FeatherWing (Adafruit_CAD_Parts STL) moved into the case frame: X = -(y - 5.08), Y = -x, Z = -z
    (board center at the origin, screen up, Z = 0 on the board's front face)."""
    if not os.path.isfile(BOARD_STL):
        log("no board model at", BOARD_STL)
        return None
    data = open(BOARD_STL, "rb").read()
    m = rg.Mesh()
    if data[:5] == b"solid" and b"facet" in data[:400]:
        vals = [float(c) for t in re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", data) for c in t]
    else:
        n = struct.unpack("<I", data[80:84])[0]
        vals = []
        for i in range(n):
            vals.extend(struct.unpack("<9f", data[84 + 50 * i + 12:84 + 50 * i + 48]))
    for i in range(0, len(vals), 9):
        k = m.Vertices.Count
        for j in range(3):
            m.Vertices.Add(-(vals[i + 3 * j + 1] - 5.08), -vals[i + 3 * j], -vals[i + 3 * j + 2])
        m.Faces.AddFace(k, k + 1, k + 2)
    m.Vertices.CombineIdentical(True, True)
    m.Faces.CullDegenerateFaces()
    m.Normals.ComputeNormals()
    m.Compact()
    log("board mesh valid: %s" % m.IsValid)
    return m


def capture(doc, path, direction, target, w=1600, h=1000, lens=50):
    view = doc.Views.ActiveView
    vp = view.ActiveViewport
    vp.ChangeToPerspectiveProjection(True, lens)
    dm = Rhino.Display.DisplayModeDescription.FindByName(MODE) or Rhino.Display.DisplayModeDescription.FindByName("Shaded")
    if dm:
        vp.DisplayMode = dm
    vp.SetCameraTarget(target, False)
    vp.SetCameraDirection(direction, False)
    view.Redraw()
    vp.ZoomExtents()
    view.Redraw()
    view.CaptureToBitmap(System.Drawing.Size(w, h)).Save(path)


def half(brep):
    """The part with x < SECTION_X cut away, for a section view (through the Unit DMX and the TFT's right edge)."""
    cut = rg.Box(rg.BoundingBox(rg.Point3d(-100, -100, -100), rg.Point3d(SECTION_X, 100, 100))).ToBrep()
    r = rg.Brep.CreateBooleanDifference(brep, cut, 0.01)
    return max(r, key=lambda b: b.GetVolume()) if r else None


def gh_previews(enable, saved=None):
    try:
        import clr
        clr.AddReference("Grasshopper")
        import Grasshopper as gh
    except Exception:
        return {}
    docs = list(gh.Instances.DocumentServer)
    if not enable:
        saved = dict((d.DocumentID, d.PreviewMode) for d in docs)
        for d in docs:
            d.PreviewMode = gh.Kernel.GH_PreviewMode.Disabled
    else:
        for d in docs:
            if saved and d.DocumentID in saved:
                d.PreviewMode = saved[d.DocumentID]
    Rhino.RhinoDoc.ActiveDoc.Views.Redraw()
    return saved


def other_layers(hide, saved=None):
    doc = Rhino.RhinoDoc.ActiveDoc
    if hide:
        saved = {}
        for l in doc.Layers:
            if l.IsDeleted or l.Name in OUR_LAYERS or l.Name == "Default":
                continue
            saved[l.Id] = l.IsVisible
            if l.IsVisible:
                l.IsVisible = False
                l.CommitChanges()
    else:
        for l in doc.Layers:
            if not l.IsDeleted and saved and l.Id in saved and l.IsVisible != saved[l.Id]:
                l.IsVisible = saved[l.Id]
                l.CommitChanges()
    doc.Views.Redraw()
    return saved


def export():
    t0 = time.time()
    g = load_geom()
    finals, fit, refs, report, hardware = g["make_geometry"]()
    for line in report:
        log(line)
    log("geometry built in %.1f s" % (time.time() - t0))
    doc = Rhino.RhinoDoc.ActiveDoc
    colors = {"Shell": ("bridge_shell", (70, 70, 78)), "Bottom": ("bridge_bottom", (110, 110, 120)),
              "Slider": ("bridge_slider", (220, 120, 40))}
    L = dict((k, layer(doc, n, c)) for k, (n, c) in colors.items())
    L_ref = layer(doc, "bridge_reference", (40, 140, 80))
    L_board = layer(doc, "bridge_reference_tft", (30, 110, 60))
    L_fit = layer(doc, "bridge_fit_test", (220, 120, 40))
    L_prev = layer(doc, "bridge_preview", (150, 150, 160))
    L_hw = layer(doc, "bridge_hardware", (40, 40, 44))
    for hname, hb in hardware:
        if hb is not None:
            add(doc, hb, L_hw)
    for name, brep in finals.items():
        if brep is not None:
            add(doc, brep, L[name])
    for rname, r in refs:
        if r is not None and rname not in ("tft_pcb", "glass"):
            add(doc, r, L_ref)
    bm = board_mesh()
    if bm is not None:
        bid = add(doc, bm, L_board)
        log("TFT reference: %d faces, added: %s" % (bm.Faces.Count, bid != System.Guid.Empty))
    if fit is not None:
        add(doc, fit, L_fit)
        doc.Layers[L_fit].IsVisible = False

    # print-ready STLs: shell bezel down, bottom plate as is, slider as is (arm + plate on the bed), fit test bezel down
    parts = [("shell", finals["Shell"], True), ("bottom", finals["Bottom"], False),
             ("slider", finals["Slider"], False), ("fit_test_reset_enable", fit, True)]
    for pname, brep, flip in parts:
        if brep is None:
            log("no geometry for", pname)
            continue
        n = write_stl(to_mesh(print_pose(brep, flip)), os.path.join(OUT, "bridge_case_%s.stl" % pname), pname)
        bb = brep.GetBoundingBox(True)
        log("%s: %d triangles, closed solid=%s, volume %.1f cm3, %.1f x %.1f x %.1f mm"
            % (pname, n, brep.IsSolid, brep.GetVolume() / 1000.0, bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y,
               bb.Max.Z - bb.Min.Z))

    # previews (mesh copies on one layer, so the captures don't show brep display seams)
    for k in L:
        doc.Layers[L[k]].IsVisible = False
    tgt = rg.Point3d(0, 0, -20)
    ids = []
    explode = {"Bottom": -35.0, "Shell": 30.0, "Slider": 30.0}
    for k, dz in explode.items():
        if finals[k] is not None:
            ids.append(add(doc, finals[k], L_prev, dz=dz, mesh=True))
    doc.Layers[L_board].IsVisible = True
    doc.Layers[L_ref].IsVisible = True
    capture(doc, os.path.join(OUT, "preview_exploded.png"), rg.Vector3d(-0.7, 1.0, -0.7), tgt)
    capture(doc, os.path.join(OUT, "preview_exploded_under.png"), rg.Vector3d(-0.7, 1.0, 0.6), tgt)
    for i in ids:
        doc.Objects.Delete(i, True)
    ids = [add(doc, finals[k], L_prev, mesh=True) for k in explode if finals[k] is not None]
    doc.Layers[L_board].IsVisible = False
    doc.Layers[L_ref].IsVisible = False
    capture(doc, os.path.join(OUT, "preview_closed.png"), rg.Vector3d(-0.5, 1.0, -0.8), tgt)
    capture(doc, os.path.join(OUT, "preview_closed_back.png"), rg.Vector3d(0.4, -1.0, -0.45), tgt)
    capture(doc, os.path.join(OUT, "preview_closed_right.png"), rg.Vector3d(-1.0, 0.25, -0.35), tgt)
    capture(doc, os.path.join(OUT, "preview_closed_left.png"), rg.Vector3d(1.0, -0.3, -0.35), tgt)
    capture(doc, os.path.join(OUT, "preview_top.png"), rg.Vector3d(0.0001, 0.0001, -1.0), tgt, lens=200)
    for i in ids:
        doc.Objects.Delete(i, True)
    # section through the Unit DMX: left part cut away, boards shown
    ids = []
    for k in explode:
        if finals[k] is not None:
            hb = half(finals[k])
            if hb is not None:
                ids.append(add(doc, hb, L_prev, mesh=True))
    doc.Layers[L_board].IsVisible = True
    doc.Layers[L_ref].IsVisible = True
    capture(doc, os.path.join(OUT, "preview_section.png"), rg.Vector3d(1.0, 0.0001, -0.05), tgt, lens=80)
    capture(doc, os.path.join(OUT, "preview_section_angle.png"), rg.Vector3d(1.0, 0.7, 0.45), tgt)
    for i in ids:
        doc.Objects.Delete(i, True)
    for k in L:
        doc.Layers[L[k]].IsVisible = True
    doc.Layers[L_ref].IsVisible = False
    doc.Layers[L_prev].IsVisible = False
    doc.WriteFile(os.path.join(OUT, "bridge_case.3dm"), Rhino.FileIO.FileWriteOptions())
    log("total %.1f s" % (time.time() - t0))


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    saved = gh_previews(False)
    hidden = other_layers(True)
    try:
        export()
    finally:
        gh_previews(True, saved)
        other_layers(False, hidden)
    log("wrote", OUT)


try:
    main()
except Exception:
    LOG.append(traceback.format_exc())
finally:
    try:
        os.makedirs(OUT)
    except OSError:
        pass
    with open(os.path.join(OUT, "export_log.txt"), "w") as fh:
        fh.write("\n".join(LOG) + "\n")
