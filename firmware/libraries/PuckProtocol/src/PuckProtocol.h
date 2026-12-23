// Shared radio settings and frame layout for bridge and pucks.
// Source of truth: docs/protocol.md. Change both together.
#pragma once
#include <Arduino.h>
#include <RadioLib.h>

// ---- Board pins for the RFM69 ----
// Feather RP2040 RFM: PIN_RFM_CS / PIN_RFM_RST / PIN_RFM_DIO0 come from the board variant.
// QT Py / Xiao breadboard puck (RFM69HCW breakout #3070): QT Py RP2040, QT Py M0 or Seeed Xiao RP2040.
// Same footprint, so the wiring is identical (docs/hardware.md). The variants map A3/A2 to each board's GPIOs:
// QT Py RP2040 A3/A2 = GPIO26/27, Xiao RP2040 D3/D2 = GPIO29/28. SPI on SCK/MI/MO (SPI0) on all.
#if (defined(ARDUINO_ADAFRUIT_QTPY_RP2040) || defined(ADAFRUIT_QTPY_M0) || defined(ARDUINO_SEEED_XIAO_RP2040)) && !defined(PIN_RFM_CS)
  #define PIN_RFM_CS   A3
  #define PIN_RFM_DIO0 A2   // M0: EXTINT 4 (variant.cpp), no conflicts. RP2040: any GPIO can interrupt
  #define PIN_RFM_RST  RADIOLIB_NC   // no QT Py pin: A1 goes to the zone switch (pin budget in docs/hardware.md).
                                      // Tie the breakout's RST to GND: floating, init failed (-16). Hung radio = power cycle.
#endif
#if !defined(PIN_RFM_CS) || !defined(PIN_RFM_DIO0) || !defined(PIN_RFM_RST)
  #error "No RFM69 pins for this board: define PIN_RFM_CS, PIN_RFM_DIO0, PIN_RFM_RST"
#endif

