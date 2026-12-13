"""Streaming reader for Sigrok version-2 logic archives."""

from __future__ import annotations

import configparser
import re
import zipfile
from pathlib import Path
from typing import Iterator

from .models import SampleBlock

_LOGIC_MEMBER = re.compile(r"logic-(\d+)(?:-(\d+))?$")
_SAMPLE_RATE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([kMGT]?Hz)\s*$", re.I)
_RATE_SCALE = {"hz": 1, "khz": 1_000, "mhz": 1_000_000, "ghz": 1_000_000_000}


class CaptureFormatError(ValueError):
    """Raised when a Sigrok archive is missing required logic metadata."""


class SigrokArchive:
    """Read metadata and packed digital samples from a Sigrok `.sr` ZIP."""

    def __init__(self, path: str | Path):
        """Open and validate the archive without decompressing sample data."""
        self.path = Path(path)
        try:
            self._archive = zipfile.ZipFile(self.path)
        except (OSError, zipfile.BadZipFile) as exc:
            raise CaptureFormatError(f"Cannot open Sigrok archive: {self.path}") from exc

        try:
            self.version = self._read_version()
            if self.version != 2:
                raise CaptureFormatError(
                    f"Unsupported Sigrok archive version {self.version}; expected version 2"
                )
            self._metadata = self._read_metadata()
            self.sample_rate_hz = self._parse_sample_rate()
            self.unitsize = self._parse_int("device 1", "unitsize")
            if self.unitsize != 1:
                raise CaptureFormatError(
                    f"Unsupported sample unit size {self.unitsize}; expected 1 byte"
                )
            self.probe_names = self._read_probe_names()
            self._logic_members = self._find_logic_members()
            if not self._logic_members:
                raise CaptureFormatError("Archive contains no device-1 logic sample members")
        except Exception:
            self._archive.close()
            raise

    def close(self) -> None:
        """Close the underlying ZIP archive."""
        self._archive.close()

    def __enter__(self) -> SigrokArchive:
        """Return this archive as a context manager."""
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        """Close the archive when leaving a context manager."""
        self.close()

    @property
    def channels(self) -> tuple[str, ...]:
        """Return the channel names in their packed-sample bit order."""
        return self.probe_names

    @property
    def sample_count(self) -> int:
        """Return the total number of device-1 sample bytes in the archive."""
        return sum(info.file_size for info in self._logic_members)

    def channel_bit(self, channel: str) -> int:
        """Return the packed bit index for a channel name."""
        try:
            return self.probe_names.index(channel)
        except ValueError as exc:
            available = ", ".join(self.probe_names)
            raise ValueError(
                f"Unknown channel {channel!r}; available channels: {available}"
            ) from exc

    def iter_sample_blocks(self, block_size: int = 1 << 20) -> Iterator[SampleBlock]:
        """Yield bounded sample blocks in chronological archive order."""
        if block_size <= 0:
            raise ValueError("block_size must be positive")

        absolute_sample = 0
        for info in self._logic_members:
            with self._archive.open(info) as member:
                while data := member.read(block_size):
                    yield SampleBlock(absolute_sample, data)
                    absolute_sample += len(data)

    def _read_version(self) -> int:
        """Parse the Sigrok archive format version marker."""
        try:
            marker = self._archive.read("version").decode("ascii").strip()
            return int(marker)
        except (KeyError, UnicodeDecodeError, ValueError) as exc:
            raise CaptureFormatError("Missing or invalid Sigrok version marker") from exc

    def _read_metadata(self) -> configparser.ConfigParser:
        """Load Sigrok metadata while preserving channel option names."""
        try:
            raw = self._archive.read("metadata").decode("utf-8")
        except (KeyError, UnicodeDecodeError) as exc:
            raise CaptureFormatError("Missing or invalid Sigrok metadata") from exc
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read_string(raw)
        except configparser.Error as exc:
            raise CaptureFormatError("Malformed Sigrok metadata") from exc
        return parser

    def _parse_sample_rate(self) -> int:
        """Read the device sample rate and convert it to samples per second."""
        value = self._metadata.get("device 1", "samplerate", fallback="")
        match = _SAMPLE_RATE.match(value)
        if not match:
            raise CaptureFormatError(f"Unsupported or missing sample rate: {value!r}")
        magnitude, unit = match.groups()
        return int(float(magnitude) * _RATE_SCALE[unit.lower()])

    def _parse_int(self, section: str, option: str) -> int:
        """Read a required integer metadata field."""
        try:
            return self._metadata.getint(section, option)
        except (configparser.Error, ValueError) as exc:
            raise CaptureFormatError(
                f"Missing or invalid metadata field [{section}] {option}"
            ) from exc

    def _read_probe_names(self) -> tuple[str, ...]:
        """Read probe labels and ensure the metadata is supported."""
        count = self._parse_int("device 1", "total probes")
        if not 1 <= count <= 8:
            raise CaptureFormatError(
                f"Unsupported probe count {count}; one-byte samples support 1..8"
            )
        names = tuple(
            self._metadata.get("device 1", f"probe{index}", fallback="")
            for index in range(1, count + 1)
        )
        if any(not name for name in names):
            raise CaptureFormatError("One or more probe labels are missing")
        return names

    def _find_logic_members(self) -> list[zipfile.ZipInfo]:
        """Find and naturally sort the logic sample chunks for device one."""
        members = []
        for info in self._archive.infolist():
            match = _LOGIC_MEMBER.fullmatch(info.filename)
            if match and int(match.group(1)) == 1:
                members.append((int(match.group(2) or 0), info))
        members.sort(key=lambda item: item[0])
        return [info for _, info in members]
