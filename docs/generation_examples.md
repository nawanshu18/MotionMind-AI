# MotionMind AI - Generation Examples

## Overview

This document provides example prompts, configurations, and expected results for various generation scenarios using the MotionMind AI Video Generation Engine.

---

## Text-to-Video Examples

### Basic Usage

```python
from motionmind import create_engine, WorkflowType

engine = create_engine()

job = engine.generate_video(
    prompt="A cinematic shot of a red sports car driving along a coastal highway at sunset, golden hour lighting, ocean waves crashing, photorealistic",
    duration=5.0,
    fps=24,
    width=1280,
    height=704,
    steps=20,
    cfg=5.0,
    workflow_type=WorkflowType.TEXT_TO_VIDEO,
)

# Wait for completion
import time
while True:
    result = engine.get_job_status(job.job_id)
    if result.status.value in ("completed", "failed"):
        break
    time.sleep(5)
    print(f"Status: {result.status.value}")

if result.status.value == "completed":
    print(f"Video saved to: {result.output_paths}")
```

### Example Prompts by Category

#### Automotive/Transportation

| Prompt | Duration | Notes |
|--------|----------|-------|
| "A futuristic electric car accelerating on a neon-lit cyberpunk highway, rain-slicked roads reflecting holographic billboards, cinematic camera tracking" | 5s | Cyberpunk aesthetic |
| "Vintage 1960s convertible cruising down Route 66, desert landscape, heat haze, golden hour, film grain" | 4s | Period piece |
| "Formula 1 car launching off the starting grid, tires smoking, motion blur, high-speed photography style" | 3s | High action |
| "Autonomous delivery drone navigating through a dense urban canyon, packages glowing, smooth flight" | 5s | Sci-fi |

#### Nature/Landscape

| Prompt | Duration | Notes |
|--------|----------|-------|
| "Majestic waterfall cascading into a crystal-clear pool, moss-covered rocks, rainbow in mist, 8k photorealistic" | 5s | Static beauty |
| "Aurora borealis dancing over snow-covered mountains, stars rotating, timelapse style, ultra wide angle" | 5s | Night sky |
| "Ocean waves crashing against dramatic cliffs, sea spray, golden sunset light, slow motion" | 4s | Dynamic nature |
| "Cherry blossoms falling in spring breeze, petals swirling, Japanese garden, soft focus" | 3s | Delicate motion |

#### People/Characters

| Prompt | Duration | Notes |
|--------|----------|-------|
| "Young woman walking through Tokyo Shibuya crossing at night, neon reflections in wet pavement, candid street photography" | 4s | Urban life |
| "Astronaut floating in space, Earth rotating below, visor reflection, cinematic lighting, IMAX quality" | 5s | Space |
| "Dancer performing contemporary piece in abandoned warehouse, dust motes in light beams, expressive movement" | 5s | Artistic |
| "Elderly craftsman carving wooden sculpture, hands close-up, wood shavings flying, warm workshop lighting" | 5s | Detail focus |

#### Abstract/Artistic

| Prompt | Duration | Notes |
|--------|----------|-------|
| "Liquid metal morphing between geometric shapes, mercury surface tension, macro photography, vibrant colors" | 4s | Abstract |
| "Particles forming and dissolving into human silhouette, cosmic dust, ethereal glow, slow motion" | 5s | Metaphysical |
| "Ink blooming in water, marbling patterns, high contrast black and white, meditative" | 3s | Minimalist |
| "Neural network visualization, data flowing through layers, glowing connections, sci-fi aesthetic" | 4s | Tech visualization |

### Advanced Configuration Examples

#### High Quality (Slower)
```python
job = engine.generate_video(
    prompt="...",
    duration=5.0,
    fps=24,
    width=1280,
    height=704,
    steps=30,        # More steps = better quality
    cfg=7.0,         # Higher CFG = stronger prompt adherence
    sampler_name="dpmpp_2m",
    scheduler="karras",
)
```

