# MotionMind AI - API Integration Documentation

## Overview

This document describes how to integrate the MotionMind AI Video Generation Engine with the main MotionMind AI backend via the REST API.

## Base URL

```
http://localhost:8000/api/v1
```

## Authentication

Currently no authentication required (add as needed for production).

## Endpoints

### System Status

#### GET /health
Health check endpoint.

**Response**:
```json
{
  "status": "ok",
  "service": "motionmind-api"
}
```

#### GET /status
Get system status, ComfyUI connection, and job statistics.

**Response**:
```json
{
  "connected": true,
  "comfyui_url": "http://127.0.0.1:8188",
  "system_stats": {
    "system": {
      "os": "Linux",
      "python_version": "3.10.12",
      "pytorch_version": "2.3.0",
      "cuda_version": "12.1"
    },
    "devices": [
      {
        "name": "NVIDIA RTX 4090",
        "vram_total": 24576,
        "vram_free": 18432
      }
    ]
  },
  "available_workflows": {
    "text_to_video": ["workflows/wan22_t2v_5b.json"],
    "image_to_video": ["workflows/wan22_i2v_5b.json"],
    "text_to_image": ["workflows/wan22_t2i.json"]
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

### Video Generation

#### POST /generate/video
Generate video from text prompt (text-to-video).

**Request**:
```json
{
  "prompt": "A cinematic car driving through a futuristic city at sunset, neon lights reflecting on wet streets",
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

**Response** (202 Accepted):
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

**Parameters**:

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| prompt | string | Yes | - | Text description |
| negative_prompt | string | No | "" | Things to avoid |
| duration | float | No | 5.0 | Seconds (must satisfy 4n+1 rule) |
| fps | int | No | 24 | Frames per second |
| width | int | No | 1280 | Output width |
| height | int | No | 704 | Output height |
| steps | int | No | 20 | Sampling steps |
| cfg | float | No | 5.0 | CFG scale |
| seed | int/null | No | null | Random seed |
| sampler_name | string | No | "uni_pc" | Sampler algorithm |
| scheduler | string | No | "simple" | Noise scheduler |
| workflow_type | string | No | "text_to_video" | "text_to_video" or "image_to_video" |

**Frame Count Rule**: `duration * fps + 1` must equal `4n + 1` (e.g., 5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49, 53, 57, 61, 65, 69, 73, 77, 81, 85, 89, 93, 97, 101, 105, 109, 113, 117, 121...)

At 24 FPS: 5.0s = 121 frames ✓, 1.0s = 25 frames ✓

---

#### POST /generate/video-from-image
Generate video from input image + prompt (image-to-video).

**Request**:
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

**Response** (202 Accepted): Same as text-to-video.

**Additional Parameter**:
- `image_path`: Path to input image (must be accessible by server)

---

### Image Generation

#### POST /generate/image
Generate image from text prompt.

**Request**:
```json
{
  "prompt": "A beautiful sunset over mountains, photorealistic, 8k, highly detailed",
  "negative_prompt": "blurry, low quality, distorted, ugly, watermark, text, signature",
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

**Response** (202 Accepted):
```json
{
  "job_id": "e5f6g7h8",
  "status": "queued",
  "output_path": null,
  "error": null,
  "prompt_id": "comfyui-prompt-uuid",
  "workflow_type": "text_to_image"
}
```

**Parameters**:

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| prompt | string | Yes | - | Text description |
| negative_prompt | string | No | "" | Things to avoid |
| width | int | No | 1024 | Output width |
| height | int | No | 1024 | Output height |
| steps | int | No | 20 | Sampling steps |
| cfg | float | No | 7.0 | CFG scale |
| seed | int/null | No | null | Random seed |
| batch_size | int | No | 1 | Number of images (1-4) |
| sampler_name | string | No | "uni_pc" | Sampler algorithm |
| scheduler | string | No | "simple" | Noise scheduler |

---

### Job Management

#### GET /jobs/{job_id}
Get current job status.

**Response**:
```json
{
  "job_id": "a1b2c3d4",
  "status": "running",
  "output_paths": [],
  "error": null,
  "prompt_id": "comfyui-prompt-uuid",
  "workflow_type": "text_to_video",
  "config": {
    "prompt": "A cinematic car...",
    "duration": 5.0,
    "fps": 24,
    "width": 1280,
    "height": 704
  },
  "created_at": 1705324800.123,
  "started_at": 1705324805.456,
  "completed_at": null,
  "metadata": {}
}
```

**Status Values**:
- `pending` - Job created, not yet submitted
- `queued` - Submitted to ComfyUI, waiting in queue
- `running` - Actively generating
- `completed` - Finished successfully
- `failed` - Generation error
- `cancelled` - User cancelled
- `timeout` - Exceeded max wait time

---

#### GET /jobs/{job_id}/result
Get final job result (for completed jobs).

**Response**: Same as status, but only returns for terminal states (completed, failed, cancelled, timeout).

---

#### POST /jobs/{job_id}/cancel
Cancel a running/queued job.

**Response**:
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

#### GET /jobs
List jobs with optional filtering.

**Query Parameters**:
- `status` - Filter by status (pending, queued, running, completed, failed, cancelled, timeout)
- `limit` - Max results (1-1000, default 100)

**Response**:
```json
{
  "jobs": [
    {
      "job_id": "a1b2c3d4",
      "status": "completed",
      "output_paths": ["/outputs/2025-01-15/video/a1b2c3d4_120000.mp4"],
      "error": null,
      "prompt_id": "comfyui-prompt-uuid",
      "workflow_type": "text_to_video",
      "config": {...},
      "created_at": 1705324800.123,
      "started_at": 1705324805.456,
      "completed_at": 1705325100.789,
      "metadata": {}
    }
  ],
  "total": 1,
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

### Output Management

#### GET /outputs
List generated output files.

**Query Parameters**:
- `file_type` - Filter by type: "video", "image", "gif"
- `job_id` - Filter by job ID
- `limit` - Max results (1-1000, default 100)

**Response**:
```json
{
  "outputs": [
    {
      "path": "/outputs/2025-01-15/video/a1b2c3d4_120000.mp4",
      "filename": "a1b2c3d4_120000.mp4",
      "file_type": "video",
      "size_bytes": 7386680,
      "size_mb": 7.04,
      "created_at": "2025-01-15T12:00:00",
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

#### GET /outputs/{output_path}
Get detailed info for a specific output file.

**Response**: Same as single item in outputs list.

---

### Workflow Information

#### GET /workflows
List available workflow files by type.

**Response**:
```json
{
  "text_to_video": ["workflows/wan22_t2v_5b.json"],
  "image_to_video": ["workflows/wan22_i2v_5b.json"],
  "text_to_image": ["workflows/wan22_t2i.json"]
}
```

---

#### GET /workflows/{workflow_type}/requirements
Get model and node requirements for a workflow type.

**Response**:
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

#### GET /workflows/{workflow_type}/validate
Validate a workflow type can be loaded.

**Response**:
```json
{
  "workflow_type": "text_to_video",
  "valid": true
}
```

---

## Integration Examples

### Python Client

```python
import requests
import time

BASE_URL = "http://localhost:8000/api/v1"

def generate_video(prompt, **kwargs):
    """Generate video and wait for completion."""
    # Submit job
    response = requests.post(f"{BASE_URL}/generate/video", json={
        "prompt": prompt,
        **kwargs
    })
    response.raise_for_status()
    job = response.json()
    job_id = job["job_id"]
    print(f"Job started: {job_id}")

    # Poll for completion
    while True:
        response = requests.get(f"{BASE_URL}/jobs/{job_id}")
        response.raise_for_status()
        job = response.json()
        print(f"Status: {job['status']}")

        if job["status"] in ("completed", "failed", "cancelled", "timeout"):
            break
        time.sleep(5)

    return job

# Usage
result = generate_video(
    "A cinematic car driving through a futuristic city",
    duration=5,
    fps=24,
    width=1280,
    height=704
)

if result["status"] == "completed":
    print(f"Video ready: {result['output_paths']}")
else:
    print(f"Failed: {result['error']}")
```

### JavaScript/TypeScript Client

```typescript
interface JobResponse {
  job_id: string;
  status: string;
  output_paths: string[];
  error: string | null;
  prompt_id: string | null;
  workflow_type: string;
}

interface VideoRequest {
  prompt: string;
  negative_prompt?: string;
  duration?: number;
  fps?: number;
  width?: number;
  height?: number;
  steps?: number;
  cfg?: number;
  seed?: number | null;
  sampler_name?: string;
  scheduler?: string;
  workflow_type?: string;
}

class MotionMindClient {
  constructor(private baseUrl: string = "http://localhost:8000/api/v1") {}

  async generateVideo(request: VideoRequest): Promise<JobResponse> {
    const response = await fetch(`${this.baseUrl}/generate/video`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    });
    if (!response.ok) throw new Error(await response.text());
    return response.json();
  }

  async getJobStatus(jobId: string): Promise<JobResponse> {
    const response = await fetch(`${this.baseUrl}/jobs/${jobId}`);
    if (!response.ok) throw new Error(await response.text());
    return response.json();
  }

  async waitForCompletion(jobId: string, intervalMs: number = 5000): Promise<JobResponse> {
    while (true) {
      const job = await this.getJobStatus(jobId);
      console.log(`Status: ${job.status}`);
      if (["completed", "failed", "cancelled", "timeout"].includes(job.status)) {
        return job;
      }
      await new Promise(r => setTimeout(r, intervalMs));
    }
  }
}

// Usage
const client = new MotionMindClient();
const job = await client.generateVideo({
  prompt: "A cinematic car driving through a futuristic city",
  duration: 5,
  fps: 24,
});
const result = await client.waitForCompletion(job.job_id);
```

### cURL Examples

```bash
# Generate video
curl -X POST http://localhost:8000/api/v1/generate/video \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A cinematic car driving through a futuristic city",
    "duration": 5,
    "fps": 24,
    "width": 1280,
    "height": 704
  }'

