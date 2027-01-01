# MotionMind AI - Testing Instructions

## Overview

This document describes how to run tests for the MotionMind AI Video Generation Engine. All tests are designed to run **without GPU, ComfyUI server, or cloud credits** using comprehensive mocking.

## Test Structure

```
video_engine/
├── tests/
│   └── test_engine.py          # Engine, config, workflow, client, job, output tests
├── scripts/
│   └── test_video_client.py    # Legacy ComfyUI client tests
└── motionmind/                 # Source code under test
```

## Running Tests

### Prerequisites

```bash
# Core dependencies (already installed)
pip install requests pymediainfo

# For API tests (optional - requires fastapi)
pip install fastapi uvicorn pydantic httpx
```

### Run All Tests

```bash
cd /path/to/video_engine

# Engine tests (31 tests)
python -m unittest tests.test_engine -v

# Legacy client tests (14 tests)
cd scripts
python -m unittest test_video_client -v
```

### Run Specific Test Classes

```bash
# Config tests only
python -m unittest tests.test_engine.TestConfig -v

# Workflow tests only
python -m unittest tests.test_engine.TestWorkflowManager -v

# Client tests only
python -m unittest tests.test_engine.TestComfyUIClient -v

# Job manager tests only
python -m unittest tests.test_engine.TestJobManager -v

# Output manager tests only
python -m unittest tests.test_engine.TestOutputManager -v

# Generation engine tests only
python -m unittest tests.test_engine.TestGenerationEngine -v
```

### Run with Coverage (if pytest-cov installed)

```bash
pip install pytest pytest-cov
python -m pytest tests/ --cov=motionmind --cov-report=html
```

## Test Categories

### 1. Configuration Tests (`TestConfig`)

Tests for `GenerationConfig`, `VideoConfig`, `ImageConfig`, `EngineConfig`.

| Test | Description |
|------|-------------|
| `test_generation_config_valid` | Valid config passes validation |
| `test_generation_config_empty_prompt` | Empty prompt raises ConfigurationError |
| `test_generation_config_invalid_resolution` | Negative dimensions raise error |
| `test_video_config_valid` | Valid video config with frame count |
| `test_video_config_invalid_duration` | Zero/negative duration raises error |
| `test_video_config_4n_plus_1_rule` | Frame count validation (4n+1) |
| `test_image_config_valid` | Valid image config |
| `test_engine_config_defaults` | EngineConfig default values |

**Key Validation**: Wan 2.2 frame count rule - `duration * fps + 1` must equal `4n + 1`

### 2. Workflow Tests (`TestWorkflowManager`)

Tests for `WorkflowManager` and workflow loading/validation.

| Test | Description |
|------|-------------|
| `test_load_workflow` | Loads workflow JSON successfully |
| `test_validate_missing_nodes` | Detects missing required nodes |
| `test_apply_video_config` | Applies config to workflow nodes |
| `test_save_workflow` | Saves configured workflow to file |

**Test Workflow**: Creates minimal valid workflow with all required node types.

### 3. Client Tests (`TestComfyUIClient`)

Tests for `ComfyUIClient` with mocked HTTP responses.

| Test | Description |
|------|-------------|
| `test_check_connection_success` | Successful /system_stats call |
| `test_check_connection_failure` | Handles connection errors |
| `test_queue_prompt_success` | Successful job submission |
| `test_queue_prompt_missing_id` | Handles missing prompt_id in response |
| `test_wait_for_completion_success` | Polling returns completed job |
| `test_wait_for_completion_failure` | Handles generation errors |

**Mocking**: Uses `@patch("motionmind.client.requests.Session.get")` for history polling.

### 4. Job Manager Tests (`TestJobManager`)

Tests for `JobManager`, `JobStatus`, `JobResult`.

| Test | Description |
|------|-------------|
| `test_create_job` | Creates job with UUID and PENDING status |
| `test_get_job` | Retrieves job by ID |
| `test_get_nonexistent_job` | Returns None for missing job |
| `test_update_job_status` | Updates status with timestamps |
| `test_list_jobs` | Lists all jobs |
| `test_list_jobs_filtered` | Filters by status |
| `test_job_stats` | Aggregates statistics |

