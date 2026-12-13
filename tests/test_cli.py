"""CLI validation and export-safety regressions."""

from pathlib import Path
from zipfile import ZipFile

import pytest

from p3battery_analyzer.cli import main


def _write_capture(path: Path, *, sample_rate: str = "4 MHz") -> None:
    """Write a minimal Sigrok archive for command-line validation tests."""
    metadata = f"""[global]
sigrok version=0.6.0

[device 1]
total probes=1
samplerate={sample_rate}
unitsize=1
probe1=D0
"""
    with ZipFile(path, "w") as archive:
        archive.writestr("version", "2")
        archive.writestr("metadata", metadata)
        archive.writestr("logic-1", bytes(128))


def _analyze_args(capture: Path, *options: str) -> list[str]:
    """Build a minimal analyze command for CLI assertions."""
    return ["analyze", str(capture), "--channel", "D0", *options]


def test_rejects_export_path_that_is_input_capture(tmp_path, capsys):
    """An export cannot truncate the input capture itself."""
    capture = tmp_path / "input.sr"
    _write_capture(capture)
    original = capture.read_bytes()

    result = main(_analyze_args(capture, "--jsonl", str(capture)))

    assert result == 2
    assert capture.read_bytes() == original
    assert "conflicts with input capture" in capsys.readouterr().err


def test_rejects_hardlink_alias_to_input_capture(tmp_path, capsys):
    """Filesystem identity catches hard-link aliases, not just equal names."""
    capture = tmp_path / "input.sr"
    alias = tmp_path / "export.jsonl"
    _write_capture(capture)
    alias.hardlink_to(capture)
    original = capture.read_bytes()

    result = main(_analyze_args(capture, "--jsonl", str(alias)))

    assert result == 2
    assert capture.read_bytes() == original
    assert "conflicts with input capture" in capsys.readouterr().err


def test_rejects_conflicting_export_paths_through_symlink(tmp_path, capsys):
    """JSONL and CSV destinations cannot alias through a symlink."""
    capture = tmp_path / "input.sr"
    jsonl = tmp_path / "export.jsonl"
    csv_alias = tmp_path / "export.csv"
    _write_capture(capture)
    jsonl.write_text("preserve", encoding="utf-8")
    csv_alias.symlink_to(jsonl)

    result = main(
        _analyze_args(capture, "--jsonl", str(jsonl), "--csv", str(csv_alias))
    )

    assert result == 2
    assert jsonl.read_text(encoding="utf-8") == "preserve"
    assert "refer to the same file" in capsys.readouterr().err


def test_validates_capture_before_opening_export(tmp_path, capsys):
    """Invalid channel input leaves a pre-existing export untouched."""
    capture = tmp_path / "input.sr"
    output = tmp_path / "frames.jsonl"
    _write_capture(capture)
    output.write_text("preserve", encoding="utf-8")

    result = main(
        ["analyze", str(capture), "--channel", "missing", "--jsonl", str(output)]
    )

    assert result == 2
    assert output.read_text(encoding="utf-8") == "preserve"
    assert "Unknown channel" in capsys.readouterr().err


def test_rejects_invalid_archive_before_opening_export(tmp_path, capsys):
    """An unreadable capture cannot truncate an existing export."""
    capture = tmp_path / "invalid.sr"
    output = tmp_path / "frames.jsonl"
    capture.write_bytes(b"not a Sigrok archive")
    output.write_text("preserve", encoding="utf-8")

    result = main(_analyze_args(capture, "--jsonl", str(output)))

    assert result == 2
    assert output.read_text(encoding="utf-8") == "preserve"
    assert "Cannot open Sigrok archive" in capsys.readouterr().err


def test_rejects_undersampled_capture_before_creating_export(tmp_path, capsys):
    """An invalid sampling ratio fails before an export file is created."""
    capture = tmp_path / "input.sr"
    output = tmp_path / "frames.jsonl"
    _write_capture(capture, sample_rate="1 kHz")

    result = main(
        [
            "analyze",
            str(capture),
            "--channel",
            "D0",
            "--baud",
            "600",
            "--jsonl",
            str(output),
        ]
    )

    assert result == 2
    assert not output.exists()
    assert "at least 2 samples per UART bit" in capsys.readouterr().err


def test_rejects_nonpositive_block_size_before_creating_export(tmp_path, capsys):
    """Invalid analysis options fail before output creation."""
    capture = tmp_path / "input.sr"
    output = tmp_path / "frames.jsonl"
    _write_capture(capture)

    result = main(
        [
            "analyze",
            str(capture),
            "--channel",
            "D0",
            "--block-size",
            "0",
            "--jsonl",
            str(output),
        ]
    )

    assert result == 2
    assert not output.exists()
    assert "block_size must be positive" in capsys.readouterr().err


def test_argparse_reports_missing_required_arguments():
    """Malformed CLI invocations use argparse's nonzero error status."""
    with pytest.raises(SystemExit) as error:
        main(["analyze"])

    assert error.value.code == 2
