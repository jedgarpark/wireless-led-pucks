#!/usr/bin/env python3
"""3D files of the carrier board for printing / enclosure work: fab/3d/ (git-ignored).

  puck-carrier-bare.step / .stl        board only (outline, holes)
  puck-carrier-populated.step / .stl   with every 3D model (holders, modules, LED, standoffs, switches, passives)

KiCad can't put VRML models in a STEP file, and several of ours are VRML only (gen_models.py, easyeda2kicad).
So first each 3d/*.wrl without a STEP twin is converted to a faceted STEP of the same name (3d/*.step, same frame,
mm), and the exports run with --subst-models. The STL exports read the VRML directly, so both match.
Run with any python3: python3 export_3d.py
"""
import os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kicad_env import KICAD_CLI

PCB = os.path.join(HERE, "puck-carrier.kicad_pcb")
MODELS = os.path.join(HERE, "3d")
OUT = os.path.join(HERE, "fab", "3d")


def read_wrl(path):
    """IndexedFaceSet shapes of a VRML 2 file with no transforms (all of ours) -> [(points_mm, faces, rgb)]."""
    txt = open(path).read()
    shapes = []
    for chunk in re.split(r"\bShape\s*\{", txt)[1:]:
        col = re.search(r"diffuseColor\s+([-\d.eE]+)\s+([-\d.eE]+)\s+([-\d.eE]+)", chunk)
        pts = re.search(r"point\s*\[([^\]]*)\]", chunk)
        idx = re.search(r"coordIndex\s*\[([^\]]*)\]", chunk)
        if not (pts and idx):
            continue
        v = [float(x) * 2.54 for x in re.split(r"[\s,]+", pts.group(1).strip()) if x]   # VRML unit = 2.54 mm
        points = [tuple(v[i:i + 3]) for i in range(0, len(v) - 2, 3)]
        faces, cur = [], []
        for x in re.split(r"[\s,]+", idx.group(1).strip()):
            if not x:
                continue
            i = int(x)
            if i < 0:
                if len(cur) >= 3:
                    faces.append(cur)
                cur = []
            else:
                cur.append(i)
        if len(cur) >= 3:
            faces.append(cur)
        rgb = tuple(float(c) for c in col.groups()) if col else (0.6, 0.6, 0.6)
        shapes.append((points, faces, rgb))
    return shapes