**Thread Safety**: Uses `RLock` for concurrent access.

### 5. Output Manager Tests (`TestOutputManager`)

Tests for `OutputManager`, `OutputInfo`.

| Test | Description |
|------|-------------|
| `test_save_output` | Moves file to organized location |
| `test_list_outputs` | Lists outputs with metadata |
| `test_get_storage_stats` | Calculates disk usage by type |

**Organization**: Date/type subdirectories with JSON metadata sidecars.

### 6. Engine Tests (`TestGenerationEngine`)

Integration tests for `GenerationEngine` with mocked client.

| Test | Description |
|------|-------------|
| `test_create_engine` | Factory function creates engine |
| `test_get_available_workflows` | Discovers workflows by type |
| `test_generate_video_mocked` | Full generation flow (mocked) |

**Mocking**: Patches `ComfyUIClient` methods and `threading.Thread.start`.

### 7. Legacy Client Tests (`scripts/test_video_client.py`)

Original client tests (14 tests) for `MotionMindVideoClient`.

| Test | Description |
|------|-------------|
| `test_connection_success` | Successful connection |
| `test_connection_failure` | Connection refused |
| `test_connection_timeout` | Request timeout |
| `test_job_submission_success` | Valid workflow submission |
| `test_job_submission_missing_workflow` | FileNotFoundError |
| `test_job_submission_invalid_response` | Missing prompt_id |
| `test_job_submission_http_error` | HTTP error handling |
| `test_wait_for_completion_success` | Completed job |
| `test_wait_for_completion_failure` | Error status |
| `test_wait_for_completion_timeout` | Timeout handling |
| `test_wait_for_completion_http_error` | HTTP error during polling |
| `test_download_outputs_success` | Single file download |
| `test_download_outputs_multiple_files` | Multiple outputs |
| `test_download_outputs_http_error` | Download failure |

---

## Test Design Principles

### 1. No External Dependencies

- **No GPU required** - All ComfyUI calls mocked
- **No ComfyUI server** - HTTP responses mocked
- **No cloud credits** - No actual generation
- **No model files** - Workflow JSON created in memory

### 2. Comprehensive Mocking

```python
# Example: Mocking ComfyUI client
@patch("motionmind.client.requests.Session.get")
def test_wait_for_completion(self, mock_get):
    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "prompt-123": {
            "status": {"status_str": "success", "completed": True},
            "outputs": {}
        }
    }
    mock_get.return_value = mock_response
    
    result = client.wait_for_completion("prompt-123", interval=0)
    self.assertTrue(result["status"]["completed"])
```

### 3. Temporary Files

```python
# Example: Temporary workflow file
with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
    json.dump(workflow, f)
    workflow_path = Path(f.name)

try:
    # Test with workflow_path
    manager = WorkflowManager(workflow_path, WorkflowType.TEXT_TO_VIDEO)
finally:
    workflow_path.unlink()  # Cleanup
```

### 4. Isolation

- Each test creates its own instances
- No shared state between tests
- `setUp()` / `tearDown()` for common fixtures

---

## Expected Test Output

### Successful Run (Engine Tests)

```
test_check_connection_failure ... ok
test_check_connection_success ... ok
test_queue_prompt_missing_id ... ok
test_queue_prompt_success ... ok
test_wait_for_completion_failure ... ok
test_wait_for_completion_success ... ok
test_engine_config_defaults ... ok
test_generation_config_empty_prompt ... ok
test_generation_config_invalid_resolution ... ok
test_generation_config_valid ... ok
test_image_config_valid ... ok
test_video_config_4n_plus_1_rule ... ok
test_video_config_invalid_duration ... ok
test_video_config_valid ... ok
test_create_engine ... ok
test_generate_video_mocked ... ok
test_get_available_workflows ... ok
test_create_job ... ok
test_get_job ... ok
test_get_nonexistent_job ... ok
test_job_stats ... ok
test_list_jobs ... ok
test_list_jobs_filtered ... ok
test_update_job_status ... ok
test_get_storage_stats ... ok
test_list_outputs ... ok
test_save_output ... ok
test_apply_video_config ... ok
test_load_workflow ... ok
test_save_workflow ... ok
test_validate_missing_nodes ... ok

----------------------------------------------------------------------
Ran 31 tests in 0.035s

OK
```

