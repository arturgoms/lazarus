# Phase 5 — P3 battery firmware static analysis

**Status:** byte-level inventory complete; processor-aware analysis blocked
**Scope:** extracted `m1100` and `m1101` from P3 Advanced package `01.10.0090`
**Analysis mode:** offline; no firmware changes, flashing, hardware communication, or packet transmission

## Executive summary

The firmware modules are present and match the extractor metadata and expected
sizes. They are raw, headerless byte images rather than ELF or PE files. Ghidra
is a suitable open-source option and its upstream source includes TI MSP430 and
MSP430X processor definitions plus a headless analyzer. It is not installed in
this environment, and no Java runtime is available. Therefore this pass does
**not** claim validated instruction boundaries, branch targets, cross-references,
load addresses, reset vectors, interrupt vectors, or routine identifications.

The public P3 battery board documentation identifies an MSP430 MCU. That is
evidence for a likely architecture family, not proof that either extracted
module maps directly to the specific photographed MSP430G2755 board revision.
The module sizes exceed that chip's commonly documented 16 KiB flash capacity,
so the target chip, image layout, and mapping need reconciliation before
assigning addresses.

No new firmware evidence justifies changing the Protocol Analyzer's
`docs/protocol.md`; it remains unchanged. The included `captures/p3-1.sr`
baseline is validated by the analyzer integration test. No firmware-to-capture
routine or payload correlation was established here. This report supersedes the
capture-inventory paragraph in the earlier preliminary `research-report.md`,
which predates the Protocol Analyzer's successful decode of `p3-1.sr`.

## Reproducibility

From the repository root:

```sh
python3 scripts/inspect_modules.py \
  --research-dir /path/to/phantom3-battery-research
```

This writes
`analysis/outputs/phase5-static-inventory.json` by default. Supply the path to
the private research directory containing the extracted modules. The script
uses only the Python standard library and does not modify module bytes. It
records metadata, sizes, SHA-256 hashes, executable-magic checks, long `0xFF`
runs, aligned word counts, candidate pattern locations, a known ASCII marker
location, and offsets/counts for shared aligned byte windows. It does not emit
raw firmware byte excerpts. Pattern and byte-window matches are unclassified;
they are not disassembly.

To select another output path:

```sh
python3 scripts/inspect_modules.py \
  --research-dir /path/to/phantom3-battery-research \
  --output analysis/outputs/phase5-static-inventory.json
```

## Module identity and byte observations

Values below were independently checked against the extracted module `.ini`
files and SHA-256 hashes. The machine-readable inventory is the reproducible
source for byte-offset counts.

| Module | Extractor description | Version | Size | SHA-256 |
|---|---|---:|---:|---|
| `m1100` | Battery controller 1 app | `01.08.0000` | 18,348 bytes (`0x47AC`) | `33b7fa843d3cb726d4cb623d9472232b402c657f12502eafbf52b8334ea26b5a` |
| `m1101` | Battery controller 2 app | `02.00.0033` | 23,034 bytes (`0x59FA`) | `92934af7da062de678d05d5e5aff0acea0f35e608e83968dc3c2613c790f805c` |

Both module metadata files report `encrypt_type=0`, matching the upstream
extractor's “unencrypted” classification. That describes the package metadata;
it is not a conclusion about other module versions or products.

Neither image starts with ELF, PE/MZ, or Intel HEX text magic. The upstream
`Firmware-m1100` wiki describes unencrypted uC firmware as a native binary
memory image with no ELF header, loaded at a chip-specific address. This
supports treating these files as raw images, but does not provide the load
address for either image.

### Candidate architecture

The P3 Battery Intelligent Board wiki identifies a TI MSP430 MCU on a documented
DJI0617 board variant. The firmware module pages describe `m1100` as battery
firmware and `m1101` as programming the battery microcontroller. Their bytes
also contain patterns compatible with MSP430 code, including `0x4030` words.
However, raw patterns alone are ambiguous, and the exact mapping from these
firmware versions to a particular board revision is not documented. **MSP430
is the leading architecture hypothesis, not a validated disassembly result.**

