"""Synthetic tests for UART sample decoding."""

import math

import pytest

from p3battery_analyzer.models import SampleBlock
from p3battery_analyzer.uart import UARTStats, iter_uart_bytes, validate_uart_config


def _samples_for_uart(values, *, bit_index=2, samples_per_bit=4):
    """Encode UART values into packed samples for a synthetic capture."""

    def boundary(bit_number):
        """Map a fractional bit boundary to its nearest sample index."""
        return math.floor(bit_number * samples_per_bit + 0.5)

    idle_samples = boundary(2)
    samples = bytearray([1 << bit_index] * idle_samples)
    bit_number = 0
    for value in values:
        bits = [0]
        bits.extend((value >> bit) & 1 for bit in range(8))
        bits.append(1)
        for bit in bits:
            next_boundary = idle_samples + boundary(bit_number + 1)
            samples.extend(
                bytes([(bit << bit_index)]) * (next_boundary - len(samples))
            )
            bit_number += 1
    samples.extend(bytes([1 << bit_index]) * boundary(2))
    return bytes(samples)


def test_decodes_8n1_bytes_across_sample_block_boundaries():
    """Bytes retain probe names and start timestamps across split blocks."""
    values = [0xAB, 0x00, 0xFF, 0x38]
    samples = _samples_for_uart(values)
    split = 17
    blocks = [
        SampleBlock(0, samples[:split]),
        SampleBlock(split, samples[split:]),
    ]
    stats = UARTStats()

    decoded = list(
        iter_uart_bytes(
            blocks,
            sample_rate_hz=4_000,
            channel="D2",
            bit_index=2,
            baud_rate=1_000,
            stats=stats,
        )
    )

    assert [item.value for item in decoded] == values
    assert all(item.channel == "D2" for item in decoded)
    assert all(item.timestamp_seconds == item.sample_index / 4_000 for item in decoded)
    assert decoded[0].sample_index == 8
    assert stats.decoded_bytes == len(values)
    assert stats.framing_errors == 0


def test_decodes_inverted_uart_line():
    """An explicitly inverted line is supported without auto-detection."""
    bit_index = 0
    samples = _samples_for_uart([0x5A], bit_index=bit_index)
    inverted = bytes((~value) & 0xFF for value in samples)

    decoded = list(
        iter_uart_bytes(
            [SampleBlock(0, inverted)],
            sample_rate_hz=4_000,
            channel="D0",
            bit_index=bit_index,
            baud_rate=1_000,
            inverted=True,
        )
    )

    assert [item.value for item in decoded] == [0x5A]


def test_decodes_fractional_samples_per_bit_ratio():
    """Fractional bit periods are sampled at rounded bit centers."""
    samples = _samples_for_uart([0xA6], samples_per_bit=4.5)

    decoded = list(
        iter_uart_bytes(
            [SampleBlock(0, samples)],
            sample_rate_hz=4_500,
            channel="D2",
            bit_index=2,
            baud_rate=1_000,
        )
    )

    assert [item.value for item in decoded] == [0xA6]
    assert decoded[0].sample_index == 9


def test_accepts_minimum_samples_per_bit_ratio():
    """The documented lower sampling boundary remains decodable."""
    samples = _samples_for_uart([0xA6], samples_per_bit=2)

    decoded = list(
        iter_uart_bytes(
            [SampleBlock(0, samples)],
            sample_rate_hz=2_000,
            channel="D2",
            bit_index=2,
            baud_rate=1_000,
        )
    )

    assert [item.value for item in decoded] == [0xA6]


@pytest.mark.parametrize("block_size", [1, 2, 7, 17, 64, 512])
def test_decoding_is_independent_of_sample_block_size(block_size):
    """Small and large blocks preserve byte values and start-sample positions."""
    values = [0xAB, 0x00, 0x7E, 0xFF]
    samples = _samples_for_uart(values)
    blocks = [
        SampleBlock(start, samples[start : start + block_size])
        for start in range(0, len(samples), block_size)
    ]

    decoded = list(
        iter_uart_bytes(
            blocks,
            sample_rate_hz=4_000,
            channel="D2",
            bit_index=2,
            baud_rate=1_000,
        )
    )

    assert [(item.value, item.sample_index) for item in decoded] == [
        (0xAB, 8),
        (0x00, 48),
        (0x7E, 88),
        (0xFF, 128),
    ]


def test_noise_candidate_and_framing_error_are_counted():
    """A short idle glitch is ignored and a low stop bit is reported."""
    samples = bytearray(_samples_for_uart([0x5A]))
    samples[3] = 0
    samples[4] = 1
    stop_start = 8 + 9 * 4
    samples[stop_start : stop_start + 4] = b"\x00" * 4
    stats = UARTStats()

    decoded = list(
        iter_uart_bytes(
            [SampleBlock(0, bytes(samples))],
            sample_rate_hz=4_000,
            channel="D2",
            bit_index=2,
            baud_rate=1_000,
            stats=stats,
        )
    )

    assert decoded == []
    assert stats.ignored_start_candidates == 1
    assert stats.framing_errors == 1
    assert stats.decoded_bytes == 0


@pytest.mark.parametrize(
    ("sample_rate_hz", "baud_rate"),
    [(0, 1_000), (-1, 1_000), (4_000, 0), (4_000, -1), (1_999, 1_000)],
)
def test_rejects_invalid_sampling_configurations(sample_rate_hz, baud_rate):
    """Invalid rates and undersampled UART signals fail before decoding."""
    with pytest.raises(ValueError):
        validate_uart_config(sample_rate_hz, baud_rate)


def test_rejects_invalid_probe_indices():
    """Decoder validates the selected packed-sample probe index."""
    with pytest.raises(ValueError, match="bit_index"):
        list(
            iter_uart_bytes(
                [],
                sample_rate_hz=4_000,
                channel="D8",
                bit_index=8,
                baud_rate=1_000,
            )
        )
