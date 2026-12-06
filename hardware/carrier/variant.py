#!/usr/bin/env python3
"""Fabrication outputs for one board design, two controller variants.

Run with KiCad's bundled Python (pcbnew), e.g. ./kpy variant.py ...:
  variant.py xiao        Seeed XIAO RP2040 soldered flat on its pads (JLCPCB can place it)
  variant.py qtpy        same pads with 1.0 mm plated holes: an Adafruit QT Py RP2040 on 0.1" headers
  variant.py             both

There is one design: puck-carrier.kicad_pcb (routed, XIAO footprint). The routing keeps the bottom copper behind
both XIAO pad columns empty (gen_board.py, "QTPY_holes_keepout"), so the qtpy variant only swaps footprint M1 for
XIAO-RP2040-SMD_QTPy-Holes; every track, via and pour stays as routed. Same pinout by position (QT Py A0..TX /
5V..RX = XIAO D0..D6 / 5V..D7); the firmware needs the QT Py pin map.

Each variant goes to fab/<variant>/: the variant board (+ project, for its rules), DRC report, Gerbers and drill
files, a zip of those for the order, and the JLCPCB assembly files (jlc_bom.py: BOM, CPL, hand-fit list). The
variant name is added to the "TOP" line of the top silkscreen.
"""
import os, shutil, subprocess, sys, zipfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "puck-carrier.kicad_pcb")
PRO = os.path.join(HERE, "puck-carrier.kicad_pro")
LIB = os.path.join(HERE, "puck-carrier.pretty")
from kicad_env import KICAD_CLI

VARIANTS = {
    "xiao": dict(footprint=None, tag="XIAO"),
    # (the top battery holder's outline also crosses the bottom pads of QT Py pins 6-9: silk_over_copper, clipped)
    "qtpy": dict(footprint="XIAO-RP2040-SMD_QTPy-Holes", tag="QT Py"),
}
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
ACCEPTED_DRC = ("courtyards_overlap",    # INA test-point row at 2.54 mm
                "silk_over_copper")      # holder outlines (bottom) across the LED standoff holes: Gerbers clip silk at pads


def swap_footprint(board, ref, name):
    old = board.FindFootprintByReference(ref)
    new = pcbnew.FootprintLoad(LIB, name)
    if new is None:
        raise SystemExit(f"footprint not found: {name} (run gen_footprints.py)")
    new.SetFPID(pcbnew.LIB_ID("puck-carrier", name))
    new.SetReference(old.GetReference()); new.SetValue(old.GetValue())
    new.SetPath(old.GetPath()); new.SetSheetname(old.GetSheetname()); new.SetSheetfile(old.GetSheetfile())
    for f in old.GetFields():                     # LCSC etc.
        if not f.IsMandatory():
            new.SetField(f.GetName(), f.GetText())
    new.Reference().SetVisible(old.Reference().IsVisible())
    new.Reference().SetLayer(old.Reference().GetLayer()); new.Value().SetLayer(old.Value().GetLayer())
    nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
    board.Remove(old)
    board.Add(new)
    new.SetPosition(old.GetPosition()); new.SetOrientation(old.GetOrientation())
    for p in new.Pads():
        p.SetNet(nets[p.GetNumber()])
    return new


def build(variant):
    cfg = VARIANTS[variant]
    out = os.path.join(HERE, "fab", variant)
    if os.path.isdir(out):
        shutil.rmtree(out)
    gerb = os.path.join(out, "gerbers")
    os.makedirs(gerb)
    base = f"puck-carrier-{variant}"
    pcb_out = os.path.join(out, base + ".kicad_pcb")

    board = pcbnew.LoadBoard(PCB)
    for d in board.GetDrawings():                 # mark the variant on the top silkscreen
        if isinstance(d, pcbnew.PCB_TEXT) and d.GetText() == "TOP" and d.GetLayer() == pcbnew.F_SilkS:
            d.SetText(f"TOP - {cfg['tag']}")
    if cfg["footprint"]:
        m1 = swap_footprint(board, "M1", cfg["footprint"])
        m1.SetExcludedFromBOM(True); m1.SetExcludedFromPosFiles(True); m1.SetDNP(True)   # hand-fitted on headers
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    shutil.copy(PRO, os.path.join(out, base + ".kicad_pro"))
    with open(os.path.join(out, "fp-lib-table"), "w") as f:   # the project's library, seen from fab/<variant>/
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "puck-carrier")(type "KiCad")'
                '(uri "${KIPRJMOD}/../../puck-carrier.pretty")(options "")(descr ""))\n)\n')
    board.Save(pcb_out)

    drc = os.path.join(out, base + "-drc.txt")
    subprocess.run([KICAD_CLI, "pcb", "drc", "-o", drc, pcb_out], check=True, capture_output=True)
    kinds = [l.split("]")[0][1:] for l in open(drc) if l.startswith("[")]
    bad = [k for k in kinds if k not in ACCEPTED_DRC + cfg.get("accept", ())]
    unconnected = next((l for l in open(drc) if "unconnected pads" in l), "").strip()

    subprocess.run([KICAD_CLI, "pcb", "export", "gerbers", "-o", gerb + "/", "--layers", LAYERS,
                    "--no-x2", "--subtract-soldermask", pcb_out], check=True, capture_output=True)
    subprocess.run([KICAD_CLI, "pcb", "export", "drill", "-o", gerb + "/", "--format", "excellon",
                    "--excellon-units", "mm", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2",
                    pcb_out], check=True, capture_output=True)
    zpath = os.path.join(out, base + "-gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gerb)):
            z.write(os.path.join(gerb, f), f)
    # JLCPCB assembly files (BOM, CPL, hand-fit list), from the saved board in a fresh process (pcbnew objects go
    # stale after the footprint swap above)
    subprocess.run([sys.executable, os.path.join(HERE, "jlc_bom.py"), pcb_out], check=True)
    holes = sum(1 for f in os.listdir(gerb) if f.endswith(".drl") for l in open(os.path.join(gerb, f)) if l.startswith("X"))
    print(f"{variant}: {len(os.listdir(gerb))} files -> {os.path.relpath(zpath, HERE)}; drilled holes {holes}; "
          f"DRC {len(kinds)} ({', '.join(sorted(set(kinds))) or 'none'}); {unconnected}")
    if bad:
        print(f"  !! {variant}: DRC problems beyond the accepted ones: {sorted(set(bad))} (see {os.path.relpath(drc, HERE)})")
    return not bad


if __name__ == "__main__":
    names = sys.argv[1:] or list(VARIANTS)
    for v in names:
        if v not in VARIANTS:
            raise SystemExit(f"unknown variant {v!r}; choose from {', '.join(VARIANTS)}")
    ok = all([build(v) for v in names])
    sys.exit(0 if ok else 1)