The P3 board page identifies an MSP430G2755 on one board revision; TI lists
16 KiB flash for that device. Both module files are larger than 16 KiB. This
does not by itself disprove an MSP430 target: the file might contain multiple
address regions, gaps, metadata, or target a different chip/revision. It does
mean a single contiguous G2755 flash mapping cannot be accepted without
additional evidence.

## Significant findings and confidence

“Disassembly” is explicitly unavailable below: this host has no MSP430-aware
decoder. File offsets must not be confused with processor addresses.

### m1100

| Field | Finding |
|---|---|
| Module / version | `m1100`, `01.08.0000` |
| File offsets | A data-like prefix occupies the initial bytes; code-like words appear by `0x0024`; long `0xFF` runs occur near the end (full offsets in JSON inventory). |
| Candidate memory address | **Unknown.** Package metadata has no load address. |
| Relevant disassembly | **Not available.** The apparent instructions have not been decoded with an MSP430 processor module. |
| Cross-references | **Not available.** No code analysis database or instruction-aware reference graph exists. |
| Supporting evidence | Extractor `.ini` reports battery controller 1 app, version `01.08.0000`, `encrypt_type=0`; P3 board documentation identifies an MSP430 MCU on one documented board variant. |
| Confidence | **High** for file identity/metadata; **medium** for MSP430-family hypothesis; **low/unresolved** for image layout and exact chip mapping. |

The final aligned word begins at file offset `0x47AA`. Without a justified
image base and processor-aware vector interpretation, it is **not** labeled as
a reset vector.
The large erased-looking regions are candidate padding/unused regions only.

### m1101

| Field | Finding |
|---|---|
| Module / version | `m1101`, `02.00.0033` |
| File offsets | The image contains the ASCII marker `PHANTOM3_DJIBAT` at `0x58D4`. Near `0x59BC`, an aligned sequence contains repeated MSP430-looking words followed by 16-bit little-endian values; a final word occurs at `0x59F8`. |
| Candidate memory address | **Unknown.** No load address or validated address mapping is available. |
| Relevant disassembly | **Not available.** Aligned `0x4030` word patterns are recorded as candidates; interpretation as `MOV #imm,PC` stubs remains a hypothesis until decoded. |
| Cross-references | **Not available.** The apparent following words have not been validated as addresses or control-flow targets. |
| Supporting evidence | Extractor `.ini` reports battery controller 2 app, version `02.00.0033`, `encrypt_type=0`; upstream module wiki identifies `m1101` as a battery microcontroller module. |
| Confidence | **High** for file identity/metadata and marker presence; **medium-low** for the possible MSP430 jump-stub interpretation; **unresolved** for vectors, load address, and target MCU variant. |

The aligned `0x4030` pattern could represent MSP430 immediate-to-PC
instructions, but periodic words can also occur in data. No reset or
interrupt-vector claim is made from it.

## Comparison

The modules differ in size and version. The inventory script reports exact
shared 16-byte windows at even file offsets, but byte equality does not establish
shared functions: repeated data, constants, and instruction boundaries are not
resolved. No shared routines or architectural differences can be claimed
without a processor-aware comparison at confirmed image mappings.

## Requested routine survey

No candidate was elevated to a routine identification in this pass. In
particular, no evidence-quality findings were established for UART setup/RX/TX,
packet framing, CRC, command dispatch, SMBus, voltage/current/temperature
acquisition, telemetry serialization, protection, or fault reporting.

Searching for protocol constants or a byte sequence in isolation would not
satisfy the required evidence standard. Such routines need coherent control
flow, instruction boundaries, references to relevant peripherals/data, and
ideally independent correlation to the experimental capture or documented MCU
register map.

## Ghidra and headless-analysis blocker

Environment inspected on macOS 27.0.1:

- `ghidra`, `analyzeHeadless`, `msp430-elf-objdump`, `msp430-objdump`,
  `radare2`, and `rizin` are not on `PATH`.
