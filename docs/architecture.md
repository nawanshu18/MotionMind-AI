# MotionMind AI - Architecture Documentation

## Overview

The MotionMind AI Video Generation Engine follows a **modular, layered architecture** with clear separation of concerns. Each component has a single responsibility and communicates through well-defined interfaces.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                      GenerationEngine                            │
│  (Orchestrator: config → workflow → client → job → output)      │
└─────────────────────────────────────────────────────────────────┘
         │                  │                  │                  │
         ▼                  ▼                  ▼                  ▼
┌─────────────────┐ ┌───────────────┐ ┌─────────────┐ ┌────────────────┐
│    Config       │ │   Workflow    │ │   Client    │ │      Job       │
│  Management     │ │  Management   │ │  (ComfyUI)  │ │  Management    │
└─────────────────┘ └───────────────┘ └─────────────┘ └────────────────┘
         │                  │                  │                  │
         ▼                  ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Output Manager                              │
│         (File organization, metadata, storage stats)            │
└─────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────┐
│                        FastAPI Layer                             │
│            (REST API: generate, status, outputs, workflows)     │
└─────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Configuration Layer (`config.py`)

**Purpose**: Centralized configuration management with validation.

**Classes**:
- `GenerationConfig` - Base config (prompt, resolution, sampling params)
- `VideoConfig` - Video-specific (duration, fps, 4n+1 frame validation)
- `ImageConfig` - Image-specific (batch_size)
- `EngineConfig` - Global settings (paths, timeouts, ComfyUI URL)

**Key Features**:
- Dataclass-based with type hints
- Automatic validation on `validate()` call
- Wan 2.2 frame count rule enforcement (4n+1)
- Serialization to/from dictionaries

### 2. Workflow Layer (`workflow.py`)

**Purpose**: Load, validate, and parameterize ComfyUI workflows.

**Classes**:
- `WorkflowManager` - Main workflow handler
- `WorkflowType` - Enum (TEXT_TO_VIDEO, IMAGE_TO_VIDEO, TEXT_TO_IMAGE)
- `WORKFLOW_REQUIREMENTS` - Node/type requirements per workflow type

**Key Features**:
- JSON workflow loading with error handling
- Automatic node discovery by class_type
- Connection validation
- Parameter application per config type
- Workflow saving for debugging/reuse
- Workflow discovery from directory

**Node Mapping Strategy**:
```
Logical Name          → ComfyUI Node Type
─────────────────────────────────────────────────
sampler               → KSampler
positive_prompt       → CLIPTextEncode
negative_prompt       → CLIPTextEncode
unet_loader           → UNETLoader
clip_loader           → CLIPLoader
vae_loader            → VAELoader
latent                → Wan22TextToVideoLatent / Wan22ImageToVideoLatent / EmptyLatentImage
vae_decode            → VAEDecode
create_video          → CreateVideo
save_video            → SaveVideo
save_image            → SaveImage
```

### 3. Client Layer (`client.py`)

**Purpose**: ComfyUI REST API communication.

**Class**: `ComfyUIClient`

**Methods**:
| Method | Endpoint | Purpose |
|--------|----------|---------|
| `check_connection()` | GET /system_stats | Health check |
| `queue_prompt()` | POST /prompt | Submit workflow |
| `get_history()` | GET /history/{id} | Job status |
| `get_queue()` | GET /queue | Queue status |
| `wait_for_completion()` | Poll /history | Block until done |
| `cancel_job()` | POST /queue (delete) | Cancel job |
| `interrupt()` | POST /interrupt | Stop current |
| `download_output()` | GET /view | Download file |
| `download_outputs()` | Batch /view | Download all |
| `upload_image()` | POST /upload/image | Upload for i2v |
| `get_system_stats()` | GET /system_stats | GPU/memory info |
| `get_object_info()` | GET /object_info | Node schemas |

**Error Handling**:
- Custom exceptions (ConnectionError, GenerationError, TimeoutError, OutputError)
- Automatic retries (configurable)
- Detailed logging

### 4. Job Layer (`job.py`)

**Purpose**: Async job lifecycle management with thread safety.

**Classes**:
- `JobStatus` - Enum (PENDING, QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED, TIMEOUT)
- `JobResult` - Dataclass with full job metadata
- `JobManager` - Thread-safe job registry

**Features**:
- UUID-based job IDs (8-char short form)
- Status transitions with timestamps
- Callback registration for status changes
- Thread-safe operations (RLock)
- Job listing with filtering
- Statistics aggregation
- Automatic cleanup of old jobs

**Status Flow**:
```
PENDING → QUEUED → RUNNING → COMPLETED
                    ↘ FAILED
                    ↘ CANCELLED
                    ↘ TIMEOUT
```

### 5. Output Layer (`output.py`)

**Purpose**: Organized file management with metadata.

**Classes**:
- `OutputInfo` - File metadata (path, type, size, timestamps)
- `OutputManager` - File operations

**Organization**:
```
outputs/
├── 2025-01-15/
│   ├── video/
│   │   ├── job_a1b2_120000.mp4
│   │   └── job_a1b2_120000.mp4.json
│   └── image/
│       ├── job_c3d4_120001.png
│       └── job_c3d4_120001.png.json
```

**Features**:
- Date-based subdirectories
- Type-based subdirectories
- Duplicate handling (auto-increment)
- JSON metadata sidecars
- Storage statistics
- Cleanup by age

