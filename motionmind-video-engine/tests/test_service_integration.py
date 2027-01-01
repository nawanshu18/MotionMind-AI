"""End-to-end media integration; requires FFmpeg and FFprobe on PATH."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from video_engine import compose_video


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg and FFprobe unavailable")
def test_full_composition(tmp_path: Path):
    clips=[]
    for index, color in enumerate(("navy", "darkgreen")):
        clip=tmp_path/f"scene{index}.mp4"
        subprocess.run(["ffmpeg","-y","-f","lavfi","-i",f"color=c={color}:s=320x180:r=24:d=2","-an","-c:v","libx264","-pix_fmt","yuv420p",str(clip)],check=True,capture_output=True)
        clips.append(clip)
    voice=tmp_path/"voice.wav"; music=tmp_path/"music.wav"
    subprocess.run(["ffmpeg","-y","-f","lavfi","-i","sine=frequency=660:duration=3","-c:a","pcm_s16le",str(voice)],check=True,capture_output=True)
    subprocess.run(["ffmpeg","-y","-f","lavfi","-i","sine=frequency=220:duration=2","-c:a","pcm_s16le",str(music)],check=True,capture_output=True)
    result=compose_video(clips,[2,2],["cut","crossfade"],voiceover_audio_paths=[voice,voice],subtitle_texts=["Opening scene","Second scene"],background_music_path=music,output_dir=tmp_path/"out",resolution="320x180",fps=24)
    assert result.status == "success" and result.file_size_bytes > 0
    assert Path(result.output_path).is_file()
    metadata=json.loads(subprocess.run(["ffprobe","-v","error","-show_format","-show_streams","-of","json",result.output_path],capture_output=True,text=True,check=True).stdout)
    assert "mp4" in metadata["format"]["format_name"]
    assert any(s["codec_type"]=="video" for s in metadata["streams"])
    assert any(s["codec_type"]=="audio" for s in metadata["streams"])
    assert result.resolution=="320x180" and result.fps==24
    assert result.duration_seconds and 3.4 <= result.duration_seconds <= 4.1