def write_step(path, shapes, name):
    """Faceted STEP (AP214): one open shell of planar POLY_LOOP faces per VRML shape, coloured."""
    ents = []

    def add(s):
        ents.append(s)
        return f"#{len(ents)}"

    def newell(poly):
        nx = ny = nz = 0.0
        for a, b in zip(poly, poly[1:] + poly[:1]):
            nx += (a[1] - b[1]) * (a[2] + b[2]); ny += (a[2] - b[2]) * (a[0] + b[0]); nz += (a[0] - b[0]) * (a[1] + b[1])
        n = (nx * nx + ny * ny + nz * nz) ** 0.5
        return (nx / n, ny / n, nz / n) if n > 1e-12 else None

    def num(v):                                   # STEP reals need a decimal point
        t = f"{v:.6f}".rstrip("0")
        return t + "0" if t.endswith(".") else t
    vec = lambda p: "(" + ",".join(num(c) for c in p) + ")"

    ctx_unit = add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
    ang_unit = add("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
    sol_unit = add("( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() )")
    unc = add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-04),{ctx_unit},'distance_accuracy_value','')")
    ctx = add(f"( GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({unc})) "
              f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({ctx_unit},{ang_unit},{sol_unit})) REPRESENTATION_CONTEXT('',''))")
    appctx = add("APPLICATION_CONTEXT('automotive design')")
    add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,{appctx})")
    pctx = add(f"PRODUCT_CONTEXT('',{appctx},'mechanical')")
    prod = add(f"PRODUCT('{name}','{name}','',({pctx}))")
    pdfw = add(f"PRODUCT_DEFINITION_FORMATION('','',{prod})")
    pdctx = add(f"PRODUCT_DEFINITION_CONTEXT('part definition',{appctx},'design')")
    pd = add(f"PRODUCT_DEFINITION('design','',{pdfw},{pdctx})")
    pds = add(f"PRODUCT_DEFINITION_SHAPE('','',{pd})")
    o = add("CARTESIAN_POINT('',(0.,0.,0.))")
    z = add("DIRECTION('',(0.,0.,1.))")
    x = add("DIRECTION('',(1.,0.,0.))")
    axis = add(f"AXIS2_PLACEMENT_3D('',{o},{z},{x})")

    models, styled = [], []
    for points, faces, rgb in shapes:
        cps = [add(f"CARTESIAN_POINT('',{vec(p)})") for p in points]
        fcs = []
        for face in faces:
            face = [i for k, i in enumerate(face) if i != face[k - 1]]          # drop repeated corners
            if len(face) < 3 or any(i >= len(points) for i in face):
                continue
            poly = [points[i] for i in face]
            n = newell(poly)
            if n is None:
                continue
            ref = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
            d = sum(r * c for r, c in zip(ref, n))
            xd = tuple(r - d * c for r, c in zip(ref, n))
            m = sum(c * c for c in xd) ** 0.5
            xd = tuple(c / m for c in xd)
            loop = add("POLY_LOOP('',(" + ",".join(cps[i] for i in face) + "))")
            bound = add(f"FACE_OUTER_BOUND('',{loop},.T.)")
            nd = add(f"DIRECTION('',{vec(n)})")
            xdd = add(f"DIRECTION('',{vec(xd)})")
            ax = add(f"AXIS2_PLACEMENT_3D('',{cps[face[0]]},{nd},{xdd})")
            pl = add(f"PLANE('',{ax})")
            fcs.append(add(f"FACE_SURFACE('',({bound}),{pl},.T.)"))
        if not fcs:
            continue
        shell = add("OPEN_SHELL('',(" + ",".join(fcs) + "))")
        sbsm = add(f"SHELL_BASED_SURFACE_MODEL('',({shell}))")
        models.append(sbsm)
        col = add(f"COLOUR_RGB('',{num(rgb[0])},{num(rgb[1])},{num(rgb[2])})")
        fill = add(f"FILL_AREA_STYLE_COLOUR('',{col})")
        fas = add(f"FILL_AREA_STYLE('',({fill}))")
        ssfa = add(f"SURFACE_STYLE_FILL_AREA({fas})")
        sss = add(f"SURFACE_SIDE_STYLE('',({ssfa}))")
        ssu = add(f"SURFACE_STYLE_USAGE(.BOTH.,{sss})")
        psa = add(f"PRESENTATION_STYLE_ASSIGNMENT(({ssu}))")
        styled.append(add(f"STYLED_ITEM('color',({psa}),{sbsm})"))
    rep = add(f"MANIFOLD_SURFACE_SHAPE_REPRESENTATION('{name}',({axis}," + ",".join(models) + f"),{ctx})")
    add(f"SHAPE_DEFINITION_REPRESENTATION({pds},{rep})")
    add(f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(" + ",".join(styled) + f"),{ctx})")

    with open(path, "w") as fh:
        fh.write("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('faceted model converted from VRML by export_3d.py'),'2;1');\n"
                 f"FILE_NAME('{os.path.basename(path)}','',(''),(''),'export_3d.py','','');\n"
                 "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\nENDSEC;\nDATA;\n")
        for i, e in enumerate(ents, 1):
            fh.write(f"#{i}={e};\n")
        fh.write("ENDSEC;\nEND-ISO-10303-21;\n")
    return sum(1 for e in ents if e.startswith("FACE_SURFACE"))


def cli(*args):
    r = subprocess.run([KICAD_CLI, "pcb", "export", *args], capture_output=True, text=True)
    msgs = sorted({l for l in (r.stdout + r.stderr).splitlines()
                   if ("Could not" in l or "not found" in l or "Cannot" in l) and "J2" not in l and "SolderWire" not in l})
    if r.returncode or msgs:
        print("   ", *(msgs or [r.stderr[-400:]]), sep="\n    ")
    return r.returncode == 0


if __name__ == "__main__":
    for fn in sorted(os.listdir(MODELS)):
        if fn.endswith(".wrl"):
            step = os.path.join(MODELS, fn[:-4] + ".step")
            src = os.path.join(MODELS, fn)
            if os.path.exists(step) and "export_3d.py" not in open(step).read(400):
                continue                                   # a real STEP model: keep it
            n = write_step(step, read_wrl(src), fn[:-4])
            print(f"converted {fn} -> {os.path.basename(step)} ({n} faces)")
    os.makedirs(OUT, exist_ok=True)
    ok = True
    for kind, extra in (("bare", ["--board-only"]), ("populated", ["--subst-models"])):
        for fmt in ("step", "stl"):
            out = os.path.join(OUT, f"puck-carrier-{kind}.{fmt}")
            ok &= cli(fmt, "-f", *extra, "-o", out, PCB)
            print(f"{os.path.relpath(out, HERE)}: {os.path.getsize(out) / 1e6:.1f} MB")
    print("J2 (LED wire pads) has no 3D model in KiCad 10's library: nothing to show there.")
    sys.exit(0 if ok else 1)
