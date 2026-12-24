#!/usr/bin/env python3
"""Generate the NeoPuck Pro - integrated 19-pixel schematic (KiCad 10) from the netlist below.

The 19-pixel version of hardware/puck-integrated/ (the 3W-LED board, untouched): the same RP2040 + flash + crystal,
TPS61023 boost, 3.3 V LDO, USB-C and DL-RFM69HC module, with 19 on-board WS2812B 5050 NeoPixels (center + 6 + 12 in
rings) instead of the 3W LED, LED OUT pads for a second ring (two-sided orb), and one 1 x 6 pogo-clip row (VBUS, D+,
D-, GND, BOOT, RUN) as layout I of hardware/puck-integrated/variants_20px.py. Spec: docs/hardware.md. Every pin gets a
net label (or power symbol / no-connect) at its end, so the netlist here is the single source of truth: edit PARTS,
rerun, then ERC:

  python3 hardware/puck-integrated-19/gen_schematic.py
  "$KICAD_CLI" sch erc hardware/puck-integrated-19/puck-integrated-19.kicad_sch

Standard symbols are copied from the KiCad install; the custom ones (TPS61023, hex rotary switch) are defined here and
also written to puck-integrated.kicad_sym.
"""
import math, os, re, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
from kicad_env import KICAD_SYM
PROJECT = "puck-integrated-19"
SCH_UUID = "7d2c41e8-5b93-4a6f-9e10-c84b2f3a1d95"     # fixed, so instance paths stay stable

def uid():
    return str(uuid.uuid4())

def sym_uuid(ref):
    """Fixed per reference, so the PCB can link footprints to symbols (gen_board.py uses it too)."""
    return str(uuid.uuid5(uuid.UUID(SCH_UUID), ref))

# ---------------------------------------------------------------------------------------------
# Tiny s-expression helpers (enough for KiCad symbol libraries)

def block_at(text, i):
    d, j = 0, i
    while j < len(text):
        c = text[j]
        if c == '"':                       # skip strings
            j += 1
            while text[j] != '"':
                j += 2 if text[j] == '\\' else 1
        elif c == '(':
            d += 1
        elif c == ')':
            d -= 1
            if d == 0:
                return text[i:j + 1]
        j += 1
    raise ValueError("unbalanced")

def find_symbol(text, name):
    m = re.search(r'\n\t\(symbol "%s"\n' % re.escape(name), text)
    if not m:
        raise KeyError(name)
    return block_at(text, m.start() + 2)

def children(block):
    """Top-level child blocks (as text) of an s-expression block."""
    out, d, i, start = [], 0, 0, None
    while i < len(block):
        c = block[i]
        if c == '"':
            i += 1
            while block[i] != '"':
                i += 2 if block[i] == '\\' else 1
        elif c == '(':
            d += 1
            if d == 2:
                start = i
        elif c == ')':
            if d == 2 and start is not None:
                out.append(block[start:i + 1]); start = None
            d -= 1
        i += 1
    return out

_cache = {}
def lib_symbol(lib, name):
    """Symbol text from a KiCad library, flattened if it 'extends' another, renamed lib:name."""
    path = os.path.join(KICAD_SYM, lib + ".kicad_sym")
    text = _cache.setdefault(path, open(path).read())
    blk = find_symbol(text, name)
    m = re.search(r'\(extends "([^"]+)"\)', blk)
    if m:
        base = find_symbol(text, m.group(1))
        props = [c for c in children(blk) if c.startswith('(property')]
        keep = [c for c in children(base) if not c.startswith('(property')]
        keep = [re.sub(r'\(symbol "%s_' % re.escape(m.group(1)), '(symbol "%s_' % name, c) for c in keep]
        blk = '(symbol "%s"\n' % name + "\n".join(props + keep) + "\n)"
    return blk.replace('(symbol "%s"' % name, '(symbol "%s:%s"' % (lib, name), 1)

