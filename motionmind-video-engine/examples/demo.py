"""Create two original sample clips with FFmpeg and compose a demo."""
from pathlib import Path

from video_engine.composer import compose
from video_engine.utils import run, tool_path


def main():
    root = Path(__file__).resolve().parents[1]
    clips = root / "assets" / "clips"; clips.mkdir(parents=True, exist_ok=True)
    ffmpeg = tool_path("ffmpeg")
    for i, (color, title) in enumerate([("0x17324d", "MotionMind AI"), ("0x3a245d", "Ideas into video")], 1):
        path = clips / f"demo_scene{i}.mp4"
        run([ffmpeg, "-y", "-f", "lavfi", "-i", f"color=c={color}:s=1280x720:r=30:d=4",
             "-vf", f"drawtext=text='{title}':fontcolor=white:fontsize=56:x=(w-text_w)/2:y=(h-text_h)/2",
             "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)])
    plan = {"job_id": "motionmind-demo", "aspect_ratio": "16:9", "resolution": "1280x720",
            "scenes": [
                {"video_path": str(clips / "demo_scene1.mp4"), "voiceover": "Welcome to MotionMind AI.", "duration_sec": 4, "transition": "fade"},
                {"video_path": str(clips / "demo_scene2.mp4"), "voiceover": "Ideas become stories with video and narration.", "duration_sec": 4, "transition": "crossfade"}],
            "output_path": str(root / "output" / "motionmind_demo.mp4")}
    print(compose(plan))


if __name__ == "__main__": main()
