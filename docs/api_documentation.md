# MotionMind AI - API Documentation

## Base URL
```
http://localhost:8002/api/v1
```

## Authentication
Currently no authentication required. Add reverse proxy for production.

---

## Endpoints

### Health Check
```http
GET /health
```

**Response:**
```json
{
  "status": "ok",
  "service": "motionmind-api"
}
```

---

### System Status
```http
GET /api/v1/status
```

**Response:**
```json
{
  "connected": true,
  "comfyui_url": "http://127.0.0.1:8188",
  "system_stats": {
    "devices": [
      {
        "name": "NVIDIA GeForce RTX 4090",
        "vram_total": 24576,
        "vram_free": 18432,
        "type": "cuda"
      }
    ]
  },
  "available_workflows": {
    "text_to_video": ["workflows/wan22_5b_text_to_video_api.json"],
    "image_to_video": ["workflows/wan22_5b_image_to_video_api.json"]
  },
  "job_stats": {
    "pending": 2,
    "queued": 1,
    "running": 1,
    "completed": 45,
    "failed": 3,
    "cancelled": 2,
    "timeout": 0,
    "total": 54
  }
}
```

---

### Generate Video (Text-to-Video)

```http
POST /api/v1/generate/video
Content-Type: application/json
```

**Request:**
```json
{
  "prompt": "A cinematic car driving through a futuristic city at sunset",
  "negative_prompt": "blurry, low quality, distorted, ugly, static, watermark, text",
  "duration": 5.0,
  "fps": 24,
  "width": 1280,
  "height": 704,
  "steps": 20,
  "cfg": 5.0,
  "seed": null,
  "sampler_name": "uni_pc",
  "scheduler": "simple",
  "workflow_type": "text_to_video"
}
```

**Response (202 Accepted):**
```json
{
  "job_id": "a1b2c3d4",
  "status": "queued",
  "output_path": null,
  "error": null,
  "prompt_id": "comfyui-prompt-uuid",
  "workflow_type": "text_to_video"
}
```

**Field Validation:**
| Field | Type | Required | Default | Constraints |
|-------|------|----------|---------|-------------|
| prompt | string | Yes | - | min 1 char |
| negative_prompt | string | No | "" | - |
| duration | float | No | 5.0 | > 0, must satisfy 4n+1 frame rule |
| fps | int | No | 24 | > 0 |
| width | int | No | 1280 | > 0 |
| height | int | No | 704 | > 0 |
| steps | int | No | 20 | > 0 |
| cfg | float | No | 5.0 | > 0 |
| seed | int/null | No | null | - |
| sampler_name | string | No | "uni_pc" | enum |
| scheduler | string | No | "simple" | enum |
| workflow_type | string | No | "text_to_video" | "text_to_video" or "image_to_video" |

**Frame Count Rule (4n+1):** Wan 2.2 requires `duration * fps + 1 = 4n + 1`. Valid combinations at 24 fps: 1s (25), 2s (49), 3s (73), 4s (97), 5s (121) frames.

---

### Generate Video (Image-to-Video)

```http
POST /api/v1/generate/video-from-image
Content-Type: application/json
```

**Request:**
```json
{
  "prompt": "The car accelerates forward, wheels spinning, camera follows smoothly",
  "image_path": "/path/to/input_image.png",
  "negative_prompt": "blurry, low quality, distorted",
  "duration": 3.0,
  "fps": 24,
  "width": 1280,
  "height": 704,
  "steps": 20,
  "cfg": 5.0,
  "seed": null,
  "sampler_name": "uni_pc",
  "scheduler": "simple"
}
```

**Response (202 Accepted):**
```json
{
  "job_id": "e5f6g7h8",
  "status": "queued",
  "output_path": null,
  "error": null,
  "prompt_id": "comfyui-prompt-uuid",
  "workflow_type": "image_to_video"
}
```

**Additional Field:**
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| image_path | string | Yes | Path to input image on server |

---

### Generate Image (Text-to-Image)

```http
POST /api/v1/generate/image
Content-Type: application/json
```

**Request:**
```json
{
  "prompt": "A beautiful sunset over mountains, photorealistic, 8k",
  "negative_prompt": "blurry, low quality, watermark, text",
  "width": 1024,
  "height": 1024,
  "steps": 20,
  "cfg": 7.0,
  "seed": null,
  "batch_size": 1,
  "sampler_name": "uni_pc",
  "scheduler": "simple"
}
```

**Response (202 Accepted):**
```json
{
  "job_id": "i9j0k1l2",
  "status": "queued",
  "output_path": null,
  "error": null,
  "prompt_id": "comfyui-prompt-uuid",
  "workflow_type": "text_to_image"
}
```

---

### Get Job Status

```http
GET /api/v1/jobs/{job_id}
```

**Response:**
```json
{
  "job_id": "a1b2c3d4",
  "status": "running",
  "output_paths": [],
  "error": null,
  "prompt_id": "comfyui-prompt-uuid",
  "workflow_type": "text_to_video",
  "config": {...},
  "created_at": 1705324800.123,
  "started_at": 1705324805.456,
  "completed_at": null,
  "metadata": {}
}
```

**Status Values:**
| Status | Description |
|--------|-------------|
| pending | Job created, not yet submitted |
| queued | Submitted to ComfyUI, waiting in queue |
| running | Actively generating |
| completed | Finished successfully |
| failed | Generation error |
| cancelled | User cancelled |
| timeout | Exceeded max wait time |

