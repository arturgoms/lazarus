#!/usr/bin/env python3
"""Inventory extracted firmware modules without interpreting instructions."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

MODULES = {
    "m1100": "P3S_FW_V01.10.0090_m1100.bin",
    "m1101": "P3S_FW_V01.10.0090_m1101.bin",
}
METADATA_FIELDS = ("target", "version", "encrypt_type", "splvalue", "reserved2")


def parse_metadata(path: Path) -> dict[str, str]:
    """Read selected scalar values from the extractor's adjacent INI file."""
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        if key in METADATA_FIELDS:
            values[key] = value
    return values


def find_runs(data: bytes, value: int, minimum_length: int) -> list[dict[str, int]]:
    """Return file-offset ranges for runs of a repeated byte."""
    runs: list[dict[str, int]] = []
    cursor = 0
    while cursor < len(data):
        if data[cursor] != value:
            cursor += 1
            continue
        end = cursor + 1
        while end < len(data) and data[end] == value:
            end += 1
        if end - cursor >= minimum_length:
            runs.append(
                {
                    "start_offset": cursor,
                    "end_offset_exclusive": end,
                    "length": end - cursor,
                }
            )
        cursor = end
    return runs


def find_mov_immediate_pc_candidates(data: bytes) -> list[dict[str, int]]:
    """Find aligned MSP430-looking 0x4030 words and following little-endian words."""
    candidates: list[dict[str, int]] = []
    for offset in range(0, len(data) - 3, 2):
        if data[offset : offset + 2] != b"\x30\x40":
            continue
        candidates.append(
            {
                "file_offset": offset,
            }
        )
    return candidates


def find_ascii_marker(data: bytes, marker: bytes) -> list[int]:
    """Return all offsets at which a supplied research marker occurs."""
    offsets = []
    start = 0
    while (offset := data.find(marker, start)) >= 0:
        offsets.append(offset)
        start = offset + 1
    return offsets


def summarize_module(research_dir: Path, module: str, filename: str) -> dict[str, Any]:
    """Summarize a firmware module using reproducible byte-level observations."""
    binary_path = research_dir / "extracted" / filename
    metadata_path = binary_path.with_suffix(".ini")
    data = binary_path.read_bytes()
    aligned_words = [
        int.from_bytes(data[offset : offset + 2], "little")
        for offset in range(0, len(data) - 1, 2)
    ]
    ascii_marker = b"PHANTOM3_DJIBAT"

    return {
        "module": module,
        "filename": filename,
        "metadata_filename": metadata_path.name,
        "metadata": parse_metadata(metadata_path),
        "file_size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "standard_executable_magic": {
            "elf": data.startswith(b"\x7fELF"),
            "pe_mz": data.startswith(b"MZ"),
            "intel_hex_text": data.lstrip().startswith(b":"),
        },
        "aligned_little_endian_words": {
            "word_count": len(aligned_words),
        },
        "ff_runs_minimum_16_bytes": find_runs(data, 0xFF, 16),
        "msp430_mov_immediate_pc_byte_pattern_candidates": {
            "pattern": "30 40 followed by a 16-bit little-endian word",
            "count": len(find_mov_immediate_pc_candidates(data)),
            "last_24": find_mov_immediate_pc_candidates(data)[-24:],
            "interpretation": (
                "candidate byte-pattern search only; not a disassembly or proof "
                "that matches are code"
            ),
        },
        "phantom3_djibat_ascii_marker_offsets": find_ascii_marker(data, ascii_marker),
    }


def common_exact_windows(
    left_path: Path, right_path: Path, window_size: int = 16
) -> dict[str, Any]:
    """Count shared exact byte windows without assigning function semantics."""
    left = left_path.read_bytes()
    right = right_path.read_bytes()
    right_windows: dict[bytes, list[int]] = {}
    for offset in range(0, len(right) - window_size + 1, 2):
        window = right[offset : offset + window_size]
        right_windows.setdefault(window, []).append(offset)

    matches = []
    for left_offset in range(0, len(left) - window_size + 1, 2):
        window = left[left_offset : left_offset + window_size]
        if window == b"\xff" * window_size:
            continue
        for right_offset in right_windows.get(window, []):
            matches.append(
                {
                    "left_file_offset": left_offset,
                    "right_file_offset": right_offset,
                }
            )
    return {
        "window_size_bytes": window_size,
        "aligned_step_bytes": 2,
        "shared_exact_window_occurrences": len(matches),
        "first_100_matches": matches[:100],
        "interpretation": (
            "byte identity only; repeated data and instruction boundaries are "
            "not resolved"
        ),
    }


def build_inventory(research_dir: Path) -> dict[str, Any]:
    """Build the JSON inventory for the two extracted target modules."""
    modules = {
        module: summarize_module(research_dir, module, filename)
        for module, filename in MODULES.items()
    }
    return {
        "analysis_scope": "offline byte-level inventory; no processor disassembly",
        "research_directory": research_dir.name,
        "modules": modules,
        "pairwise_comparison": common_exact_windows(
            research_dir / "extracted" / MODULES["m1100"],
            research_dir / "extracted" / MODULES["m1101"],
        ),
    }


def main() -> int:
    """Write the reproducible JSON inventory and print its destination."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--research-dir",
        type=Path,
        required=True,
        help="existing phantom3-battery research directory",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1]
        / "analysis"
        / "outputs"
        / "phase5-static-inventory.json",
        help="output JSON path (default: analysis/outputs/phase5-static-inventory.json)",
    )
    args = parser.parse_args()

    research_dir = args.research_dir.resolve()
    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    inventory = build_inventory(research_dir)
    output.write_text(
        json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
