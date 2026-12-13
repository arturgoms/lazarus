"""Phantom 3 battery UART frame parsing and CRC validation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Iterator

from .models import Frame, UARTByte

FRAME_DELIMITER = 0xAB
MIN_FRAME_LENGTH = 5
MAX_FRAME_LENGTH = 0x3FF


def crc8_smbus(data: bytes | bytearray | memoryview) -> int:
    """Calculate CRC-8/SMBUS (poly 0x07, init 0, no reflection or xor-out)."""
    crc = 0
    for value in data:
        crc ^= value
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


@dataclass
class ParseStats:
    """Counts of valid frames and parser recovery events."""

    valid_frames: int = 0
    malformed_lengths: int = 0
    crc_failures: int = 0
    truncated_frames: int = 0
    discarded_bytes: int = 0


class ProtocolParser:
    """Incrementally parse UART bytes and recover at later 0xAB delimiters."""

    def __init__(self, *, max_frame_length: int = MAX_FRAME_LENGTH):
        """Initialize a parser with a bounded protocol-frame size."""
        if not MIN_FRAME_LENGTH <= max_frame_length <= MAX_FRAME_LENGTH:
            raise ValueError("max_frame_length must be between 5 and 1023")
        self.max_frame_length = max_frame_length
        self.stats = ParseStats()
        self._pending: list[UARTByte] = []

    def feed(self, value: UARTByte) -> list[Frame]:
        """Add one decoded byte and return any newly completed valid frames."""
        self._pending.append(value)
        return self._drain(final=False)

    def finish(self) -> list[Frame]:
        """Finalize the stream and count any incomplete candidate frames."""
        return self._drain(final=True)

    def parse(self, values: Iterable[UARTByte]) -> Iterator[Frame]:
        """Yield valid frames from an iterable of UART bytes."""
        for value in values:
            yield from self.feed(value)
        yield from self.finish()

    def _drain(self, *, final: bool) -> list[Frame]:
        """Parse complete candidates and preserve incomplete trailing bytes."""
        frames: list[Frame] = []
        cursor = 0
        pending = self._pending

        while cursor < len(pending):
            while cursor < len(pending) and pending[cursor].value != FRAME_DELIMITER:
                cursor += 1
                self.stats.discarded_bytes += 1
            if len(pending) - cursor < 3:
                break

            packed_header = pending[cursor + 1].value | (pending[cursor + 2].value << 8)
            total_length = packed_header & MAX_FRAME_LENGTH
            version = (packed_header >> 10) & 0x3F
            if total_length < MIN_FRAME_LENGTH or total_length > self.max_frame_length:
                self.stats.malformed_lengths += 1
                cursor += 1
                continue
            if len(pending) - cursor < total_length:
                if final:
                    next_candidate = self._find_complete_candidate(pending, cursor + 1)
                    if next_candidate is not None:
                        self.stats.truncated_frames += 1
                        self.stats.discarded_bytes += next_candidate - cursor
                        cursor = next_candidate
                        continue
                break

            candidate = pending[cursor : cursor + total_length]
            raw = bytes(value.value for value in candidate)
            if crc8_smbus(raw[:-1]) != raw[-1]:
                self.stats.crc_failures += 1
                cursor += 1
                continue

            first = candidate[0]
            frames.append(
                Frame(
                    raw=raw,
                    channel=first.channel,
                    start_sample=first.sample_index,
                    timestamp_seconds=first.timestamp_seconds,
                    total_length=total_length,
                    protocol_version=version,
                    command_id=raw[3],
                )
            )
            self.stats.valid_frames += 1
            cursor += total_length

        if final and cursor < len(pending):
            remaining = len(pending) - cursor
            if pending[cursor].value == FRAME_DELIMITER and remaining >= 3:
                packed_header = pending[cursor + 1].value | (
                    pending[cursor + 2].value << 8
                )
                claimed_length = packed_header & MAX_FRAME_LENGTH
                if claimed_length >= MIN_FRAME_LENGTH and remaining < claimed_length:
                    self.stats.truncated_frames += 1
            self.stats.discarded_bytes += remaining
            cursor = len(pending)

        if cursor:
            del pending[:cursor]
        return frames

    @staticmethod
    def _find_complete_candidate(pending: list[UARTByte], start: int) -> int | None:
        """Find the next complete CRC-valid candidate after an incomplete one."""
        for candidate_start in range(start, len(pending) - MIN_FRAME_LENGTH + 1):
            if pending[candidate_start].value != FRAME_DELIMITER:
                continue
            remaining = len(pending) - candidate_start
            if remaining < 3:
                continue
            packed_header = (
                pending[candidate_start + 1].value
                | (pending[candidate_start + 2].value << 8)
            )
            candidate_length = packed_header & MAX_FRAME_LENGTH
            if not MIN_FRAME_LENGTH <= candidate_length <= MAX_FRAME_LENGTH:
                continue
            if remaining < candidate_length:
                continue
            raw = bytes(
                item.value
                for item in pending[
                    candidate_start : candidate_start + candidate_length
                ]
            )
            if crc8_smbus(raw[:-1]) == raw[-1]:
                return candidate_start
        return None
