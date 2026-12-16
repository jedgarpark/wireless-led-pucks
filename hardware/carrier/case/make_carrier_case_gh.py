# -*- coding: utf-8 -*-
"""
Builds the parametric Grasshopper definition for the NeoPuck Pro - carrier case:
one Python 3 Script component (the whole generator, copied in from carrier_case_geom.py)
driven by number sliders.

Run in Rhino 9 with Grasshopper available (ScriptEditor > Run, or
`rhinocode script /path/to/make_carrier_case_gh.py`). It opens a new Grasshopper
definition and saves it next to this file as carrier_case.gh:

   sliders --> [Python 3: NeoPuck Pro - carrier case] --> Ring / Base cap / Top cap / Diffuser (preview on)
                                                      --> Fit test / Boards (preview off)
                                                      --> out (report panel)

Drag a slider and the parts rebuild. Bake them (right-click > Bake) when you like the result,
or run export_carrier_case.py for STLs (it uses the defaults in carrier_case_geom.py, so copy
slider values you want to keep back into that file). The component's code is editable: double-click it.
"""
from __future__ import print_function
import os
import re
import traceback

import Rhino
import System
import clr

# (name, min, max); the default comes from carrier_case_geom.py
RANGES = {
    "CLR": (0.1, 1.5), "WALL": (1.2, 4.0), "PITCH": (1.5, 5.0), "TH_DEPTH": (0.5, 2.0), "TURNS": (0.75, 4.0),
    "TH_CLR": (0.0, 0.8), "TH_AX_CLR": (0.0, 0.4), "LED_GAP": (12.0, 40.0), "DIFF_T": (0.6, 4.0),
    "DOME": (0.0, 25.0), "DIFF_HOLE": (0.0, 96.0), "FILTER_T": (0.0, 0.5), "CAP_OPENING": (20.0, 96.0), "CAP_T": (1.2, 5.0), "CAP_WALL": (1.2, 4.0),
    "GRIP": (0, 72), "GRIP_A": (0.0, 1.5), "OPEN_CHAMFER": (0.0, 3.0), "TOP_FILLET": (0.0, 10.0), "BASE_FILLET": (0.0, 10.0), "BELOW": (14.5, 30.0),
    "FLOOR": (1.2, 4.0), "TAB_W": (7.0, 16.0), "TAB_SKIN": (0.8, 3.0), "TAB_REACH": (3.5, 8.0),
    "SCREW_D": (2.8, 4.0), "NUT_AF": (5.4, 6.5), "USB_SLOT": (0, 2), "USB_W": (9.0, 20.0),
    "USB_H": (3.5, 12.0), "USB_Z": (2.0, 16.0), "SW1_W": (4.0, 16.0), "SW1_H": (2.0, 8.0),
    "ANT_Z": (2.5, 12.0), "ANT_ARC": (0.0, 180.0), "ANT_W": (0.8, 2.5), "ANT_D": (0.4, 1.5),
}
INTEGER = ("GRIP", "USB_SLOT")
OUTPUTS = ("ring", "base_cap", "top_cap", "diffuser", "fit_test", "boards")
SHOWN = ("ring", "base_cap", "top_cap", "diffuser")
LIST_OUTPUTS = ("fit_test", "boards")
LOG = []


def here():
    f = globals().get("__file__", "")
    if f.startswith("file://"):
        f = f[len("file://"):]
    d = os.path.dirname(os.path.abspath(f)) if f else ""
    return d if os.path.isfile(os.path.join(d, "carrier_case_geom.py")) else \
        "/Volumes/EXPRESS_2TB_HD/code/neopuck/wireless-led-pucks/hardware/carrier/case"


def sliders_from(code):
    out = []
    for m in re.finditer(r'^\w+\s*=\s*P\("(\w+)",\s*([-\d.]+)\)', code, re.M):
        name, default = m.group(1), float(m.group(2))
        lo, hi = RANGES.get(name, (min(0.0, default), max(1.0, default * 2)))
        out.append((name, default, min(lo, default), max(hi, default)))
    return out