#### Fast Preview (Lower Quality)
```python
job = engine.generate_video(
    prompt="...",
    duration=2.0,     # Shorter = fewer frames
    fps=16,           # Lower FPS
    width=896,        # Lower resolution
    height=512,
    steps=15,         # Fewer steps
    cfg=4.0,
    sampler_name="euler",
    scheduler="simple",
)
```

#### Specific Seed for Reproducibility
```python
job = engine.generate_video(
    prompt="...",
    seed=42,          # Fixed seed for reproducible results
    duration=5.0,
    fps=24,
)
```

---

## Image-to-Video Examples

### Basic Usage

```python
from pathlib import Path

job = engine.generate_video_from_image(
    image_path=Path("input_image.png"),
    prompt="The car starts moving forward smoothly, wheels rotating, camera follows from behind",
    duration=3.0,
    fps=24,
    width=1280,
    height=704,
    steps=20,
    cfg=5.0,
)
```

### Example Scenarios

| Input Image | Prompt | Duration | Use Case |
|-------------|--------|----------|----------|
| Static car photo | "Car accelerates, wheels spin, dust kicks up" | 3s | Vehicle animation |
| Portrait photo | "Person turns head slowly, smiles, hair moves in breeze" | 4s | Talking head |
| Landscape photo | "Camera pans slowly across landscape, clouds drift" | 5s | Ken Burns effect |
| Product photo | "Product rotates 360 degrees, lighting shifts" | 4s | E-commerce |
| Architecture | "Sun moves across sky, shadows shift, lights turn on" | 5s | Archviz |

### Image Requirements

- **Format**: PNG, JPG, WebP
- **Resolution**: Match output (1280x704 recommended)
- **Aspect Ratio**: 16:9 (1280:704) for best results
- **Quality**: High resolution, clear subject

---

## Text-to-Image Examples

### Basic Usage

```python
job = engine.generate_image(
    prompt="A majestic lion in African savanna at golden hour, photorealistic, 8k, highly detailed fur, cinematic lighting",
    width=1024,
    height=1024,
    steps=25,
    cfg=7.5,
    batch_size=4,  # Generate 4 variations
)
```

### Example Prompts by Style

#### Photorealistic
```
"A hyperrealistic portrait of an elderly fisherman, weathered face, salt-and-pepper beard, intense eyes, ocean background, 85mm lens, f/1.8, golden hour"
```

#### Fantasy/Concept Art
```
"Floating island city in the clouds, connected by bridges, waterfalls cascading off edges, steampunk architecture, dramatic lighting, concept art, ArtStation trending"
```

#### Product Photography
```
"Minimalist product shot of wireless headphones, matte black, soft studio lighting, clean white background, commercial photography, 8k"
```

#### Illustration
```
"Children's book illustration: curious fox cub exploring autumn forest, watercolor style, soft edges, warm color palette, whimsical, Beatrix Potter style"
```

### Batch Generation
```python
# Generate multiple variations
job = engine.generate_image(
    prompt="...",
    batch_size=4,  # Creates 4 images
    width=1024,
    height=1024,
)

# Results will have 4 output paths
result = engine.get_job_result(job.job_id)
for i, path in enumerate(result.output_paths):
    print(f"Variation {i+1}: {path}")
```

---

## Parameter Reference

### Samplers

| Sampler | Speed | Quality | Best For |
|---------|-------|---------|----------|
| `uni_pc` | Fast | Good | Default, general use |
| `euler` | Fast | Good | Quick previews |
| `euler_ancestral` | Fast | Creative | Artistic variation |
| `dpmpp_2m` | Medium | High | Quality generation |
| `dpmpp_sde` | Slow | Highest | Maximum quality |
| `ddim` | Medium | Good | Consistent results |

### Schedulers

| Scheduler | Characteristics |
|-----------|-----------------|
| `simple` | Linear, predictable |
| `normal` | Standard cosine |
| `karras` | Optimized for DPM++ |
| `exponential` | Fast early, slow late |
| `sgm_uniform` | Stable diffusion style |

### CFG (Classifier-Free Guidance)

| CFG Range | Effect |
|-----------|--------|
| 1.0-3.0 | Creative, loose adherence |
| 4.0-6.0 | Balanced (recommended) |
| 7.0-10.0 | Strong prompt adherence |
| 10.0+ | Rigid, may cause artifacts |