### Successful Run (Client Tests)

```
test_connection_failure ... ok
test_connection_success ... ok
test_connection_timeout ... ok
test_download_outputs_http_error ... ok
test_download_outputs_multiple_files ... ok
test_download_outputs_success ... ok
test_job_submission_http_error ... ok
test_job_submission_invalid_response ... ok
test_job_submission_missing_workflow ... ok
test_job_submission_success ... ok
test_wait_for_completion_failure ... ok
test_wait_for_completion_http_error ... ok
test_wait_for_completion_success ... ok
test_wait_for_completion_timeout ... ok

----------------------------------------------------------------------
Ran 14 tests in 0.114s

OK
```

---

## Debugging Failed Tests

### Common Issues

| Issue | Cause | Fix |
|-------|-------|-----|
| `ModuleNotFoundError: motionmind` | PYTHONPATH not set | Run from project root or `cd tests && python -m unittest` |
| `ConfigurationError not defined` | Missing import | Add `from .exceptions import ConfigurationError` |
| `Multiple nodes found for positive_prompt` | Test workflow has duplicate CLIPTextEncode | Expected warning, not error |
| `AssertionError: RUNNING != PENDING` | Thread starts immediately | Check status in `[PENDING, RUNNING]` |

### Verbose Output

```bash
# Maximum verbosity
python -m unittest tests.test_engine -v 2>&1 | head -100

# With test names
python -m unittest tests.test_engine.TestConfig.test_video_config_4n_plus_1_rule -v
```

### Debug Single Test

```python
# Add to test temporarily
import logging
logging.basicConfig(level=logging.DEBUG)
```

---

## Continuous Integration

### GitHub Actions Example

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install requests pymediainfo
      
      - name: Run engine tests
        run: |
          cd video_engine
          python -m unittest tests.test_engine -v
      
      - name: Run client tests
        run: |
          cd video_engine/scripts
          python -m unittest test_video_client -v
```

---

## Test Coverage Goals

| Component | Target | Current |
|-----------|--------|---------|
| Config | 100% | ✓ |
| Workflow | 95% | ✓ |
| Client | 95% | ✓ |
| Job Manager | 100% | ✓ |
| Output Manager | 90% | ✓ |
| Engine | 85% | ✓ |
| API | 80% | Requires FastAPI |

---

## Adding New Tests

### For New Config Parameters

```python
def test_new_parameter_validation(self):
    config = VideoConfig(prompt="test", new_param=invalid_value)
    with self.assertRaises(ConfigurationError):
        config.validate()
```

### For New Workflow Types

```python
def test_new_workflow_type(self):
    # Add to WorkflowType enum
    # Add to WORKFLOW_REQUIREMENTS
    # Create test workflow JSON
    # Test loading and validation
    pass
```

### For New API Endpoints

```python
def test_new_endpoint(self):
    response = self.client.post("/api/v1/new-endpoint", json={...})
    self.assertEqual(response.status_code, 200)
```

---

## Performance Testing (Manual)

For actual generation performance (requires GPU):

```bash
# Start ComfyUI with GPU
cd ComfyUI
python main.py --listen 127.0.0.1 --port 8188 --gpu-only

# Run generation benchmark
cd video_engine
python -c "
from motionmind import create_engine
import time

engine = create_engine()
start = time.time()
job = engine.generate_video('A test video', duration=1, fps=24)
while True:
    result = engine.get_job_status(job.job_id)
    if result.status.value in ('completed', 'failed'):
        break
    time.sleep(2)
print(f'Total time: {time.time() - start:.1f}s')
print(f'Output: {result.output_paths}')
"
```