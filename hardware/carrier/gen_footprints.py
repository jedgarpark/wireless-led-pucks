#!/usr/bin/env python3
"""Generate the carrier PCB's custom footprints (KiCad 9) into puck-carrier.pretty/.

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

    def npth(self, x, y, d):
        self.items.append(f'(pad "" np_thru_hole circle (at {n(x)} {n(y)}) (size {n(d)} {n(d)}) (drill {n(d)}) (layers "*.Cu" "*.Mask") {u()})')

    def smd(self, num, x, y, w, h, shape="rect", rr=None, layers='"F.Cu" "F.Paste" "F.Mask"'):
        extra = f" (roundrect_rratio {rr})" if rr else ""
        self.items.append(f'(pad "{num}" smd {shape} (at {n(x)} {n(y)}) (size {n(w)} {n(h)}) (layers {layers}){extra} {u()})')

    def raw(self, s):
        self.items.append(s)

    def model(self, path, offset=(0, 0, 0), rot=(0, 0, 0)):
        """3D model: path under ${KIPRJMOD}/3d or KiCad's library; offset mm, model frame (y up)."""
        if not path.startswith("${"):
            path = "${KIPRJMOD}/3d/" + path
        self.models = getattr(self, "models", []) + [
            f'(model "{path}" (offset (xyz {n(offset[0])} {n(offset[1])} {n(offset[2])})) (scale (xyz 1 1 1)) '
            f'(rotate (xyz {n(rot[0])} {n(rot[1])} {n(rot[2])})))']

    def write(self):
        eff = '(effects (font (size 1 1) (thickness 0.15)))'
        hid = '(hide yes)'
        head = [f'(footprint "{self.name}" (version 20241229) (generator "gen_footprints.py") (generator_version "9.0") (layer "F.Cu")',
                f'(descr "{self.descr}")',
                f'(property "Reference" "REF**" (at {n(self.ref_at[0])} {n(self.ref_at[1])} 0) (layer "F.SilkS") {u()} {eff})',
                f'(property "Value" "{self.name}" (at {n(self.val_at[0])} {n(self.val_at[1])} 0) (layer "F.Fab") {u()} {eff})',
                f'(property "Datasheet" "" (at 0 0 0) (layer "F.Fab") {hid} {u()} {eff})',
                f'(property "Description" "{self.descr}" (at 0 0 0) (layer "F.Fab") {hid} {u()} {eff})',
                f'(attr {self.attr})']
        open(os.path.join(OUT, self.name + ".kicad_mod"), "w").write("\n".join(head + self.items + getattr(self, "models", [])) + "\n)\n")

def courtyard(fp, x1, y1, x2, y2):
    fp.rect(x1, y1, x2, y2, "F.CrtYd", w=0.05)

# ---------------------------------------------------------------------------------------------

def xiao():
    # Origin: lower-left corner of the board (Seeed's footprint); board 17.8 x 21, USB at the top (y = -21).
    fp = FP("XIAO-RP2040-SMD", "Seeed XIAO RP2040, castellated pads soldered flat. Bottom pads (SWD, RUN, VIN, GND) "
            "omitted: keep vias and exposed copper out from under the module", "smd", ref_at=(8.9, -23.5), val_at=(8.9, 1.5))
    for i in range(7):
        y = -18.12 + 2.54 * i
        fp.smd(str(i + 1), 0.835, y, 2.75, 2, "roundrect", 0.25)       # D0..D6, left
        fp.smd(str(14 - i), 17.0, y, 2.75, 2, "roundrect", 0.25)       # 5V, GND, 3V3, D10..D7, right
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
    fp.model("Seeed_XIAO_RP2040.step", offset=(8.92, 10.5, 0))           # Seeed wiki download; model centered
    fp.write()

def rfm69():
    # Origin: pin 1 (VIN) of the bottom header. Eagle origin = board lower-left; pin 1 at (2.286, 2.54).
    ox, oy = 2.286, 2.54
    P = lambda x, y: (x - ox, -(y - oy))                                # Eagle (y up) -> KiCad (y down), pin-1 origin
    fp = FP("Adafruit_RFM69HCW_Breakout", "Adafruit RFM69HCW breakout #3070 (25.4 x 29.21 mm), bottom 9-pin + top 5-pin "
            "headers, 2.54 mm. Antenna at the top-right corner: no copper pour near it", "through_hole",
            ref_at=(10.16, 4.5), val_at=(10.16, 6.5))
    for i in range(9):                                                  # VIN GND EN G0 SCK MISO MOSI CS RST
        x, y = P(2.286 + 2.54 * i, 2.54)
        fp.tht(str(i + 1), x, y, 1.778, 1.0, "rect" if i == 0 else "circle")
    for i in range(5):                                                  # G1..G5 (support only)
        x, y = P(2.286 + 2.54 * i, 27.94)
        fp.tht(str(10 + i), x, y, 1.778, 1.0)
    x1, y1 = P(0, 0); x2, y2 = P(25.4, 29.21)
    fp.rect(x1, y2, x2, y1, "F.Fab", w=0.1)
    fp.rect(x1 - 0.15, y2 - 0.15, x2 + 0.15, y1 + 0.15, "F.SilkS")
    ax, ay = P(21.336, 24.511)
    fp.circle(ax, ay, 1.0, "F.Fab", w=0.1)
    fp.text("ANT", ax, ay + 2.2, size=0.8)
    fp.text("VIN", 0, -2.2, "F.SilkS", 0.8); fp.text("RST", 20.32, -2.2, "F.SilkS", 0.8)
    fp.text("RFM69HCW", 10.16, -13, size=1.0)
    courtyard(fp, x1 - 0.5, y2 - 0.5, x2 + 0.5, y1 + 0.5)
    fp.model("Adafruit_RFM69HCW_3070.wrl")                              # simplified (gen_models.py)
    fp.model("${KICAD9_3DMODEL_DIR}/Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x%02d_P2.54mm_Vertical.step" % 9, rot=(0, 0, -90))                                 # headers: pins along +x
    fp.model("${KICAD9_3DMODEL_DIR}/Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x%02d_P2.54mm_Vertical.step" % 5, offset=(0, 25.4, 0), rot=(0, 0, -90))
    fp.write()