### Steps vs Quality

| Steps | Time | Quality | Use Case |
|-------|------|---------|----------|
| 10-15 | Fast | Draft | Quick iteration |
| 20-25 | Medium | Good | Production |
| 30-40 | Slow | High | Final renders |
| 50+ | Very slow | Maximum | Archival |

---

## Expected Outputs

### File Organization

```
outputs/
├── 2025-01-15/
│   ├── video/
│   │   ├── a1b2c3d4_143022.mp4
│   │   └── a1b2c3d4_143022.mp4.json
│   └── image/
│       ├── e5f6g7h8_143045.png
│       ├── e5f6g7h8_143045.png.json
│       ├── e5f6g7h8_143045_1.png
│       └── e5f6g7h8_143045_1.png.json
```

### Metadata Sidecar (.json)

```json
{
  "path": "/outputs/2025-01-15/video/a1b2c3d4_143022.mp4",
  "filename": "a1b2c3d4_143022.mp4",
  "file_type": "video",
  "size_bytes": 7386680,
  "size_mb": 7.04,
  "created_at": "2025-01-15T14:30:22.123456",
  "metadata": {
    "config": {
      "prompt": "A cinematic car...",
      "duration": 5.0,
      "fps": 24,
      "width": 1280,
      "height": 704,
      "steps": 20,
      "cfg": 5.0
    },
    "prompt_id": "comfyui-prompt-uuid"
  }
}
```

### Video Specifications

| Property | Value |
|----------|-------|
| Codec | H.264 (typically) |
| Container | MP4 |
| Resolution | As configured (default 1280x704) |
| FPS | As configured (default 24) |
| Duration | As configured (5s = 121 frames) |
| Color Space | sRGB |
| Bit Depth | 8-bit |

---

## API Examples

### cURL - Text-to-Video

```bash
curl -X POST http://localhost:8000/api/v1/generate/video \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A majestic eagle soaring over mountains, cinematic, 4k",
    "duration": 5,
    "fps": 24,
    "width": 1280,
    "height": 704,
    "steps": 20,
    "cfg": 5.0
  }'

# Response: {"job_id": "a1b2c3d4", "status": "queued", ...}
```

### cURL - Check Status

```bash
curl http://localhost:8000/api/v1/jobs/a1b2c3d4

# Response when completed:
# {"job_id": "a1b2c3d4", "status": "completed", "output_paths": ["/outputs/..."], ...}
```

### cURL - List Recent Videos

```bash
curl "http://localhost:8000/api/v1/outputs?file_type=video&limit=10"
```

### Python Requests

```python
import requests
import time

BASE = "http://localhost:8000/api/v1"

# Submit
resp = requests.post(f"{BASE}/generate/video", json={
    "prompt": "Sunset over ocean, peaceful waves",
    "duration": 5,
    "fps": 24,
})
job = resp.json()
job_id = job["job_id"]

# Poll
while True:
    resp = requests.get(f"{BASE}/jobs/{job_id}")
    job = resp.json()
    print(f"Status: {job['status']}")
    if job["status"] in ("completed", "failed", "cancelled", "timeout"):
        break
    time.sleep(5)

if job["status"] == "completed":
    print(f"Video: {job['output_paths']}")
```

---

## Troubleshooting Examples

### Problem: "Frame count must follow 4n+1 rule"

```python
# WRONG - 120 frames (not 4n+1)
engine.generate_video(prompt="...", duration=5, fps=24)  # 5*24+1 = 121 ✓
engine.generate_video(prompt="...", duration=4, fps=24)  # 4*24+1 = 97 ✓
engine.generate_video(prompt="...", duration=3, fps=24)  # 3*24+1 = 73 ✓

# WRONG - 25 fps gives 126 frames
engine.generate_video(prompt="...", duration=5, fps=25)  # 5*25+1 = 126 ✗

# Fix: Use valid combinations
valid_combos = [
    (5.0, 24),   # 121 frames
    (4.0, 24),   # 97 frames
    (3.0, 24),   # 73 frames
    (2.0, 24),   # 49 frames
    (1.0, 24),   # 25 frames
    (5.0, 16),   # 81 frames
]
```