---

### Get Job Result (Terminal States Only)

```http
GET /api/v1/jobs/{job_id}/result
```

**Response (Completed):**
```json
{
  "job_id": "a1b2c3d4",
  "status": "completed",
  "output_paths": ["/outputs/2025-01-15/video/a1b2c3d4_143022.mp4"],
  "error": null,
  "prompt_id": "comfyui-prompt-uuid",
  "workflow_type": "text_to_video",
  "config": {...},
  "created_at": 1705324800.123,
  "started_at": 1705324805.456,
  "completed_at": 1705325100.789,
  "metadata": {}
}
```

---

### Cancel Job

```http
POST /api/v1/jobs/{job_id}/cancel
```

**Response:**
```json
{
  "job_id": "a1b2c3d4",
  "status": "cancelled",
  "output_path": null,
  "error": "Job cancelled by user",
  "prompt_id": "comfyui-prompt-uuid",
  "workflow_type": "text_to_video"
}
```

---

### List Jobs

```http
GET /api/v1/jobs?status=completed&limit=10
```

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| status | string | - | Filter: pending, queued, running, completed, failed, cancelled, timeout |
| limit | int | 100 | Max results (1-1000) |

**Response:**
```json
{
  "jobs": [...],
  "total": 50,
  "stats": {
    "pending": 2,
    "queued": 1,
    "running": 1,
    "completed": 45,
    "failed": 3,
    "cancelled": 2,
    "timeout": 0,
    "total": 54
  }
}
```

---

### List Outputs

```http
GET /api/v1/outputs?file_type=video&limit=10
```

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| file_type | string | - | video, image, gif |
| job_id | string | - | Filter by job ID |
| limit | int | 100 | Max results (1-1000) |

**Response:**
```json
{
  "outputs": [
    {
      "path": "/outputs/2025-01-15/video/a1b2c3d4_143022.mp4",
      "filename": "a1b2c3d4_143022.mp4",
      "file_type": "video",
      "size_bytes": 7386680,
      "size_mb": 7.04,
      "created_at": "2025-01-15T14:30:22.123456",
      "metadata": {
        "config": {...},
        "prompt_id": "comfyui-prompt-uuid"
      }
    }
  ],
  "total": 1,
  "storage_stats": {
    "total_files": 45,
    "total_size_bytes": 325478912,
    "total_size_mb": 310.4,
    "total_size_gb": 0.3,
    "by_type": {
      "video": {"count": 30, "size_mb": 280.5},
      "image": {"count": 15, "size_mb": 29.9},
      "gif": {"count": 0, "size_mb": 0},
      "unknown": {"count": 0, "size_mb": 0}
    }
  }
}
```

---

### Get Output Info

```http
GET /api/v1/outputs/{output_path}
```

---

### List Workflows

```http
GET /api/v1/workflows
```

**Response:**
```json
{
  "text_to_video": ["workflows/wan22_5b_text_to_video_api.json"],
  "image_to_video": ["workflows/wan22_5b_image_to_video_api.json"]
}
```

---

### Get Workflow Requirements

```http
GET /api/v1/workflows/{workflow_type}/requirements
```

**Response:**
```json
{
  "required_nodes": {
    "sampler": "KSampler",
    "positive_prompt": "CLIPTextEncode",
    "negative_prompt": "CLIPTextEncode",
    "unet_loader": "UNETLoader",
    "clip_loader": "CLIPLoader",
    "vae_loader": "VAELoader",
    "latent": "Wan22TextToVideoLatent",
    "vae_decode": "VAEDecode",
    "create_video": "CreateVideo",
    "save_video": "SaveVideo"
  },
  "models": [
    "wan2.2_t2v_5B_fp16.safetensors",
    "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
    "wan2.2_vae.safetensors"
  ]
}
```

---

### Validate Workflow

```http
GET /api/v1/workflows/{workflow_type}/validate
```

**Response:**
```json
{
  "workflow_type": "text_to_video",
  "valid": true
}
```

---

## Error Responses

### 400 Bad Request
```json
{
  "detail": "Configuration error message"
}
```

### 404 Not Found
```json
{
  "detail": "Job not found: a1b2c3d4"
}
```

### 422 Validation Error
```json
{
  "detail": [
    {
      "loc": ["body", "duration"],
      "msg": "Input should be greater than 0",
      "type": "value_error.number.not_gt"
    }
  ]
}
```

### 503 Service Unavailable
```json
{
  "detail": "ComfyUI not connected"
}
```

---

## Example Usage (cURL)

```bash
# Generate video
curl -X POST http://localhost:8002/api/v1/generate/video \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A cinematic car driving through a futuristic city",
    "duration": 5,
    "fps": 24,
    "width": 1280,
    "height": 704
  }'

# Check job status
curl http://localhost:8002/api/v1/jobs/a1b2c3d4

# Get final result
curl http://localhost:8002/api/v1/jobs/a1b2c3d4/result

# List recent videos
curl "http://localhost:8002/api/v1/outputs?file_type=video&limit=10"
```

---

## Python Client Example

```python
import requests
import time

BASE = "http://localhost:8002/api/v1"

# Submit job
resp = requests.post(f"{BASE}/generate/video", json={
    "prompt": "A cinematic car driving through a futuristic city",
    "duration": 5,
    "fps": 24,
})
job = resp.json()
job_id = job["job_id"]

# Poll for completion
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