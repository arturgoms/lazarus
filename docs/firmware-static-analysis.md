# Phase 5.1 — Firmware architecture and memory mapping

**Status:** Ghidra headless analysis completed; exact MCU and image layout remain unresolved
**Scope:** extracted `m1100` and `m1101` from package `P3S_FW_V01.10.0090`
**Analysis mode:** offline and read-only; no firmware modification, flashing, hardware communication, or packet transmission

## Executive summary

The local archive and extractor log identify the package as **P3S**. The
upstream firmware catalog lists this exact package and DJI download URL under
**Phantom 3 Advanced**. The extracted module sizes and SHA-256 hashes match the
checked-in inventory.

Ghidra 12.2 headless analysis decodes both files under classic MSP430 with
end-anchored 16-bit mappings, but the evidence differs: `m1101`'s candidate
reset vector at file offset `0x59F8` points to decoded code at address `0xD58C`;
`m1100`'s candidate reset vector at `0x47AA` points to `0x8020`, outside the
mapped image. Disabling Ghidra's entry-point analyzer leaves both images with
zero decoded instructions. The decoded target depends on analysis seeded from
generic entry points and cannot independently validate the image base.

Neither complete image fits in the MSP430G2755's documented 16 KiB flash. A
whole-image placement at `0xC000` overflows the 16-bit address space; the
end-anchored mappings begin below the documented flash range. MSP430X imports
at `0xC000` yield no decoded instructions. Classic MSP430 is the leading
architecture hypothesis, but neither the exact MCU nor a complete physical
memory layout is established. No routine or protocol semantics are assigned.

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

The Ghidra exporter records the tool's decoded listing without creating
instructions or functions itself. Run it with a separately named project for
each candidate mapping, keeping project databases and reports outside version
control:

```sh
export JAVA_HOME="$(brew --prefix openjdk@25)/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:$PATH"
GHIDRA_HOME="$(brew --prefix ghidra)/libexec"
RESEARCH_DIR=/path/to/phantom3-battery-research/extracted
PROJECTS=/path/to/ghidra-projects
EVIDENCE=/path/to/ghidra-evidence

"$GHIDRA_HOME/support/analyzeHeadless" "$PROJECTS" m1101_msp430_endanchored \
  -import "$RESEARCH_DIR/P3S_FW_V01.10.0090_m1101.bin" \
  -loader BinaryLoader -loader-baseAddr A606 \
  -processor TI_MSP430:LE:16:default \
  -scriptPath scripts/ghidra \
  -postScript ExportMsp430Evidence.java "$EVIDENCE/m1101-msp430-a606" \
  -analysisTimeoutPerFile 180 -max-cpu 2
```

Repeat using separate project names and output directories for the candidates
in the mapping table below. Substitute `m1100` and base `B854` for its
end-anchored run. `-loader-baseAddr` is hexadecimal without `0x`. The script
exports `program.txt` and four comma-separated files: `vectors.csv`,
`instructions.csv`, `functions.csv`, and `references.csv`.
File offsets are relative to the imported block start; only
the input image is used. No output contains raw firmware byte excerpts.

## Provenance, module identity, and byte observations

Values below were independently checked against the extracted module `.ini`
files and SHA-256 hashes. The machine-readable inventory is the reproducible
source for byte-offset counts.

