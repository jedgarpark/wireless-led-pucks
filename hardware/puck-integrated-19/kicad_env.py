"""Where KiCad lives: one place for every carrier script. Override with KICAD_APP=/path/to/KiCad.app.
Scripts that import pcbnew run under KiCad's own Python: ./kpy <script> (see kpy)."""
import os

KICAD_APP = os.environ.get("KICAD_APP", "/Volumes/EXPRESS_2TB_HD/apps/KiCad/KiCad.app")   # KiCad 10.0.6
KICAD_CLI = os.path.join(KICAD_APP, "Contents/MacOS/kicad-cli")
KICAD_FP = os.path.join(KICAD_APP, "Contents/SharedSupport/footprints")
KICAD_SYM = os.path.join(KICAD_APP, "Contents/SharedSupport/symbols")
KICAD_PY = os.path.join(KICAD_APP, "Contents/Frameworks/Python.framework/Versions/Current/bin/python3")
