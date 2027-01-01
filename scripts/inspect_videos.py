from pymediainfo import MediaInfo
from pathlib import Path

files = [
    Path("outputs/wan22_5b_text_to_video.mp4"),
    Path("outputs/video_ComfyUI_00001_.mp4")
]

for file in files:
    print(f"\n--- {file.name} ---")
    media = MediaInfo.parse(str(file))

    print(f"File size: {file.stat().st_size / (1024 * 1024):.2f} MB")
    print(f"Duration: {media.general_tracks[0].duration / 1000:.2f} seconds")

    for track in media.video_tracks:
        print(f"Resolution: {track.width}x{track.height}")
        print(f"Frame rate: {track.frame_rate} FPS")
        print(f"Codec: {track.codec}")

