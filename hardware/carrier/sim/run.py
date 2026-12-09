#!/usr/bin/env python3
"""Run the carrier power-path simulations with ngspice (brew install ngspice) and print tables.

  python3 run.py stall      max path resistance before the boost stalls, per battery state and load
  python3 run.py switch     power-switch drop (Q1+Q2) vs pack voltage and current; reversed pack
  python3 run.py step       dimmer step 0 -> full on the carrier vs the breadboard: rail and VSYS dips
  python3 run.py sense      A0 divider lag (R1/R2 1M/1M + C3 100 nF) for a load step
  python3 run.py all

Models and assumptions: carrier.lib, ao3415a.lib, README.md.
"""
import os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

# Battery states: (label, vcell open-circuit under light load, rcell internal resistance per cell)
BATTERIES = [
    ("NiMH full",       1.32, 0.05),
    ("NiMH mid",        1.22, 0.05),
    ("NiMH low",        1.10, 0.06),
    ("NiMH at cutoff",  0.95, 0.08),   # firmware CUTOFF 2700 mV ~ 0.9 V/cell under load
    ("Alkaline fresh",  1.55, 0.15),
    ("Alkaline half",   1.25, 0.35),
    ("Alkaline low",    1.05, 0.60),
]
# LED current on 5V_LED (A): from the measured pack power (red 255 ~ 925 mW from the pack)
LOADS = [
    ("cap 255 (~1 W)",      0.16),
    ("cap 450 (show)",      0.28),
    ("full 3 W (no cap)",   0.60),
]
CARRIER_RPATH = 0.15   # holders + contacts + traces on the carrier, estimate (README)
BREADBOARD_RPATH = 3.0  # measured on the breadboard, 2026-12-06

def ngspice(netlist):
    with tempfile.NamedTemporaryFile("w", suffix=".cir", dir=HERE, delete=False) as f:
        f.write(netlist)
        path = f.name
    try:
        out = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, cwd=HERE, timeout=600)
    finally:
        os.unlink(path)
    text = out.stdout + out.stderr
    if "error" in text.lower() and "measure" not in text.lower():
        errs = [l for l in text.splitlines() if "rror" in l]
        if errs:
            print("\n".join(errs[:5]), file=sys.stderr)
    return text

def meas(text, name):
    m = re.search(rf"^{name}\s*=\s*([-+0-9.eE]+)", text, re.M)
    return float(m.group(1)) if m else None

HEADER = ".include carrier.lib\n"

def circuit(vcell, rcell, iled, rp_expr, son=1, pol=1, ilim=4.0, ilogic=0.045):
    return HEADER + f"""
Xpack packp 0 rp PACK vcell={vcell} rcell={rcell} pol={pol}
Brp rp 0 V = {rp_expr}
Xsw packp vbat_sw 0 PSWITCH son={son}
Xsense vbat_sw a0 0 VSENSE
Xboost vbat_sw v5 0 MINIBOOST ilim={ilim}
Xload v5 vsys 0 il LOADS ilogic={ilogic}
"""

# ---------------------------------------------------------------------------------------------
def stall():
    """Ramp the path resistance up 0 -> 4 ohm over 1 s, then back down: where does 5V_LED fall
    out of regulation (< 4.75 V), and where does it come back? Quasi-static: the loop settles in ms."""
    T, RMAX = 1.0, 4.0
    print("Max path resistance (pack holders/contacts/wiring, beyond the cells' own) before 5V_LED drops below 4.75 V")
    print("('recovers' = resistance the path must come back down to before the rail returns; LED stays on)\n")
    print(f"{'battery':<16} {'LED load':<19} {'stalls above':>12} {'recovers below':>15} {'rail when stalled':>18}")
    for bname, vcell, rcell in BATTERIES:
        for lname, iled in LOADS:
            rp = f"0.02 + {RMAX/T}*(time < {T} ? time : {2*T} - time)"
            net = circuit(vcell, rcell, iled, rp) + f"""
Vil il 0 {iled}
.tran 50u {2*T} 0 50u uic
.ic v(v5)=5.2 v(vsys)=4.9 v(xboost.int)=0.5
.meas tran tfall WHEN v(v5)=4.75 FALL=1
.meas tran trise WHEN v(v5)=4.75 RISE=1 FROM={T}
.meas tran vstall FIND v(v5) AT={T}
.end
"""
            out = ngspice(net)
            tf, tr, vs = meas(out, "tfall"), meas(out, "trise"), meas(out, "vstall")
            r_up = f"{0.02 + RMAX/T*tf:.2f} ohm" if tf else f"> {RMAX:.0f} ohm"
            r_dn = f"{0.02 + RMAX/T*(2*T-tr):.2f} ohm" if tr else ("-" if not tf else "never")
            vtxt = f"{vs:.2f} V" if (tf and vs) else "-"
            print(f"{bname:<16} {lname:<19} {r_up:>12} {r_dn:>15} {vtxt:>18}")
        print()
    print(f"Carrier path estimate: ~{CARRIER_RPATH} ohm. Breadboard (2026-12-06): ~{BREADBOARD_RPATH:.0f} ohm.")