def main():
    d = here()
    code = open(os.path.join(d, "carrier_case_geom.py")).read()
    sliders = sliders_from(code)
    LOG.append("%d sliders" % len(sliders))

    ghp = Rhino.RhinoApp.GetPlugInObject("Grasshopper")
    if not ghp.IsEditorLoaded():
        ghp.LoadEditor()
    ghp.ShowEditor()

    clr.AddReference("Grasshopper")
    import Grasshopper as gh
    from Grasshopper.Kernel import GH_ParameterSide
    from System.Drawing import PointF, Color

    path = os.path.join(d, "carrier_case.gh")
    for old in list(gh.Instances.DocumentServer):
        if old.FilePath and os.path.normpath(old.FilePath) == os.path.normpath(path):
            gh.Instances.DocumentServer.RemoveDocument(old)
    ghdoc = gh.Kernel.GH_Document()
    gh.Instances.DocumentServer.AddDocument(ghdoc)
    gh.Instances.ActiveCanvas.Document = ghdoc

    def place(obj, x, y, nickname=None):
        if nickname:
            obj.NickName = nickname
        obj.CreateAttributes()
        obj.Attributes.Pivot = PointF(x, y)
        ghdoc.AddObject(obj, False)
        return obj

    proxy = gh.Instances.ComponentServer.FindObjectByName("Python 3 Script", True, True)
    comp = proxy.CreateInstance()

    while comp.Params.Input.Count > 0:
        comp.Params.UnregisterInputParameter(comp.Params.Input[0], True)
    for name, default, lo, hi in sliders:
        p = comp.CreateParameter(GH_ParameterSide.Input, comp.Params.Input.Count)
        p.Name = name
        p.NickName = name
        p.Description = "%s, default %g" % (name, default)
        p.Optional = True
        comp.Params.RegisterInputParam(p)
    for prm in list(comp.Params.Output):
        if prm.NickName != "out":
            comp.Params.UnregisterOutputParameter(prm, True)
    for name in OUTPUTS:
        p = comp.CreateParameter(GH_ParameterSide.Output, comp.Params.Output.Count)
        p.Name = name
        p.NickName = name
        if name in LIST_OUTPUTS:
            p.Access = gh.Kernel.GH_ParamAccess.list
        comp.Params.RegisterOutputParam(p)
    comp.Params.OnParametersChanged()
    comp.VariableParameterMaintenance()
    comp.SetSource(code)
    # A component created from code starts with marshalling off: outputs would be
    # wrapped as generic Goo that Brep params reject, and lists as single items.
    comp.MarshInputs = True
    comp.MarshOutputs = True
    comp.MarshGuids = True
    comp.Hidden = True
    place(comp, 420, 60, "NeoPuck Pro - carrier case")

    for i, (name, default, lo, hi) in enumerate(sliders):
        s = gh.Kernel.Special.GH_NumberSlider()
        s.CreateAttributes()
        if name in INTEGER:
            s.Slider.Type = gh.GUI.Base.GH_SliderAccuracy.Integer
        else:
            s.Slider.Type = gh.GUI.Base.GH_SliderAccuracy.Float
            s.Slider.DecimalPlaces = 2
        s.Slider.Minimum = System.Decimal(lo)
        s.Slider.Maximum = System.Decimal(hi)
        s.SetSliderValue(System.Decimal(default))
        s.NickName = name
        s.Attributes.Pivot = PointF(40, 40 + i * 26)
        ghdoc.AddObject(s, False)
        comp.Params.Input[i].AddSource(s)

    outs = dict((p.NickName, p) for p in comp.Params.Output)
    for j, name in enumerate(OUTPUTS):
        prm = place(gh.Kernel.Parameters.Param_Brep(), 760, 60 + j * 60, name.replace("_", " ").capitalize())
        prm.AddSource(outs[name])
        prm.Hidden = name not in SHOWN
    panel = gh.Kernel.Special.GH_Panel()
    panel.CreateAttributes()
    panel.Attributes.Pivot = PointF(760, 440)
    panel.Attributes.Bounds = System.Drawing.RectangleF(760, 440, 520, 320)
    ghdoc.AddObject(panel, False)
    panel.AddSource(outs["out"])

    grp = gh.Kernel.Special.GH_Group()
    grp.NickName = "NeoPuck Pro - carrier case (parametric)"
    grp.Colour = Color.FromArgb(40, 60, 140, 240)
    grp.CreateAttributes()
    ghdoc.AddObject(grp, False)
    for o in ghdoc.Objects:
        if o is not grp:
            grp.AddObject(o.InstanceGuid)

    comp.ExpireSolution(False)
    ghdoc.NewSolution(False)
    gh.Instances.ActiveCanvas.Refresh()

    ghdoc.FilePath = path
    ok = gh.Kernel.GH_DocumentIO(ghdoc).SaveQuiet(path)
    LOG.append("saved %s: %s" % (path, ok))
    for lvl in (gh.Kernel.GH_RuntimeMessageLevel.Error, gh.Kernel.GH_RuntimeMessageLevel.Warning):
        LOG.append("component %s: %s" % (lvl, list(comp.RuntimeMessages(lvl))))
    for o in ghdoc.Objects:
        if isinstance(o, gh.Kernel.Parameters.Param_Brep):
            errs = list(o.RuntimeMessages(gh.Kernel.GH_RuntimeMessageLevel.Error))
            LOG.append("%s param: %d brep(s)%s" % (o.NickName, o.VolatileDataCount,
                                                    ", errors: %s" % errs if errs else ""))
    LOG.append("report: %s" % [str(x) for x in outs["out"].VolatileData.AllData(True)])


try:
    main()
except Exception:
    LOG.append(traceback.format_exc())
finally:
    with open(os.path.join(here(), "out", "gh_build_log.txt"), "w") as fh:
        fh.write("\n".join(LOG) + "\n")
