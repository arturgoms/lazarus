"""Tests for CRC and protocol frame parsing/recovery."""

from p3battery_analyzer.models import UARTByte
from p3battery_analyzer.protocol import ProtocolParser, crc8_smbus


def _frame(command, payload=b"", version=1):
    """Build a protocol frame for parser tests only."""
    total_length = 5 + len(payload)
    packed_header = total_length | (version << 10)
    body = bytes(
        (0xAB, packed_header & 0xFF, packed_header >> 8, command)
    ) + payload
    return body + bytes((crc8_smbus(body),))


def _uart_values(data):
    """Wrap bytes as timestamped UART records."""
    for index, value in enumerate(data):
        yield UARTByte(
            value=value,
            channel="D2",
            sample_index=index * 10,
            timestamp_seconds=index / 115_200,
        )


def test_crc8_smbus_check_value():
    """The standard SMBUS CRC check string evaluates to 0xF4."""
    assert crc8_smbus(b"123456789") == 0xF4


def test_parses_raw_payload_and_header_fields():
    """Version, length, command, and payload are extracted without semantics."""
    raw = _frame(0x91, b"\x00\xff\xab", version=3)
    parser = ProtocolParser()

    frames = list(parser.parse(_uart_values(raw)))

    assert len(frames) == 1
    assert frames[0].raw == raw
    assert frames[0].protocol_version == 3
    assert frames[0].command_id == 0x91
    assert frames[0].payload == b"\x00\xff\xab"
    assert frames[0].total_length == len(raw)


def test_recovers_after_bad_crc_and_malformed_length():
    """A bad frame or impossible header does not hide a later valid delimiter."""
    corrupt = bytearray(_frame(0x22, b"\x10\x20"))
    corrupt[-1] ^= 0x80
    valid = _frame(0x77, b"\x01")
    stream = b"\x00\x99" + b"\xab\x00\x00" + bytes(corrupt) + valid
    parser = ProtocolParser()

    frames = list(parser.parse(_uart_values(stream)))

    assert [frame.raw for frame in frames] == [valid]
    assert parser.stats.malformed_lengths == 1
    assert parser.stats.crc_failures == 1
    assert parser.stats.valid_frames == 1


def test_counts_truncated_candidate_at_end_of_stream():
    """A final incomplete frame is reported rather than silently accepted."""
    partial = _frame(0x38, b"\x01\x02")[:-2]
    parser = ProtocolParser()

    assert list(parser.parse(_uart_values(partial))) == []
    assert parser.stats.truncated_frames == 1
