"""Offline 8N1 UART decoding from packed digital sample blocks."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Iterable, Iterator

from .models import SampleBlock, UARTByte

DEFAULT_BAUD_RATE = 115_200
MIN_SAMPLES_PER_BIT = 2
_FALLING_EDGE = re.compile(b"\x01\x00")


@dataclass
class UARTStats:
    """Counters describing UART decoding quality."""

    decoded_bytes: int = 0
    framing_errors: int = 0
    ignored_start_candidates: int = 0


def iter_uart_bytes(
    blocks: Iterable[SampleBlock],
    *,
    sample_rate_hz: int,
    channel: str,
    bit_index: int,
    baud_rate: int = DEFAULT_BAUD_RATE,
    inverted: bool = False,
    stats: UARTStats | None = None,
) -> Iterator[UARTByte]:
    """Decode 8N1 bytes while retaining sample timestamps and channel labels."""
    samples_per_bit = validate_uart_config(sample_rate_hz, baud_rate)
    if not 0 <= bit_index <= 7:
        raise ValueError("bit_index must be between 0 and 7")

    stats = stats if stats is not None else UARTStats()
    stop_center = _round_sample(9.5 * samples_per_bit)
    retain = stop_center + 2
    translation = bytes(
        int(bool((value >> bit_index) & 1) ^ inverted) for value in range(256)
    )
    carry = b""
    scan_from = 0
    next_allowed_sample = 0

    for block in blocks:
        combined = carry + block.data
        base_sample = block.start_sample - len(carry)
        safe_end = len(combined) - stop_center
        if safe_end <= 0:
            carry = combined[-retain:]
            continue

        line = combined.translate(translation)
        safe_end_sample = base_sample + safe_end
        for edge in _FALLING_EDGE.finditer(line):
            relative_start = edge.start() + 1
            start_sample = base_sample + relative_start
            if start_sample < scan_from:
                continue
            if start_sample >= safe_end_sample:
                break
            if start_sample < next_allowed_sample:
                continue

            start_center = relative_start + _round_sample(0.5 * samples_per_bit)
            if line[start_center] != 0:
                stats.ignored_start_candidates += 1
                continue

            value = 0
            for bit in range(8):
                center = relative_start + _round_sample((1.5 + bit) * samples_per_bit)
                value |= line[center] << bit

            if line[relative_start + stop_center] != 1:
                stats.framing_errors += 1
                continue

            stats.decoded_bytes += 1
            next_allowed_sample = start_sample + stop_center
            yield UARTByte(
                value=value,
                channel=channel,
                sample_index=start_sample,
                timestamp_seconds=start_sample / sample_rate_hz,
            )

        scan_from = safe_end_sample
        carry = combined[-retain:]


def _round_sample(offset: float) -> int:
    """Round a sample offset to the nearest integer, avoiding banker rounding."""
    return math.floor(offset + 0.5)


def validate_uart_config(sample_rate_hz: int, baud_rate: int) -> float:
    """Validate a UART sampling configuration and return samples per bit."""
    if sample_rate_hz <= 0 or baud_rate <= 0:
        raise ValueError("sample_rate_hz and baud_rate must be positive")
    samples_per_bit = sample_rate_hz / baud_rate
    if samples_per_bit < MIN_SAMPLES_PER_BIT:
        raise ValueError(
            "sample_rate_hz must provide at least "
            f"{MIN_SAMPLES_PER_BIT} samples per UART bit"
        )
    return samples_per_bit