# ---------------------------------------------------------------------------------------------
def switch():
    print("Power switch Q1+Q2 (AO3415A x2, back to back): drop and loss, switch on")
    print(f"{'pack V':>7} {'current':>8} {'drop':>8} {'loss':>8}")
    for vp in (4.8, 3.9, 3.3, 2.7):
        for i in (0.3, 0.6, 1.0, 1.5):
            net = HEADER + f"""
Vp packp 0 {vp}
Xsw packp vbat_sw 0 PSWITCH son=1
Iload vbat_sw 0 {i}
.op
.control
op
print v(packp)-v(vbat_sw)
.endc
.end
"""
            out = ngspice(net)
            m = re.search(r"v\(packp\)-v\(vbat_sw\) = ([-+0-9.eE]+)", out)
            d = float(m.group(1)) if m else float("nan")
            print(f"{vp:>6.1f}V {i:>7.1f}A {d*1000:>6.0f}mV {d*i*1000:>6.0f}mW")
    print("\nReversed pack (4.8 V alkaline in backwards), load = boost input + divider:")
    for son in (1, 0):
        net = HEADER + f"""
Vp packp 0 -4.8
Xsw packp vbat_sw 0 PSWITCH son={son}
Xsense vbat_sw a0 0 VSENSE
Rload vbat_sw 0 10
.op
.control
op
print i(Vp) v(vbat_sw) v(a0)
.endc
.end
"""
        out = ngspice(net)
        ip = re.search(r"i\(vp\) = ([-+0-9.eE]+)", out)
        vb = re.search(r"v\(vbat_sw\) = ([-+0-9.eE]+)", out)
        va = re.search(r"v\(a0\) = ([-+0-9.eE]+)", out)
        print(f"  SW1 {'on ' if son else 'off'}: pack current {abs(float(ip.group(1)))*1e6:.2f} uA, "
              f"VBAT_SW {float(vb.group(1))*1000:.1f} mV, A0 {float(va.group(1))*1000:.1f} mV")
    print("\nSwitch off, normal pack 4.8 V: leakage into the circuit")
    net = HEADER + """
Vp packp 0 4.8
Xsw packp vbat_sw 0 PSWITCH son=0
Xsense vbat_sw a0 0 VSENSE
Rload vbat_sw 0 10k
.op
.control
op
print i(Vp) v(vbat_sw)
.endc
.end
"""
    out = ngspice(net)
    ip = re.search(r"i\(vp\) = ([-+0-9.eE]+)", out)
    vb = re.search(r"v\(vbat_sw\) = ([-+0-9.eE]+)", out)
    print(f"  pack current {abs(float(ip.group(1)))*1e9:.1f} nA, VBAT_SW {float(vb.group(1))*1000:.1f} mV")
    print("\nSwitch on, 4.8 V: quiescent current through R4 (gate pull-up) to GND")
    net = HEADER + """
Vp packp 0 4.8
Xsw packp vbat_sw 0 PSWITCH son=1
Rload vbat_sw 0 1e12
.op
.control
op
print i(Vp)
.endc
.end
"""
    out = ngspice(net)
    ip = re.search(r"i\(vp\) = ([-+0-9.eE]+)", out)
    print(f"  {abs(float(ip.group(1)))*1e6:.2f} uA")

# ---------------------------------------------------------------------------------------------
def step():
    print("Dimmer step: LED current 0 -> I in 1 ms at t = 5 ms (worst case; firmware smoothing is gentler)")
    print(f"{'battery':<16} {'path':<11} {'LED':>6} {'Vin min':>8} {'5V_LED min':>11} {'VSYS min':>9} {'5V_LED at 50 ms':>16}")
    for bname, vcell, rcell in [BATTERIES[1], BATTERIES[3], BATTERIES[5]]:
        for pname, rpath in (("carrier", CARRIER_RPATH), ("breadboard", BREADBOARD_RPATH)):
            for iled in (0.28, 0.60):
                net = circuit(vcell, rcell, iled, f"{rpath}") + f"""
Vil il 0 PWL(0 0 5m 0 6m {iled})
.tran 10u 60m 0 10u uic
.ic v(v5)=5.2 v(vsys)=4.9 v(xboost.int)=0.1
.meas tran vinmin MIN v(vbat_sw) FROM=5m
.meas tran v5min MIN v(v5) FROM=5m
.meas tran vsysmin MIN v(vsys) FROM=5m
.meas tran v5end FIND v(v5) AT=55m
.end
"""
                out = ngspice(net)
                vals = [meas(out, k) for k in ("vinmin", "v5min", "vsysmin", "v5end")]
                f = lambda v: f"{v:.2f} V" if v is not None else "?"
                print(f"{bname:<16} {pname:<11} {iled:>5.2f}A {f(vals[0]):>8} {f(vals[1]):>11} {f(vals[2]):>9} {f(vals[3]):>16}")
    print("\nVSYS feeds the module's 3.3 V regulator; below ~3.5 V its output starts to sag.")

# ---------------------------------------------------------------------------------------------
def sense():
    print("A0 divider lag: pack (after the switch) steps 3.90 -> 3.50 V at t = 10 ms")
    net = HEADER + """
Vp vbat_sw 0 PWL(0 3.9 10m 3.9 10.01m 3.5)
Xsense vbat_sw a0 0 VSENSE
.tran 100u 400m 0 100u
.ic v(a0)=1.95
.meas tran t63 WHEN v(a0)=1.8236 FALL=1
.meas tran t95 WHEN v(a0)=1.76 FALL=1
.meas tran a0_20ms FIND v(a0) AT=30m
.end
"""
    out = ngspice(net)
    t63, t95, a20 = meas(out, "t63"), meas(out, "t95"), meas(out, "a0_20ms")
    print(f"  A0 reaches 63% of the step after {(t63-0.01)*1000:.0f} ms, 95% after {(t95-0.01)*1000:.0f} ms")
    print(f"  20 ms after the step A0 reads {a20*2:.3f} V of pack (true 3.500 V)")
    print("  Time constant = (1M || 1M) x 100 nF = 50 ms.")

if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in (("stall", stall), ("switch", switch), ("step", step), ("sense", sense)):
        if what in (name, "all"):
            fn()
            print()
