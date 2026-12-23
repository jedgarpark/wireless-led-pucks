#!/bin/bash
# Usage: [ZONE=n] tools/flash.sh <role|PORT> <sketch-dir>
# Compiles and uploads a sketch. Roles map to a board type and, once known, a USB serial number,
# so port renames don't matter. A role without a serial picks the one connected board of its type.
set -euo pipefail
cd "$(dirname "$0")/.."

FEATHER=rp2040:rp2040:adafruit_feather_rfm
QTPY=adafruit:samd:adafruit_qtpy_m0
QTPY2040=rp2040:rp2040:adafruit_qtpy
XIAO2040=rp2040:rp2040:seeed_xiao_rp2040

role() {   # prints "<fqbn> <serial or -> [build flags]"
  case "$1" in
    bridge) echo "$FEATHER DF657856A3463925" ;;                   # first Feather RP2040 RFM
    bridge2) echo "$FEATHER DF657856A3325021" ;;                  # second bridge Feather (the old `puck` Feather, turned into a bridge 2026-12-18): tft_bridge
    puck)   echo "$FEATHER DF657856A3325021 -DPUCK_ZONE=1" ;;     # same board as bridge2 (was the NeoPuck Lite - breadboard until 2026-12-18), zone 1
    qtpuck) echo "$QTPY2040 DF63C857470B322B -DPUCK_ZONE=2" ;;   # QT Py RP2040 + RFM69 breakout (breadboard), zone 2
    carrier1) echo "$QTPY2040 DF63344893605034 -DPUCK_ZONE=1" ;;   # Pro - carrier v0.1 board 1: QT Py RP2040 (build with ZONE_SW=1: zone from SW2)
    carrier2) echo "$QTPY2040 DF63C857476A322B -DPUCK_ZONE=1" ;;   # Pro - carrier v0.1 board 2: QT Py RP2040 (build with ZONE_SW=1: zone from SW2)
    carrier3) echo "$QTPY2040 DF653C952767442E -DPUCK_ZONE=1" ;;   # Pro - carrier v0.1 board 3: QT Py RP2040 (build with ZONE_SW=1: zone from SW2)
    carrier4) echo "$QTPY2040 DF633448931F2B30 -DPUCK_ZONE=1" ;;   # Pro - carrier v0.1 board 4: QT Py RP2040 (build with ZONE_SW=1: zone from SW2)
    carrier5) echo "$QTPY2040 DF66141727842926 -DPUCK_ZONE=1" ;;   # Pro - carrier v0.1 board 5: QT Py RP2040 (build with ZONE_SW=1: zone from SW2)
    liteperma) echo "$FEATHER DF661417279E2C29 -DPUCK_ZONE=1" ;;   # NeoPuck Lite - perma (Feather Doubler): EXTLED=1 LEDPIN=A1 ZONE_BTN=1 SHIM=1 RGB=1 BUDGET=128
    xiaopuck) echo "$XIAO2040 4250304B38363118 -DPUCK_ZONE=2" ;;   # Seeed Xiao RP2040 on the QT Py breadboard, zone 2
    qtpuckm0) echo "$QTPY 0E28C0DC50324630572E3120FF0D201C -DPUCK_ZONE=2" ;;   # QT Py M0 + RFM69 breakout (earlier breadboard puck), zone 2
    *)      echo "" ;;
  esac
}

