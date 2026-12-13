"""Tests for summary, comparison, and output records."""

import csv
import io
import json

from p3battery_analyzer.analysis import CaptureSummary, compare_captures
from p3battery_analyzer.cli import _comparison_record
from p3battery_analyzer.export import CSVFrameWriter, JSONLFrameWriter
from p3battery_analyzer.models import Frame


def _frame(raw, timestamp, command=0x38):
    """Create a decoded frame record for summary/export tests."""
    return Frame(
        raw=raw,
        channel="D2",
        start_sample=int(timestamp * 1_000_000),
        timestamp_seconds=timestamp,
        total_length=len(raw),
        protocol_version=1,
        command_id=command,
    )


def test_summary_counts_unique_repeated_packets_and_timing():
    """Repeated packets and inter-frame intervals are summarized."""
    summary = CaptureSummary("one.sr", 4_000_000, 100, "D2", 115_200)
    summary.add_frame(_frame(b"\xab\x01", 1.0))
    summary.add_frame(_frame(b"\xab\x01", 1.5))
    summary.add_frame(_frame(b"\xab\x02", 2.25, command=0x24))

    assert summary.frame_count == 3
    assert summary.unique_packet_count == 2
    assert summary.repeated_packet_count == 1
    assert summary.command_counts == {0x38: 2, 0x24: 1}
    assert summary.timing.interval_count == 2
    assert summary.timing.minimum_seconds == 0.5
    assert summary.timing.maximum_seconds == 0.75
    assert summary.timing.mean_seconds == 0.625


def test_compare_counts_unique_frames_and_multiplicity_differences():
    """Capture comparison reports exact packet-set and occurrence differences."""
    left = CaptureSummary("left.sr", 4_000_000, 100, "D2", 115_200)
    right = CaptureSummary("right.sr", 4_000_000, 100, "D2", 115_200)
    shared = _frame(b"\xab\x01", 1.0)
    left.add_frame(shared)
    left.add_frame(_frame(b"\xab\x02", 2.0))
    right.add_frame(_frame(shared.raw, 0.5))
    right.add_frame(_frame(shared.raw, 1.0))

    difference = compare_captures(left, right)

    assert difference.shared_unique_packets == 1
    assert difference.left_only_unique_packets == 1
    assert difference.right_only_unique_packets == 0
    assert difference.left_only_frames == 1
    assert difference.right_only_frames == 0
    assert difference.shared_packet_occurrence_differences == (("ab01", 1, 2),)
    assert _comparison_record(difference)["shared_packet_occurrence_differences"] == [
        {
            "packet_hex": "ab01",
            "left_occurrences": 1,
            "right_occurrences": 2,
            "difference": 1,
        }
    ]


def test_jsonl_and_csv_keep_raw_payload_uninterpreted():
    """Exports preserve raw and payload hex without guessed field names."""
    frame = Frame(b"\xab\x05\x04\x38\x01", "D2", 80, 0.00002, 5, 1, 0x38)
    json_output = io.StringIO()
    csv_output = io.StringIO()
    JSONLFrameWriter(json_output).write(frame)
    CSVFrameWriter(csv_output).write(frame)

    record = json.loads(json_output.getvalue())
    rows = list(csv.DictReader(io.StringIO(csv_output.getvalue())))
    assert record["payload_hex"] == ""
    assert record["raw_hex"] == "ab05043801"
    assert record["crc_valid"] is True
    assert rows[0]["payload_hex"] == ""
    assert rows[0]["command_id"] == "56"