# Check job status
curl http://localhost:8000/api/v1/jobs/a1b2c3d4

# List recent jobs
curl "http://localhost:8000/api/v1/jobs?status=completed&limit=10"

# List outputs
curl "http://localhost:8000/api/v1/outputs?file_type=video&limit=20"

# Cancel job
curl -X POST http://localhost:8000/api/v1/jobs/a1b2c3d4/cancel
```

---

## Error Handling

### HTTP Status Codes

| Code | Meaning |
|------|---------|
| 200 | Success |
| 202 | Accepted (job queued) |
| 400 | Bad Request (invalid parameters) |
| 404 | Not Found (job/output not found) |
| 422 | Unprocessable Entity (validation error) |
| 500 | Internal Server Error |
| 503 | Service Unavailable (ComfyUI disconnected) |

### Error Response Format

```json
{
  "detail": "Error description"
}
```

Or for validation errors:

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

### Common Errors

| Error | Cause | Resolution |
|-------|-------|------------|
| "ComfyUI not connected" | Server down or wrong URL | Check ComfyUI is running at configured URL |
| "Frame count must follow 4n+1 rule" | Invalid duration/fps combo | Adjust to valid frame count (5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49, 53, 57, 61, 65, 69, 73, 77, 81, 85, 89, 93, 97, 101, 105, 109, 113, 117, 121) |
| "Workflow not found" | Missing workflow file | Add workflow to workflows/ directory |
| "Model not found" | Missing model in ComfyUI | Download model to ComfyUI models/ |
| "Job not found" | Invalid job_id | Check job_id exists |

---

## Rate Limits

No built-in rate limiting. Implement at reverse proxy (nginx, Cloudflare) if needed.

---

## Webhooks (Future)

Planned: Callback URLs for job completion notifications.

---

## SDK Generation

OpenAPI spec available at: `http://localhost:8000/openapi.json`

Generate client SDKs:
```bash
# Python
openapi-python-client generate --url http://localhost:8000/openapi.json

# TypeScript
openapi-typescript-codegen -i http://localhost:8000/openapi.json -o ./client
```