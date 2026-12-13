"""JSONL and CSV export for CRC-valid frames."""

from __future__ import annotations

import csv
import json
from typing import TextIO

from .models import Frame


class JSONLFrameWriter:
    """Write one JSON object per valid protocol frame."""

    def __init__(self, output: TextIO):
        """Create a JSONL writer around an open text stream."""
        self._output = output

    def write(self, frame: Frame) -> None:
        """Write a frame while keeping payload bytes uninterpreted."""
        record = {
            "timestamp_seconds": frame.timestamp_seconds,
            "sample_index": frame.start_sample,
            "channel": frame.channel,
            "protocol_version": frame.protocol_version,
            "command_id": frame.command_id,
            "total_length": frame.total_length,
            "payload_hex": frame.payload.hex(),
            "raw_hex": frame.raw.hex(),
            "crc_valid": True,
        }
        self._output.write(json.dumps(record, separators=(",", ":")) + "\n")


class CSVFrameWriter:
    """Write frame fields and raw bytes as a CSV row."""

    def __init__(self, output: TextIO):
        """Write a CSV header to an open text stream."""
        self._writer = csv.writer(output)
        self._writer.writerow(
            (
                "timestamp_seconds",
                "sample_index",
                "channel",
                "protocol_version",
                "command_id",
                "total_length",
                "payload_hex",
                "raw_hex",
                "crc_valid",
            )
        )

    def write(self, frame: Frame) -> None:
        """Write one CRC-valid frame without interpreting its payload."""
        self._writer.writerow(
            (
                frame.timestamp_seconds,
                frame.start_sample,
                frame.channel,
                frame.protocol_version,
                frame.command_id,
                frame.total_length,
                frame.payload.hex(),
                frame.raw.hex(),
                True,
            )
        )
