# Analysis artifacts and local inputs

This directory contains reviewed, non-binary analysis outputs intended for
version control. The checked-in `outputs/phase5-static-inventory.json` records
module metadata, hashes, and byte offsets; it does not contain raw firmware
bytes.

Keep source archives, extracted firmware, bundled extractor dependencies,
extraction logs, and Ghidra project databases outside this repository. Their
distribution rights or contents have not been established for publication.
The repository `.gitignore` excludes common raw artifact extensions and private
working directories as a safety net.

The inventory script requires the external directory holding the local
`extracted/` firmware files:

```sh
python scripts/inspect_modules.py \
  --research-dir /path/to/phantom3-battery-research \
  --output analysis/outputs/phase5-static-inventory.json
```

The capture regression test uses `captures/p3-1.sr`. Do not add other captures
unless their contents and sharing rights have been reviewed.
