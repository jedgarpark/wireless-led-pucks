#!/usr/bin/env python3
"""Generate the carrier PCB schematic (KiCad 10) from the netlist below.

Spec: docs/hardware.md, "Carrier PCB: Xiao RP2040 + breakouts". Every part is placed on its own
and wired with net labels at its pin ends, so the netlist here is the single source of truth:
edit PARTS, rerun, then ERC:

  python3 hardware/carrier/gen_schematic.py
  "$KICAD_CLI" sch erc hardware/carrier/puck-carrier.kicad_sch

Standard symbols are copied from the KiCad install; the custom ones (Xiao, RFM69 breakout,
MiniBoost, hex rotary switch) are defined here and also written to puck-carrier.kicad_sym.
"""
import math, os, re, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
from kicad_env import KICAD_SYM
PROJECT = "puck-carrier"
SCH_UUID = "6f1c2c1e-3a0b-4f5e-9d61-0c8a4d2b7a01"     # fixed, so instance paths stay stable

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
    """Box w x h grid units, centred on the origin. pins: (num, name, type, side L/R/T/B, offset in grid units:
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
    # Pins grouped by job, not by board position: zone + battery sense on the left, radio SPI + LED on the right in
    # the radio's order (so those wires run straight across), supplies on top, ground at the bottom.
    "XIAO_RP2040": box_symbol(
        "XIAO_RP2040", "M", "XIAO RP2040", "puck-carrier:XIAO-RP2040-SMD", 20, 16, [
            ("1", "D0/A0", "bidirectional", "L", 7), ("2", "D1/A1", "bidirectional", "L", 4),
            ("8", "D7/RX", "bidirectional", "L", 2), ("5", "D4/SDA", "bidirectional", "L", -2),
            ("6", "D5/SCL", "bidirectional", "L", -6),
            ("3", "D2/A2", "bidirectional", "R", 6), ("9", "D8/SCK", "bidirectional", "R", 4),
            ("10", "D9/MISO", "bidirectional", "R", 2), ("11", "D10/MOSI", "bidirectional", "R", 0),
            ("4", "D3/A3", "bidirectional", "R", -2), ("7", "D6/TX", "bidirectional", "R", -6),
            ("14", "5V", "power_in", "T", -4), ("12", "3V3", "power_out", "T", 4), ("13", "GND", "power_in", "B", 0)],
        desc="Seeed Studio XIAO RP2040, castellated pads soldered flat (bottom pads unused)"),
    "RFM69HCW_Breakout": box_symbol(
        "RFM69HCW_Breakout", "M", "RFM69HCW breakout #3070", "puck-carrier:Adafruit_RFM69HCW_Breakout", 20, 18, [
            ("4", "G0", "output", "L", 6), ("5", "SCK", "input", "L", 4), ("6", "MISO", "output", "L", 2),
            ("7", "MOSI", "input", "L", 0), ("8", "CS", "input", "L", -2),
            ("3", "EN", "input", "R", 7), ("9", "RST", "input", "R", 5),
            ("10", "G1", "bidirectional", "R", 1), ("11", "G2", "bidirectional", "R", -1),
            ("12", "G3", "bidirectional", "R", -3), ("13", "G4", "bidirectional", "R", -5),
            ("14", "G5", "bidirectional", "R", -7),
            ("1", "VIN", "power_in", "T", 0), ("2", "GND", "power_in", "B", 0)],
        desc="Adafruit RFM69HCW 915 MHz breakout; pins 1-9 bottom header, 10-14 top header (G1-G5)"),
    "MiniBoost_5V": box_symbol(
        "MiniBoost_5V", "M", "MiniBoost 5V #4654", "puck-carrier:Adafruit_MiniBoost_4654", 14, 8, [
            ("1", "Vin", "power_in", "L", 1), ("4", "En", "input", "L", -1), ("3", "5V", "power_out", "R", 1),
            ("2", "GND", "power_in", "B", 0)],
        desc="Adafruit MiniBoost 5V @ 1A (TPS61023); header Vin, GND, 5V, En; En pulled up 100k to Vin"),
    "SW_Hex_Rotary": box_symbol(
        "SW_Hex_Rotary", "SW", "SKAR-16S", "puck-carrier:SW_SKAR-16S", 8, 10, [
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
# The netlist is the source of truth (gen_board.py builds the PCB from it). Positions in grid units.

FP_R = "Resistor_SMD:R_0603_1608Metric"
FP_C = "Capacitor_SMD:C_0603_1608Metric"
FP_TP_THT = "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm"
FP_TP_SMD = "TestPoint:TestPoint_Pad_D1.5mm"
FP_WIRE3 = "Connector_Wire:SolderWire-0.5sqmm_1x03_P4.6mm_D0.9mm_OD2.1mm_Relief"
FP_M3 = "MountingHole:MountingHole_3.2mm_M3"

PARTS = [
    # --- battery: three AA in series (bottom side), bench header in parallel
    ("BT1", ("Device", "Battery_Cell"), "AA", "puck-carrier:BH-AA-A5BJ012", "C5290180",
     {"1": "CELL12", "2": "GND"}, (36, 64, 0, None)),
    ("BT2", ("Device", "Battery_Cell"), "AA", "puck-carrier:BH-AA-A5BJ012", "C5290180",
     {"1": "CELL23", "2": "CELL12"}, (36, 56, 0, None)),
    ("BT3", ("Device", "Battery_Cell"), "AA", "puck-carrier:BH-AA-A5BJ012", "C5290180",
     {"1": "PACK+", "2": "CELL23"}, (36, 48, 0, None)),
    # bench power instead of the AA cells (3-5 V, never both at once): into PACK+, so it goes through the power
    # switch and the reverse-polarity FETs like the pack does
    ("J3", ("Connector_Generic", "Conn_01x02"), "BENCH 3-5V", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", "",
     {"1": "PACK+", "2": "GND"}, (24, 48, 0, None)),
    # --- power switch: back-to-back P-FETs (switch + reverse-pack protection)
    ("Q1", ("Transistor_FET", "AO3401A"), "AO3415A", "Package_TO_SOT_SMD:SOT-23", "C133233",
     {"1": "SW_G", "2": "SW_S", "3": "PACK+"}, (52, 42, 90, None)),
    ("Q2", ("Transistor_FET", "AO3401A"), "AO3415A", "Package_TO_SOT_SMD:SOT-23", "C133233",
     {"1": "SW_G", "2": "SW_S", "3": "VBAT_SW"}, (68, 42, 90, "y")),
    ("R4", ("Device", "R"), "1M", FP_R, "C22935", {"1": "SW_S", "2": "SW_G"}, (60, 43, 0, None)),
    ("SW1", ("Switch", "SW_SPDT"), "MSK12C02", "puck-carrier:SW_MSK12C02", "C431540",
     {"2": "SW_G", "1": "GND", "3": None}, (60, 56, 270, None)),
    # --- battery sense
    ("R1", ("Device", "R"), "1M", FP_R, "C22935", {"1": "VBAT_SW", "2": "VBAT_SENSE"}, (78, 43, 0, None)),
    ("R2", ("Device", "R"), "1M", FP_R, "C22935", {"1": "VBAT_SENSE", "2": "GND"}, (78, 49, 0, None)),
    ("C3", ("Device", "C"), "100n", FP_C, "C14663", {"1": "VBAT_SENSE", "2": "GND"}, (84, 49, 0, None)),
    # --- INA260 insertion point
    ("TP1", ("Connector", "TestPoint"), "VIN+", FP_TP_THT, "", {"1": "VBAT_SW"}, (75, 40, 0, None)),
    ("JP1", ("Jumper", "SolderJumper_2_Bridged"), "INA cut", "puck-carrier:SolderJumper-2_Bridged_Wide", "",
     {"1": "VBAT_SW", "2": "VBOOST_IN"}, (90, 40, 0, None)),
    ("TP2", ("Connector", "TestPoint"), "VIN-", FP_TP_THT, "", {"1": "VBOOST_IN"}, (95, 40, 0, None)),
    # --- boost
    ("M3", ("puck-carrier", "MiniBoost_5V"), "MiniBoost 5V #4654", "puck-carrier:Adafruit_MiniBoost_4654", "",
     {"1": "VBOOST_IN", "4": "VBOOST_IN", "3": "5V_LED", "2": "GND"}, (119, 41, 0, None)),
    ("C1", ("Device", "C_Polarized"), "1000u 10V", "Capacitor_SMD:CP_Elec_8x10.5", "C2904875",
     {"1": "5V_LED", "2": "GND"}, (136, 43, 0, None)),
    ("D1", ("Device", "D_Schottky"), "SS14", "Diode_SMD:D_SMA", "C2480",
     {"2": "5V_LED", "1": "VSYS"}, (147, 40, 180, None)),
    ("C4", ("Device", "C"), "10u", FP_C, "C19702", {"1": "VSYS", "2": "GND"}, (154, 43, 0, None)),
    # --- zone switch + cut jumpers (free SDA/SCL for an INA260 on test boards)
    ("SW2", ("puck-carrier", "SW_Hex_Rotary"), "SKAR-16S", "puck-carrier:SW_SKAR-16S", "C2841467",
     {"C1": "GND", "C2": "GND", "1": "ZONE_1", "2": "ZONE_2", "4": "ZONE_4", "8": "ZONE_8"}, (88, 111, 0, None)),
    ("JP2", ("Jumper", "SolderJumper_2_Bridged"), "zone/SDA", "Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm", "",
     {"1": "ZONE_4", "2": "SDA"}, (110, 114, 0, None)),
    ("JP3", ("Jumper", "SolderJumper_2_Bridged"), "zone/SCL", "Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm", "",
     {"1": "ZONE_8", "2": "SCL"}, (110, 118, 0, None)),
    # --- controller
    ("M1", ("puck-carrier", "XIAO_RP2040"), "XIAO RP2040", "puck-carrier:XIAO-RP2040-SMD", "",
     {"1": "VBAT_SENSE", "2": "ZONE_1", "3": "RF_IRQ", "4": "RF_CS", "5": "SDA", "6": "SCL",
      "7": "LED_DATA_3V", "8": "ZONE_2", "9": "RF_SCK", "10": "RF_MISO", "11": "RF_MOSI",
      "12": "3V3", "13": "GND", "14": "VSYS"}, (140, 112, 0, None)),
    # --- radio
    ("M2", ("puck-carrier", "RFM69HCW_Breakout"), "RFM69HCW breakout #3070", "puck-carrier:Adafruit_RFM69HCW_Breakout", "",
     {"1": "VSYS", "2": "GND", "3": None, "9": "GND", "10": None, "11": None,
      "4": "RF_IRQ", "5": "RF_SCK", "6": "RF_MISO", "7": "RF_MOSI", "8": "RF_CS",
      "12": None, "13": None, "14": None}, (180, 112, 0, None)),
    # --- LED data: 3.3 V -> 5 V
    ("U1", ("74xGxx", "74AHCT1G125"), "SN74AHCT1G125DBVR", "Package_TO_SOT_SMD:SOT-23-5", "C7484",
     {"1": "GND", "2": "LED_DATA_3V", "3": "GND", "4": "LED_DI_RAW", "5": "5V_LED"}, (185, 150, 0, None)),
    ("C2", ("Device", "C"), "100n", FP_C, "C14663", {"1": "5V_LED", "2": "GND"}, (175, 143, 0, None)),
    ("R3", ("Device", "R"), "330", FP_R, "C23138", {"1": "LED_DI_RAW", "2": "LED_DI"}, (210, 150, 90, None)),
    # --- 3W LED wire pads
    ("J2", ("Connector_Generic", "Conn_01x03"), "3W LED in", FP_WIRE3, "",
     {"1": "5V_LED", "2": "LED_DI", "3": "GND"}, (228, 150, 0, None)),
    # --- test points (no PACK test point: J3 pin 1 is PACK+)
    ("TP4", ("Connector", "TestPoint"), "5V", FP_TP_SMD, "", {"1": "5V_LED"}, (252, 36, 90, None)),
    ("TP5", ("Connector", "TestPoint"), "VSYS", FP_TP_SMD, "", {"1": "VSYS"}, (252, 41, 90, None)),
    ("TP9", ("Connector", "TestPoint"), "3V3", FP_TP_THT, "", {"1": "3V3"}, (252, 46, 90, None)),
    ("TP10", ("Connector", "TestPoint"), "GND", FP_TP_THT, "", {"1": "GND"}, (252, 63, 90, None)),
    ("TP6", ("Connector", "TestPoint"), "DATA", FP_TP_SMD, "", {"1": "LED_DI"}, (252, 51, 90, None)),
    ("TP7", ("Connector", "TestPoint"), "SDA", FP_TP_THT, "", {"1": "SDA"}, (252, 55, 90, None)),
    ("TP8", ("Connector", "TestPoint"), "SCL", FP_TP_THT, "", {"1": "SCL"}, (252, 59, 90, None)),
    # --- mounting: enclosure (H1-H3, plain M3 holes) and 3W LED board (H4-H7, 28.0 x 21.4 mm): SMT M3 standoffs on
    # top, so the LED screws in from the top with nothing on the bottom (battery holders cover that side). M3x4 screws.
    ("H1", ("Mechanical", "MountingHole"), "M3 enclosure", FP_M3, "", {}, (250, 80, 0, None)),
    ("H2", ("Mechanical", "MountingHole"), "M3 enclosure", FP_M3, "", {}, (262, 80, 0, None)),
    ("H3", ("Mechanical", "MountingHole"), "M3 enclosure", FP_M3, "", {}, (274, 80, 0, None)),
    ("H4", ("Mechanical", "MountingHole"), "SMTSO", "puck-carrier:SMTSO_M3_H1.5mm", "C2915632", {}, (250, 90, 0, None)),
    ("H5", ("Mechanical", "MountingHole"), "SMTSO", "puck-carrier:SMTSO_M3_H1.5mm", "C2915632", {}, (260, 90, 0, None)),
    ("H6", ("Mechanical", "MountingHole"), "SMTSO", "puck-carrier:SMTSO_M3_H1.5mm", "C2915632", {}, (270, 90, 0, None)),
    ("H7", ("Mechanical", "MountingHole"), "SMTSO", "puck-carrier:SMTSO_M3_H1.5mm", "C2915632", {}, (280, 90, 0, None)),
    # --- power flags (ERC: nets fed only through passives); drawn on their wires
    ("#FLG01", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "GND"}, (254, 63, 0, None)),
    ("#FLG02", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "PACK+"}, (46, 40, 0, None)),
    ("#FLG03", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "VBOOST_IN"}, (107, 40, 0, None)),
    ("#FLG04", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "VSYS"}, (158, 40, 0, None)),
]

# Power nets drawn with power symbols (net name = symbol value), every other net with wires and labels.
POWER = {"GND": "GND", "5V_LED": "+5V", "VSYS": "VCC", "3V3": "+3V3"}

# Wires, in grid units: each a polyline. Pins not on a wire get a label, a power symbol or a no-connect.
WIRES = [
    # battery stack -> PACK+ rail -> Q1
    [(36, 50), (36, 52)], [(36, 58), (36, 60)],
    [(36, 44), (36, 40), (48, 40)],
    # back-to-back FETs, gate pull-up, switch to GND
    [(56, 40), (64, 40)], [(52, 46), (52, 50), (68, 50), (68, 46)],
    [(60, 46), (60, 50)], [(60, 52), (60, 50)],
    # VBAT_SW -> TP1, battery divider, JP1
    [(72, 40), (86, 40)], [(78, 46), (84, 46), (90, 46)],
    # VBOOST_IN -> TP2 -> MiniBoost Vin + En
    [(94, 40), (110, 40)], [(110, 40), (110, 42)],
    # 5V_LED -> C1 -> D1 -> VSYS -> C4
    [(128, 40), (144, 40)], [(150, 40), (162, 40)],
    # zone switch -> jumpers -> controller
    [(82, 108), (80, 108), (80, 112)], [(82, 110), (80, 110)],
    [(94, 108), (128, 108)], [(94, 110), (128, 110)],
    [(94, 112), (98, 112), (98, 114), (106, 114)], [(114, 114), (128, 114)],
    [(94, 114), (96, 114), (96, 118), (106, 118)], [(114, 118), (128, 118)],
    # controller -> radio SPI + IRQ
    [(152, 106), (168, 106)], [(152, 108), (168, 108)], [(152, 110), (168, 110)],
    [(152, 112), (168, 112)], [(152, 114), (168, 114)],
    # LED data: TX -> buffer -> 330R -> LED pads; buffer supply, decoupling, OE to GND
    [(152, 118), (158, 118), (158, 150), (173, 150)],
    [(181, 142), (181, 140), (175, 140)], [(185, 142), (185, 139), (191, 139), (191, 141)],
    [(195, 150), (207, 150)], [(213, 150), (224, 150)],
    # test points
    [(252, 36), (256, 36)], [(252, 41), (256, 41)], [(252, 46), (256, 46)], [(252, 51), (256, 51)], [(252, 55), (256, 55)], [(252, 59), (256, 59)], [(252, 63), (256, 63)],
]

# Net names on wires: (net, (x, y), label angle). Power nets get a symbol at the point instead of a label.
TAGS = [
    ("CELL23", (36, 51), 180), ("CELL12", (36, 59), 180), ("PACK+", (39, 40), 0),
    ("SW_S", (61, 40), 0), ("SW_G", (63, 50), 0),
    ("VBAT_SW", (79, 40), 0), ("VBAT_SENSE", (90, 46), 0), ("VBOOST_IN", (97, 40), 0),
    ("5V_LED", (140, 40), 0), ("VSYS", (162, 40), 0),
    ("GND", (80, 112), 0),
    ("ZONE_1", (100, 108), 0), ("ZONE_2", (100, 110), 0), ("ZONE_4", (99, 114), 0), ("SDA", (118, 114), 0),
    ("ZONE_8", (98, 118), 0), ("SCL", (118, 118), 0),
    ("RF_IRQ", (154, 106), 0), ("RF_SCK", (154, 108), 0), ("RF_MISO", (154, 110), 0),
    ("RF_MOSI", (154, 112), 0), ("RF_CS", (154, 114), 0),
    ("LED_DATA_3V", (160, 150), 0), ("5V_LED", (181, 140), 0), ("GND", (191, 141), 0),
    ("LED_DI_RAW", (196, 150), 0), ("LED_DI", (214, 150), 0),
    ("5V_LED", (256, 36), 0), ("VSYS", (256, 41), 0), ("3V3", (256, 46), 0), ("LED_DI", (256, 51), 0), ("SDA", (256, 55), 0), ("SCL", (256, 59), 0), ("GND", (256, 63), 0),
]

# Text placement per part: (ref dx, dy, value dx, dy, justify) in grid units from the symbol origin; "" hides it.
TEXT = {
    "BT": (2, -1, 2, 1, "left"), "R": (2, -0.5, 2, 1, "left"), "C": (2, -0.5, 2, 1, "left"), "C2": (-2, -0.5, -2, 1, "right"),
    "Q1": (0, -6, 0, -4.5, "center"), "Q2": (0, -6, 0, -4.5, "center"),
    "SW1": (3, -1, 3, 0.5, "left"), "JP1": (0, -2.5, 0, 2.5, "center"),
    "JP2": (0, 1.5, None, None, "center"), "JP3": (0, 1.5, None, None, "center"),
    "D1": (0, -2.5, 0, 2.5, "center"), "R3": (0, -2.5, 0, 2.5, "center"),
    "U1": (5, 4, 5, 5.5, "left"), "J2": (0, -4, 0, 4, "center"), "J3": (0, -4.5, 0, -3, "center"),
    "TP1": (1.5, -4.5, 1.5, -3, "left"), "TP2": (1.5, -4.5, 1.5, -3, "left"),
    "TP": (-3, 0.5, None, None, "right"), "H": (0, -3, 0, 3, "center"),
}

TEXT.update({
    "M1": (-10, -8.7, 1.5, 9.7, "left"), "M2": (-10, -9.7, 1.5, 10.7, "left"),
    "M3": (-7, -4.7, 1, -4.7, "left"), "SW2": (-4, -5.7, -4, 6.7, "left"),
})

def text_spot(ref):
    """TEXT entry for a reference: exact, then its letter prefix (TP4 -> TP), then the first letter."""
    for k in (ref, ref.rstrip("0123456789"), ref[:1]):
        if k in TEXT:
            return TEXT[k]
    return (2, -1, 2, 1, "left")

TITLES = [  # block titles (bold, 2.5 mm)
    ((14, 26), "POWER: 3x AA -> switch -> 5.2 V boost"), ((74, 94), "ZONE SWITCH"), ((128, 94), "CONTROLLER"),
    ((166, 94), "RADIO"), ((166, 134), "LED DATA (3.3 V -> 5 V)"), ((246, 30), "TEST POINTS"),
    ((246, 74), "MOUNTING"),
]

NOTES = [  # (x, y) top-left in grid units, text (wrapped)
    ((14, 72), "Battery: 3x AA (MYOUNG BH-AA-A5BJ012) on the bottom, in series. J3: bench supply 3-5 V instead of the cells, never both."),
    ((48, 64), "Power switch: back-to-back P-FETs (AO3415A). SW1 on = gates to GND. Off = no drain; a reversed pack keeps both off."),
    ((74, 56), "Battery sense on A0, after the switch (no drain when off)."),
    ((84, 27), "INA260 point: cut JP1, wire INA260 Vin+ to TP1 and Vin- to TP2. Re-bridge JP1 to undo."),
    ((112, 52), "MiniBoost En tied to Vin (always on; the FETs switch the pack). D1: USB on the XIAO can't back-feed 5V_LED."),
    ((74, 124), "Zone 1-16 = code 0-F + 1. Common to GND, internal pull-ups. Test boards: cut JP2/JP3 to free SDA/SCL for an INA260."),
    ((128, 128), "XIAO RP2040 or QT Py RP2040 (same pins by position); all 11 edge pads used."),
    ((196, 98), "RST tied to GND (no spare pin). EN and G1-G5 unused; G1-G5 soldered for support only."),
    ((196, 160), "3W NeoPixel #4544: DI-end leads soldered to J2; DO-end leads clipped."),
    ((246, 98), "H1-H3: M3 enclosure holes. H4-H7: SMT M3 standoffs for the 3W LED (M3x4 screws from the top)."),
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
            syms[key] = (CUSTOM[name].replace(f'(symbol "{name}"', f'(symbol "{key}"', 1) if lib == "puck-carrier"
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
            elif ref.startswith("#FLG"):
                raise SystemExit(f"{ref} is not on a wire")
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
           f'(uuid "{SCH_UUID}") (paper "A3")',
           '(title_block (title "NeoPuck carrier PCB")'
           ' (date "2026-12-06") (rev "0.1") (company "JEP Productions")'
           ' (comment 1 "XIAO/QT Py RP2040 + RFM69 + MiniBoost + 3W NeoPixel") (comment 2 "Generated by hardware/carrier/gen_schematic.py: edit there"))',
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
        in_bom = not (is_flag or ref.startswith(("TP", "JP", "J")) or (ref.startswith("H") and not lcsc))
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