ROLE="$1"; SKETCH="$2"
read -r FQBN SERIAL FLAGS <<<"$(role "$ROLE")" || true
[[ -n "${ZONE:-}" ]] && FLAGS="-DPUCK_ZONE=$ZONE"   # one-off override: ZONE=10 tools/flash.sh qtpuck ...
[[ -n "${ZONE_SW:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_ZONE_SWITCH=1"   # zone from the rotary switch (or jumpers) at boot: A1/RX/SDA/SCL (QT Py/Xiao), A1/A2/A3/D24 (Feather): ZONE_SW=1
[[ -n "${ZONE_BTN:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_ZONE_BUTTON=1"   # zone set with the BOOT button, saved in flash (NeoPuck Lite; no switch): ZONE_BTN=1
[[ -n "${EXTLED:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_EXT_LED=1"   # Feather 3W puck: show LED on D5, on-board NeoPixel = status: EXTLED=1
[[ -n "${LEDPIN:-}" ]] && FLAGS="${FLAGS:-} -DSHOW_PIN=$LEDPIN"   # Feather EXTLED: show LED pin (default D5); NeoPuck Lite: LEDPIN=A1
[[ -n "${SHIM:-}" ]] && FLAGS="${FLAGS:-} -DSHIM_PIXELS=$SHIM"   # temporary shifter pixel(s) before the show LED: SHIM=1
[[ -n "${BUDGET:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_POWER_BUDGET=$BUDGET"   # show LED power cap (channel power cost, 0..765): BUDGET=255 for the 3W LED
[[ -n "${TOTAL:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_CAP_TOTAL=1"   # BUDGET covers all PIXELS together, split evenly (two 3W LEDs for a sphere): TOTAL=1
[[ -n "${AUTO2:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_AUTO_PIXELS=1 -DSHOW_PIXELS=2"   # one or two 3W LEDs, found at power-on from the pack dip (yellow flash on LED 2); BUDGET = total, split across them; needs BATT=1: AUTO2=1
[[ -n "${RGB:-}" ]] && FLAGS="${FLAGS:-} -DSHOW_RGB=1"   # show LED is RGB order (3W NeoPixel #4544): RGB=1
[[ -n "${ORDER:-}" ]] && FLAGS="${FLAGS:-} -DSHOW_NEO=NEO_$ORDER"   # show LED byte order, any Adafruit NEO_ type incl. RGBW (W sent 0): ORDER=GRBW
[[ -n "${PIXELS:-}" ]] && FLAGS="${FLAGS:-} -DSHOW_PIXELS=$PIXELS -DTEST_PIXELS=$PIXELS"   # show light = this many identical pixels (7-pixel Jewel): PIXELS=7
[[ -n "${BPP:-}" ]] && FLAGS="${FLAGS:-} -DTEST_BPP=$BPP"   # color_order: bytes per pixel (4 = RGBW): BPP=4
[[ -n "${LOWLOG:-}" ]] && FLAGS="${FLAGS:-} -DLOG_LOW_END=$LOWLOG"   # fade test: log output changes at or below this level: LOWLOG=16
[[ -n "${NODITHER:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_NO_DITHER=1"   # turn off temporal dithering (on by default): NODITHER=1
[[ -n "${INA:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_INA260=1 -DINA_TRIP_MA=$INA"   # INA260 on the LED feed, trip (mA): INA=150
[[ -n "${CUTOFF:-}" ]] && FLAGS="${FLAGS:-} -DINA_CUTOFF_MV=$CUTOFF"   # with INA on the battery side: LED off below this pack voltage (mV): CUTOFF=2700
[[ -n "${BATT:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_BATT_SENSE=1"   # pack divider on A0 (carrier PCB) for the sag limit, when there is no INA260: BATT=1
[[ -n "${SAGFRAC:-}" ]] && FLAGS="${FLAGS:-} -DSAG_FRAC=${SAGFRAC}f"   # sag limit: allowed pack drop under load, fraction of resting voltage (default 0.15): SAGFRAC=0.10
[[ -n "${STATUS:-}" ]] && FLAGS="${FLAGS:-} -DSTATUS_BRIGHTNESS=$STATUS"   # on-board status NeoPixel brightness, 0..255 (default 5): STATUS=10
[[ -n "${RXBW:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_RX_BW_HZ=$RXBW"   # radio test: receive filter width in Hz (default 250000): RXBW=500000
[[ -n "${FOFS:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_FREQ_OFFSET_HZ=$FOFS"   # radio test: tune this board n Hz off 915 MHz (crystal offset): FOFS=-30000
[[ -n "${IRQPOLL:-}" ]] && FLAGS="${FLAGS:-} -DPUCK_IRQ_POLL=1"   # radio diagnostic: poll PayloadReady over SPI (bypasses the G0/DIO0 wire), log live RSSI peaks: IRQPOLL=1
if [[ -n "${HOLD:-}" ]]; then   # rundown test: hold this color at full dimmer, ignore DMX: HOLD=255,0,0
  IFS=, read -r HR HG HB <<<"$HOLD"
  FLAGS="${FLAGS:-} -DPUCK_HOLD_R=$HR -DPUCK_HOLD_G=$HG -DPUCK_HOLD_B=$HB"
fi
if [[ -n "${FQBN:-}" ]]; then
  PORT=$(arduino-cli board list --format json | python3 -c "
import json,sys
fqbn,serial='$FQBN','$SERIAL'
hits=[]
for p in json.load(sys.stdin).get('detected_ports',[]):
    port=p['port']; sn=port.get('properties',{}).get('serialNumber')
    fq=[b.get('fqbn') for b in p.get('matching_boards',[])]
    base=':'.join(fqbn.split(':')[:3])
    if (serial!='-' and sn==serial) or (serial=='-' and base in fq): hits.append(port['address'])
if serial=='-' and len(hits)>1: sys.exit('more than one '+fqbn+' connected; add its serial to tools/flash.sh')
print(hits[0] if hits else '')")
  [[ -n "$PORT" ]] || { echo "$ROLE not connected" >&2; exit 1; }
else
  PORT="$ROLE"; FQBN="${FQBN_OVERRIDE:-$FEATHER}"
fi
echo "Flashing $SKETCH -> $ROLE ($FQBN) on $PORT ${FLAGS:+[$FLAGS]}"
EXTRA=()
[[ -n "${FLAGS:-}" ]] && EXTRA=(--build-property "compiler.cpp.extra_flags=$FLAGS")

if [[ "$FQBN" == rp2040:* ]]; then
  # RP2040: don't use the default UF2-drive upload. It needs macOS to mount RPI-RP2, and when
  # macOS's disk service wedges (seen 2026-12-02) the board is left stuck in BOOTSEL.
  # Instead: compile, reset into BOOTSEL with a 1200-baud touch, load over USB with picotool.
  OUT=$(mktemp -d)
  trap 'rm -rf "$OUT"' EXIT
  arduino-cli compile --fqbn "$FQBN" --libraries firmware/libraries ${EXTRA[@]+"${EXTRA[@]}"} --output-dir "$OUT" "$SKETCH"
  PICOTOOL=$(ls -d ~/Library/Arduino15/packages/rp2040/tools/pqt-picotool/*/picotool 2>/dev/null | tail -1)
  [[ -x "$PICOTOOL" ]] || { echo "picotool not found" >&2; exit 1; }
  python3 -c "
import os,termios
fd=os.open('$PORT',os.O_RDWR|os.O_NONBLOCK|os.O_NOCTTY)
a=termios.tcgetattr(fd); a[4]=a[5]=termios.B1200; termios.tcsetattr(fd,termios.TCSANOW,a); os.close(fd)"
  for _ in 1 2 3 4 5 6 7 8 9 10; do   # wait up to ~5 s for the BOOTSEL device
    "$PICOTOOL" info >/dev/null 2>&1 && break
    sleep 0.5
  done
  "$PICOTOOL" load -x "$OUT"/*.uf2
else
  arduino-cli compile --upload --fqbn "$FQBN" --libraries firmware/libraries ${EXTRA[@]+"${EXTRA[@]}"} -p "$PORT" "$SKETCH"
fi
