from pathlib import Path

from video_engine.subtitle_generator import generate_srt, timestamp
from video_engine.transitions import build_video_graph


def test_timestamp():
    assert timestamp(1.234) == "00:00:01,234"


def test_srt_timing(tmp_path: Path):
    path = generate_srt([
        {"duration_sec": 2, "voiceover": "First", "transition": "crossfade"},
        {"duration_sec": 3, "voiceover": "Second"},
    ], tmp_path / "captions.srt")
    text = path.read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:02,000" in text
    assert "00:00:01,500 --> 00:00:04,500" in text


def test_transition_graph():
    graph, output = build_video_graph(2, [5, 4], ["fade", "crossfade"])
    assert "xfade=" in graph and output == "[mix1]"


def test_empty_scenes_rejected():
    import pytest
    with pytest.raises(ValueError):
        build_video_graph(0, [], [])
