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
import os, re, uuid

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

def custom_symbol(name, ref, value, footprint, left, right, width=15.24, desc=""):
    """Rectangle with pins on the left/right, 2.54 mm apart. left/right: [(num, name, type)]."""
    n = max(len(left), len(right))
    h = (n + 1) * 2.54
    top = h / 2
    top = round(top / 2.54) * 2.54
    lines = [f'(symbol "{name}" (exclude_from_sim no) (in_bom yes) (on_board yes)',
             f'(property "Reference" "{ref}" (at 0 {top + 2.54:.2f} 0) {FONT})',
             f'(property "Value" "{value}" (at 0 {-top - 2.54:.2f} 0) {FONT})',
             f'(property "Footprint" "{footprint}" (at 0 0 0) {HIDE})',
             f'(property "Datasheet" "" (at 0 0 0) {HIDE})',
             f'(property "Description" "{desc}" (at 0 0 0) {HIDE})',
             f'(symbol "{name}_0_1" (rectangle (start {-width/2:.2f} {top:.2f}) (end {width/2:.2f} {-top:.2f})'
             ' (stroke (width 0.254) (type default)) (fill (type background))))',
             f'(symbol "{name}_1_1"']
    for side, pins in (("L", left), ("R", right)):
        for k, (num, pname, ptype) in enumerate(pins):
            if num is None:
                continue
            y = top - 2.54 * (k + 1)
            x = -width / 2 - 2.54 if side == "L" else width / 2 + 2.54
            ang = 0 if side == "L" else 180
            lines.append(f'(pin {ptype} line (at {x:.2f} {y:.2f} {ang}) (length 2.54)'
                         f' (name "{pname}" {FONT}) (number "{num}" {FONT}))')
    lines.append(')')
    lines.append(')')
    return "\n".join(lines)

CUSTOM = {
    "XIAO_RP2040": custom_symbol(
        "XIAO_RP2040", "M", "XIAO RP2040", "puck-carrier:XIAO-RP2040-SMD",
        left=[("1", "D0/A0", "bidirectional"), ("2", "D1/A1", "bidirectional"), ("3", "D2/A2", "bidirectional"),
              ("4", "D3/A3", "bidirectional"), ("5", "D4/SDA", "bidirectional"), ("6", "D5/SCL", "bidirectional"),
              ("7", "D6/TX", "bidirectional")],
        right=[("14", "5V", "power_in"), ("13", "GND", "power_in"), ("12", "3V3", "power_out"),
               ("11", "D10/MOSI", "bidirectional"), ("10", "D9/MISO", "bidirectional"),
               ("9", "D8/SCK", "bidirectional"), ("8", "D7/RX", "bidirectional")],
        width=17.78, desc="Seeed Studio XIAO RP2040, castellated pads soldered flat (bottom pads unused)"),
    "RFM69HCW_Breakout": custom_symbol(
        "RFM69HCW_Breakout", "M", "RFM69HCW breakout #3070", "puck-carrier:Adafruit_RFM69HCW_Breakout",
        left=[("1", "VIN", "power_in"), ("2", "GND", "power_in"), ("3", "EN", "input"), ("9", "RST", "input"),
              (None, "", ""), ("10", "G1", "bidirectional"), ("11", "G2", "bidirectional")],
        right=[("4", "G0", "output"), ("5", "SCK", "input"), ("6", "MISO", "output"), ("7", "MOSI", "input"),
               ("8", "CS", "input"), ("12", "G3", "bidirectional"), ("13", "G4", "bidirectional"),
               ("14", "G5", "bidirectional")],
        width=17.78, desc="Adafruit RFM69HCW 915 MHz breakout; pins 1-9 bottom header, 10-14 top header (G1-G5)"),
    "MiniBoost_5V": custom_symbol(
        "MiniBoost_5V", "M", "MiniBoost 5V #4654", "puck-carrier:Adafruit_MiniBoost_4654",
        left=[("1", "Vin", "power_in"), ("4", "En", "input")],
        right=[("3", "5V", "power_out"), ("2", "GND", "power_in")],
        width=15.24, desc="Adafruit MiniBoost 5V @ 1A (TPS61023); header Vin, GND, 5V, En; En pulled up 100k to Vin"),
    "SW_Hex_Rotary": custom_symbol(
        "SW_Hex_Rotary", "SW", "SKAR-16S", "puck-carrier:SW_SKAR-16S",
        left=[("C1", "C", "passive"), ("C2", "C", "passive")],
        right=[("1", "1", "passive"), ("2", "2", "passive"), ("4", "4", "passive"), ("8", "8", "passive")],
        width=10.16, desc="16-position hex rotary switch, real code; bit closes to C"),
}

