"""Streaming summaries and cross-capture comparison."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO

from .capture import SigrokArchive
from .export import CSVFrameWriter, JSONLFrameWriter
from .models import Frame
from .protocol import ProtocolParser
from .uart import DEFAULT_BAUD_RATE, UARTStats, iter_uart_bytes


@dataclass(frozen=True)
class TimingSummary:
    """Basic inter-packet timing statistics in seconds."""

    interval_count: int
    minimum_seconds: float | None
    mean_seconds: float | None
    maximum_seconds: float | None


@dataclass
class CaptureSummary:
    """Aggregate counts and timing for one capture."""

    capture: str
    sample_rate_hz: int
    sample_count: int
    channel: str
    baud_rate: int
    frame_count: int = 0
    command_counts: Counter[int] = field(default_factory=Counter)
    length_counts: Counter[int] = field(default_factory=Counter)
    version_counts: Counter[int] = field(default_factory=Counter)
    packet_counts: Counter[bytes] = field(default_factory=Counter, repr=False)
    minimum_interval: float | None = None
    maximum_interval: float | None = None
    interval_total: float = 0.0
    interval_count: int = 0
    _previous_timestamp: float | None = field(default=None, repr=False)

    @property
    def unique_packet_count(self) -> int:
        """Return the number of distinct valid raw frames."""
        return len(self.packet_counts)

    @property
    def repeated_packet_count(self) -> int:
        """Return the number of frames beyond the first occurrence of each."""
        return self.frame_count - self.unique_packet_count

    @property
    def timing(self) -> TimingSummary:
        """Return accumulated inter-packet timing statistics."""
        mean = (
            self.interval_total / self.interval_count if self.interval_count else None
        )
        return TimingSummary(
            interval_count=self.interval_count,
            minimum_seconds=self.minimum_interval,
            mean_seconds=mean,
            maximum_seconds=self.maximum_interval,
        )

    def add_frame(self, frame: Frame) -> None:
        """Add one valid frame to the running summary."""
        self.frame_count += 1
        self.command_counts[frame.command_id] += 1
        self.length_counts[frame.total_length] += 1
        self.version_counts[frame.protocol_version] += 1
        self.packet_counts[frame.raw] += 1
        if self._previous_timestamp is not None:
            interval = frame.timestamp_seconds - self._previous_timestamp
            self.interval_count += 1
            self.interval_total += interval
            if self.minimum_interval is None or interval < self.minimum_interval:
                self.minimum_interval = interval
            if self.maximum_interval is None or interval > self.maximum_interval:
                self.maximum_interval = interval
        self._previous_timestamp = frame.timestamp_seconds


@dataclass(frozen=True)
class CaptureComparison:
    """Frame-set differences between two analyzed captures."""

    left_capture: str
    right_capture: str
    shared_unique_packets: int
    left_only_unique_packets: int
    right_only_unique_packets: int
    left_only_frames: int
    right_only_frames: int
    shared_packet_occurrence_differences: tuple[tuple[str, int, int], ...] = ()


def analyze_capture(
    path: str | Path,
    *,
    channel: str,
    baud_rate: int = DEFAULT_BAUD_RATE,
    inverted: bool = False,
    block_size: int = 1 << 20,
    jsonl_output: TextIO | None = None,
    csv_output: TextIO | None = None,
) -> tuple[CaptureSummary, UARTStats, ProtocolParser]:
    """Analyze a Sigrok capture without retaining its sample stream in memory."""
    with SigrokArchive(path) as capture:
        bit_index = capture.channel_bit(channel)
        summary = CaptureSummary(
            capture=str(path),
            sample_rate_hz=capture.sample_rate_hz,
            sample_count=capture.sample_count,
            channel=channel,
            baud_rate=baud_rate,
        )
        uart_stats = UARTStats()
        parser = ProtocolParser()
        json_writer = JSONLFrameWriter(jsonl_output) if jsonl_output else None
        csv_writer = CSVFrameWriter(csv_output) if csv_output else None

        uart_bytes = iter_uart_bytes(
            capture.iter_sample_blocks(block_size),
            sample_rate_hz=capture.sample_rate_hz,
            channel=channel,
            bit_index=bit_index,
            baud_rate=baud_rate,
            inverted=inverted,
            stats=uart_stats,
        )
        for value in uart_bytes:
            for frame in parser.feed(value):
                summary.add_frame(frame)
                if json_writer:
                    json_writer.write(frame)
                if csv_writer:
                    csv_writer.write(frame)
        for frame in parser.finish():
            summary.add_frame(frame)
            if json_writer:
                json_writer.write(frame)
            if csv_writer:
                csv_writer.write(frame)
        return summary, uart_stats, parser


def compare_captures(
    left: CaptureSummary, right: CaptureSummary
) -> CaptureComparison:
    """Compare exact valid packet bytes and multiplicities between captures."""
    left_packets = set(left.packet_counts)
    right_packets = set(right.packet_counts)
    left_only = left_packets - right_packets
    right_only = right_packets - left_packets
    shared_occurrence_differences = tuple(
        (packet.hex(), left.packet_counts[packet], right.packet_counts[packet])
        for packet in sorted(left_packets & right_packets)
        if left.packet_counts[packet] != right.packet_counts[packet]
    )
    return CaptureComparison(
        left_capture=left.capture,
        right_capture=right.capture,
        shared_unique_packets=len(left_packets & right_packets),
        left_only_unique_packets=len(left_only),
        right_only_unique_packets=len(right_only),
        left_only_frames=sum(left.packet_counts[packet] for packet in left_only),
        right_only_frames=sum(right.packet_counts[packet] for packet in right_only),
        shared_packet_occurrence_differences=shared_occurrence_differences,
    )
