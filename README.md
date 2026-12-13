# Lazarus

Lazarus aims to develop an open-source intelligent battery for the DJI Phantom 3
Advanced. The preferred build would require purchasing only the cells and reuse
suitable hardware where it can meet the pack's protection and telemetry
requirements. The pack design and parts list are still research goals.

The repository currently contains offline analysis tools and research notes.
The analyzer reads Sigrok captures to characterize the aircraft's battery UART
traffic.

## Install

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
```

## Analyze a capture

The reviewed `p3-1.sr` capture is in `captures/`:

```sh
p3-battery-analyzer inspect captures/p3-1.sr
p3-battery-analyzer analyze captures/p3-1.sr --channel D2 \
  --jsonl /path/to/frames.jsonl --csv /path/to/frames.csv
```

The UART defaults to 115200 baud, 8N1, idle-high. Select the channel explicitly;
use `--baud` to override the rate or `--invert` for inverted logic.

## Tests

```sh
python -m pytest
```

Unit and synthetic UART/protocol tests need no research artifacts. The real
capture regression test uses `captures/p3-1.sr` when present and skips otherwise.
To run it against a different local capture:

```sh
P3_CAPTURE_PATH=/path/to/capture.sr \
  python -m pytest tests/test_capture_integration.py
```

## Firmware inventory

The inventory script expects extracted firmware files to remain outside this
repository:

```sh
python scripts/inspect_modules.py \
  --research-dir /path/to/phantom3-battery-research \
  --output analysis/outputs/phase5-static-inventory.json
```

See [protocol notes](docs/protocol.md), [research provenance](docs/research.md),
[hardware scope](docs/hardware.md), [safety boundaries](docs/safety.md),
[firmware static analysis](docs/firmware-static-analysis.md), and the
[analysis data policy](analysis/README.md).

## Data and licensing

The included capture is used for offline regression and documentation. Do not
add proprietary firmware archives or extracted firmware, the historical adapter
sketch, bundled dependencies, or Ghidra project databases. Their provenance
and sharing terms are not established for redistribution. No license has been
selected for this repository yet; choose one before public distribution.
