# MotionMind AI - Wan Video Generation Milestone

## Result

The first video-generation milestone has two playable ComfyUI Cloud samples. Both are 5.04 seconds at 1280x704 and 24 FPS:

| Sample | File size | Metadata |
|---|---:|---|
| Text-to-video | 7.04 MB | 1280x704, 24 FPS, 5.04 s |
| ComfyUI sample | 6.55 MB | 1280x704, 24 FPS, 5.04 s |

Files: `outputs/wan22_5b_text_to_video.mp4` and `outputs/video_ComfyUI_00001_.mp4`.
Run `python scripts/inspect_videos.py` to inspect both samples with MediaInfo and FFprobe.
FFprobe validation: both files contain one H.264/AVC video stream at 1280x704 and 24 FPS. FFprobe reports durations of 5.041667 seconds and file sizes of 7.386680 MB and 6.867617 MB.

## Model Choice and Comparison

| Model | Intended use | Practical trade-off |
|---|---|---|
| Wan 2.2 TI2V-5B | Text-only and image-to-video | Hybrid model; one checkpoint supports both workflows and 720p/24 FPS. Selected for this project. |
| Wan 2.2 T2V-A14B | Text-to-video | Dedicated, higher-capacity 14B model; heavier deployment than the 5B hybrid. |
| Wan 2.2 I2V-A14B | Image-to-video | Dedicated 14B image-conditioned model; heavier deployment than the 5B hybrid. |
| Wan 2.1 T2V-1.3B | Lighter text-to-video alternative | Official card reports 8.19 GB VRAM and about 4 minutes for 5 seconds at 480p on RTX 4090 without quantization. This is vendor-reported, not measured here. |

Wan 2.2's 5B release is **TI2V-5B**, not a separate T2V-5B checkpoint. Its optional `start_image` input is disconnected for text-only generation and connected for image-to-video.

Official references:
- [Wan 2.2 model documentation](https://github.com/Wan-Video/Wan2.2)
- [Wan 2.2 TI2V-5B model card](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B)
- [ComfyUI Wan 2.2 workflow and model locations](https://docs.comfy.org/tutorials/video/wan/wan2_2)
- [Wan 2.1 T2V-1.3B model card](https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B)
- [Wan 2.2 license](https://github.com/Wan-Video/Wan2.2/blob/main/LICENSE.txt)

The official Wan 2.2 documentation lists Apache 2.0. Preserve license/notice files and confirm the exact license for any separately repackaged encoder or weights before redistribution.

## Workflow and Engine Verification

- Both checked-in API workflows now use `wan2.2_ti2v_5B_fp16.safetensors`.
- Text-to-video uses `Wan22ImageToVideoLatent` with `start_image` omitted.
- Image-to-video connects `LoadImage` to `start_image`; the engine discovers the node instead of assuming node ID `60`.
- Prompt nodes are resolved from ComfyUI's positive/negative titles, preventing the negative prompt from overwriting the positive prompt.
- Invalid image-to-video parameters are rejected before uploading an image to ComfyUI.
- Engine unit tests: 36 passed.
- Legacy ComfyUI client tests: 14 passed.
- API tests: 17 passed.
- Total focused tests: 67 passed.

## Hardware Blocker and Measurements

- Local machine: Intel Iris Xe integrated graphics; no supported NVIDIA GPU is available.
- Local ComfyUI was found at `127.0.0.1:8188` running ComfyUI `0.50.0` in CPU mode.
- `Wan22ImageToVideoLatent` is available, but the required TI2V-5B diffusion, UMT5 text encoder, and Wan VAE files are not installed in this ComfyUI instance.
- Local model inference was not attempted because the host has no CUDA GPU and no Wan 2.2 model files. The two existing samples were generated via ComfyUI Cloud.
- The cloud GPU type, generation time, and VRAM usage were not recorded. Do not present estimated GPU numbers in the hardware docs as measurements from this project.
- Image-to-video's workflow and upload path are structurally tested, but a new end-to-end image-conditioned sample still needs a GPU ComfyUI host with the model files.

## Remaining External Work

1. Provision or connect a CUDA GPU host with the three required TI2V-5B model files and run both workflows end to end.
2. Record ComfyUI version, GPU, VRAM peak, generation duration, prompt/seed, and output metadata.
3. Generate one image-conditioned sample and compare it with the text-to-video sample.