def custom_lib_text():
    return ('(kicad_symbol_lib (version 20241209) (generator "gen_schematic.py") (generator_version "9.0")\n'
            + "\n".join(CUSTOM.values()) + "\n)\n")

# ---------------------------------------------------------------------------------------------
# Parts: (ref, (lib, symbol), value, footprint, LCSC, {pin: net or None for no-connect}, (x, y), note)
# Positions in mm on an A3 sheet. Nets are labels.

FP_R = "Resistor_SMD:R_0603_1608Metric"
FP_C = "Capacitor_SMD:C_0603_1608Metric"
FP_TP_THT = "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm"
FP_TP_SMD = "TestPoint:TestPoint_Pad_D1.5mm"
FP_WIRE3 = "Connector_Wire:SolderWire-0.5sqmm_1x03_P4.6mm_D0.9mm_OD2.1mm_Relief"
FP_M3 = "MountingHole:MountingHole_3.2mm_M3"

PARTS = [
    # --- battery: three AA in series, bottom side
    ("BT1", ("Device", "Battery_Cell"), "AA", "puck-carrier:BH-AA-A5BJ012", "C5290180",
     {"1": "CELL12", "2": "GND"}, (30.48, 50.8)),
    ("BT2", ("Device", "Battery_Cell"), "AA", "puck-carrier:BH-AA-A5BJ012", "C5290180",
     {"1": "CELL23", "2": "CELL12"}, (50.8, 50.8)),
    ("BT3", ("Device", "Battery_Cell"), "AA", "puck-carrier:BH-AA-A5BJ012", "C5290180",
     {"1": "PACK+", "2": "CELL23"}, (71.12, 50.8)),
    # --- power switch: back-to-back P-FETs (switch + reverse-pack protection)
    ("Q1", ("Transistor_FET", "AO3401A"), "AO3415A", "Package_TO_SOT_SMD:SOT-23", "C133233",
     {"1": "SW_G", "2": "SW_S", "3": "PACK+"}, (40.64, 88.9)),
    ("Q2", ("Transistor_FET", "AO3401A"), "AO3415A", "Package_TO_SOT_SMD:SOT-23", "C133233",
     {"1": "SW_G", "2": "SW_S", "3": "VBAT_SW"}, (71.12, 88.9)),
    ("R4", ("Device", "R"), "1M", FP_R, "C22935", {"1": "SW_S", "2": "SW_G"}, (55.88, 109.22)),
    ("SW1", ("Switch", "SW_SPDT"), "MSK12C02", "puck-carrier:SW_MSK12C02", "C431540",
     {"2": "SW_G", "1": "GND", "3": None}, (55.88, 129.54)),
    # --- battery sense
    ("R1", ("Device", "R"), "1M", FP_R, "C22935", {"1": "VBAT_SW", "2": "VBAT_SENSE"}, (30.48, 160.02)),
    ("R2", ("Device", "R"), "1M", FP_R, "C22935", {"1": "VBAT_SENSE", "2": "GND"}, (50.8, 160.02)),
    ("C3", ("Device", "C"), "100n", FP_C, "C14663", {"1": "VBAT_SENSE", "2": "GND"}, (71.12, 160.02)),
    # --- INA260 insertion point
    ("JP1", ("Jumper", "SolderJumper_2_Bridged"), "INA cut", "puck-carrier:SolderJumper-2_Bridged_Wide", "",
     {"1": "VBAT_SW", "2": "VBOOST_IN"}, (30.48, 193.04)),
    ("TP1", ("Connector", "TestPoint"), "VIN+", FP_TP_THT, "", {"1": "VBAT_SW"}, (50.8, 193.04)),
    ("TP2", ("Connector", "TestPoint"), "VIN-", FP_TP_THT, "", {"1": "VBOOST_IN"}, (71.12, 193.04)),
    # --- boost
    ("M3", ("puck-carrier", "MiniBoost_5V"), "MiniBoost 5V #4654", "puck-carrier:Adafruit_MiniBoost_4654", "",
     {"1": "VBOOST_IN", "4": "VBOOST_IN", "3": "5V_LED", "2": "GND"}, (124.46, 55.88)),
    ("C1", ("Device", "C_Polarized"), "1000u 10V", "Capacitor_SMD:CP_Elec_8x10.5", "C2904875",
     {"1": "5V_LED", "2": "GND"}, (114.3, 91.44)),
    ("D1", ("Device", "D_Schottky"), "SS14", "Diode_SMD:D_SMA", "C2480",
     {"2": "5V_LED", "1": "VSYS"}, (139.7, 91.44)),
    ("C4", ("Device", "C"), "10u", FP_C, "C19702", {"1": "VSYS", "2": "GND"}, (160.02, 91.44)),
    # --- LED data: 3.3 V -> 5 V
    ("U1", ("74xGxx", "74AHCT1G125"), "SN74AHCT1G125DBVR", "Package_TO_SOT_SMD:SOT-23-5", "C7484",
     {"1": "GND", "2": "LED_DATA_3V", "3": "GND", "4": "LED_DI_RAW", "5": "5V_LED"}, (124.46, 134.62)),
    ("C2", ("Device", "C"), "100n", FP_C, "C14663", {"1": "5V_LED", "2": "GND"}, (154.94, 129.54)),
    ("R3", ("Device", "R"), "330", FP_R, "C23138", {"1": "LED_DI_RAW", "2": "LED_DI"}, (154.94, 160.02)),
    # --- 3W LED wire pads
    ("J2", ("Connector_Generic", "Conn_01x03"), "3W LED in", FP_WIRE3, "",
     {"1": "5V_LED", "2": "LED_DI", "3": "GND"}, (124.46, 185.42)),
    # bench power instead of the AA cells (3-5 V, never both at once): into PACK+, so it goes through the power
    # switch and the reverse-polarity FETs like the pack does
    ("J3", ("Connector_Generic", "Conn_01x02"), "BENCH 3-5V", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", "",
     {"1": "PACK+", "2": "GND"}, (167.64, 185.42)),
    # --- Xiao
    ("M1", ("puck-carrier", "XIAO_RP2040"), "XIAO RP2040", "puck-carrier:XIAO-RP2040-SMD", "",
     {"1": "VBAT_SENSE", "2": "ZONE_1", "3": "RF_IRQ", "4": "RF_CS", "5": "SDA", "6": "SCL",
      "7": "LED_DATA_3V", "8": "ZONE_2", "9": "RF_SCK", "10": "RF_MISO", "11": "RF_MOSI",
      "12": "3V3", "13": "GND", "14": "VSYS"}, (213.36, 60.96)),
    # --- zone switch + cut jumpers (free SDA/SCL for an INA260 on test boards)
    ("SW2", ("puck-carrier", "SW_Hex_Rotary"), "SKAR-16S", "puck-carrier:SW_SKAR-16S", "C2841467",
     {"C1": "GND", "C2": "GND", "1": "ZONE_1", "2": "ZONE_2", "4": "ZONE_4", "8": "ZONE_8"}, (213.36, 121.92)),
    ("JP2", ("Jumper", "SolderJumper_2_Bridged"), "zone/SDA", "Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm", "",
     {"1": "ZONE_4", "2": "SDA"}, (198.12, 152.4)),
    ("JP3", ("Jumper", "SolderJumper_2_Bridged"), "zone/SCL", "Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm", "",
     {"1": "ZONE_8", "2": "SCL"}, (228.6, 152.4)),
    # --- radio
    ("M2", ("puck-carrier", "RFM69HCW_Breakout"), "RFM69HCW breakout #3070", "puck-carrier:Adafruit_RFM69HCW_Breakout", "",
     {"1": "VSYS", "2": "GND", "3": None, "9": "GND", "10": None, "11": None,
      "4": "RF_IRQ", "5": "RF_SCK", "6": "RF_MISO", "7": "RF_MOSI", "8": "RF_CS",
      "12": None, "13": None, "14": None}, (292.1, 60.96)),
    # --- test points
    # (no PACK test point: J3 pin 1 is PACK+)
    ("TP4", ("Connector", "TestPoint"), "5V", FP_TP_SMD, "", {"1": "5V_LED"}, (284.48, 121.92)),
    ("TP5", ("Connector", "TestPoint"), "VSYS", FP_TP_SMD, "", {"1": "VSYS"}, (299.72, 121.92)),
    ("TP6", ("Connector", "TestPoint"), "DATA", FP_TP_SMD, "", {"1": "LED_DI"}, (314.96, 121.92)),
    ("TP7", ("Connector", "TestPoint"), "SDA", FP_TP_THT, "", {"1": "SDA"}, (269.24, 147.32)),
    ("TP8", ("Connector", "TestPoint"), "SCL", FP_TP_THT, "", {"1": "SCL"}, (284.48, 147.32)),
    ("TP9", ("Connector", "TestPoint"), "3V3", FP_TP_THT, "", {"1": "3V3"}, (299.72, 147.32)),
    ("TP10", ("Connector", "TestPoint"), "GND", FP_TP_THT, "", {"1": "GND"}, (314.96, 147.32)),
    # --- mounting: enclosure (H1-H3, plain M3 holes) and 3W LED board (H4-H7, 28.0 x 21.4 mm): SMT M3 standoffs on
    # top, so the LED screws in from the top with nothing on the bottom (battery holders cover that side). M3x4 screws.
    ("H1", ("Mechanical", "MountingHole"), "M3 enclosure", FP_M3, "", {}, (269.24, 187.96)),
    ("H2", ("Mechanical", "MountingHole"), "M3 enclosure", FP_M3, "", {}, (284.48, 187.96)),
    ("H3", ("Mechanical", "MountingHole"), "M3 enclosure", FP_M3, "", {}, (299.72, 187.96)),
    ("H4", ("Mechanical", "MountingHole"), "SMTSO", "puck-carrier:SMTSO_M3_H1.5mm", "C2915632", {}, (269.24, 205.74)),
    ("H5", ("Mechanical", "MountingHole"), "SMTSO", "puck-carrier:SMTSO_M3_H1.5mm", "C2915632", {}, (284.48, 205.74)),
    ("H6", ("Mechanical", "MountingHole"), "SMTSO", "puck-carrier:SMTSO_M3_H1.5mm", "C2915632", {}, (299.72, 205.74)),
    ("H7", ("Mechanical", "MountingHole"), "SMTSO", "puck-carrier:SMTSO_M3_H1.5mm", "C2915632", {}, (314.96, 205.74)),
    # --- power flags (ERC: nets fed only through passives)
    ("#FLG01", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "GND"}, (342.9, 50.8)),
    ("#FLG02", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "PACK+"}, (358.14, 50.8)),
    ("#FLG03", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "VBOOST_IN"}, (373.38, 50.8)),
    ("#FLG04", ("power", "PWR_FLAG"), "PWR_FLAG", "", "", {"1": "VSYS"}, (388.62, 50.8)),
]

