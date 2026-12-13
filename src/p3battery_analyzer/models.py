"""Shared immutable records for capture, UART, and protocol layers."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SampleBlock:
    """A contiguous block of packed digital samples from a capture."""

    start_sample: int
    data: bytes


@dataclass(frozen=True)
class UARTByte:
    """A byte decoded from a UART line, with its capture location."""

    value: int
    channel: str
    sample_index: int
    timestamp_seconds: float


@dataclass(frozen=True)
class Frame:
    """A CRC-valid protocol frame with undecoded raw payload bytes."""

    raw: bytes
    channel: str
    start_sample: int
    timestamp_seconds: float
    total_length: int
    protocol_version: int
    command_id: int

    @property
    def payload(self) -> bytes:
        """Return payload bytes without assigning meaning to their fields."""
        return self.raw[4:-1]