namespace puck {

// ---- Radio PHY (RFM69HCW on Feather RP2040 RFM) ----
#ifndef PUCK_FREQ_OFFSET_HZ
#define PUCK_FREQ_OFFSET_HZ 0     // radio test builds only (FOFS=n in flash.sh): tune this board n Hz off 915 MHz
#endif
constexpr uint32_t FREQ_HZ      = 915000000 + (PUCK_FREQ_OFFSET_HZ);  // 915 MHz ISM
constexpr uint32_t BITRATE_BPS  = 100000;     // ~5 ms per 55-byte frame
constexpr uint32_t FREQ_DEV_HZ  = 50000;      // modulation index 1.0
#ifndef PUCK_RX_BW_HZ
#define PUCK_RX_BW_HZ 250000      // radio test builds only (RXBW=n in flash.sh): wider filter to find a crystal offset
#endif
constexpr uint32_t RX_BW_HZ     = PUCK_RX_BW_HZ;  // RadioLib uses double-sided BW; must be >= 2*(Fdev + BR/2)
constexpr uint16_t PREAMBLE_BITS = 32;
static uint8_t SYNC_WORD[] = {0x4E, 0x50, 0x55, 0x4B};  // "NPUK": rejects other RFM69 traffic

// ---- DMX map: each zone is an 8-channel fixture (docs/protocol.md) ----
constexpr uint8_t NUM_ZONES     = 16;
constexpr uint8_t DMX_FOOTPRINT = 8;
enum : uint8_t { CH_DIMMER = 0, CH_RED = 1, CH_GREEN = 2, CH_BLUE = 3, CH_STROBE = 4 };  // offsets in footprint
constexpr uint8_t ZONE_BYTES    = 5;   // footprint offsets 1-5 go on air; 6-8 are reserved

// DMX channel (1-based) where zone 1..16 starts.
inline uint16_t dmxZoneStart(uint8_t zone, uint16_t startAddr = 1) {
  return startAddr + (uint16_t)(zone - 1) * DMX_FOOTPRINT;
}

// ---- Strobe: DMX 0..9 = open (no strobe), 10..255 = 1..20 Hz (linear) ----
// An "open" range rather than a single 0: console faders and strobe-speed sliders often don't
// land exactly on 0 (ENTTEC EMU's strobe-mode button leaves the channel at the last speed).
constexpr float   STROBE_MIN_HZ = 1.0f, STROBE_MAX_HZ = 20.0f;
constexpr uint8_t STROBE_FIRST  = 10;   // first DMX value that strobes
inline float strobeHz(uint8_t v) {
  return v >= STROBE_FIRST ? STROBE_MIN_HZ + (v - STROBE_FIRST) * (STROBE_MAX_HZ - STROBE_MIN_HZ) / (255.0f - STROBE_FIRST) : 0.0f;
}

// ---- Radio frame (bridge -> pucks): 2 banks of 8 zones ----
constexpr uint8_t ZONES_PER_BANK = 8;
constexpr uint8_t NUM_BANKS      = NUM_ZONES / ZONES_PER_BANK;
constexpr uint8_t HEADER_LEN     = 4;
constexpr uint8_t OFF_ZONE_DATA  = HEADER_LEN;
constexpr uint8_t OFF_STROBE_PHASE = OFF_ZONE_DATA + ZONES_PER_BANK * ZONE_BYTES;   // 44
constexpr uint8_t FRAME_LEN      = OFF_STROBE_PHASE + ZONES_PER_BANK;                // 52
static_assert(FRAME_LEN <= 64, "frame must fit the RFM69 FIFO");

constexpr uint8_t MAGIC   = 0x50;
constexpr uint8_t VERSION = 3;

enum : uint8_t { OFF_MAGIC = 0, OFF_VERSION = 1, OFF_SEQ = 2, OFF_CMD_BANK = 3 };
enum : uint8_t { CMD_SHOW = 0, CMD_PING = 1, CMD_MAINT = 2 };

inline uint8_t bankOf(uint8_t zone) { return (zone - 1) / ZONES_PER_BANK; }
inline uint8_t slotOf(uint8_t zone) { return (zone - 1) % ZONES_PER_BANK; }
inline uint8_t frameCmd(const uint8_t* f)  { return f[OFF_CMD_BANK] & 0x0F; }
inline uint8_t frameBank(const uint8_t* f) { return f[OFF_CMD_BANK] >> 4; }

// Pointer to a zone's 5 bytes (Dimmer, R, G, B, Strobe) in a frame of that zone's bank.
inline const uint8_t* zoneData(const uint8_t* frame, uint8_t zone) {
  return frame + OFF_ZONE_DATA + slotOf(zone) * ZONE_BYTES;
}

// A zone's strobe phase (0..1) as stamped by the bridge when the frame was sent.
inline float zoneStrobePhase(const uint8_t* frame, uint8_t zone) {
  return frame[OFF_STROBE_PHASE + slotOf(zone)] / 256.0f;
}

// Bridge-side strobe clock: one phase accumulator per zone, driven by that zone's strobe
// channel. Every bank's frames carry phases from the same accumulators, so pucks in
// different banks flash together even though their packets go out 25 ms apart.
// A zone's phase resets to 0 (flash on) when its strobe goes from 0 to non-zero.
class StrobeClock {
 public:
  void update(const uint8_t* dmx, uint16_t startAddr, uint32_t nowUs) {
    float dt = started_ ? (nowUs - lastUs_) * 1e-6f : 0.0f;
    lastUs_ = nowUs; started_ = true;
    for (uint8_t z = 1; z <= NUM_ZONES; z++) {
      uint16_t c = dmxZoneStart(z, startAddr) + CH_STROBE;   // 1-based
      uint8_t v = (c >= 1 && c <= 512) ? dmx[c - 1] : 0;
      float& p = phase_[z - 1];
      if (v < STROBE_FIRST) { p = 0.0f; continue; }
      p += dt * strobeHz(v);
      p -= (int)p;
    }
  }
  uint8_t phaseByte(uint8_t zone) const { return (uint8_t)(phase_[zone - 1] * 256.0f); }
 private:
  float phase_[NUM_ZONES] = {0};
  uint32_t lastUs_ = 0;
  bool started_ = false;
};

// True if this looks like one of our frames (magic + version).
inline bool frameValid(const uint8_t* f) {
  return f[OFF_MAGIC] == MAGIC && f[OFF_VERSION] == VERSION && frameBank(f) < NUM_BANKS;
}

// Build one bank's frame from a DMX universe. dmx[0] is channel 1 (512 bytes).
// strobe: the bridge's StrobeClock, updated just before; nullptr sends phase 0 (no strobe in use).
inline void buildFrame(uint8_t* frame, const uint8_t* dmx, uint16_t startAddr,
                       uint8_t bank, uint8_t seq, const StrobeClock* strobe = nullptr,
                       uint8_t cmd = CMD_SHOW) {
  frame[OFF_MAGIC]    = MAGIC;
  frame[OFF_VERSION]  = VERSION;
  frame[OFF_SEQ]      = seq;
  frame[OFF_CMD_BANK] = (uint8_t)((bank << 4) | (cmd & 0x0F));
  for (uint8_t slot = 0; slot < ZONES_PER_BANK; slot++) {
    uint8_t zone = bank * ZONES_PER_BANK + slot + 1;
    uint16_t ch = dmxZoneStart(zone, startAddr);           // 1-based
    for (uint8_t i = 0; i < ZONE_BYTES; i++) {
      uint16_t c = ch + i;
      frame[OFF_ZONE_DATA + slot * ZONE_BYTES + i] = (c >= 1 && c <= 512) ? dmx[c - 1] : 0;
    }
    frame[OFF_STROBE_PHASE + slot] = strobe ? strobe->phaseByte(zone) : 0;
  }
}

// ---- Puck -> bridge reply (first round trip, 2026-12-15; docs/protocol.md "Puck -> bridge telemetry") ----
// The bridge sends CMD_PING in place of a show frame (it still carries the bank's zone data, so pucks treat it
// as show data too) and listens until its next send slot. A puck that answers sends one reply right away,
// same length and radio settings as a show frame (fixed-length mode). The bank nibble is 0xF, so frameValid()
// rejects it: show pucks never take it for show data. For now only NON-DMX pucks (zone switch position C) answer.
constexpr uint8_t CMD_REPLY      = 3;
constexpr uint8_t REPLY_BANK     = 0x0F;
constexpr uint8_t TELEMETRY_VER  = 1;
enum : uint8_t {
  OFF_R_UID = 4,          // 8 bytes: RP2040 flash unique ID
  OFF_R_ZONE = 12,        // 1..16
  OFF_R_CODE = 13,        // raw zone switch code, 0xFF = no switch
  OFF_R_FLAGS = 14,       // bit 0 NON-DMX mode, bit 1 battery reading valid
  OFF_R_BATT_MV = 15,     // uint16 LE
  OFF_R_PING_RSSI = 17,   // int8 dBm: the ping as the puck heard it
  OFF_R_UPTIME_S = 18,    // uint32 LE
  OFF_R_GOOD = 22,        // uint32 LE: show frames received (own bank)
  OFF_R_LOST = 26,        // uint32 LE: show frames lost (own bank)
  OFF_R_TELEM_VER = 30,   // TELEMETRY_VER
};
enum : uint8_t { RFLAG_NONDMX = 1, RFLAG_BATT = 2 };

inline bool isReply(const uint8_t* f) {
  return f[OFF_MAGIC] == MAGIC && f[OFF_VERSION] == VERSION && (f[OFF_CMD_BANK] >> 4) == REPLY_BANK
         && (f[OFF_CMD_BANK] & 0x0F) == CMD_REPLY;
}
inline void putU16(uint8_t* p, uint16_t v) { p[0] = v; p[1] = v >> 8; }
inline void putU32(uint8_t* p, uint32_t v) { for (int i = 0; i < 4; i++) p[i] = v >> (8 * i); }
inline uint16_t getU16(const uint8_t* p) { return p[0] | (uint16_t)p[1] << 8; }
inline uint32_t getU32(const uint8_t* p) { uint32_t v = 0; for (int i = 3; i >= 0; i--) v = v << 8 | p[i]; return v; }

// Header of a reply; the caller fills the OFF_R_* fields. seq = the ping's sequence number, echoed.
inline void beginReply(uint8_t* f, uint8_t seq) {
  memset(f, 0, FRAME_LEN);
  f[OFF_MAGIC] = MAGIC; f[OFF_VERSION] = VERSION; f[OFF_SEQ] = seq;
  f[OFF_CMD_BANK] = (uint8_t)((REPLY_BANK << 4) | CMD_REPLY);
  f[OFF_R_TELEM_VER] = TELEMETRY_VER;
}

// ---- Bridge -> one puck command (2026-12-15; docs/protocol.md "Bridge -> puck commands") ----
// Sent in place of one show frame, addressed by unique ID; bank nibble 0xF like a reply, so frameValid() rejects it.
// The addressed puck answers with a reply (seq echoed) carrying RFLAG_ACK, plus RFLAG_REFUSED if it didn't apply
// it (e.g. set color on a puck in a DMX zone). The bridge resends until acked (a few tries).
constexpr uint8_t CMD_PUCK = 4;
enum : uint8_t { OFF_C_UID = 4, OFF_C_OP = 12, OFF_C_ARG = 13 };   // UID 8 bytes, opcode, arguments
enum : uint8_t { OP_SET_COLOR = 1 };                                // args: R, G, B
enum : uint8_t { RFLAG_ACK = 4, RFLAG_REFUSED = 8 };

inline bool isCommand(const uint8_t* f) {
  return f[OFF_MAGIC] == MAGIC && f[OFF_VERSION] == VERSION && (f[OFF_CMD_BANK] >> 4) == REPLY_BANK
         && (f[OFF_CMD_BANK] & 0x0F) == CMD_PUCK;
}
inline void buildSetColor(uint8_t* f, uint8_t seq, const uint8_t* uid, uint8_t r, uint8_t g, uint8_t b) {
  memset(f, 0, FRAME_LEN);
  f[OFF_MAGIC] = MAGIC; f[OFF_VERSION] = VERSION; f[OFF_SEQ] = seq;
  f[OFF_CMD_BANK] = (uint8_t)((REPLY_BANK << 4) | CMD_PUCK);
  memcpy(f + OFF_C_UID, uid, 8);
  f[OFF_C_OP] = OP_SET_COLOR;
  f[OFF_C_ARG] = r; f[OFF_C_ARG + 1] = g; f[OFF_C_ARG + 2] = b;
}

// Build a Module for this board using its own pin definitions.
inline Module* makeModule() {
  return new Module(PIN_RFM_CS, PIN_RFM_DIO0, PIN_RFM_RST);
}

// Bring up the radio with the shared settings. Returns RADIOLIB_ERR_NONE on success.
// Templated on the driver: RF69 (RadioLib's RF69::begin accepts only chip version 0x24) or SX1231 (accepts
// SX1231 revisions 0x21-0x24; same register setup otherwise). Pucks use SX1231: an RFM69HCW on Pro - carrier
// board 3 reads 0x23 (SX1231 rev 2C, found 2026-12-16), and clone modules may too. RF69::begin isn't virtual,
// so the driver type has to be known here, not passed as RF69&.
template <class Radio>
inline int16_t beginRadio(Radio& radio, int8_t txPowerDbm) {
  ConfigFSK_t cfg;
  cfg.frequency          = FREQ_HZ;
  cfg.bitRate            = BITRATE_BPS;
  cfg.frequencyDeviation = FREQ_DEV_HZ;
  cfg.receiverBandwidth  = RX_BW_HZ;
  cfg.power              = txPowerDbm;
  cfg.preambleLength     = PREAMBLE_BITS;
  int16_t s = radio.begin(cfg);
  if (s != RADIOLIB_ERR_NONE) return s;
  if ((s = radio.setOutputPower(txPowerDbm, true)) != RADIOLIB_ERR_NONE) return s;  // HCW: high-power PA
  if ((s = radio.setSyncWord(SYNC_WORD, sizeof(SYNC_WORD))) != RADIOLIB_ERR_NONE) return s;
  if ((s = radio.fixedPacketLengthMode(FRAME_LEN)) != RADIOLIB_ERR_NONE) return s;
  // Whitening: DMX data is full of long 0x00/0xFF runs (blackout, full white), which
  // without DC-free coding makes the receiver lose bit sync and silently drop frames.
  if ((s = radio.setEncoding(RADIOLIB_ENCODING_WHITENING)) != RADIOLIB_ERR_NONE) return s;
  if ((s = radio.setCrcFiltering(true)) != RADIOLIB_ERR_NONE) return s;
  if ((s = radio.disableAddressFiltering()) != RADIOLIB_ERR_NONE) return s;
  return RADIOLIB_ERR_NONE;
}

// Radio start for boards whose RFM69 has no reset line (pucks: RST tied to GND). The radio relies on its own
// power-on reset, so wait it out after power-up, then retry with backoff instead of failing on the first try
// (a slow battery/boost ramp or switch bounce can leave it not ready yet). ~0.6 s worst case.
constexpr uint32_t RADIO_POR_MS = 15;    // SX1231: ~10 ms from power-on reset to ready
template <class Radio>
inline int16_t startRadio(Radio& radio, int8_t txPowerDbm, uint8_t tries = 6) {
  while (millis() < RADIO_POR_MS) {}
  int16_t s = RADIOLIB_ERR_UNKNOWN;
  uint32_t wait = 20;
  for (uint8_t i = 0; i < tries; i++) {
    if ((s = beginRadio(radio, txPowerDbm)) == RADIOLIB_ERR_NONE) return s;
    delay(wait);
    wait *= 2;                           // 20, 40, 80, 160, 320 ms
  }
  return s;
}

// Is the radio still answering over SPI? A hung or browned-out chip reads back 0x00 / 0xFF instead of its
// version register (0x24 on most RFM69HCW modules, 0x21-0x23 on older SX1231 revisions).
inline bool radioAlive(RF69& radio) {
  int16_t v = radio.getChipVersion();
  return v >= 0x21 && v <= RADIOLIB_RF69_CHIP_VERSION;
}

}  // namespace puck