NOTES = [
    ((25.4, 30.48), "Battery: 3x AA (MYOUNG BH-AA-A5BJ012) on the bottom, in series through copper pours"),
    ((25.4, 76.2), "Power switch: back-to-back P-FETs (AO3415A, 53 mOhm max at -2.5 V). SW1 on = gate to GND. Off = no drain; reversed pack = both off"),
    ((25.4, 147.32), "Battery sense on A0, after the switch (no drain when off): 1M/1M, 100 nF"),
    ((25.4, 180.34), "INA260 point: cut JP1, wire INA260 Vin+ to TP1 and Vin- to TP2. Re-bridge JP1 to undo"),
    ((106.68, 30.48), "MiniBoost: En tied to Vin (always on; the P-FETs switch the pack). 5.2 V out = 5V_LED"),
    ((106.68, 76.2), "D1: 5V_LED -> VSYS (Xiao 5V pad + radio). USB on the Xiao can't back-feed 5V_LED"),
    ((106.68, 116.84), "LED data: Xiao D6 (3.3 V) -> 74AHCT1G125 (5 V) -> 330R -> 3W LED DI"),
    ((106.68, 172.72), "3W LED (#4544): its DI-end leads soldered to J2 (strain relief); DO-end leads clipped off"),
    ((193.04, 30.48), "XIAO RP2040: all 11 edge pads used. Bottom pads not used (removed from footprint)"),
    ((193.04, 104.14), "Zone: SW2 hex rotary, common to GND, internal pull-ups, code read inverted"),
    ((193.04, 175.26), "Test boards: cut JP2/JP3 to free SDA/SCL for an INA260 (zone then set in firmware)"),
    ((269.24, 30.48), "RFM69 breakout: RST tied to GND (no spare pin); EN and G1-G5 unused (G1-G5 soldered for support)"),
    ((269.24, 111.76), "Test points"),
    ((269.24, 177.8), "Mounting: H1-H3 M3 enclosure holes. H4-H7: SMT M3 standoffs (1.5 mm) for the 3W LED, 4 corners so it fits either way; M3x4 screws from the top, nothing on the bottom under the battery holders"),
]

