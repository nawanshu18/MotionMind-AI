"""
MotionMind AI - Tests for Generation Engine
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
import sys
import tempfile
import json

sys.path.insert(0, str(Path(__file__).parent.parent))

from motionmind.config import GenerationConfig, VideoConfig, ImageConfig, EngineConfig
from motionmind.workflow import WorkflowManager, WorkflowType, WORKFLOW_REQUIREMENTS
from motionmind.client import ComfyUIClient
from motionmind.job import JobManager, JobStatus, JobResult
from motionmind.output import OutputManager, OutputInfo
from motionmind.engine import GenerationEngine, create_engine
from motionmind.exceptions import *


class TestConfig(unittest.TestCase):
    """Test configuration classes."""

    def test_generation_config_valid(self):
        config = GenerationConfig(prompt="test prompt")
        self.assertTrue(config.validate())

    def test_generation_config_empty_prompt(self):
        config = GenerationConfig(prompt="")
        with self.assertRaises(ConfigurationError):
            config.validate()

    def test_generation_config_invalid_resolution(self):
        config = GenerationConfig(prompt="test", width=-1, height=100)
        with self.assertRaises(ConfigurationError):
            config.validate()

    def test_video_config_valid(self):
        config = VideoConfig(prompt="test", duration=5, fps=24)
        self.assertTrue(config.validate())
        self.assertEqual(config.frame_count, 121)

    def test_video_config_invalid_duration(self):
        config = VideoConfig(prompt="test", duration=0)
        with self.assertRaises(ConfigurationError):
            config.validate()

    def test_video_config_4n_plus_1_rule(self):
        # 5 seconds at 24 fps = 121 frames = 4*30 + 1 ✓
        config = VideoConfig(prompt="test", duration=5, fps=24)
        self.assertTrue(config.validate())

        # 1 second at 24 fps = 25 frames = 4*6 + 1 ✓
        config = VideoConfig(prompt="test", duration=1, fps=24)
        self.assertTrue(config.validate())

    def test_image_config_valid(self):
        config = ImageConfig(prompt="test", width=1024, height=1024)
        self.assertTrue(config.validate())

    def test_engine_config_defaults(self):
        config = EngineConfig()
        self.assertEqual(config.comfyui_url, "http://127.0.0.1:8188")
        self.assertEqual(config.default_timeout, 1800)


class TestWorkflowManager(unittest.TestCase):
    """Test workflow management."""

    def setUp(self):
        # Create a minimal valid workflow for testing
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

    def _create_temp_workflow(self, workflow_dict):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(workflow_dict, f)
            return Path(f.name)

    def test_load_workflow(self):
        path = self._create_temp_workflow(self.test_workflow)
        try:
            manager = WorkflowManager(path, WorkflowType.TEXT_TO_VIDEO)
            self.assertEqual(len(manager.workflow), 11)
        finally:
            path.unlink()

    def test_validate_missing_nodes(self):
        # Remove a required node
        incomplete = {k: v for k, v in self.test_workflow.items() if k != "1"}
        path = self._create_temp_workflow(incomplete)
        try:
            with self.assertRaises(WorkflowError):
                WorkflowManager(path, WorkflowType.TEXT_TO_VIDEO)
        finally:
            path.unlink()

    def test_apply_video_config(self):
        path = self._create_temp_workflow(self.test_workflow)
        try:
            manager = WorkflowManager(path, WorkflowType.TEXT_TO_VIDEO)
            config = VideoConfig(prompt="new prompt", duration=5, fps=24, width=1280, height=704)
            manager.apply_video_config(config)

            # Check prompt was updated
            self.assertEqual(manager.workflow["3"]["inputs"]["text"], "new prompt")
            # Check sampler settings
            self.assertEqual(manager.workflow["1"]["inputs"]["steps"], 20)
            # Check latent settings
            self.assertEqual(manager.workflow["5"]["inputs"]["width"], 1280)
            self.assertEqual(manager.workflow["5"]["inputs"]["height"], 704)
            self.assertEqual(manager.workflow["5"]["inputs"]["length"], 121)
            # Check video fps
            self.assertEqual(manager.workflow["10"]["inputs"]["fps"], 24)
        finally:
            path.unlink()

    def test_save_workflow(self):
        path = self._create_temp_workflow(self.test_workflow)
        try:
            manager = WorkflowManager(path, WorkflowType.TEXT_TO_VIDEO)
            with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
                output_path = Path(f.name)
            try:
                manager.save(output_path)
                self.assertTrue(output_path.exists())
                with output_path.open() as f:
                    saved = json.load(f)
                self.assertEqual(len(saved), 11)
            finally:
                if output_path.exists():
                    output_path.unlink()
        finally:
            path.unlink()


class TestComfyUIClient(unittest.TestCase):
    """Test ComfyUI client."""

    def setUp(self):
        self.client = ComfyUIClient("http://test:8188")

    def test_check_connection_success(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"system": "ok"}
        self.client.session.get = Mock(return_value=response)

        result = self.client.check_connection()
        self.assertEqual(result, {"system": "ok"})

    def test_check_connection_failure(self):
        import requests
        self.client.session.get = Mock(side_effect=requests.ConnectionError("Failed"))
        result = self.client.check_connection()
        self.assertIsNone(result)

    def test_queue_prompt_success(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"prompt_id": "abc-123"}
        self.client.session.post = Mock(return_value=response)

        prompt_id = self.client.queue_prompt({"test": "workflow"})
        self.assertEqual(prompt_id, "abc-123")

    def test_queue_prompt_missing_id(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"error": "bad"}
        self.client.session.post = Mock(return_value=response)

        with self.assertRaises(GenerationError):
            self.client.queue_prompt({"test": "workflow"})

    @patch("motionmind.client.requests.Session.get")
    def test_wait_for_completion_success(self, mock_get):
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "abc-123": {
                "status": {"status_str": "success", "completed": True},
                "outputs": {}
            }
        }
        mock_get.return_value = mock_response

        result = self.client.wait_for_completion("abc-123", interval=0)
        self.assertTrue(result["status"]["completed"])

    @patch("motionmind.client.requests.Session.get")
    def test_wait_for_completion_failure(self, mock_get):
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "abc-123": {
                "status": {"status_str": "error", "completed": True, "error": "OOM"},
                "outputs": {}
            }
        }
        mock_get.return_value = mock_response

        with self.assertRaises(GenerationError):
            self.client.wait_for_completion("abc-123", interval=0)


class TestJobManager(unittest.TestCase):
    """Test job management."""

    def setUp(self):
        self.manager = JobManager()

    def test_create_job(self):
        job = self.manager.create_job("text_to_video", {"prompt": "test"})
        self.assertIsNotNone(job.job_id)
        self.assertEqual(job.status, JobStatus.PENDING)
        self.assertEqual(job.workflow_type, "text_to_video")

    def test_get_job(self):
        job = self.manager.create_job("test", {})
        retrieved = self.manager.get_job(job.job_id)
        self.assertEqual(job.job_id, retrieved.job_id)

    def test_get_nonexistent_job(self):
        result = self.manager.get_job("nonexistent")
        self.assertIsNone(result)

    def test_update_job_status(self):
        job = self.manager.create_job("test", {})
        updated = self.manager.update_job_status(job.job_id, JobStatus.RUNNING)
        self.assertEqual(updated.status, JobStatus.RUNNING)

    def test_list_jobs(self):
        self.manager.create_job("test1", {})
        self.manager.create_job("test2", {})
        jobs = self.manager.list_jobs()
        self.assertEqual(len(jobs), 2)

    def test_list_jobs_filtered(self):
        job1 = self.manager.create_job("test1", {})
        job2 = self.manager.create_job("test2", {})
        self.manager.update_job_status(job1.job_id, JobStatus.COMPLETED)
        jobs = self.manager.list_jobs(status=JobStatus.COMPLETED)
        self.assertEqual(len(jobs), 1)

    def test_job_stats(self):
        self.manager.create_job("test1", {})
        self.manager.create_job("test2", {})
        stats = self.manager.get_stats()
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["pending"], 2)


class TestOutputManager(unittest.TestCase):
    """Test output management."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.manager = OutputManager(base_output_dir=self.temp_dir)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_save_output(self):
        # Create a test file
        test_file = self.temp_dir / "source.txt"
        test_file.write_text("test content")

        info = self.manager.save_output(test_file, "video", "job123")
        self.assertTrue(info.path.exists())
        self.assertEqual(info.file_type, "video")
        self.assertEqual(info.size_bytes, len("test content"))

    def test_list_outputs(self):
        test_file = self.temp_dir / "source.txt"
        test_file.write_text("test")

        self.manager.save_output(test_file, "video", "job123")
        outputs = self.manager.list_outputs()
        self.assertEqual(len(outputs), 1)

    def test_get_storage_stats(self):
        test_file = self.temp_dir / "source.txt"
        test_file.write_text("x" * 1000)

        self.manager.save_output(test_file, "video", "job123")
        stats = self.manager.get_storage_stats()
        self.assertEqual(stats["total_files"], 1)
        self.assertGreater(stats["total_size_bytes"], 0)