### 6. Engine Layer (`engine.py`)

**Purpose**: Main orchestration - ties all components together.

**Class**: `GenerationEngine`

**Public Methods**:

| Method | Purpose |
|--------|---------|
| `generate_video()` | Text-to-video generation |
| `generate_video_from_image()` | Image-to-video generation |
| `generate_image()` | Text-to-image generation |
| `get_job_status()` | Check job status |
| `get_job_result()` | Get completed result |
| `cancel_job()` | Cancel running job |
| `list_jobs()` | List/filter jobs |
| `get_job_stats()` | Job statistics |
| `list_outputs()` | List generated files |
| `get_output_info()` | File details |
| `get_storage_stats()` | Disk usage |
| `check_connection()` | ComfyUI health |
| `get_system_stats()` | System info |
| `get_available_workflows()` | Workflow discovery |
| `validate_workflow()` | Workflow check |

**Generation Flow**:
```
generate_video()
    │
    ├─► Create JobResult (PENDING)
    │
    ├─► Start background thread
    │       │
    │       ├─► Update status: RUNNING
    │       │
    │       ├─► Get WorkflowManager for type
    │       │
    │       ├─► Apply VideoConfig to workflow
    │       │
    │       ├─► Save configured workflow
    │       │
    │       ├─► Client.queue_prompt() → prompt_id
    │       │
    │       ├─► JobManager.set_prompt_id()
    │       │
    │       ├─► Client.wait_for_completion()
    │       │
    │       ├─► Client.download_outputs()
    │       │
    │       ├─► OutputManager.save_outputs()
    │       │
    │       └─► JobManager.update_status(COMPLETED/FAILED)
    │
    └─► Return JobResult immediately (async)
```

### 7. API Layer (`api.py`)

**Purpose**: REST API for backend integration.

**Endpoints**:

| Category | Endpoints |
|----------|-----------|
| Health | GET /health, GET /api/v1/status |
| Video Gen | POST /api/v1/generate/video, POST /api/v1/generate/video-from-image |
| Image Gen | POST /api/v1/generate/image |
| Jobs | GET/POST /api/v1/jobs, GET /api/v1/jobs/{id}, GET /api/v1/jobs/{id}/result, POST /api/v1/jobs/{id}/cancel |
| Outputs | GET /api/v1/outputs, GET /api/v1/outputs/{path} |
| Workflows | GET /api/v1/workflows, GET /api/v1/workflows/{type}/requirements, GET /api/v1/workflows/{type}/validate |

**Request/Response Schemas**: Defined as Pydantic models for validation and OpenAPI docs.

## Data Flow

```
User Request
    │
    ▼
┌──────────────────────────────────────┐
│         API Layer (FastAPI)          │
│  - Request validation (Pydantic)     │
│  - Response serialization            │
└──────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────┐
│        GenerationEngine              │
│  - Config creation                   │
│  - Job creation                      │
│  - Background thread spawn           │
└──────────────────────────────────────┘
    │
    ▼ (background)
┌──────────────────────────────────────┐
│         WorkflowManager              │
│  - Load workflow JSON                │
│  - Apply config to nodes             │
│  - Validate connections              │
└──────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────┐
│         ComfyUIClient                │
│  - Queue prompt                      │
│  - Poll for completion               │
│  - Download outputs                  │
└──────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────┐
│         OutputManager                │
│  - Organize files                    │
│  - Write metadata                    │
└──────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────┐
│         JobManager                   │
│  - Update status                     │
│  - Trigger callbacks                 │
└──────────────────────────────────────┘
```

## Threading Model

- **Main Thread**: API requests, job creation, status queries
- **Worker Threads**: One per generation job (daemon threads)
- **Thread Safety**: JobManager uses RLock for all operations
- **Callbacks**: Executed in worker thread context (caller must handle)

## Error Handling Strategy

```
Exceptions (hierarchy)
├── MotionMindError (base)
│   ├── ConfigurationError (invalid params)
│   ├── WorkflowError (missing nodes, bad connections)
│   ├── ConnectionError (ComfyUI unreachable)
│   ├── GenerationError (ComfyUI returned error)
│   ├── TimeoutError (generation exceeded timeout)
│   ├── OutputError (download failed)
│   ├── JobNotFoundError (invalid job_id)
│   └── ModelNotFoundError (missing model files)
```

All exceptions caught at API layer → HTTP responses with appropriate status codes.

## Configuration Precedence

1. **EngineConfig** - Global defaults (paths, timeouts)
2. **VideoConfig/ImageConfig** - Per-generation parameters
3. **Workflow JSON** - Node defaults (overridden by config)
4. **ComfyUI Server** - Model availability, hardware limits

## Extensibility Points

1. **New Workflow Types**: Add to `WorkflowType` enum + `WORKFLOW_REQUIREMENTS`
2. **New Config Params**: Extend `GenerationConfig` dataclass
3. **New Client Methods**: Add to `ComfyUIClient`
4. **New Job Statuses**: Extend `JobStatus` enum
5. **New Output Types**: Extend `OutputManager._guess_type()`
6. **New API Endpoints**: Add to `create_app()`

## Testing Strategy

- **Unit Tests**: Each component tested in isolation with mocks
- **Integration Tests**: Engine tested with mocked client
- **No GPU Required**: All tests use mocked ComfyUI responses
- **Test Coverage**: Config, Workflow, Client, Job, Output, Engine, API