# ---------------------------------------------------------------------------------------------

def fmt(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s

def main():
    syms, placed = {}, []
    for ref, (lib, name), value, fp, lcsc, nets, (x, y) in PARTS:
        key = f"{lib}:{name}"
        if key not in syms:
            if lib == "puck-carrier":
                syms[key] = CUSTOM[name].replace(f'(symbol "{name}"', f'(symbol "{key}"', 1)
            else:
                syms[key] = lib_symbol(lib, name)
        pins = pins_of(syms[key])
        placed.append((ref, key, value, fp, lcsc, nets, x, y, pins))

    out = [f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0")',
           f'(uuid "{SCH_UUID}") (paper "A3")',
           '(title_block (title "Wireless LED puck carrier: XIAO RP2040 + breakouts") (date "2026-12-05") (rev "0.1")'
           ' (comment 1 "Spec: docs/hardware.md, Carrier PCB") (comment 2 "Generated by hardware/carrier/gen_schematic.py"))',
           '(lib_symbols']
    out += list(syms.values())
    out.append(')')

    labels, ncs = [], []
    for ref, key, value, fp, lcsc, nets, x, y, pins in placed:
        pinnums = [p[0] for p in pins]
        for num in nets:
            if num not in pinnums:
                raise SystemExit(f"{ref}: no pin {num} in {key} (has {pinnums})")
        for num, pname, ptype, px, py, ang in pins:
            if num not in nets:
                if not ref.startswith("H"):
                    raise SystemExit(f"{ref}: pin {num} ({pname}) not assigned")
                continue
            sx, sy = x + px, y - py
            net = nets[num]
            if net is None:
                ncs.append(f'(no_connect (at {fmt(sx)} {fmt(sy)}) (uuid "{uid()}"))')
                continue
            la = (ang + 180) % 360
            just = "left" if la in (0, 90) else "right"
            labels.append(f'(label "{net}" (at {fmt(sx)} {fmt(sy)} {la}) (fields_autoplaced yes)'
                          f' (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid "{uid()}"))')

    for ref, key, value, fp, lcsc, nets, x, y, pins in placed:
        is_pwr = key.startswith("power:")
        if key.startswith("puck-carrier:"):            # big boxes: reference above, value below
            ys = [y - p[4] for p in pins]
            rx, ry, vx, vy = x, min(ys) - 3.81, x, max(ys) + 3.81
        else:
            rx, ry, vx, vy = x + 3.81, y - 6.35, x + 3.81, y + 7.62
        props = [f'(property "Reference" "{ref}" (at {fmt(rx)} {fmt(ry)} 0) {HIDE if is_pwr else FONT})',
                 f'(property "Value" "{value}" (at {fmt(vx)} {fmt(vy)} 0) {FONT})',
                 f'(property "Footprint" "{fp}" (at {fmt(x)} {fmt(y)} 0) {HIDE})',
                 f'(property "Datasheet" "" (at {fmt(x)} {fmt(y)} 0) {HIDE})']
        if lcsc:
            props.append(f'(property "LCSC" "{lcsc}" (at {fmt(x)} {fmt(y)} 0) {HIDE})')
        pinlines = " ".join(f'(pin "{p[0]}" (uuid "{uid()}"))' for p in pins)
        out.append(f'(symbol (lib_id "{key}") (at {fmt(x)} {fmt(y)} 0) (unit 1) (exclude_from_sim no)'
                   f' (in_bom {"no" if is_pwr or ref.startswith("TP") or ref.startswith("JP") or ref.startswith("J") or (ref.startswith("H") and not lcsc) else "yes"})'
                   f' (on_board {"no" if is_pwr else "yes"}) (dnp no) (uuid "{sym_uuid(ref)}")\n'
                   + "\n".join(props) + "\n" + pinlines + "\n"
                   f'(instances (project "{PROJECT}" (path "/{SCH_UUID}" (reference "{ref}") (unit 1)))))')
    out += labels + ncs
    import textwrap
    for (x, y), text in NOTES:
        lines = textwrap.wrap(text, 52)
        y0 = y - 2.0 * (len(lines) - 1)               # grow upward so the text ends where it did
        body = "\\n".join(lines)                   # KiCad stores line breaks as \n
        out.append(f'(text "{body}" (exclude_from_sim no) (at {fmt(x)} {fmt(y0)} 0)'
                   f' (effects (font (size 1.27 1.27) bold) (justify left bottom)) (uuid "{uid()}"))')
    out.append('(sheet_instances (path "/" (page "1")))')
    out.append('(embedded_fonts no))')

    open(os.path.join(HERE, PROJECT + ".kicad_sch"), "w").write("\n".join(out) + "\n")
    open(os.path.join(HERE, PROJECT + ".kicad_sym"), "w").write(custom_lib_text())
    nets = sorted({n for p in PARTS for n in p[5].values() if n})
    print(f"{len(PARTS)} symbols, {len(labels)} labels, {len(ncs)} no-connects, {len(nets)} nets")

if __name__ == "__main__":
    main()
