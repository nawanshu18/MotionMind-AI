"""
MotionMind AI - Tests for FastAPI Backend
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
import sys
import tempfile
import json

sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi.testclient import TestClient
from motionmind.api import create_app
from motionmind.engine import GenerationEngine, create_engine
from motionmind.job import JobStatus, JobResult
from motionmind.config import EngineConfig


class TestAPI(unittest.TestCase):
    """Test FastAPI endpoints."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.workflows_dir = self.temp_dir / "workflows"
        self.workflows_dir.mkdir()
        self.outputs_dir = self.temp_dir / "outputs"
        self.outputs_dir.mkdir()

        # Create minimal workflows for each type
        self.test_workflow = {
            "1": {"class_type": "KSampler", "inputs": {"seed": 1, "steps": 20, "cfg": 5, "sampler_name": "uni_pc", "scheduler": "simple", "denoise": 1, "model": ["2", 0], "positive": ["3", 0], "negative": ["4", 0], "latent_image": ["5", 0]}},
            "2": {"class_type": "ModelSamplingSD3", "inputs": {"shift": 8, "model": ["6", 0]}},
            "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "test", "clip": ["7", 0]}},
            "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "neg", "clip": ["7", 0]}},
            "5": {"class_type": "Wan22TextToVideoLatent", "inputs": {"width": 1280, "height": 704, "length": 121, "batch_size": 1, "vae": ["8", 0]}},
            "6": {"class_type": "UNETLoader", "inputs": {"unet_name": "test.safetensors", "weight_dtype": "default"}},
            "7": {"class_type": "CLIPLoader", "inputs": {"clip_name": "test.safetensors", "type": "wan", "device": "default"}},
            "8": {"class_type": "VAELoader", "inputs": {"vae_name": "test.safetensors"}},
            "9": {"class_type": "VAEDecode", "inputs": {"samples": ["1", 0], "vae": ["8", 0]}},
            "10": {"class_type": "CreateVideo", "inputs": {"fps": 24, "images": ["9", 0]}},
            "11": {"class_type": "SaveVideo", "inputs": {"filename_prefix": "test", "video": ["10", 0]}},
        }

        workflow_file = self.workflows_dir / "test_t2v.json"
        workflow_file.write_text(json.dumps(self.test_workflow))

        # Image workflow (different latent)
        img_workflow = self.test_workflow.copy()
        img_workflow["5"] = {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}}
        img_workflow["10"] = {"class_type": "SaveImage", "inputs": {"filename_prefix": "test", "images": ["9", 0]}}
        img_workflow.pop("11", None)

        img_workflow_file = self.workflows_dir / "test_t2i.json"
        img_workflow_file.write_text(json.dumps(img_workflow))

        # Create engine with mock client
        config = EngineConfig(
            comfyui_url="http://test:8188",
            workflows_dir=self.workflows_dir,
            outputs_dir=self.outputs_dir,
        )
        self.engine = GenerationEngine(config)

        # Mock the client methods
        self.engine.client.check_connection = Mock(return_value={"system": "ok"})
        self.engine.client.queue_prompt = Mock(return_value="prompt-123")
        self.engine.client.wait_for_completion = Mock(return_value={
            "status": {"status_str": "success", "completed": True},
            "outputs": {}
        })
        self.engine.client.download_outputs = Mock(return_value=[])
        self.engine.client.upload_image = Mock(return_value={"name": "input_image.png"})

        self.app = create_app(self.engine)
        self.client = TestClient(self.app)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_health_check(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_system_status(self):
        response = self.client.get("/api/v1/status")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["connected"])
        self.assertIn("job_stats", data)

    def test_generate_video(self):
        response = self.client.post("/api/v1/generate/video", json={
            "prompt": "A test video",
            "duration": 1,
            "fps": 24,
        })
        self.assertEqual(response.status_code, 202)
        data = response.json()
        self.assertIn("job_id", data)
        self.assertEqual(data["status"], "pending")
        self.assertEqual(data["workflow_type"], "text_to_video")

    def test_generate_video_invalid_workflow(self):
        response = self.client.post("/api/v1/generate/video", json={
            "prompt": "test",
            "workflow_type": "invalid_type",
        })
        self.assertEqual(response.status_code, 422)

    def test_generate_image(self):
        response = self.client.post("/api/v1/generate/image", json={
            "prompt": "A test image",
            "width": 1024,
            "height": 1024,
        })
        self.assertEqual(response.status_code, 202)
        data = response.json()
        self.assertIn("job_id", data)
        self.assertEqual(data["workflow_type"], "text_to_image")

    def test_generate_video_from_image_missing_file(self):
        response = self.client.post("/api/v1/generate/video-from-image", json={
            "prompt": "test",
            "image_path": "/nonexistent/image.png",
        })
        self.assertEqual(response.status_code, 404)

    def test_get_job_status(self):
        # First create a job
        response = self.client.post("/api/v1/generate/video", json={
            "prompt": "test",
            "duration": 1,
            "fps": 24,
        })
        job_id = response.json()["job_id"]

        # Get status
        response = self.client.get(f"/api/v1/jobs/{job_id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["job_id"], job_id)

    def test_get_nonexistent_job(self):
        response = self.client.get("/api/v1/jobs/nonexistent")
        self.assertEqual(response.status_code, 404)

    def test_cancel_job(self):
        response = self.client.post("/api/v1/generate/video", json={
            "prompt": "test",
            "duration": 1,
            "fps": 24,
        })
        job_id = response.json()["job_id"]

        response = self.client.post(f"/api/v1/jobs/{job_id}/cancel")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn(data["status"], ["cancelled", "failed"])

    def test_list_jobs(self):
        # Create a couple jobs
        self.client.post("/api/v1/generate/video", json={"prompt": "test1", "duration": 1, "fps": 24})
        self.client.post("/api/v1/generate/video", json={"prompt": "test2", "duration": 1, "fps": 24})

        response = self.client.get("/api/v1/jobs")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["total"], 2)
        self.assertIn("stats", data)

    def test_list_jobs_filtered(self):
        self.client.post("/api/v1/generate/video", json={"prompt": "test", "duration": 1, "fps": 24})

        response = self.client.get("/api/v1/jobs?status=pending")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertGreaterEqual(data["total"], 1)

    def test_list_outputs(self):
        response = self.client.get("/api/v1/outputs")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("outputs", data)
        self.assertIn("storage_stats", data)

    def test_list_workflows(self):
        response = self.client.get("/api/v1/workflows")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("text_to_video", data)

    def test_get_workflow_requirements(self):
        response = self.client.get("/api/v1/workflows/text_to_video/requirements")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("required_nodes", data)
        self.assertIn("models", data)

    def test_validate_workflow(self):
        response = self.client.get("/api/v1/workflows/text_to_video/validate")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("valid", data)

    def test_video_generation_request_validation(self):
        # Missing required prompt
        response = self.client.post("/api/v1/generate/video", json={
            "duration": 1,
            "fps": 24,
        })
        self.assertEqual(response.status_code, 422)

        # Invalid duration
        response = self.client.post("/api/v1/generate/video", json={
            "prompt": "test",
            "duration": -1,
        })
        self.assertEqual(response.status_code, 422)

    def test_image_generation_request_validation(self):
        # Missing required prompt
        response = self.client.post("/api/v1/generate/image", json={
            "width": 1024,
        })
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main(verbosity=2)