def pins_of(blk):
    """[(number, name, type, x, y, angle)] for body style 1."""
    out = []
    for unit in re.finditer(r'\(symbol "[^"]*?_(\d+)_(\d+)"', blk):
        if unit.group(2) not in ("0", "1"):
            continue
        ub = block_at(blk, unit.start())
        for p in re.finditer(r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', ub):
            pb = block_at(ub, p.start())
            name = re.search(r'\(name "([^"]*)"', pb).group(1)
            num = re.search(r'\(number "([^"]*)"', pb).group(1)
            out.append((num, name, p.group(1), float(p.group(2)), float(p.group(3)), int(float(p.group(4)))))
    return out

# ---------------------------------------------------------------------------------------------
# Custom symbols

FONT = '(effects (font (size 1.27 1.27)))'
HIDE = '(effects (font (size 1.27 1.27)) (hide yes))'

U = 1.27            # layout grid: every coordinate below is in grid units (1.27 mm), y down as on the sheet

def box_symbol(name, ref, value, footprint, w, h, pins, desc=""):
    """Box w x h grid units, centered on the origin. pins: (num, name, type, side L/R/T/B, offset in grid units:
    y up for L/R, x for T/B). Pins are 2 units long; power pins on top, ground at the bottom."""
    hw, hh = w * U / 2, h * U / 2
    lines = [f'(symbol "{name}" (exclude_from_sim no) (in_bom yes) (on_board yes)',
             f'(property "Reference" "{ref}" (at {-hw:.2f} {hh + U:.2f} 0) (effects (font (size 1.27 1.27)) (justify left)))',
             f'(property "Value" "{value}" (at {-hw:.2f} {-hh - U:.2f} 0) (effects (font (size 1.27 1.27)) (justify left)))',
             f'(property "Footprint" "{footprint}" (at 0 0 0) {HIDE})',
             f'(property "Datasheet" "" (at 0 0 0) {HIDE})',
             f'(property "Description" "{desc}" (at 0 0 0) {HIDE})',
             f'(symbol "{name}_0_1" (rectangle (start {-hw:.2f} {hh:.2f}) (end {hw:.2f} {-hh:.2f})'
             ' (stroke (width 0.254) (type default)) (fill (type background))))',
             f'(symbol "{name}_1_1"']
    for num, pname, ptype, side, off in pins:
        o = off * U
        x, y, ang = {"L": (-hw - 2 * U, o, 0), "R": (hw + 2 * U, o, 180),
                     "T": (o, hh + 2 * U, 270), "B": (o, -hh - 2 * U, 90)}[side]
        lines.append(f'(pin {ptype} line (at {x:.2f} {y:.2f} {ang}) (length {2 * U:.2f})'
                     f' (name "{pname}" {FONT}) (number "{num}" {FONT}))')
    lines += [')', ')']
    return "\n".join(lines)

CUSTOM = {
    "TPS61023": box_symbol(
        "TPS61023", "U", "TPS61023DRLR", "Package_TO_SOT_SMD:SOT-563", 14, 10, [
            ("3", "VIN", "power_in", "L", 2), ("2", "EN", "input", "L", -2),
            ("5", "SW", "passive", "R", 3), ("6", "VOUT", "power_out", "R", 0), ("1", "FB", "input", "R", -3),
            ("4", "GND", "power_in", "B", 0)],
        desc="TI TPS61023 3.7 A synchronous boost, SOT-563 (pins 1 FB, 2 EN, 3 VIN, 4 GND, 5 SW, 6 VOUT); the MiniBoost's chip"),
    "SW_Hex_Rotary": box_symbol(
        "SW_Hex_Rotary", "SW", "SKAR-16S", "puck-integrated:SW_SKAR-16S", 8, 10, [
            ("C1", "C", "passive", "L", 3), ("C2", "C", "passive", "L", 1),
            ("1", "1", "passive", "R", 3), ("2", "2", "passive", "R", 1), ("4", "4", "passive", "R", -1),
            ("8", "8", "passive", "R", -3)],
        desc="16-position hex rotary switch, real code; bit closes to C"),
}

def custom_lib_text():
    return ('(kicad_symbol_lib (version 20241209) (generator "gen_schematic.py") (generator_version "9.0")\n'
            + "\n".join(CUSTOM.values()) + "\n)\n")

# ---------------------------------------------------------------------------------------------
# Parts: (ref, (lib, symbol), value, footprint, LCSC, {pin: net, None = no-connect}, (x, y, rotation, mirror))
# The netlist is the source of truth (gen_board.py builds the PCB from it). Positions in grid units (1.27 mm).
# Two-pin parts lie horizontally (rotation 90: pin 1 left) so their net labels run sideways.
# LCSC numbers: the carrier's (checked 2026-12-05/06) where the part is the same; new ones are marked in docs/hardware.md
# until checked against JLCPCB's library.

FP_R = "Resistor_SMD:R_0603_1608Metric"
FP_C = "Capacitor_SMD:C_0603_1608Metric"
FP_C0805 = "Capacitor_SMD:C_0805_2012Metric"
FP_TP_THT = "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm"
FP_TP_SMD = "TestPoint:TestPoint_Pad_D1.5mm"
FP_WIRE3 = "Connector_Wire:SolderWire-0.5sqmm_1x03_P4.6mm_D0.9mm_OD2.1mm_Relief"
FP_M3 = "MountingHole:MountingHole_3.2mm_M3"
FP_PIN = "puck-integrated"

R_1M, R_330, R_27, R_1K, R_5K1, R_10K, R_100K, R_750K = "C22935", "C23138", "C25190", "C21190", "C23186", "C25804", "C25803", "C23240"
C_100N, C_1U, C_10U, C_22U, C_33P = "C14663", "C15849", "C19702", "C45783", "C1663"   # C1663 (33 pF C0G): not yet checked

def passive(ref, kind, value, lcsc, n1, n2, x, y, fp=None):
    sym = {"R": ("Device", "R"), "C": ("Device", "C"), "L": ("Device", "L")}[kind]
    return (ref, sym, value, fp or (FP_R if kind == "R" else FP_C), lcsc, {"1": n1, "2": n2}, (x, y, 90, None))

def rp2040_pins():
    """RP2040 pin -> net. GPIO choice for this board, where the QFN is turned 90 degrees (its GPIO0-11 side faces the
    LEDs and the radio): radio on SPI1, GPIO8-11 (MISO, CS, SCK, MOSI) + reset GPIO12 + IRQ GPIO13, the side toward
    the module; zone bits GPIO2-5; I2C0 (INA260 test hookup) GPIO0/1; LED data GPIO14 (toward the buffer); status LED
    25 (as on a Pico), battery ADC0 = GPIO26. UART not pinned out (USB serial). Everything else no-connect.
    Differs from the 3W board (radio SPI0 on GPIO16-21, I2C1 on 6/7, LED data 22): firmware needs its own pin map."""
    p = {str(n): "3V3" for n in (1, 10, 22, 33, 42, 49)}              # IOVDD
    p.update({"43": "3V3", "44": "3V3", "48": "3V3",                  # ADC_AVDD, VREG_VIN, USB_VDD
              "45": "1V1", "23": "1V1", "50": "1V1",                  # VREG_VOUT -> DVDD
              "57": "GND", "19": "GND",                               # pad, TESTEN
              "20": "XIN", "21": "XOUT", "24": "SWCLK", "25": "SWDIO", "26": "RUN",
              "46": "USB_DM", "47": "USB_DP",
              "51": "QSPI_SD3", "52": "QSPI_SCLK", "53": "QSPI_SD0", "54": "QSPI_SD2", "55": "QSPI_SD1", "56": "QSPI_SS"})
    gpio = {0: "SDA", 1: "SCL", 2: "ZONE_1", 3: "ZONE_2", 4: "ZONE_4", 5: "ZONE_8",
            8: "RF_MISO", 9: "RF_CS", 10: "RF_SCK", 11: "RF_MOSI", 12: "RF_RST", 13: "RF_IRQ",
            14: "LED_DATA_3V", 25: "STATUS_LED", 26: "VBAT_SENSE"}
    pin_of = {**{g: g + 2 for g in range(0, 8)}, **{g: g + 3 for g in range(8, 16)}, **{g: g + 11 for g in range(16, 22)},
              **{g: g + 12 for g in range(22, 30)}}
    for g in range(30):
        p[str(pin_of[g])] = gpio.get(g)
    return p

PARTS = [
    # ======== POWER: 3x AA -> back-to-back P-FET switch -> (INA cut) -> TPS61023 boost 5.06 V
    ("BT3", ("Device", "Battery_Cell"), "AA", "puck-integrated:BH-AA-A5BJ012", "C5290180", {"1": "PACK+", "2": "CELL23"}, (16, 34, 0, None)),
    ("BT2", ("Device", "Battery_Cell"), "AA", "puck-integrated:BH-AA-A5BJ012", "C5290180", {"1": "CELL23", "2": "CELL12"}, (16, 48, 0, None)),
    ("BT1", ("Device", "Battery_Cell"), "AA", "puck-integrated:BH-AA-A5BJ012", "C5290180", {"1": "CELL12", "2": "GND"}, (16, 62, 0, None)),
    ("J3", ("Connector_Generic", "Conn_01x02"), "BENCH 3-5V", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", "",
     {"1": "PACK+", "2": "GND"}, (20, 76, 0, None)),
    ("Q1", ("Transistor_FET", "AO3401A"), "AO3415A", "Package_TO_SOT_SMD:SOT-23", "C133233", {"1": "SW_G", "2": "SW_S", "3": "PACK+"}, (46, 34, 90, None)),
    ("Q2", ("Transistor_FET", "AO3401A"), "AO3415A", "Package_TO_SOT_SMD:SOT-23", "C133233", {"1": "SW_G", "2": "SW_S", "3": "VBAT_SW"}, (46, 48, 90, "y")),
    passive("R4", "R", "1M", R_1M, "SW_S", "SW_G", 46, 58),
    ("SW1", ("Switch", "SW_SPDT"), "MSK12C02", "puck-integrated:SW_MSK12C02", "C431540", {"2": "SW_G", "1": "GND", "3": None}, (46, 68, 0, None)),
    passive("R1", "R", "1M", R_1M, "VBAT_SW", "VBAT_SENSE", 80, 32),
    passive("R2", "R", "1M", R_1M, "VBAT_SENSE", "GND", 80, 36),
    passive("C3", "C", "100n", C_100N, "VBAT_SENSE", "GND", 80, 40),
    ("JP1", ("Jumper", "SolderJumper_2_Bridged"), "INA cut", "puck-integrated:SolderJumper-2_Bridged_Wide", "",
     {"1": "VBAT_SW", "2": "VBOOST_IN"}, (80, 46, 0, None)),
    ("TP1", ("Connector", "TestPoint"), "VIN+", FP_TP_THT, "", {"1": "VBAT_SW"}, (70, 58, 0, None)),
    ("TP2", ("Connector", "TestPoint"), "VIN-", FP_TP_THT, "", {"1": "VBOOST_IN"}, (90, 58, 0, None)),
    # boost (TI TPS61023 typical application, as on the MiniBoost): 1 uH, 2x10 uF in, 2x22 uF out; FB 750k/100k:
    # Vout = 0.595 V x (1 + 750/100) = 5.06 V. EN tied to VIN: the FETs switch the pack.
    ("U4", ("puck-integrated", "TPS61023"), "TPS61023DRLR", "Package_TO_SOT_SMD:SOT-563", "C919459",
     {"3": "VBOOST_IN", "2": "VBOOST_IN", "5": "BST_SW", "6": "5V_LED", "1": "BST_FB", "4": "GND"}, (124, 42, 0, None)),
    passive("L1", "L", "1u FHD4020S", "C602028", "VBOOST_IN", "BST_SW", 156, 28, fp="Inductor_SMD:L_Changjiang_FNR4020S"),
    passive("C5", "C", "10u", C_10U, "VBOOST_IN", "GND", 156, 32),
    passive("C6", "C", "10u", C_10U, "VBOOST_IN", "GND", 156, 36),
    passive("C7", "C", "22u", C_22U, "5V_LED", "GND", 156, 40, fp=FP_C0805),
    passive("C8", "C", "22u", C_22U, "5V_LED", "GND", 156, 44, fp=FP_C0805),
    passive("R5", "R", "750k 1%", R_750K, "5V_LED", "BST_FB", 156, 48),
    passive("R6", "R", "100k 1%", R_100K, "BST_FB", "GND", 156, 52),
    ("C1", ("Device", "C_Polarized"), "1000u 10V", "Capacitor_SMD:CP_Elec_8x10.5", "C2904875", {"1": "5V_LED", "2": "GND"}, (156, 58, 90, None)),

    # ======== LOGIC SUPPLY: VSYS = 5V_LED or USB VBUS (Schottky OR) -> ME6211 3.3 V LDO
    ("D1", ("Device", "D_Schottky"), "SS14", "Diode_SMD:D_SMA", "C2480", {"2": "5V_LED", "1": "VSYS"}, (196, 28, 0, None)),
    ("D2", ("Device", "D_Schottky"), "SS14", "Diode_SMD:D_SMA", "C2480", {"2": "VBUS", "1": "VSYS"}, (196, 34, 0, None)),
    ("U5", ("Regulator_Linear", "ME6211C33M5"), "ME6211C33M5G-N", "Package_TO_SOT_SMD:SOT-23-5", "C82942",
     {"1": "VSYS", "3": "VSYS", "2": "GND", "4": None, "5": "3V3"}, (196, 48, 0, None)),
    passive("C4", "C", "10u", C_10U, "VSYS", "GND", 224, 28),
    passive("C9", "C", "1u", C_1U, "VSYS", "GND", 224, 32),
    passive("C10", "C", "10u", C_10U, "3V3", "GND", 224, 36),

    # ======== USB-C (device, USB 2.0): flashing, serial, powers the logic (not the LED) with no cells fitted
    ("J1", ("Connector", "USB_C_Receptacle_USB2.0_16P"), "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", "C165948",
     {"A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "SH": "GND",
      "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
      "A5": "CC1", "B5": "CC2", "A6": "USB_DP_C", "B6": "USB_DP_C", "A7": "USB_DM_C", "B7": "USB_DM_C",
      "A8": None, "B8": None}, (258, 46, 0, None)),
    ("U6", ("Power_Protection", "USBLC6-2SC6"), "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "C7519",
     {"1": "USB_DP_C", "6": "USB_DP_C", "3": "USB_DM_C", "4": "USB_DM_C", "5": "VBUS", "2": "GND"}, (296, 36, 0, None)),
    passive("R7", "R", "5.1k", R_5K1, "CC1", "GND", 300, 50),
    passive("R8", "R", "5.1k", R_5K1, "CC2", "GND", 300, 54),
    passive("R9", "R", "27", R_27, "USB_DP_C", "USB_DP", 300, 58),
    passive("R10", "R", "27", R_27, "USB_DM_C", "USB_DM", 300, 62),

    # ======== MCU: RP2040, per Raspberry Pi's "Hardware design with RP2040" minimal design
    ("U2", ("MCU_RaspberryPi", "RP2040"), "RP2040", "Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm", "C2040",
     rp2040_pins(), (70, 136, 0, None)),
    # 2 MB QSPI flash W25Q16JVSSIQ (the Pico's flash; firmware ~82 KB + an OTA image + LittleFS fit easily; same SOIC-8 208 mil as the W25Q32/64 if more is ever needed); BOOTSEL = flash CS pulled low through 1k at reset (button also readable as
    # a second user button with BOOTSEL in the Philhower core)
    ("U3", ("Memory_Flash", "W25Q32JVSS"), "W25Q16JVSSIQ", "Package_SO:SOIC-8_5.3x5.3mm_P1.27mm", "C82317",
     {"1": "QSPI_SS", "2": "QSPI_SD1", "3": "QSPI_SD2", "4": "GND", "5": "QSPI_SD0", "6": "QSPI_SCLK", "7": "QSPI_SD3", "8": "3V3"},
     (124, 104, 0, None)),
    passive("C11", "C", "100n", C_100N, "3V3", "GND", 150, 98),
    passive("R13", "R", "1k", R_1K, "QSPI_SS", "BOOT_R", 150, 104),
    ("SW3", ("Switch", "SW_Push"), "BOOT", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", "C318884", {"1": "BOOT_R", "2": "GND"}, (150, 112, 0, None)),
    # 12 MHz crystal (20 pF load): XOUT through 1k (drive limit), load caps 2 x (20 - ~4 pF stray) = 33 pF
    ("Y1", ("Device", "Crystal_GND24"), "12MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "C9002",
     {"1": "XIN", "3": "XTAL_O", "2": "GND", "4": "GND"}, (124, 136, 0, None)),
    passive("R11", "R", "1k", R_1K, "XOUT", "XTAL_O", 150, 128),
    passive("C12", "C", "33p", C_33P, "XIN", "GND", 150, 132),
    passive("C13", "C", "33p", C_33P, "XTAL_O", "GND", 150, 136),
    passive("R12", "R", "10k", R_10K, "3V3", "RUN", 150, 144),
    # decoupling: 100 nF per IOVDD pin (6) + ADC_AVDD; 1 uF on VREG_VIN and on VREG_VOUT (DVDD); 100 nF per DVDD pin
    *[passive(f"C{14 + i}", "C", "100n", C_100N, "3V3", "GND", 180, 98 + 4 * i) for i in range(7)],
    passive("C21", "C", "1u", C_1U, "3V3", "GND", 180, 126),
    passive("C22", "C", "1u", C_1U, "1V1", "GND", 180, 132),
    passive("C23", "C", "100n", C_100N, "1V1", "GND", 180, 136),
    passive("C24", "C", "100n", C_100N, "1V1", "GND", 180, 140),

    # ======== RADIO: DreamLNK DL-RFM69HC-915M (LCSC C2844478, same pinout and size as HopeRF's RFM69HCW, which is out of
    # stock at LCSC and not sold bare by Digi-Key/Mouser; the RFM69HCW fits the same footprint as the alternate),
    # 3.3 V logic straight to the RP2040; reset driven (active high)
    ("U7", ("RF_Module", "RFM69HCW"), "DL-RFM69HC-915M", "puck-integrated:HOPERF_RFM69HCW_16x16", "C2844478",
     {"1": "GND", "8": "GND", "10": "GND", "2": "RF_MISO", "3": "RF_MOSI", "4": "RF_SCK", "5": "RF_CS", "6": "RF_RST",
      "7": None, "9": "RF_ANT", "11": None, "12": None, "13": "3V3", "14": "RF_IRQ", "15": None, "16": None},
     (226, 112, 0, None)),
    passive("C25", "C", "10u", C_10U, "3V3", "GND", 256, 100),
    passive("C26", "C", "100n", C_100N, "3V3", "GND", 256, 104),
    # antenna: a 78 mm 1/4-wave wire soldered in this hole (no U.FL: dropped 2026-12-15)
    ("TP17", ("Connector", "TestPoint"), "ANT wire", FP_TP_THT, "", {"1": "RF_ANT"}, (256, 126, 0, None)),

    # ======== LED DATA: 3.3 V -> 5 V buffer, series resistor, wire pads (unchanged from the carrier)
    ("U1", ("74xGxx", "74AHCT1G125"), "SN74AHCT1G125DBVR", "Package_TO_SOT_SMD:SOT-23-5", "C7484",
     {"1": "GND", "2": "LED_DATA_3V", "3": "GND", "4": "LED_DI_RAW", "5": "5V_LED"}, (226, 160, 0, None)),
    passive("C2", "C", "100n", C_100N, "5V_LED", "GND", 256, 150),
    passive("R3", "R", "330", R_330, "LED_DI_RAW", "LED_DI", 256, 156),

    # ======== LEDS: 19 x OPSCO SK6812-B-012 (LCSC C5380881, black body) in one chain, each with 100 nF 0402 (C1525) at VDD.
    # Chosen 2026-12-23 because JLC's BOM tool accepts it for Economic PCBA. The XINGLIGHT XL-5050RGBC-WS2812B
    # (C2843785) and the Worldsemi WS2812B-B/T-V6 (C55629353) both came up "Standard Only" there (JLC lists them MSL 5 /
    # 5a), which moves the whole board to Standard; the WS2812B-B/T (C2761795) is discontinued. Datasheet in
    # reference/SK6812-B-012_C5380881.pdf. Its pin NUMBERS differ (1 GND, 2 DIN, 3 VDD, 4 DOUT) but the corners match
    # this footprint, top view: VDD top-left, DIN top-right, DOUT bottom-left, GND bottom-right at the cut corner. So the
    # footprint pads keep the WS2812B numbering below. GRB 800 kHz, T0H 0.2-0.4 us, T1H 0.6-1.0 us, reset > 200 us,
    # VIH 0.7 VDD, VDD 3.7-5.5 V, 12 mA per color, 5.4 x 5.0 mm over the leads.
    # Chain: LED1 (center) -> inner ring -> outer ring; LED19's DOUT goes to J4 for a second ring (two-sided orb).
    *[("LED%d" % (k + 1), ("LED", "WS2812B"), "SK6812-B", "LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm", "C5380881",
       {"1": "5V_LED", "3": "GND", "4": "LED_DI" if k == 0 else "LED_D%d" % k, "2": "LED_D%d" % (k + 1) if k < 18 else "LED_DOUT"},
       (24 + 20 * (k % 10), 226 + 26 * (k // 10), 0, None)) for k in range(19)],
    *[passive("C%d" % (101 + k), "C", "100n", "C1525", "5V_LED", "GND", 24 + 20 * (k % 10), 240 + 26 * (k // 10),
              fp="Capacitor_SMD:C_0402_1005Metric") for k in range(19)],
    ("J4", ("Connector_Generic", "Conn_01x03"), "LED OUT", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", "",
     {"1": "5V_LED", "2": "LED_DOUT", "3": "GND"}, (256, 166, 0, None)),

    # ======== USER: zone switch, user button, status LED
    ("SW2", ("puck-integrated", "SW_Hex_Rotary"), "SKAR-16S", "puck-integrated:SW_SKAR-16S", "C2841467",
     {"C1": "GND", "C2": "GND", "1": "ZONE_1", "2": "ZONE_2", "4": "ZONE_4", "8": "ZONE_8"}, (294, 100, 0, None)),
    # RESET button (was MODE, 2026-12-15): RUN to GND. With BOOT: hold BOOT, tap RESET = USB bootloader, no unplugging
    ("SW4", ("Switch", "SW_Push"), "RESET", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", "C318884", {"1": "RUN", "2": "GND"}, (294, 118, 0, None)),
    passive("R14", "R", "1k", R_1K, "STATUS_LED", "STAT_A", 290, 126),
    ("D3", ("Device", "LED"), "green", "LED_SMD:LED_0603_1608Metric", "C12624", {"2": "STAT_A", "1": "GND"}, (306, 126, 180, None)),

    # ======== TEST / PROGRAMMING PADS
    # INA260 row (as on the carrier): VIN+ VIN- GND 3V3 SDA SCL
    ("TP10", ("Connector", "TestPoint"), "GND", FP_TP_THT, "", {"1": "GND"}, (110, 58, 0, None)),
    ("TP9", ("Connector", "TestPoint"), "3V3", FP_TP_THT, "", {"1": "3V3"}, (282, 150, 0, None)),
    ("TP7", ("Connector", "TestPoint"), "SDA", FP_TP_THT, "", {"1": "SDA"}, (288, 150, 0, None)),
    ("TP8", ("Connector", "TestPoint"), "SCL", FP_TP_THT, "", {"1": "SCL"}, (294, 150, 0, None)),
    ("TP4", ("Connector", "TestPoint"), "5V", FP_TP_SMD, "", {"1": "5V_LED"}, (300, 150, 0, None)),
    ("TP5", ("Connector", "TestPoint"), "VSYS", FP_TP_SMD, "", {"1": "VSYS"}, (306, 150, 0, None)),
    ("TP6", ("Connector", "TestPoint"), "DATA", FP_TP_SMD, "", {"1": "LED_DI"}, (312, 150, 0, None)),
    # SWD: small pads beside the RP2040, for wired debugging only
    ("TP11", ("Connector", "TestPoint"), "SWDIO", FP_TP_SMD, "", {"1": "SWDIO"}, (282, 166, 0, None)),
    ("TP12", ("Connector", "TestPoint"), "SWCLK", FP_TP_SMD, "", {"1": "SWCLK"}, (288, 166, 0, None)),
    ("TP16", ("Connector", "TestPoint"), "GND", FP_TP_SMD, "", {"1": "GND"}, (294, 166, 0, None)),
    # pogo-clip row (1 x 6, 2.54 mm, e.g. Adafruit #5433): power, USB, bootloader and reset for flashing / testing
    ("TP18", ("Connector", "TestPoint"), "VBUS", FP_TP_THT, "", {"1": "VBUS"}, (282, 180, 0, None)),
    ("TP19", ("Connector", "TestPoint"), "D+", FP_TP_THT, "", {"1": "USB_DP_C"}, (288, 180, 0, None)),
    ("TP20", ("Connector", "TestPoint"), "D-", FP_TP_THT, "", {"1": "USB_DM_C"}, (294, 180, 0, None)),
    ("TP21", ("Connector", "TestPoint"), "GND", FP_TP_THT, "", {"1": "GND"}, (300, 180, 0, None)),
    ("TP22", ("Connector", "TestPoint"), "BOOT", FP_TP_THT, "", {"1": "BOOT_R"}, (306, 180, 0, None)),
    ("TP23", ("Connector", "TestPoint"), "RUN", FP_TP_THT, "", {"1": "RUN"}, (312, 180, 0, None)),

    # ======== MOUNTING: enclosure holes H1-H3 (as on the carrier)
    *[("H%d" % (i + 1), ("Mechanical", "MountingHole"), "M3 enclosure", FP_M3, "", {}, (30 + 12 * i, 196, 0, None)) for i in range(3)],

    # ======== power flags (ERC: nets fed only through passives)
    ("#FLG01", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "GND"}, (130, 196, 0, None)),
    ("#FLG02", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "PACK+"}, (140, 196, 0, None)),
    ("#FLG03", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "VBOOST_IN"}, (150, 196, 0, None)),
    ("#FLG04", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "VSYS"}, (160, 196, 0, None)),
    ("#FLG05", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "VBUS"}, (170, 196, 0, None)),
]

# Power nets drawn with power symbols (net name = symbol value), every other net with labels.
POWER = {"GND": "GND", "5V_LED": "+5V", "VSYS": "VCC", "3V3": "+3V3", "1V1": "+1V1", "VBUS": "VBUS"}

WIRES = []       # every pin is labelled at its end: no drawn wires
TAGS = []

# Text placement per part: (ref dx, dy, value dx, dy, justify) in grid units from the symbol origin; "" hides it.
TEXT = {
    "BT": (2, -1, 2, 1, "left"), "R": (0, -1.5, 0, 1.5, "center"), "C": (0, -1.5, 0, 1.5, "center"),
    "L": (0, -1.5, 0, 1.5, "center"), "C1": (0, -2.5, 0, 2.5, "center"),
    "Q1": (0, -6, 0, -4.5, "center"), "Q2": (0, -6, 0, -4.5, "center"),
    "SW1": (3, -1, 3, 0.5, "left"), "JP1": (0, -2.5, 0, 2.5, "center"),
    "D1": (0, -2, 0, 2, "center"), "D2": (0, -2, 0, 2, "center"), "D3": (0, -2, 0, 2, "center"),
    "U1": (5, 4, 5, 5.5, "left"), "J4": (0, -4, 0, 4, "center"), "J3": (0, -4.5, 0, -3, "center"),
    "TP": (0, 3, None, None, "center"), "H": (0, -3, 0, 3, "center"),
    "SW3": (0, -2, 0, 2, "center"), "SW4": (0, -2, 0, 2, "center"),
    "U2": (-18, -38, 2, -38, "left"), "U3": (-8, -12, 2, -12, "left"), "U4": (-7, -6.5, 1, -6.5, "left"),
    "U5": (-6, -7, 2, -7, "left"), "U6": (-4, -7, 2, -7, "left"), "U7": (-10, -13, 2, -13, "left"),
    "J1": (-6, -20, 2, -20, "left"), "Y1": (4, -3, 4, -1.5, "left"),
    "SW2": (-4, -6.7, -4, 7.7, "left"), "LED": (3, -6, 3, 7, "left"),
}

def text_spot(ref):
    """TEXT entry for a reference: exact, then its letter prefix (TP4 -> TP), then the first letter."""
    for k in (ref, ref.rstrip("0123456789"), ref[:1]):
        if k in TEXT:
            return TEXT[k]
    return (2, -1, 2, 1, "left")

TITLES = [  # block titles (bold, 2.5 mm)
    ((8, 22), "POWER: 3x AA -> switch -> TPS61023 5.06 V boost"), ((186, 22), "LOGIC SUPPLY: VSYS -> 3.3 V"),
    ((246, 22), "USB-C"), ((40, 90), "MCU: RP2040 + 2 MB flash + 12 MHz"), ((172, 90), "DECOUPLING"),
    ((210, 90), "RADIO: RFM69HCW module"), ((210, 144), "LED DATA (3.3 V -> 5 V)"), ((280, 90), "USER"),
    ((278, 144), "TEST / PROGRAMMING PADS"), ((24, 188), "MOUNTING"),
    ((10, 214), "LEDS: 19 x SK6812 5050 (SK6812-B, WS2812B-compatible), center + 6 + 12, one chain"),
]

NOTES = [  # (x, y) top-left in grid units, text (wrapped)
    ((8, 82), "Battery: 3x AA (MYOUNG BH-AA-A5BJ012) on the bottom, in series. J3: bench supply 3-5 V instead of the cells, never both."),
    ((40, 74), "Power switch: back-to-back P-FETs (AO3415A). SW1 on = gates to GND. Off = no drain; a reversed pack keeps both off."),
    ((66, 64), "Battery sense on ADC0 (GPIO26), after the switch. INA260: cut JP1, wire Vin+ to TP1, Vin- to TP2."),
    ((106, 64), "TPS61023 typical application (as the MiniBoost): EN tied to VIN, FB 750k/100k = 5.06 V. L1 >= 3 A saturation."),
    ((186, 58), "D1/D2: USB powers the logic only; it can't back-feed 5V_LED or the boost. ME6211 (500 mA): RP2040 + radio TX."),
    ((246, 74), "CC 5.1k pull-downs: a USB-C source gives 5 V. 27 R series on D+/D-, ESD at the connector."),
    ((96, 152), "BOOT (SW3): hold at reset/plug-in for the UF2 bootloader; readable in firmware (BOOTSEL). RUN pad: pull low to reset."),
    ((210, 132), "RESET active high (driven by GPIO12; module pull-down keeps it running). SPI1 on GPIO8-11, IRQ GPIO13. DIO1-5 unused. Antenna: 78 mm wire in TP17."),
    ((210, 172), "J4 LED OUT: 5V / LED19 DOUT / GND for a second 19-pixel ring (two-sided orb); the power cap must then cover 38 pixels."),
    ((10, 280), "19 pixels on 5V_LED: ~1.1 A at full white, over what the boost and the cells should give; the firmware power cap (per pixel, in mW) keeps the total near 1 W. Each pixel draws ~1 mA dark."),
    ((272, 132), "SW4 RESET (RUN to GND); hold BOOT + tap RESET = bootloader. D3: status (updating, update failed, low battery)."),
    ((272, 176), "Zone 1-16 = code 0-F + 1. Common to GND, internal pull-ups."),
    ((318, 160), "Clip row: power the board from VBUS, hold BOOT low and pulse RUN for the bootloader, flash over D+/D-, read USB serial. SWD pads: wired debugging only."),
    ((24, 204), "H1-H3: M3 enclosure holes."),
]
# ---------------------------------------------------------------------------------------------

def fmt(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s

def xform(px, py, rot, mirror):
    """Symbol-local mm (y up) -> sheet offset mm (y down), for rotation (deg CCW) then mirror."""
    c, s = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
    x, y = px * c - py * s, px * s + py * c
    if mirror == "y":
        x = -x
    elif mirror == "x":
        y = -y
    return x, -y

def main():
    syms = {}

    def symbol_text(lib, name):
        key = f"{lib}:{name}"
        if key not in syms:
            syms[key] = (CUSTOM[name].replace(f'(symbol "{name}"', f'(symbol "{key}"', 1) if lib == "puck-integrated"
                         else lib_symbol(lib, name))
        return key

    # Pin ends (grid units) and outward directions of every placed part
    placed, pin_at = [], {}
    for ref, (lib, name), value, fp, lcsc, nets, (gx, gy, rot, mir) in PARTS:
        key = symbol_text(lib, name)
        pins = pins_of(syms[key])
        ends = {}
        for num, pname, ptype, px, py, ang in pins:
            dx, dy = xform(px, py, rot, mir)
            ox, oy = xform(math.cos(math.radians(ang + 180)), math.sin(math.radians(ang + 180)), rot, mir)
            ends[num] = (round(gx + dx / U, 3), round(gy + dy / U, 3), round(ox), round(oy))
            pin_at[(ref, num)] = ends[num][:2]
        pinnums = [p[0] for p in pins]
        for num in nets:
            if num not in pinnums:
                raise SystemExit(f"{ref}: no pin {num} in {key} (has {pinnums})")
        for num in pinnums:
            if num not in nets and not ref.startswith("H"):
                raise SystemExit(f"{ref}: pin {num} not assigned")
        placed.append((ref, key, value, fp, lcsc, nets, gx, gy, rot, mir, pins, ends))

    segs = [(a, b) for w in WIRES for a, b in zip(w, w[1:])]

    def on_seg(p, a, b, interior=False):
        (x, y), (x1, y1), (x2, y2) = p, a, b
        if not (min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2)):
            return False
        if (x2 - x1) * (y - y1) != (y2 - y1) * (x - x1):
            return False
        return not interior or (p != a and p != b)

    def on_wire(p):
        return any(on_seg(p, a, b) for a, b in segs)

    items, extra_wires, pwr = [], [], []
    pwr_n = [0]

    def power_symbol(net, x, y, flip=False):
        pwr_n[0] += 1
        ref = f"#PWR{pwr_n[0]:02d}"
        key = symbol_text("power", POWER[net])
        is_gnd = net == "GND"
        rot = 180 if flip else 0
        vy = (y + 2.5 if is_gnd else y - 2.5) if not flip else (y - 2.5 if is_gnd else y + 2.5)
        pwr.append((ref, key, net, x, y, rot, vy))

    def label(net, x, y, ang):
        just = "left" if ang in (0, 90) else "right"
        items.append(f'(label "{net}" (at {fmt(x * U)} {fmt(y * U)} {ang}) (fields_autoplaced yes)'
                     f' (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid "{uid()}"))')

    for net, (x, y), ang in TAGS:
        if not on_wire((x, y)):
            raise SystemExit(f"tag {net} at {(x, y)} is not on a wire")
        if net in POWER:
            power_symbol(net, x, y)
        else:
            label(net, x, y, ang)

    # Pins not on a wire: power symbol (with a short stub where needed), label, or no-connect
    ncs = []
    for ref, key, value, fp, lcsc, nets, gx, gy, rot, mir, pins, ends in placed:
        for num, net in nets.items():
            x, y, ox, oy = ends[num]
            if on_wire((x, y)):
                continue
            if net is None:
                ncs.append(f'(no_connect (at {fmt(x * U)} {fmt(y * U)}) (uuid "{uid()}"))')
            elif net in POWER:
                want = (0, 1) if net == "GND" else (0, -1)              # GND hangs down, supplies point up
                if (ox, oy) == want:
                    power_symbol(net, x, y)
                elif oy == 0:                                         # sideways pin: stub out, then the symbol
                    sx = x + 2 * ox
                    extra_wires.append([(x, y), (sx, y)])
                    power_symbol(net, sx, y)
                else:                                                 # pin points the wrong way: turn the symbol
                    power_symbol(net, x, y, flip=True)
            else:
                ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(ox, oy)]
                label(net, x, y, ang)

    allw = WIRES + extra_wires
    segs = [(a, b) for w in allw for a, b in zip(w, w[1:])]

    # Junctions: three or more wire ends / pins at a point, or a wire end / pin on the middle of a wire
    pts = {}
    for w in allw:
        for p in (w[0], w[-1]):
            pts[p] = pts.get(p, 0) + 1
    for (ref, num), p in pin_at.items():
        if on_wire(p):
            pts[p] = pts.get(p, 0) + 1
    for _, _, _, x, y, _, _ in pwr:
        pts[(x, y)] = pts.get((x, y), 0) + 1
    junctions = sorted(p for p, n in pts.items()
                       if n >= 3 or (n >= 1 and any(on_seg(p, a, b, interior=True) for a, b in segs)))

    out = [f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0")',
           f'(uuid "{SCH_UUID}") (paper "A2")',
           '(title_block (title "NeoPuck Pro - integrated, 19 pixels")'
           ' (date "2026-12-23") (rev "0.1") (company "JEP Productions")'
           ' (comment 1 "RP2040 + DL-RFM69HC module + TPS61023 boost + 19 x WS2812B, no breakouts") (comment 2 "Generated by hardware/puck-integrated-19/gen_schematic.py: edit there"))',
           '(lib_symbols']
    out += list(syms.values())
    out.append(')')

    for w in allw:
        for a, b in zip(w, w[1:]):
            out.append(f'(wire (pts (xy {fmt(a[0] * U)} {fmt(a[1] * U)}) (xy {fmt(b[0] * U)} {fmt(b[1] * U)}))'
                       f' (stroke (width 0) (type default)) (uuid "{uid()}"))')
    for x, y in junctions:
        out.append(f'(junction (at {fmt(x * U)} {fmt(y * U)}) (diameter 0) (color 0 0 0 0) (uuid "{uid()}"))')

    def prop(name, text, x, y, hide=False, just="center", ang=0):
        j = "" if just == "center" else f" (justify {just})"
        eff = f'(effects (font (size 1.27 1.27)){j}{" (hide yes)" if hide else ""})'
        return f'(property "{name}" "{text}" (at {fmt(x * U)} {fmt(y * U)} {ang}) {eff})'

    for ref, key, value, fp, lcsc, nets, gx, gy, rot, mir, pins, ends in placed:
        is_flag = ref.startswith("#")
        rdx, rdy, vdx, vdy, just = text_spot(ref)
        rx, ry = gx + rdx, gy + rdy
        vx, vy = (gx + vdx, gy + vdy) if vdx is not None else (gx, gy)
        hide_val = vdx is None
        if is_flag:
            props = [prop("Reference", ref, gx, gy, hide=True), prop("Value", value, gx, gy - 3, hide=True)]
        else:
            fa = (360 - rot) % 360 if rot in (90, 270) else 0
            props = [prop("Reference", ref, rx, ry, just=just, ang=fa),
                     prop("Value", value, vx, vy, hide=hide_val, just=just, ang=fa)]
        props += [prop("Footprint", fp, gx, gy, hide=True), prop("Datasheet", "", gx, gy, hide=True)]
        if lcsc:
            props.append(prop("LCSC", lcsc, gx, gy, hide=True))
        in_bom = bool(lcsc) and not is_flag                 # JLC BOM = parts with an LCSC number
        mirror = f" (mirror {mir})" if mir else ""
        pinlines = " ".join(f'(pin "{p[0]}" (uuid "{uid()}"))' for p in pins)
        out.append(f'(symbol (lib_id "{key}") (at {fmt(gx * U)} {fmt(gy * U)} {rot}){mirror} (unit 1) (exclude_from_sim no)'
                   f' (in_bom {"yes" if in_bom else "no"}) (on_board {"no" if is_flag else "yes"}) (dnp no)'
                   f' (uuid "{sym_uuid(ref)}")\n' + "\n".join(props) + "\n" + pinlines + "\n"
                   f'(instances (project "{PROJECT}" (path "/{SCH_UUID}" (reference "{ref}") (unit 1)))))')

    for ref, key, net, x, y, rot, vy in pwr:
        pin = pins_of(syms[key])[0][0]
        out.append(f'(symbol (lib_id "{key}") (at {fmt(x * U)} {fmt(y * U)} {rot}) (unit 1) (exclude_from_sim no)'
                   f' (in_bom no) (on_board no) (dnp no) (uuid "{uid()}")\n'
                   + prop("Reference", ref, x, y, hide=True) + "\n" + prop("Value", net, x, vy) + "\n"
                   + prop("Footprint", "", x, y, hide=True) + "\n" + prop("Datasheet", "", x, y, hide=True) + "\n"
                   f'(pin "{pin}" (uuid "{uid()}"))\n'
                   f'(instances (project "{PROJECT}" (path "/{SCH_UUID}" (reference "{ref}") (unit 1)))))')

    out += items + ncs
    import textwrap
    for (x, y), text in TITLES:
        out.append(f'(text "{text}" (exclude_from_sim no) (at {fmt(x * U)} {fmt(y * U)} 0)'
                   f' (effects (font (size 2.2 2.2) (thickness 0.44) bold) (justify left bottom)) (uuid "{uid()}"))')
    for (x, y), text in NOTES:
        body = "\\n".join(textwrap.wrap(text, 46))
        out.append(f'(text "{body}" (exclude_from_sim no) (at {fmt(x * U)} {fmt(y * U)} 0)'
                   f' (effects (font (size 1.27 1.27)) (justify left top)) (uuid "{uid()}"))')
    out.append('(sheet_instances (path "/" (page "1")))')
    out.append('(embedded_fonts no))')

    open(os.path.join(HERE, PROJECT + ".kicad_sch"), "w").write("\n".join(out) + "\n")
    open(os.path.join(HERE, PROJECT + ".kicad_sym"), "w").write(custom_lib_text())
    nets = sorted({n for p in PARTS for n in p[5].values() if n})
    print(f"{len(PARTS)} symbols, {len(pwr)} power symbols, {len(allw)} wires, {len(junctions)} junctions, "
          f"{len(items)} labels, {len(ncs)} no-connects, {len(nets)} nets")

if __name__ == "__main__":
    main()
