"""Tests for Sigrok archive metadata and streaming sample blocks."""

from zipfile import ZipFile

import pytest

from p3battery_analyzer.capture import CaptureFormatError, SigrokArchive


def _write_sigrok(path, *, sample_rate="4 MHz", data=b"\x00\x04\x02\x01"):
    """Create a small version-2 Sigrok archive for reader tests."""
    metadata = f"""[global]
sigrok version=0.6.0

[device 1]
total probes=3
samplerate={sample_rate}
unitsize=1
probe1=D0
probe2=D1
probe3=D2
"""
    with ZipFile(path, "w") as archive:
        archive.writestr("version", "2")
        archive.writestr("metadata", metadata)
        archive.writestr("logic-1-1", data[:2])
        archive.writestr("logic-1-2", data[2:])


def test_reads_metadata_channels_and_ordered_blocks(tmp_path):
    """Metadata and split sample members are read in chronological order."""
    path = tmp_path / "tiny.sr"
    _write_sigrok(path)

    with SigrokArchive(path) as capture:
        assert capture.version == 2
        assert capture.sample_rate_hz == 4_000_000
        assert capture.channels == ("D0", "D1", "D2")
        assert capture.channel_bit("D2") == 2
        assert capture.sample_count == 4
        blocks = list(capture.iter_sample_blocks(block_size=3))

    assert [(block.start_sample, block.data) for block in blocks] == [
        (0, b"\x00\x04"),
        (2, b"\x02\x01"),
    ]


def test_rejects_unknown_channel(tmp_path):
    """Unknown probe labels fail with an actionable message."""
    path = tmp_path / "tiny.sr"
    _write_sigrok(path)

    with SigrokArchive(path) as capture:
        with pytest.raises(ValueError, match="available channels: D0, D1, D2"):
            capture.channel_bit("D7")


def test_rejects_unsupported_archive_version(tmp_path):
    """The reader reports unsupported archive layouts rather than guessing."""
    path = tmp_path / "unsupported.sr"
    with ZipFile(path, "w") as archive:
        archive.writestr("version", "1")
        archive.writestr("metadata", "[device 1]\n")

    with pytest.raises(CaptureFormatError, match="expected version 2"):
        SigrokArchive(path)
