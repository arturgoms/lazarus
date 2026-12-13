"""Synthetic tests for UART sample decoding."""

from p3battery_analyzer.models import SampleBlock
from p3battery_analyzer.uart import UARTStats, iter_uart_bytes


def _samples_for_uart(values, *, bit_index=2, samples_per_bit=4):
    """Encode UART values into packed samples for a synthetic capture."""
    samples = bytearray([1 << bit_index] * (2 * samples_per_bit))
    for value in values:
        bits = [0]
        bits.extend((value >> bit) & 1 for bit in range(8))
        bits.append(1)
        for bit in bits:
            samples.extend(
                bytes([(bit << bit_index)]) * samples_per_bit
            )
    samples.extend(bytes([1 << bit_index]) * (2 * samples_per_bit))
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
