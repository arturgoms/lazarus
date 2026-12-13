# Phantom 3 battery UART protocol notes

This document separates observations supported by the capture from names and
interpretations found in historical research. The analyzer keeps undecoded
payload bytes intact and does not infer meanings for unknown fields.

## Observed frame structure

The local `p3-1.sr` capture decodes on probe `D2` as idle-high UART at 115200
baud, 8 data bits, no parity, and one stop bit (8N1). Valid frames have this
byte layout:

| Offset | Observed interpretation | Evidence |
|---:|---|---|
| 0 | `0xAB` frame delimiter | Every accepted candidate begins with this byte |
| 1–2 | Little-endian packed header: bits 0–9 are total frame length; bits 10–15 are protocol version | Matches the upstream dissector masks and capture lengths |
| 3 | Command ID | Raw byte retained; historical command labels are not treated as authoritative |
| 4 through length−2 | Raw payload | No field semantics assigned by this analyzer |
| length−1 | CRC-8/SMBUS byte | CRC validates over the frame excluding the final CRC byte |

Total length includes the delimiter, two packed-header bytes, command byte,
payload, and CRC. The capture produces version `1` for all 2,448 accepted
frames. This statement is about this capture; it does not establish that every
Phantom 3 battery or firmware revision uses only version 1.

## CRC

The checked CRC is CRC-8/SMBUS: polynomial `0x07`, initial value `0x00`, no
input/output reflection, and no final XOR. It is computed over all bytes from
the delimiter through the final payload byte, excluding the CRC byte itself.
This range validates every accepted frame in `p3-1.sr`.

## Historical command labels

The public Wireshark dissector labels `0x21` as “Get Battery Type,” `0x22` as
“Get Battery Status,” `0x23` and `0x24` as “DRM ?,” `0x25` as “Get Battery
Warning Flags,” `0x31` as “Get Battery Settings,” and `0x38` as “Get Battery
Barcode.” Its labels for `0x23` and `0x24` explicitly remain uncertain. The
analyzer reports command IDs only; it does not embed those names as proven
semantics.

Source: [upstream P3 battery dissector](https://github.com/o-gs/dji-firmware-tools/blob/master/comm_dissector/wireshark/dji-p3-batt-proto.lua).

## Known capture baseline

`p3-1.sr` metadata declares 4 MHz sampling, eight probes (`D0`–`D7`), and
one-byte packed samples. Offline decoding yields:

| Metric | Count |
|---|---:|
| Valid frames | 2,448 |
| Version 1 | 2,448 |
| `0x38` | 2,309 |
| `0x24` | 43 |
| `0x23` | 43 |
| `0x22` | 43 |
| `0x21` | 5 |
| `0x25` | 5 |

These are regression expectations for this capture, not protocol rules.

## Unknowns

- The archive metadata does not identify the device, electrical wiring, or
  battery revision represented by the capture.
- The meanings, units, and validity rules of payload fields not independently
  established remain unknown.
- The capture does not establish compatibility among Phantom 3 Standard,
  Advanced, Professional, or battery-board revisions.
- No request/response semantics are inferred from repeated command IDs alone.
