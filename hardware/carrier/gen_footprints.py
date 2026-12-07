#!/usr/bin/env python3
"""Generate the carrier PCB's custom footprints (KiCad 10) into puck-carrier.pretty/.

Sources (docs/hardware.md, "Carrier PCB"):
- XIAO RP2040: pad positions from Seeed's XIAO-RP2040-SMD (OPL_Kicad_Library; that file is KiCad 10
  format, so it's rebuilt here). Bottom pads (SWD, RUN, VIN, GND) left out on purpose.
- RFM69HCW breakout #3070, MiniBoost #4654: Adafruit's Eagle boards (GitHub).
- BH-AA-A5BJ012, SKAR-16S, MSK12C02, SMTSO M3 1.5 mm: JLCPCB/EasyEDA footprints (easyeda2kicad,
  LCSC C5290180, C2841467, C431540, C2915632), cleaned up (mechanical pads unnumbered).
Origin: pin 1 (modules) or part center; Y down (KiCad).

  python3 hardware/carrier/gen_footprints.py
"""
import os, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "puck-carrier.pretty")

def u():
    return f'(uuid "{uuid.uuid4()}")'

def n(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s

class FP:
    def __init__(self, name, descr, attr, ref_at=(0, -3), val_at=(0, 3)):
        self.name, self.descr, self.attr = name, descr, attr
        self.items = []
        self.ref_at, self.val_at = ref_at, val_at

    def line(self, x1, y1, x2, y2, layer="F.SilkS", w=0.12):
        self.items.append(f'(fp_line (start {n(x1)} {n(y1)}) (end {n(x2)} {n(y2)}) (stroke (width {w}) (type solid)) (layer "{layer}") {u()})')

    def rect(self, x1, y1, x2, y2, layer, w=0.12, fill=False):
        self.items.append(f'(fp_rect (start {n(x1)} {n(y1)}) (end {n(x2)} {n(y2)}) (stroke (width {w}) (type solid)) (fill {"yes" if fill else "no"}) (layer "{layer}") {u()})')

    def circle(self, x, y, r, layer, w=0.12):
        self.items.append(f'(fp_circle (center {n(x)} {n(y)}) (end {n(x + r)} {n(y)}) (stroke (width {w}) (type solid)) (fill no) (layer "{layer}") {u()})')

    def poly(self, pts, layer):
        xy = " ".join(f"(xy {n(x)} {n(y)})" for x, y in pts)
        self.items.append(f'(fp_poly (pts {xy}) (stroke (width 0) (type solid)) (fill yes) (layer "{layer}") {u()})')

    def text(self, s, x, y, layer="F.Fab", size=1.0):
        self.items.append(f'(fp_text user "{s}" (at {n(x)} {n(y)} 0) (layer "{layer}") {u()} (effects (font (size {size} {size}) (thickness {n(size * 0.15)}))))')

    def tht(self, num, x, y, size, drill, shape="circle"):
        self.items.append(f'(pad "{num}" thru_hole {shape} (at {n(x)} {n(y)}) (size {n(size)} {n(size)}) (drill {n(drill)}) (layers "*.Cu" "*.Mask") {u()})')

    def slot(self, num, x, y, w, h, dw, dh, shape="oval"):
        """Plated slot: pad w x h, oval drill dw x dh, centred at (x, y)."""
        self.items.append(f'(pad "{num}" thru_hole {shape} (at {n(x)} {n(y)}) (size {n(w)} {n(h)}) (drill oval {n(dw)} {n(dh)}) (layers "*.Cu" "*.Mask") {u()})')

    def npth(self, x, y, d):
        self.items.append(f'(pad "" np_thru_hole circle (at {n(x)} {n(y)}) (size {n(d)} {n(d)}) (drill {n(d)}) (layers "*.Cu" "*.Mask") {u()})')

    def smd(self, num, x, y, w, h, shape="rect", rr=None, layers='"F.Cu" "F.Paste" "F.Mask"'):
        extra = f" (roundrect_rratio {rr})" if rr else ""
        self.items.append(f'(pad "{num}" smd {shape} (at {n(x)} {n(y)}) (size {n(w)} {n(h)}) (layers {layers}){extra} {u()})')

    def raw(self, s):
        self.items.append(s)

    def model(self, path, offset=(0, 0, 0), rot=(0, 0, 0), hide=False):
        """3D model: path under ${KIPRJMOD}/3d or KiCad's library; offset mm, model frame (y up). hide: listed but not
        shown (an alternative part; tick it in the footprint's 3D settings to swap)."""
        if not path.startswith("${"):
            path = "${KIPRJMOD}/3d/" + path
        self.models = getattr(self, "models", []) + [
            f'(model "{path}"{" (hide yes)" if hide else ""} (offset (xyz {n(offset[0])} {n(offset[1])} {n(offset[2])})) '
            f'(scale (xyz 1 1 1)) (rotate (xyz {n(rot[0])} {n(rot[1])} {n(rot[2])})))']

    def write(self):
        eff = '(effects (font (size 1 1) (thickness 0.15)))'
        hid = '(hide yes)'
        head = [f'(footprint "{self.name}" (version 20241229) (generator "gen_footprints.py") (generator_version "9.0") (layer "F.Cu")',
                f'(descr "{self.descr}")',
                f'(property "Reference" "REF**" (at {n(self.ref_at[0])} {n(self.ref_at[1])} 0) (layer "F.SilkS") {u()} {eff})',
                f'(property "Value" "{self.name}" (at {n(self.val_at[0])} {n(self.val_at[1])} 0) (layer "F.Fab") {u()} {eff})',
                f'(property "Datasheet" "" (at 0 0 0) (layer "F.Fab") {hid} {u()} {eff})',
                f'(attr {self.attr})']
        open(os.path.join(OUT, self.name + ".kicad_mod"), "w").write("\n".join(head + self.items + getattr(self, "models", [])) + "\n)\n")

def courtyard(fp, x1, y1, x2, y2):
    fp.rect(x1, y1, x2, y2, "F.CrtYd", w=0.05)

# ---------------------------------------------------------------------------------------------

XIAO_PAD_X = (0.835, 17.0)          # pad centers (Seeed); the pads overhang the module edge
QTPY_HOLE_DX = 7.62                  # QT Py RP2040 header rows: 15.24 mm apart (Adafruit's .brd), centered on the module

def xiao(qtpy=False):
    # Origin: lower-left corner of the board (Seeed's footprint); board 17.8 x 21, USB at the top (y = -21).
    # qtpy=True: the same pads, each with a 1.0 mm plated hole at the QT Py's header position, so a QT Py RP2040 on
    # 0.1" headers drops in (same pinout by position). Board variant "qtpy" only; see variant.py.
    if qtpy:
        fp = FP("XIAO-RP2040-SMD_QTPy-Holes", "Seeed XIAO RP2040 pads, plus 1.0 mm plated holes for an Adafruit QT Py "
                "RP2040 on 0.1 in headers (rows 15.24 mm apart)", "through_hole", ref_at=(8.9, -23.5), val_at=(8.9, 1.5))
    else:
        fp = FP("XIAO-RP2040-SMD", "Seeed XIAO RP2040, castellated pads soldered flat. Bottom pads (SWD, RUN, VIN, GND) "
                "omitted: keep vias and exposed copper out from under the module", "smd", ref_at=(8.9, -23.5), val_at=(8.9, 1.5))
    cx = sum(XIAO_PAD_X) / 2
    for i in range(7):
        y = -18.12 + 2.54 * i
        for num, px, hx in ((str(i + 1), XIAO_PAD_X[0], cx - QTPY_HOLE_DX),      # D0..D6, left
                            (str(14 - i), XIAO_PAD_X[1], cx + QTPY_HOLE_DX)):    # 5V, GND, 3V3, D10..D7, right
            if qtpy:   # pad anchored at the hole; the copper is shifted back over the Xiao pad position
                fp.raw(f'(pad "{num}" thru_hole roundrect (at {n(hx)} {n(y)}) (size 2.75 2) (drill 1 (offset {n(px - hx)} 0)) '
                       f'(layers "*.Cu" "*.Mask") (roundrect_rratio 0.25) {u()})')
            else:
                fp.smd(num, px, y, 2.75, 2, "roundrect", 0.25)
    fp.rect(0, -21, 17.8, 0, "F.Fab", w=0.1)
    fp.rect(5.4, -22.45, 12.4, -19.5, "F.Fab", w=0.1)                   # USB-C
    fp.text("USB", 8.9, -20.5)
    fp.text("XIAO RP2040", 8.9, -9)
    fp.line(-0.2, -21.2, 17.99, -21.2); fp.line(-0.2, 0.2, 17.99, 0.2)
    fp.circle(-1.3, -18.12, 0.25, "F.SilkS", w=0.3)                     # pin 1
    # keep-out note for the bottom-pad area (SWD/RUN near USB, VIN/GND at the far end)
    fp.rect(6.4, -20.2, 11.6, -15.0, "F.Fab", w=0.05)
    fp.rect(6.4, -3.3, 11.6, -0.4, "F.Fab", w=0.05)
    fp.text("no vias", 9.0, -14.2, size=0.8)
    courtyard(fp, -0.75, -22.7, 18.55, 0.75)
    if qtpy:
        fp.text("or QT Py RP2040", 8.9, -7.5, size=0.8)
    fp.model("Seeed_XIAO_RP2040.step", offset=(8.92, 10.5, 0))           # Seeed wiki download; model centered
    fp.write()

def xiao_qtpy():
    xiao(qtpy=True)

def rfm69():
    # Origin: pin 1 (VIN) of the bottom header. Eagle origin = board lower-left; pin 1 at (2.286, 2.54).
    ox, oy = 2.286, 2.54
    P = lambda x, y: (x - ox, -(y - oy))                                # Eagle (y up) -> KiCad (y down), pin-1 origin
    fp = FP("Adafruit_RFM69HCW_Breakout", "Adafruit RFM69HCW breakout #3070 (25.4 x 29.21 mm), bottom 9-pin + top 5-pin "
            "headers, 2.54 mm, on SMD staggered pin headers (KiCad PinHeader_..._SMD land pattern). Antenna at the top-right "
            "corner: no copper pour near it", "smd",
            ref_at=(10.16, 4.5), val_at=(10.16, 6.5))
    # SMD staggered headers: pads 1.0 x 2.51 mm, 1.655 mm either side of the pin row, odd pins on the outside of the
    # module (an odd pin count fits either stagger style: turn the header end for end). Nothing goes through the
    # board, so the battery holders on the bottom can cover this area.
    for i in range(9):                                                  # VIN GND EN G0 SCK MISO MOSI CS RST
        x, y = P(2.286 + 2.54 * i, 2.54)
        fp.smd(str(i + 1), x, y + (1.655 if i % 2 == 0 else -1.655), 1.0, 2.51)
    for i in range(5):                                                  # G1..G5 (support only)
        x, y = P(2.286 + 2.54 * i, 27.94)
        fp.smd(str(10 + i), x, y + (-1.655 if i % 2 == 0 else 1.655), 1.0, 2.51)
    fp.line(-1.0, 3.6, 1.0, 3.6, "F.SilkS", w=0.2)                     # pin 1 mark, outside its pad
    x1, y1 = P(0, 0); x2, y2 = P(25.4, 29.21)
    fp.rect(x1, y2, x2, y1, "F.Fab", w=0.1)
    # silk outline, broken where the header pads reach past the module edges
    sx1, sx2, sy_top, sy_bot = x1 - 0.15, x2 + 0.15, y2 - 0.15, y1 + 0.15
    fp.line(sx1, sy_top, sx1, sy_bot); fp.line(sx2, sy_top, sx2, sy_bot)
    for sy, last in ((sy_bot, 20.32), (sy_top, 10.16)):                  # 9-pin edge, 5-pin edge
        fp.line(sx1, sy, -1.0, sy); fp.line(last + 1.0, sy, sx2, sy)
    ax, ay = P(21.336, 24.511)
    fp.circle(ax, ay, 1.0, "F.Fab", w=0.1)
    fp.text("ANT", ax, ay + 2.2, size=0.8)
    fp.text("VIN", 0, -3.6, "F.SilkS", 0.8); fp.text("RST", 20.32, -3.6, "F.SilkS", 0.8)
    fp.text("RFM69HCW", 10.16, -13, size=1.0)
    courtyard(fp, x1 - 0.5, y2 - 1.95, x2 + 0.5, y1 + 0.9)                # pads reach past the module edges
    fp.model("Adafruit_RFM69HCW_3070.wrl")                              # simplified (gen_models.py)
    hdr = "${KICAD10_3DMODEL_DIR}/Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x%02d_P2.54mm_Vertical_SMD_Pin1%s.step"
    fp.model(hdr % (9, "Left"), offset=(10.16, 0, 0), rot=(0, 0, 90))  # models centered on the header: pins along +x
    fp.model(hdr % (5, "Right"), offset=(5.08, 25.4, 0), rot=(0, 0, 90))
    fp.write()

def miniboost():
    # Origin: pin 1 (Vin). Eagle: header at y 2.54, x 1.905 / 4.445 / 6.985 / 9.525; hole (2.54, 15.24).
    ox, oy = 1.905, 2.54
    P = lambda x, y: (x - ox, -(y - oy))
    fp = FP("Adafruit_MiniBoost_4654", "Adafruit MiniBoost 5V @ 1A #4654 (11.43 x 17.78 mm), header Vin GND 5V En, "
            "2.54 mm, on an SMD staggered pin header (KiCad PinHeader_1x04_P2.54mm_Vertical_SMD_Pin1Left land pattern)",
            "smd", ref_at=(3.81, 3.5), val_at=(3.81, 5.5))
    # SMD staggered header: odd pins (Vin, 5V) on the outside of the module, even (GND, En) under it. With 4 pins
    # the header's stagger style matters (turned round, Vin and En swap): it must be the "pin 1 left" style.
    for i, name in enumerate(("Vin", "GND", "5V", "En")):
        x, y = P(1.905 + 2.54 * i, 2.54)
        fp.smd(str(i + 1), x, y + (1.655 if i % 2 == 0 else -1.655), 1.0, 2.51)
    hx, hy = P(2.54, 15.24)
    # no hole under its mounting hole: it would sit 0.16 mm from the top holder's pin hole
    x1, y1 = P(0, 0); x2, y2 = P(11.43, 17.78)
    fp.rect(x1, y2, x2, y1, "F.Fab", w=0.1)
    sx1, sx2, sy_top, sy_bot = x1 - 0.15, x2 + 0.15, y2 - 0.15, y1 + 0.15    # silk broken at the header pads
    fp.line(sx1, sy_top, sx2, sy_top); fp.line(sx1, sy_top, sx1, sy_bot); fp.line(sx2, sy_top, sx2, sy_bot)
    fp.line(sx1, sy_bot, -1.0, sy_bot); fp.line(8.62, sy_bot, sx2, sy_bot)
    fp.line(-1.0, 3.6, 1.0, 3.6, "F.SilkS", w=0.2)                         # pin 1 mark, outside its pad
    fp.text("MiniBoost", 3.81, -7, size=0.8)
    for i, name in enumerate(("Vin", "GND", "5V", "En")):
        fp.text(name, 2.54 * i, -4.0, "F.SilkS", 0.8)
    courtyard(fp, x1 - 0.5, y2 - 0.5, x2 + 0.5, y1 + 0.5)
    fp.model("Adafruit_MiniBoost_4654.step", offset=(-1.905, -2.54, 2.5))   # Adafruit_CAD_Parts; board corner at its origin
    fp.model("${KICAD10_3DMODEL_DIR}/Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x04_P2.54mm_Vertical_SMD_Pin1Left.step",
             offset=(3.81, 0, 0), rot=(0, 0, 90))
    fp.write()

def aa_holder():
    # EasyEDA BAT-TH_BH-AA-A5BJ012 (C5290180): pins at x = +/-27.65 (1.5 mm), screw holes +/-20.5 (3.3 mm),
    # peg (-27.65, -7.10) 2.0 mm. Origin: between the pins. Mounted on the bottom (flip at layout).
    # Also takes a Keystone 2460 (Digi-Key 36-2460-ND; 57 x 16.9 x 13.9 mm): same centreline and polarity (+ at -x),
    # pins (0.79 mm) at x = +/-26.0 (KiCad's BatteryHolder_Keystone_2460_1xAA). So each pin pad is a plated slot
    # from 26.0 to 27.65; the 2460's own floor holes are optional (not drilled: it is held by its soldered pins).
    fp = FP("BH-AA-A5BJ012", "MYOUNG BH-AA-A5BJ012 single-AA holder (60 x 16.6 x 15.1 mm), through-hole; also fits a "
            "Keystone 2460 (pins in the same slots). Pad 1 = + (the peg end)", "through_hole", ref_at=(0, -10), val_at=(0, 10))
    PIN_IN, PIN_OUT, DRILL = 26.0, 27.65, 1.5      # Keystone 2460 / MYOUNG pin x; slot width
    cx, ln = (PIN_IN + PIN_OUT) / 2, PIN_OUT - PIN_IN + DRILL
    fp.slot("1", -cx, 0, ln + 1.5, 3.0, ln, DRILL, "rect")   # + (peg end; from LCSC photos/drawing)
    fp.slot("2", cx, 0, ln + 1.5, 3.0, ln, DRILL)            # -
    fp.npth(-20.5, 0, 3.3); fp.npth(20.5, 0, 3.3)
    fp.npth(-27.65, -7.10, 2.0)
    fp.rect(-30, -8.3, 30, 8.3, "F.Fab", w=0.1)
    fp.rect(-30.15, -8.45, 30.15, 8.45, "F.SilkS")
    fp.text("+", -23.3, 0, "F.SilkS", 1.5); fp.text("-", 23.3, 0, "F.SilkS", 1.5)
    fp.text("AA", 0, 0, size=1.2)
    courtyard(fp, -30.5, -8.8, 30.5, 8.8)
    # the holder fitted: Keystone's own STEP for the 2460 (from keyelco.com; inches, y up, pins at x -23.074 / 28.930,
    # z 0.746, feet at y -10.65): turned y -> z, pins centred on the footprint origin, feet on the board. Its pins are
    # 12.7 mm long: trim them flush on the top (BT3's comes up under the MiniBoost) before fitting the modules.
    fp.model("Keystone_2460.step", offset=(-2.928, 0.746, 10.65), rot=(-90, 0, 0))
    fp.model("BH-AA-A5BJ012.wrl", hide=True)                            # alternative: MYOUNG (C5290180), EasyEDA
    fp.write()

def skar16():
    # EasyEDA SW-SMD_6P (C2841467): columns at x = +/-3.75, rows at -2.54 / 0 / 2.54; pads 3.0 x 1.0.
    fp = FP("SW_SKAR-16S", "SM Switch SKAR-16S 16-position hex rotary switch, real code, SMD 7.4 x 7.4 mm; C1/C2 common",
            "smd", ref_at=(0, -5.2), val_at=(0, 5.2))
    for num, x, y in (("1", -3.75, -2.54), ("C1", -3.75, 0), ("4", -3.75, 2.54),
                      ("8", 3.75, -2.54), ("C2", 3.75, 0), ("2", 3.75, 2.54)):
        fp.smd(num, x, y, 3.0, 1.0)
    fp.rect(-3.7, -3.7, 3.7, 3.7, "F.Fab", w=0.1)
    fp.circle(0, 0, 2.0, "F.Fab", w=0.2)                                  # dial (fab only: vias may sit under it)
    fp.line(-2.0, -3.85, 2.0, -3.85); fp.line(-2.0, 3.85, 2.0, 3.85)
    fp.circle(-6.0, -2.54, 0.2, "F.SilkS", w=0.3)
    courtyard(fp, -5.5, -4.1, 5.5, 4.1)
    fp.model("SW_SKAR-16S.wrl")                                           # EasyEDA (C2841467), same origin
    fp.write()

def msk12():
    # EasyEDA SW-TH_MSK12C02 (C431540): pins 1/2/3 at x -2.25 / 0.75 / 2.25, y -1.70; tabs at x +/-3.6,
    # y -0.60 / 1.70; locating holes 0.9 mm at (+/-1.5, 0.55). Pin 2 = common. Actuator toward +y.
    fp = FP("SW_MSK12C02", "SHOU HAN MSK12C02 SPDT right-angle slide switch, SMD, 50 mA; pin 2 common; "
            "actuator toward +y (board edge)", "smd", ref_at=(0, -3.6), val_at=(0, 3.8))
    fp.smd("1", -2.25, -1.70, 0.6, 1.524); fp.smd("2", 0.75, -1.70, 0.6, 1.524); fp.smd("3", 2.25, -1.70, 0.6, 1.524)
    for x, y in ((3.6, -0.6), (3.6, 1.7), (-3.6, 1.7), (-3.6, -0.6)):
        fp.smd("", x, y, 1.2, 0.7)
    fp.npth(-1.5, 0.55, 0.9); fp.npth(1.5, 0.55, 0.9)
    fp.rect(-4.0, -1.4, 4.0, 1.4, "F.Fab", w=0.1)
    fp.rect(-0.75, 1.4, 0.75, 3.0, "F.Fab", w=0.1)                       # actuator
    fp.text("EDGE", 0, 2.4, size=0.8)
    courtyard(fp, -4.45, -2.75, 4.45, 3.25)
    fp.model("SW_MSK12C02.wrl", rot=(0, 0, 180))                         # EasyEDA (C431540), same origin
    fp.write()

def smtso():
    # EasyEDA SCREW-SMD_BD5.6-D4.1-H1.5 (C2915632): 6.0 mm SMD ring + 4.2 mm plated hole.
    fp = FP("SMTSO_M3_H1.5mm", "Sinhoo SMTSO3015CTJ SMT M3 standoff, 1.5 mm, body 5.6 mm; for the 3W LED board. "
            "M3x4 screws from the top", "smd", ref_at=(0, -4.0), val_at=(0, 4.0))
    fp.smd("1", 0, 0, 6.0, 6.0, "circle")                                 # same number: one pad to DRC
    fp.raw(f'(pad "1" thru_hole circle (at 0 0) (size 4.3 4.3) (drill 4.2) (layers "*.Cu" "*.Mask") {u()})')
    fp.circle(0, 0, 3.3, "F.SilkS", w=0.15)
    fp.circle(0, 0, 2.8, "F.Fab", w=0.1)
    fp.circle(0, 0, 3.5, "F.CrtYd", w=0.05)
    fp.model("SMTSO_M3_H1.5mm.wrl")                                        # from Sinhoo's drawing (gen_models.py)
    fp.write()

def neopixel_3w():
    # Not a part on the schematic: the 3W NeoPixel board itself (35 x 25), only so the 3D view shows it on its
    # standoffs. Board-only, no pads, kept out of the BOM and placement files. Origin = LED board center.
    fp = FP("Adafruit_NeoPixel_3W_4544_3D", "3D view only: Adafruit 3W NeoPixel #4544 on its SMT standoffs",
            "board_only exclude_from_pos_files exclude_from_bom", ref_at=(0, -14), val_at=(0, 14))
    fp.model("Adafruit_NeoPixel_3W_4544.wrl")                            # simplified (gen_models.py)
    fp.write()

def jumper_wide():
    # Bridged solder jumper for the full battery current (INA260 point): 1.5 x 2.5 mm pads, 0.8 mm gap,
    # 1.0 mm copper bridge. Same structure as KiCad's SolderJumper-2_..._Bridged (net tie).
    fp = FP("SolderJumper-2_Bridged_Wide", "Solder jumper, bridged by a 1.0 mm copper strip (cut to open); "
            "1.5 x 2.5 mm pads, 0.8 mm gap; for ~1 A", "smd exclude_from_pos_files exclude_from_bom allow_soldermask_bridges",
            ref_at=(0, -2.3), val_at=(0, 2.4))
    fp.raw('(net_tie_pad_groups "1, 2")')
    fp.smd("1", -1.15, 0, 1.5, 2.5, layers='"F.Cu" "F.Mask"')
    fp.smd("2", 1.15, 0, 1.5, 2.5, layers='"F.Cu" "F.Mask"')
    fp.poly([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)], "F.Cu")
    fp.rect(-0.4, -1.25, 0.4, 1.25, "F.Mask", w=0, fill=True)
    fp.rect(-2.15, -1.5, 2.15, 1.5, "F.SilkS")
    fp.text("CUT", 0, 0, size=0.5)
    courtyard(fp, -2.4, -1.75, 2.4, 1.75)
    fp.write()

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in (xiao, xiao_qtpy, rfm69, miniboost, aa_holder, skar16, msk12, smtso, jumper_wide, neopixel_3w):
        f()
    print(sorted(os.listdir(OUT)))