### Problem: Video looks blurry/low quality

```python
# Increase quality
job = engine.generate_video(
    prompt="...",
    steps=30,           # More steps
    cfg=7.0,            # Higher CFG
    width=1280,         # Full resolution
    height=704,
    sampler_name="dpmpp_2m",
    scheduler="karras",
)
```

### Problem: Generation too slow

```python
# Speed up
job = engine.generate_video(
    prompt="...",
    steps=15,           # Fewer steps
    width=896,          # Lower resolution
    height=512,
    duration=2.0,       # Shorter video
    fps=16,             # Lower FPS
    sampler_name="euler",
)
```

### Problem: Output not matching prompt

```python
# Strengthen prompt adherence
job = engine.generate_video(
    prompt="...",
    negative_prompt="blurry, low quality, distorted, ugly, deformed, noisy, artifacts",
    cfg=8.0,            # Higher CFG
    steps=25,
)
```

---

## Batch Processing Example

```python
prompts = [
    "Sunrise over mountains",
    "Ocean waves at sunset",
    "Forest in autumn",
    "City skyline at night",
    "Desert dunes with stars",
]

jobs = []
for prompt in prompts:
    job = engine.generate_video(
        prompt=prompt,
        duration=3.0,
        fps=24,
    )
    jobs.append(job)
    print(f"Started: {job.job_id} - {prompt}")

# Wait for all
import time
pending = set(j.job_id for j in jobs)
while pending:
    for job_id in list(pending):
        result = engine.get_job_status(job_id)
        if result.status.value in ("completed", "failed", "cancelled", "timeout"):
            print(f"{job_id}: {result.status.value}")
            pending.remove(job_id)
    if pending:
        time.sleep(10)

print("All jobs completed!")
```

---

## Integration with Backend

### Async Job Submission

```python
# Backend receives request
def handle_generate_request(request_data):
    job = engine.generate_video(
        prompt=request_data["prompt"],
        duration=request_data.get("duration", 5),
        fps=request_data.get("fps", 24),
        # ... other params
    )
    
    # Return immediately with job_id
    return {
        "job_id": job.job_id,
        "status": "accepted",
        "poll_url": f"/api/v1/jobs/{job.job_id}"
    }

# Frontend polls
async function pollJob(jobId) {
    while (true) {
        const response = await fetch(`/api/v1/jobs/${jobId}`);
        const job = await response.json();
        
        if (['completed', 'failed', 'cancelled', 'timeout'].includes(job.status)) {
            return job;
        }
        
        await new Promise(r => setTimeout(r, 5000));
    }
}
```

---

## Prompt Engineering Tips

### Structure
```
[Subject] + [Action/Motion] + [Environment] + [Lighting] + [Style/Quality] + [Technical]
```

### Example
```
"A red Ferrari" + "drifting around mountain hairpin turn" + 
"Alpine pass, pine trees, cliff edge" + 
"Golden hour, volumetric lighting, lens flare" + 
"Cinematic, photorealistic, 8k, highly detailed" + 
"24mm wide angle, f/2.8, motion blur, professional automotive photography"
```

### Negative Prompt Essentials
```
"blurry, low quality, distorted, ugly, deformed, noisy, artifacts, watermark, text, signature, oversaturated, underexposed, static, frozen, choppy, jittery, morphing, glitching"
```

### Style Modifiers

| Style | Add to Prompt |
|-------|---------------|
| Cinematic | "cinematic lighting, film grain, color grading, letterbox" |
| Photorealistic | "photorealistic, 8k, raw photo, DSLR, sharp focus" |
| Anime | "anime style, cel shaded, vibrant colors, Studio Ghibli" |
| Oil Painting | "oil painting, brushstrokes, impasto, classical art" |
| Cyberpunk | "neon lights, rain, holograms, high contrast, synthwave" |
| Documentary | "documentary style, handheld, natural light, candid" |