The private original ZIP is named
`P3S_FW_V01.10.0090.zip` (SHA-256
`d03f6c16570428533832fdb862367414908e43631bcee941a021080ebe5aee43`). The
extracted package binary SHA-256 is
`172f204d84f39328ab8f2c2b630d001b96e250267db49e112d19378fce73aabc`. Its
extracted package header (`P3S_FW_V01.10.0090_head.ini`) reports `model=P3S`,
manufacturer `DJI`, package version `01.10.0090`, and timestamp
`2016-11-07 13:05:05`. The local `dji_xv4_fwcon.py` extraction log independently
records the container header model as `P3S` and identifies modules `m1100` and
`m1101` as battery-controller applications. The public firmware catalog maps
the exact ZIP to Phantom 3 Advanced and records its
[DJI download URL](https://dl.djicdn.com/downloads/phantom_3/P3S_FW_V01.10.0090.zip).
The reported aircraft label `W322B` matches the Phantom 3 Advanced designation
in the Anatel certification record. The package and reported label point to
the same aircraft family. The firmware installed on the aircraft and the
battery board revision remain unverified.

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
firmware and `m1101` as programming the battery microcontroller. The board
identification and compatible byte patterns support classic MSP430 as the
leading architecture hypothesis. Ghidra's default analysis uses generic
vector slots as code pointers, so the listing cannot independently validate
those slots or the mapping.

The P3 board page identifies an MSP430G2755 on one board revision; TI lists
16 KiB flash for that device. Both module files are larger than 16 KiB. This
does not disprove an MSP430 family target. It does reject placing either whole
file contiguously in the G2755 flash range `0xC000`–`0xFFFF`. A prefix, multiple
regions, gaps, or a different chip/revision remain possible but unverified.

## Significant findings and confidence

The address values below are conditional on the stated Ghidra mapping. They are
not asserted as physical addresses. Ghidra auto-analysis results are useful
evidence, but plausible instructions and references do not prove semantic
correctness.

### m1100

| Field | Finding |
|---|---|
| Module / version | `m1100`, `01.08.0000` |
| File offsets | A data-like prefix occupies the initial bytes; code-like words appear by `0x0024`; long `0xFF` runs occur near the end (full offsets in JSON inventory). |
| Candidate mapping | End-anchored classic MSP430: base `0xB854`; imported range `0xB854`–`0xFFFF`. This is an analysis hypothesis, not a verified base. |
| Ghidra output | 403 decoded instructions (1,440 instruction bytes), 6 auto-created functions (1 has no decoded instructions); 288 references, 117 into the imported image, 90 ending on a decoded instruction. Of 93 branch references, 73 target decoded instruction starts. |
| Reset-vector candidate | Address `0xFFFE`, file offset `0x47AA`, stored word `0x8020`. The target is outside the imported image and has no decoded instruction. This is evidence **against** this complete-image/end-anchored mapping as a valid reset layout. |
| Other vector observations | Under this mapping, Ghidra's generic entry symbols at `0xFFEE` and `0xFFE4` contain `0xC110` and `0xC28E`, both decoded instruction starts. These do not repair the invalid reset candidate or prove a G2755 vector table. |
| Confidence | **High** for artifact identity and hashes; **medium** for classic MSP430-family compatibility; **low** for this image mapping; **unresolved** for exact MCU and physical layout. |

Ghidra's generic MSP430 processor specification labels `0xFFFE` as `RESET`.
Under the end-anchored test mapping the word there is `0x8020`, which falls
outside the imported file. The label is processor-spec metadata, not
device-specific validation. The large erased-looking regions remain
candidate padding/unused regions only.

### m1101

| Field | Finding |
|---|---|
| Module / version | `m1101`, `02.00.0033` |
| File offsets | The image contains the ASCII marker `PHANTOM3_DJIBAT` at `0x58D4`. Near `0x59BC`, an aligned sequence contains repeated MSP430-looking words followed by 16-bit little-endian values; a final word occurs at `0x59F8`. |
| Candidate mapping | End-anchored classic MSP430: base `0xA606`; imported range `0xA606`–`0xFFFF`. This is not a verified physical base. |
| Ghidra output | 147 decoded instructions (528 instruction bytes), 7 auto-created functions (3 have no decoded body instructions); 120 references, 58 into the imported image, 40 ending on a decoded instruction. Of 45 branch references, 36 target decoded instruction starts. |
| Reset-vector candidate | Address `0xFFFE`, file offset `0x59F8`, stored word `0xD58C`. It points inside the image. Default analysis decodes a `BIT.W` instruction at file offset `0x2F86`; the control run leaves the target undecoded. |
| Other vector observations | The MSP430 language's generic entry symbols include several words targeting decoded instruction starts. Near the end, `0x4030` alternates with pointer-like words such as `0xD7B4`; `0x4030` itself is outside the image. This pattern is not classified as code or an MCU vector table. |
| Confidence | **High** for artifact identity and hashes; **medium** for classic MSP430 compatibility; **low** for the reset interpretation; **unresolved** for exact chip and physical image segmentation. |

Examples from the generic vector slots under the end-anchored mapping:

| Generic slot | File offset | Stored word / candidate target | Ghidra target status |
|---:|---:|---:|---|
| `0xFFFC` | `0x59F6` | `0xD7B4` | In image; decoded instruction start |
| `0xFFF8` | `0x59F2` | `0xD7B4` | In image; decoded instruction start |
| `0xFFE0` | `0x59DA` | `0xC578` | In image; decoded instruction start |
| `0xFFDC` | `0x59D6` | `0xA87E` | In image; decoded instruction start |
| `0xFFC0` | `0x59BA` | `0x0000` | Outside image |

These are **candidate vector-like words**, not confirmed interrupt vectors.
The device-specific vector map is not available, and generic Ghidra symbols
alone cannot establish which slots the target MCU implements.

The repeated `0x4030` words near the file end decode as candidate vector values
outside the imported image under this mapping. They may be instructions, table
contents, or other data; no routine or interrupt-vector meaning is assigned.

## Comparison

| Observation | `m1100` | `m1101` |
|---|---|---|
| Extracted length | `0x47AC` (18,348 bytes) | `0x59FA` (23,034 bytes) |
| Whole-file end-anchored base | `0xB854` | `0xA606` |
| Ghidra classic MSP430 decode | 403 instructions, 6 functions (1 with no decoded instructions) | 147 instructions, 7 functions (3 with no decoded instructions) |
| Reset candidate at `0xFFFE` | `0x8020`, outside image | `0xD58C`, inside image at a decoded instruction |
| G2755 16 KiB flash excess | `0x7AC` (1,964 bytes) | `0x19FA` (6,650 bytes) |

Both analyses used the same Ghidra version, language, raw-binary loader, default
analysis, and end-at-`0xFFFF` hypothesis. The differences are conditional on
that mapping and the generic entry-point analysis. Only the `m1101` word at
`0xFFFE` points inside its imported image. `m1100` has more decoded code and
internal references in the default run. Shared routines and MCU models remain
unverified.

The generic Ghidra MSP430 processor specification defines 32 external entry
symbols from `0xFFC0` through `0xFFFE`, and generic peripheral symbols. Those
symbols are language defaults, not a G2755 device memory map. They were not
treated as proof that every address is a real interrupt vector or that a
reference to a generic peripheral name identifies a routine.

### Memory-mapping hypotheses

| Hypothesis | Tested result | Assessment |
|---|---|---|
| Whole image at offset/base `0x0000` | Classic MSP430 auto-analysis decoded 7 instructions for `m1100` and 3 for `m1101`; no in-image generic vector table or functions. | **Rejected as a physical mapping.** Kept only as an offset-coordinate comparison; no load-address evidence supports zero. |
| Whole image end-anchored at `0xFFFF` | `m1100` base `0xB854`; `m1101` base `0xA606`. Results and reset candidates are detailed above. | **Hypothesis only.** Both bases start below G2755 flash at `0xC000`. The word at the generic reset slot points inside the image only for `m1101`. |
| Whole image at G2755 flash base `0xC000`, classic MSP430 | Ghidra rejects both imports with 16-bit address overflow (`0xC000 + size - 1` exceeds `0xFFFF`). | **Rejected** for either complete image on a 16-bit address space. |
| Whole image at `0xC000`, MSP430X | Both imports span above `0xFFFF`; Ghidra auto-analysis decoded 0 instructions and created 0 functions. | **Not supported by these results.** No independent evidence establishes MSP430X, and this candidate did not provide a useful entry/vector mapping. |
| Only the final 16 KiB at `0xC000` | Algebraically equivalent to the end-anchored mapping for addresses `0xC000`–`0xFFFF`; it would omit `0x7AC` bytes of `m1100` or `0x19FA` bytes of `m1101`. No segment table or trusted split boundary identifies those prefixes as non-flash. | **Unresolved segmentation hypothesis**, not an accepted mapping. No derived firmware slice was created. |

The size discrepancy is therefore not resolved by assigning the entire binary
to MSP430G2755 flash. The lengths alone do not establish whether the files
contain a prefix, multiple regions, gaps, a different target, or a different
board revision. A device-specific linker/map artifact or trusted package
segmentation evidence is still required.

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

## Ghidra analysis configuration and limitations

Verified on macOS 27.0.1:

- Homebrew Ghidra **12.2** (`/opt/homebrew/opt/ghidra/libexec`).
- Homebrew OpenJDK **25.0.5.1**. `/usr/bin/java` did not locate the runtime
  without `JAVA_HOME`; setting it to Homebrew's JDK makes headless analysis run.
- `support/analyzeHeadless` is present and operational.
- Installed processor definitions include `TI_MSP430:LE:16:default` and
  `TI_MSP430X:LE:32:default` in
  `Ghidra/Processors/TI_MSP430/data/languages/TI_MSP430.ldefs`.
- Ghidra's generic processor spec contains MSP430 instruction/operand defaults,
  general-purpose peripheral symbols, and vector symbols. It is not the
  MSP430G2755 device memory map.

For each run, the configuration was `BinaryLoader`, the stated `-processor` and
`-loader-baseAddr`, Ghidra's default auto-analysis,
`-analysisTimeoutPerFile 180`, `-max-cpu 2`, and the read-only post-script
`scripts/ghidra/ExportMsp430Evidence.java`. The script only exports the listing
and metadata produced by Ghidra. It does not force disassembly, create functions,
or write to the firmware. Trial projects and evidence outputs were kept under a
temporary directory and are not committed.

To reproduce the candidate comparisons, use a fresh project name and output
directory for each pair:

```sh
mkdir -p "$PROJECTS" "$EVIDENCE"

run_trial() {
  module="$1"
  base="$2"
  processor="$3"
  label="$4"
  shift 4
  "$GHIDRA_HOME/support/analyzeHeadless" "$PROJECTS" "$label" \
    -import "$RESEARCH_DIR/P3S_FW_V01.10.0090_${module}.bin" \
    -loader BinaryLoader -loader-baseAddr "$base" \
    -processor "$processor" \
    -scriptPath scripts/ghidra \
    "$@" \
    -postScript ExportMsp430Evidence.java "$EVIDENCE/$label" \
    -analysisTimeoutPerFile 180 -max-cpu 2
}

run_trial m1100 B854 TI_MSP430:LE:16:default m1100-end-anchored
run_trial m1101 A606 TI_MSP430:LE:16:default m1101-end-anchored
run_trial m1100 0 TI_MSP430:LE:16:default m1100-offset-zero
run_trial m1101 0 TI_MSP430:LE:16:default m1101-offset-zero
run_trial m1100 C000 TI_MSP430X:LE:32:default m1100-msp430x-c000
run_trial m1101 C000 TI_MSP430X:LE:32:default m1101-msp430x-c000
run_trial m1100 B854 TI_MSP430:LE:16:default m1100-control \
  -preScript DisableEntryPointAnalysis.java
run_trial m1101 A606 TI_MSP430:LE:16:default m1101-control \
  -preScript DisableEntryPointAnalysis.java
```

The full classic-MSP430 imports at `C000` were also attempted; both fail because
the complete image exceeds the processor's 16-bit address space. Ghidra's
process can return status zero while reporting `Import failed`, so inspect the
log for `Import succeeded`, `Analysis succeeded`, and `Evidence exported to`
before using a run's output.

The control runs keep the mappings and symbols and disable only
`Disassemble Entry Points` before auto-analysis. Both produce zero instructions
and zero functions. The `m1101` word at `0xFFFE` still points inside the image,
but the target no longer has a decoded instruction. The default decode and
its branch/reference counts depend on generic entry-point seeding.
Initialization paths, routines, and device-specific register use remain open
questions. The MSP430X trial produced no decode paths from the tested settings,
leaving that architecture untested by independent entry points.

## Protocol documentation cross-check

The current Protocol Analyzer documentation states the observed `p3-1.sr`
framing, CRC, and command-count baseline and explicitly avoids assigning unknown
payload semantics. This firmware pass has not independently confirmed
additional protocol fields or linked routines to those commands. Therefore
`docs/protocol.md` is unchanged.

## Validation

- `PYTHONPATH=src python3 -m pytest -q` on Python 3.14.7: **38 passed**.
- `python3 -m compileall -q src tests scripts` and `git diff --check`: passed.
- Re-running `scripts/inspect_modules.py` to a temporary output produced JSON
  identical to `analysis/outputs/phase5-static-inventory.json`; both module
  SHA-256 values match the inventory.
- The capture regression artifact remains unchanged:
  `captures/p3-1.sr` SHA-256 is
  `eb279523f69d847df2974492e4f453021fc13fe6f1c83a64841de4afea9c653f`.
- Headless Ghidra successfully imported and exported evidence for both
  end-anchored classic-MSP430 candidates, both base-zero comparisons, and both
  MSP430X-at-`0xC000` candidates. The classic-MSP430-at-`0xC000` trials were
  rejected by Ghidra's 16-bit address-space bounds.
- Both end-anchored control runs exported the original vector words and
  reported zero instructions and zero functions.

## Sources

- Existing extracted package and checksums: the local extraction metadata and
  `outputs/extraction.log` in the private research directory, which are
  intentionally kept outside this repository.
- [Upstream firmware catalog](https://github.com/o-gs/dji-firmware-tools/blob/master/supported_firmwares_xv4.csv) — exact `P3S_FW_V01.10.0090.zip` entry and DJI URL under the Advanced archive.
- [Anatel certification record](https://fccid.io/ANATEL/05242-16-10020) — identifies `W322B` as Phantom 3 Advanced.
- [Ghidra entry-point analyzer](https://github.com/NationalSecurityAgency/ghidra/blob/Ghidra_12.2_build/Ghidra/Features/Base/src/main/java/ghidra/app/plugin/core/disassembler/EntryPointAnalyzer.java) — handling of language-defined code pointers.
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
- Installed generic processor spec:
  `Ghidra/Processors/TI_MSP430/data/languages/TI_MSP430.pspec`.
- [Ghidra headless analyzer documentation](https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/RuntimeScripts/support/analyzeHeadlessREADME.md).
- [Homebrew Ghidra formula](https://formulae.brew.sh/formula/ghidra) — current
  Ghidra formula and JDK dependency.
