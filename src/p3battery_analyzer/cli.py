"""Command-line interface for offline capture inspection and analysis."""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from .analysis import (
    CaptureComparison,
    CaptureSummary,
    analyze_capture,
    compare_captures,
)
from .capture import CaptureFormatError, SigrokArchive
from .uart import DEFAULT_BAUD_RATE, validate_uart_config


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""
    parser = argparse.ArgumentParser(
        prog="p3-battery-analyzer",
        description="Analyze Phantom 3 battery UART captures offline.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    inspect = commands.add_parser("inspect", help="show archive metadata and channels")
    inspect.add_argument("capture", type=Path)

    analyze = commands.add_parser("analyze", help="decode and summarize one capture")
    analyze.add_argument("capture", type=Path)
    _add_uart_options(analyze)
    analyze.add_argument("--jsonl", type=Path, help="write valid frames as JSONL")
    analyze.add_argument("--csv", type=Path, help="write valid frames as CSV")
    analyze.add_argument(
        "--block-size", type=int, default=1 << 20, help="sample read size (default: 1 MiB)"
    )

    compare = commands.add_parser("compare", help="compare two or more captures")
    compare.add_argument("captures", nargs="+", type=Path)
    _add_uart_options(compare)
    compare.add_argument(
        "--block-size", type=int, default=1 << 20, help="sample read size (default: 1 MiB)"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the selected command and return a process exit status."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            _inspect(args.capture)
        elif args.command == "analyze":
            _analyze(args)
        elif args.command == "compare":
            if len(args.captures) < 2:
                parser.error("compare requires at least two capture paths")
            _compare(args)
    except (OSError, ValueError, CaptureFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def _add_uart_options(parser: argparse.ArgumentParser) -> None:
    """Add shared UART decoding arguments to a subcommand."""
    parser.add_argument("--channel", required=True, help="probe label carrying UART")
    parser.add_argument(
        "--baud",
        type=int,
        default=DEFAULT_BAUD_RATE,
        help=f"UART baud rate (default: {DEFAULT_BAUD_RATE})",
    )
    parser.add_argument(
        "--invert", action="store_true", help="invert the captured UART logic level"
    )


def _inspect(path: Path) -> None:
    """Print basic capture metadata as JSON."""
    with SigrokArchive(path) as capture:
        result = {
            "capture": str(path),
            "sigrok_archive_version": capture.version,
            "sample_rate_hz": capture.sample_rate_hz,
            "sample_count": capture.sample_count,
            "duration_seconds": capture.sample_count / capture.sample_rate_hz,
            "channels": [
                {"name": name, "bit_index": index}
                for index, name in enumerate(capture.channels)
            ],
        }
    print(json.dumps(result, indent=2))


def _analyze(args: argparse.Namespace) -> None:
    """Analyze one capture and print a JSON summary."""
    output_paths = [path for path in (args.jsonl, args.csv) if path is not None]
    _validate_export_paths([args.capture], output_paths)
    _validate_capture_input(args.capture, args.channel, args.baud, args.block_size)
    with ExitStack() as stack:
        jsonl_stream = (
            stack.enter_context(args.jsonl.open("w", encoding="utf-8"))
            if args.jsonl
            else None
        )
        csv_stream = (
            stack.enter_context(args.csv.open("w", encoding="utf-8", newline=""))
            if args.csv
            else None
        )
        summary, uart_stats, protocol_parser = analyze_capture(
            args.capture,
            channel=args.channel,
            baud_rate=args.baud,
            inverted=args.invert,
            block_size=args.block_size,
            jsonl_output=jsonl_stream,
            csv_output=csv_stream,
        )
    print(
        json.dumps(
            _summary_record(summary, uart_stats, protocol_parser), indent=2, sort_keys=True
        )
    )


def _compare(args: argparse.Namespace) -> None:
    """Analyze multiple captures and report per-capture and pairwise differences."""
    for path in args.captures:
        _validate_capture_input(path, args.channel, args.baud, args.block_size)
    results = [
        analyze_capture(
            path,
            channel=args.channel,
            baud_rate=args.baud,
            inverted=args.invert,
            block_size=args.block_size,
        )
        for path in args.captures
    ]
    summaries = [result[0] for result in results]
    pairs = [
        _comparison_record(compare_captures(summaries[left], summaries[right]))
        for left in range(len(summaries))
        for right in range(left + 1, len(summaries))
    ]
    print(
        json.dumps(
            {
                "captures": [
                    _summary_record(summary, uart_stats, protocol_parser)
                    for summary, uart_stats, protocol_parser in results
                ],
                "pairwise_packet_differences": pairs,
            },
            indent=2,
            sort_keys=True,
        )
    )


def _validate_capture_input(
    path: Path, channel: str, baud_rate: int, block_size: int
) -> None:
    """Validate capture metadata, selected channel, UART rate, and block size."""
    if block_size <= 0:
        raise ValueError("block_size must be positive")
    with SigrokArchive(path) as capture:
        capture.channel_bit(channel)
        validate_uart_config(capture.sample_rate_hz, baud_rate)


def _validate_export_paths(
    input_paths: list[Path], output_paths: list[Path]
) -> None:
    """Reject output paths that alias an input or another export."""
    for index, output in enumerate(output_paths):
        for input_path in input_paths:
            if _paths_alias(output, input_path):
                raise ValueError(
                    f"Export path {output} conflicts with input capture {input_path}"
                )
        for other_output in output_paths[:index]:
            if _paths_alias(output, other_output):
                raise ValueError(
                    f"Export paths {other_output} and {output} refer to the same file"
                )


def _paths_alias(left: Path, right: Path) -> bool:
    """Check path identity across normalized names, symlinks, and hardlinks."""
    try:
        if left.resolve() == right.resolve():
            return True
    except (OSError, RuntimeError):
        pass
    try:
        return left.samefile(right)
    except OSError:
        return False


def _comparison_record(comparison: CaptureComparison) -> dict[str, Any]:
    """Convert packet occurrence differences to readable JSON records."""
    record = {
        key: value
        for key, value in comparison.__dict__.items()
        if key != "shared_packet_occurrence_differences"
    }
    record["shared_packet_occurrence_differences"] = [
        {
            "packet_hex": packet_hex,
            "left_occurrences": left_count,
            "right_occurrences": right_count,
            "difference": right_count - left_count,
        }
        for packet_hex, left_count, right_count in (
            comparison.shared_packet_occurrence_differences
        )
    ]
    return record


def _summary_record(
    summary: CaptureSummary, uart_stats: Any, protocol_parser: Any
) -> dict[str, Any]:
    """Convert an analysis result to JSON-compatible values."""
    timing = summary.timing
    return {
        "capture": summary.capture,
        "channel": summary.channel,
        "baud_rate": summary.baud_rate,
        "sample_rate_hz": summary.sample_rate_hz,
        "sample_count": summary.sample_count,
        "duration_seconds": summary.sample_count / summary.sample_rate_hz,
        "frames": summary.frame_count,
        "protocol_versions": _hex_counter(summary.version_counts),
        "commands": _hex_counter(summary.command_counts),
        "frame_lengths": dict(sorted(summary.length_counts.items())),
        "unique_packets": summary.unique_packet_count,
        "repeated_packet_occurrences": summary.repeated_packet_count,
        "inter_packet_timing_seconds": {
            "intervals": timing.interval_count,
            "minimum": timing.minimum_seconds,
            "mean": timing.mean_seconds,
            "maximum": timing.maximum_seconds,
        },
        "uart": {
            "decoded_bytes": uart_stats.decoded_bytes,
            "framing_errors": uart_stats.framing_errors,
            "ignored_start_candidates": uart_stats.ignored_start_candidates,
        },
        "parser": {
            "valid_frames": protocol_parser.stats.valid_frames,
            "malformed_lengths": protocol_parser.stats.malformed_lengths,
            "crc_failures": protocol_parser.stats.crc_failures,
            "truncated_frames": protocol_parser.stats.truncated_frames,
            "discarded_bytes": protocol_parser.stats.discarded_bytes,
        },
    }


def _hex_counter(counter: dict[int, int]) -> dict[str, int]:
    """Format integer keys as two-digit hexadecimal labels."""
    return {f"0x{key:02X}": value for key, value in sorted(counter.items())}