- `java -version` and `/usr/libexec/java_home -V` report that no Java runtime
  is installed.
- The available `/usr/bin/objdump` is the host tool and is not an MSP430
  processor-aware disassembler.
- Homebrew reports Ghidra 12.2 available and `openjdk@25` as its required
  dependency. Nothing was installed during this analysis.
- Ghidra's upstream source includes `TI_MSP430` and `TI_MSP430X` processor
  definitions. Its current language IDs include
  `TI_MSP430:LE:16:default` and `TI_MSP430X:LE:32:default`.
- Ghidra's upstream Headless Analyzer supports importing raw binaries with the
  `BinaryLoader`, setting a base address, selecting `-processor`, and running
  analysis/scripts without the GUI.

### Installation

The least-friction macOS setup from Homebrew is:

```sh
brew install ghidra
java -version
brew info ghidra
```

Homebrew's current Ghidra formula installs the required `openjdk@25`
dependency. Confirm the Java major version and Ghidra's installed directory
before using `analyzeHeadless`.

### Address/configuration requirement

The raw files do not carry a load address. Do not treat `-loader-baseAddr 0` or
any address inferred only from a trailing word as the real mapping. First
establish image layout from trusted device documentation, a matching linker/map
artifact, a validated reset/vector table, or a Ghidra analysis whose entry and
references are independently checked against a documented target memory map.

Once the processor and base address are established, a reproducible headless
import can use this template (replace `<verified-base-without-0x>` only with
evidence-backed mapping; the headless option expects a hex value without a
leading `0x`):

```sh
GHIDRA_HOME="$(brew --prefix ghidra)/libexec"
"$GHIDRA_HOME/support/analyzeHeadless" \
  analysis/ghidra-projects LazarusMsp430 \
  -import /path/to/phantom3-battery-research/extracted/P3S_FW_V01.10.0090_m1100.bin \
  -loader BinaryLoader \
  -loader-baseAddr <verified-base-without-0x> \
  -processor TI_MSP430:LE:16:default
```

Repeat as a separate import/project for `m1101`. Use `TI_MSP430X:LE:32:default`
only if evidence establishes MSP430X rather than classic MSP430. Keep generated
Ghidra databases under `outputs/`; do not modify or replace the extracted
firmware. Before assigning functions, verify decode coverage, branch target
validity, vector candidates, references to code/data, and peripheral addresses
against the applicable TI device memory map.

## Protocol documentation cross-check

The current Protocol Analyzer documentation states the observed `p3-1.sr`
framing, CRC, and command-count baseline and explicitly avoids assigning unknown
payload semantics. This firmware pass has not independently confirmed
additional protocol fields or linked routines to those commands. Therefore
`docs/protocol.md` is unchanged.

## Sources

- Existing extracted package and checksums: the local extraction metadata and
  research report, which are intentionally kept outside this repository.
- [Firmware-m1100 wiki](https://github.com/o-gs/dji-firmware-tools/wiki/Firmware-m1100)
  — raw memory-image description, module target history, and interface notes.
- [Firmware-m1101 wiki](https://github.com/o-gs/dji-firmware-tools/wiki/Firmware-m1101)
  — battery microcontroller target and version/package mapping.
- [P3 Battery Intelligent Board wiki](https://github.com/o-gs/dji-firmware-tools/wiki/P3-Battery-Intelligent-board)
  — documented MSP430 board component and battery UART/SMBus separation.
- [TI MSP430G2755 product page](https://www.ti.com/product/MSP430G2755)
  — device-family memory and peripheral documentation.
- [Ghidra 12.2 release](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.2_build).
- [Ghidra MSP430 language definitions](https://github.com/NationalSecurityAgency/ghidra/tree/Ghidra_12.2_build/Ghidra/Processors/TI_MSP430/data/languages).
- [Ghidra headless analyzer documentation](https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/RuntimeScripts/support/analyzeHeadlessREADME.md).
- [Homebrew Ghidra formula](https://formulae.brew.sh/formula/ghidra) — current
  Ghidra formula and JDK dependency.
