# Carrier power-path simulation (ngspice)

SPICE models of the carrier's power path. They answer questions the bench can't answer easily:

- How much resistance can the battery path have before the boost stalls?
- What do the power switch and its reverse-pack protection actually do?
- How fast does the A0 battery reading follow the pack?

Run: `brew install ngspice`, then `python3 run.py all`, or one of `stall`, `switch`, `step`, `sense`. `stall` takes ~6 minutes; the others take seconds.

| File | What |
| --- | --- |
| `carrier.lib` | Subcircuits: `PACK`, `PSWITCH` (Q1/Q2/R4/SW1), `VSENSE` (R1/R2/C3), `MINIBOOST`, `LOADS` (C1, LED, D1, C4, module) |
| `ao3415a.lib` | AO3415A P-FET (VDMOS), fitted by hand to the AOS datasheet |
| `run.py` | Builds each test circuit, runs ngspice in batch mode, prints the tables below |

## Results (2026-12-08)

### 1. Boost stall margin (`run.py stall`)

The test ramps the extra path resistance (holders, contacts, wiring; the cells' own resistance is modelled separately) from 0 to 4 Ω and back. It records where 5V_LED drops below 4.75 V, and where it comes back.

| Battery | cap 255 (~1 W) | cap 450 (show) | full 3 W (no cap) |
| --- | --- | --- | --- |
| NiMH full (1.32 V/cell) | 3.4 Ω | 2.0 Ω | 0.85 Ω |
| NiMH mid (1.22) | 2.8 Ω | 1.7 Ω | 0.68 Ω |
| NiMH low (1.10) | 2.2 Ω | 1.3 Ω | 0.45 Ω |
| NiMH at cutoff (0.95) | 1.5 Ω | 0.77 Ω | 0.18 Ω |
| Alkaline fresh (1.55, 0.15 Ω/cell) | > 4 Ω | 2.6 Ω | 1.0 Ω |
| Alkaline half (1.25, 0.35 Ω/cell) | 2.1 Ω | 0.87 Ω | stalls at any |
| Alkaline low (1.05, 0.6 Ω/cell) | 0.35 Ω | stalls at any | stalls at any |

The carrier's path is estimated at ~0.15 Ω. The breadboard measured ~3 Ω.

- **The model reproduces the 2026-12-06 freeze.** When the boost stalls it stops boosting, and 5V_LED settles at **2.8–3.1 V**, the pack voltage passing straight through. On the bench the rail read 3.0 V and 2.9 V at 75% and 100%.
- **Stalls latch.** To recover, the path resistance (or the load) has to drop to about half the stall point, and in the worst cases it never recovers. The latched LED load keeps it stalled. That is why the puck froze instead of dimming.
- **Carrier with NiMH at the show cap (450): no stall down to the cutoff.** The worst case, at cutoff, tolerates 0.77 Ω, about 5× the carrier's estimated path.
- **Alkaline is the weak case.** Half-used alkalines stall at cap 450 above 0.87 Ω. Low alkalines stall at cap 450 even with no path resistance, because the cells' own resistance is enough. A sag limit or a lower cap for alkaline is still needed.
- **Full 3 W (no cap) is marginal at the bottom of a NiMH pack** (0.18 Ω at cutoff), which is another reason to keep the cap.

### 2. Dimmer step (`run.py step`)

The test steps the LED current from 0 to full in 1 ms, which is harsher than the firmware's smoothing.

- **Carrier, NiMH mid or alkaline half, cap 450:** 5V_LED dips to 5.14 V and VSYS to 4.89 V. Fine.
- **Carrier at 0.60 A (no cap):**
  - NiMH mid: still fine.
  - NiMH at cutoff and half-used alkaline: the step tips the boost into a stall. The rail sits at ~3.1–3.3 V, and VSYS at 2.9–3.1 V.
- **Breadboard (3 Ω):** every case stalls, and the rail sits at ~2.8–3.0 V, as seen on the bench.
- In a stall, Vin briefly collapses to the TPS61023's 0.45 V UVLO. The model then shuts the boost off and lets the pack pass straight through. The real chip's exact behaviour in this state is not modelled.

### 3. Power switch (`run.py switch`)

Q1 + Q2 in series, switch on:

| Pack | 0.3 A | 0.6 A | 1.0 A | 1.5 A |
| --- | --- | --- | --- | --- |
| 4.8 V | 22 mV | 43 mV | 72 mV | 108 mV |
| 3.9 V | 23 mV | 47 mV | 78 mV | 118 mV |
| 2.7 V | 29 mV | 57 mV | 96 mV | 145 mV |

- At 0.6 A from a 2.7 V pack: 57 mV and 34 mW. That is ~0.1 Ω, small next to the cells.
- **Reversed pack (4.8 V backwards):** ~1 µA flows with SW1 on or off. VBAT_SW and A0 stay at 0 V, so the boost and the ADC see nothing. Protection works.
- **Switch off:** ~1.2 µA of leakage. That is model subthreshold leakage; the datasheet's IDSS max is 1 µA. Negligible either way: years per 1 Ah.
- **Switch on:** 4.8 µA through R4 (gate pull-up), as designed.

### 4. A0 battery sense lag (`run.py sense`)

The time constant is (1M ∥ 1M) × 100 nF = **50 ms**. After a 0.4 V pack step, A0 takes 50 ms to reach 63% and 150 ms to reach 95%. Twenty milliseconds after the step it still reads 3.77 V instead of 3.50 V.

The firmware's sag limit samples A0 every 10 ms, so it sees fast sag late and smoothed. That's fine for the slow sag limit. It is too slow to catch a stall as it starts, but on the carrier the margins above mean it doesn't need to. A smaller C3 (10 nF, 5 ms) would follow faster. Check the ADC still reads cleanly with 1M source impedance (test plan: "A0 cap check").

## Models and assumptions

Change these in `carrier.lib` and `run.py`, then re-run.

- **Cells:**
  - NiMH (Eneloop): 0.05–0.08 Ω/cell.
  - Alkaline: 0.15 Ω fresh, rising to 0.6 Ω when low. Alkaline resistance varies a lot by brand, temperature and load, and it drives the alkaline rows.
  - "vcell" is the open-circuit voltage at that state of charge.
- **Path:** carrier ~0.15 Ω (2 contacts per cell on Keystone 2460 holders, straps, traces, JP1). An estimate: **measure it on the first boards** (cells vs Vin drop at a known current).
- **AO3415A:** hand-fit VDMOS. Rds(on) 65 / 50 / 37 mΩ at Vgs −1.8 / −2.5 / −4.5 V, near the datasheet maxima.
- **MiniBoost (TPS61023):** not TI's model. An averaged energy-balance model:
  - current-mode PI loop to 5.2 V;
  - input current limit 4.0 A average (valley limit 3.7 A typ, 2.7 A min, plus half the ripple);
  - 80 mΩ conduction loss and 5 mW quiescent;
  - pass-through when not boosting;
  - UVLO 1.8 V rising and 0.45 V falling;
  - on-board caps assumed at 10 µF in and 22 µF out.

  It gets the power balance and the stall right. It does not model switching ripple, PFM at light load, or the loop's real dynamics.
- **Loads:**
  - LED: WS2811 constant-current outputs, current falling off below ~3 V on the rail.
  - Currents from the measured pack power (red 255 ≈ 925 mW from the pack): 0.16 A at cap 255, 0.28 A at cap 450, 0.60 A for uncapped full white.
  - Module (Xiao or QT Py + RFM69): 45 mA from VSYS.
  - C1 1000 µF with 0.15 Ω ESR; D1 SS14.