def miniboost():
    # Origin: pin 1 (Vin). Eagle: header at y 2.54, x 1.905 / 4.445 / 6.985 / 9.525; hole (2.54, 15.24).
    ox, oy = 1.905, 2.54
    P = lambda x, y: (x - ox, -(y - oy))
    fp = FP("Adafruit_MiniBoost_4654", "Adafruit MiniBoost 5V @ 1A #4654 (11.43 x 17.78 mm), header Vin GND 5V En, "
            "2.54 mm; optional 2.5 mm hole under its mounting hole", "through_hole", ref_at=(3.81, 3.5), val_at=(3.81, 5.5))
    for i, name in enumerate(("Vin", "GND", "5V", "En")):
        x, y = P(1.905 + 2.54 * i, 2.54)
        fp.tht(str(i + 1), x, y, 1.778, 1.0, "rect" if i == 0 else "circle")
    hx, hy = P(2.54, 15.24)
    fp.npth(hx, hy, 2.5)
    x1, y1 = P(0, 0); x2, y2 = P(11.43, 17.78)
    fp.rect(x1, y2, x2, y1, "F.Fab", w=0.1)
    fp.rect(x1 - 0.15, y2 - 0.15, x2 + 0.15, y1 + 0.15, "F.SilkS")
    fp.text("MiniBoost", 3.81, -7, size=0.8)
    for i, name in enumerate(("Vin", "GND", "5V", "En")):
        fp.text(name, 2.54 * i, -2.0, "F.SilkS", 0.8)
    courtyard(fp, x1 - 0.5, y2 - 0.5, x2 + 0.5, y1 + 0.5)
    fp.model("Adafruit_MiniBoost_4654.step", offset=(-1.905, -2.54, 2.5))   # Adafruit_CAD_Parts; board corner at its origin
    fp.model("${KICAD9_3DMODEL_DIR}/Connector_PinHeader_2.54mm.3dshapes/PinHeader_1x%02d_P2.54mm_Vertical.step" % 4, rot=(0, 0, -90))
    fp.write()

def aa_holder():
    # EasyEDA BAT-TH_BH-AA-A5BJ012 (C5290180): pins at x = +/-27.65 (1.5 mm), screw holes +/-20.5 (3.3 mm),
    # peg (-27.65, -7.10) 2.0 mm. Origin: between the pins. Mounted on the bottom (flip at layout).
    fp = FP("BH-AA-A5BJ012", "MYOUNG BH-AA-A5BJ012 single-AA holder (60 x 16.6 x 15.1 mm), through-hole. "
            "Pad 1 = + (the peg end), from LCSC photos/drawing; confirm on a sample", "through_hole", ref_at=(0, -10), val_at=(0, 10))
    fp.tht("1", -27.65, 0, 3.0, 1.5, "rect")       # + (peg end; from LCSC photos/drawing)
    fp.tht("2", 27.65, 0, 3.0, 1.5)                # -
    fp.npth(-20.5, 0, 3.3); fp.npth(20.5, 0, 3.3)
    fp.npth(-27.65, -7.10, 2.0)
    fp.rect(-30, -8.3, 30, 8.3, "F.Fab", w=0.1)
    fp.rect(-30.15, -8.45, 30.15, 8.45, "F.SilkS")
    fp.text("+", -24.5, 0, "F.SilkS", 1.5); fp.text("-", 24.5, 0, "F.SilkS", 1.5)
    fp.text("AA", 0, 0, size=1.2)
    courtyard(fp, -30.5, -8.8, 30.5, 8.8)
    fp.model("BH-AA-A5BJ012.wrl")                                       # EasyEDA (C5290180), same origin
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
    fp.model("SMTSO_M3_H1.5mm.wrl")                                        # EasyEDA (C2915632), same origin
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
    for f in (xiao, rfm69, miniboost, aa_holder, skar16, msk12, smtso, jumper_wide, neopixel_3w):
        f()
    print(sorted(os.listdir(OUT)))