class TestGenerationEngine(unittest.TestCase):
    """Test main generation engine."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.workflows_dir = self.temp_dir / "workflows"
        self.workflows_dir.mkdir()
        self.outputs_dir = self.temp_dir / "outputs"
        self.outputs_dir.mkdir()

        # Create a minimal workflow for testing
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

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("motionmind.client.ComfyUIClient.check_connection")
    def test_create_engine(self, mock_check):
        mock_check.return_value = {"system": "ok"}
        engine = create_engine(
            comfyui_url="http://test:8188",
            workflows_dir=str(self.workflows_dir),
            outputs_dir=str(self.outputs_dir),
        )
        self.assertIsInstance(engine, GenerationEngine)

    @patch("motionmind.client.ComfyUIClient.check_connection")
    def test_get_available_workflows(self, mock_check):
        mock_check.return_value = {"system": "ok"}
        engine = create_engine(
            comfyui_url="http://test:8188",
            workflows_dir=str(self.workflows_dir),
            outputs_dir=str(self.outputs_dir),
        )
        workflows = engine.get_available_workflows()
        self.assertIn(WorkflowType.TEXT_TO_VIDEO, workflows)

    @patch("motionmind.client.ComfyUIClient.check_connection")
    @patch("motionmind.client.ComfyUIClient.queue_prompt")
    @patch("motionmind.client.ComfyUIClient.wait_for_completion")
    @patch("motionmind.client.ComfyUIClient.download_outputs")
    @patch("motionmind.engine.threading.Thread.start")
    def test_generate_video_mocked(self, mock_thread_start, mock_download, mock_wait, mock_queue, mock_check):
        mock_check.return_value = {"system": "ok"}
        mock_queue.return_value = "prompt-123"
        mock_wait.return_value = {
            "status": {"status_str": "success", "completed": True},
            "outputs": {}
        }
        mock_download.return_value = []

        engine = create_engine(
            comfyui_url="http://test:8188",
            workflows_dir=str(self.workflows_dir),
            outputs_dir=str(self.outputs_dir),
        )

        job = engine.generate_video(
            prompt="A test video",
            duration=1,  # 1 second = 25 frames = 4*6+1 ✓
            fps=24,
        )

        self.assertIsNotNone(job.job_id)
        self.assertEqual(job.workflow_type, "text_to_video")
        # Job starts as PENDING, then immediately transitions to RUNNING when thread starts
        self.assertIn(job.status, [JobStatus.PENDING, JobStatus.RUNNING])


if __name__ == "__main__":
    unittest.main(verbosity=2)