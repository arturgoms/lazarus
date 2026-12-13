"""Regression test against the local primary Sigrok capture."""

from collections import Counter
import os
from pathlib import Path

import pytest

from p3battery_analyzer.analysis import analyze_capture

DEFAULT_CAPTURE = Path(__file__).resolve().parents[1] / "captures" / "p3-1.sr"
CAPTURE = Path(os.environ.get("P3_CAPTURE_PATH", DEFAULT_CAPTURE))


def test_p3_1_capture_matches_documented_baseline():
    """The real capture decodes into the independently verified frame baseline."""
    if not CAPTURE.exists():
        pytest.skip("Capture file is not present; set P3_CAPTURE_PATH if needed")

    summary, uart_stats, parser = analyze_capture(
        CAPTURE,
        channel="D2",
        baud_rate=115_200,
        block_size=1 << 20,
    )

    assert summary.frame_count == 2_448
    assert summary.version_counts == Counter({1: 2_448})
    assert summary.command_counts == Counter(
        {0x38: 2_309, 0x24: 43, 0x23: 43, 0x22: 43, 0x21: 5, 0x25: 5}
    )
    assert summary.length_counts == Counter({14: 2_405, 26: 43})
    assert parser.stats.valid_frames == 2_448
    assert parser.stats.crc_failures == 0
    assert parser.stats.malformed_lengths == 0
    assert summary.channel == "D2"
    assert uart_stats.decoded_bytes > summary.frame_count
