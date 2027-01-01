import unittest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
import tempfile
import json
import sys
sys.path.insert(0, str(Path(__file__).parent))
from video_client import MotionMindVideoClient


class TestVideoClient(unittest.TestCase):

    def setUp(self):
        self.client = MotionMindVideoClient()
        # Create a minimal valid workflow for testing
        self.test_workflow = {
            "3": {
                "inputs": {
                    "seed": 12345,
                    "steps": 20,
                    "cfg": 5.0,
                    "sampler_name": "uni_pc",
                    "scheduler": "simple",
                    "denoise": 1,
                    "model": ["48", 0],
                    "positive": ["6", 0],
                    "negative": ["7", 0],
                    "latent_image": ["55", 0]
                },
                "class_type": "KSampler"
            },
            "6": {
                "inputs": {
                    "text": "test prompt",
                    "clip": ["38", 0]
                },
                "class_type": "CLIPTextEncode"
            },
            "7": {
                "inputs": {
                    "text": "negative prompt",
                    "clip": ["38", 0]
                },
                "class_type": "CLIPTextEncode"
            },
            "8": {
                "inputs": {
                    "samples": ["3", 0],
                    "vae": ["39", 0]
                },
                "class_type": "VAEDecode"
            },
            "37": {
                "inputs": {
                    "unet_name": "test_model.safetensors",
                    "weight_dtype": "default"
                },
                "class_type": "UNETLoader"
            },
            "38": {
                "inputs": {
                    "clip_name": "test_clip.safetensors",
                    "type": "wan",
                    "device": "default"
                },
                "class_type": "CLIPLoader"
            },
            "39": {
                "inputs": {
                    "vae_name": "test_vae.safetensors"
                },
                "class_type": "VAELoader"
            },
            "48": {
                "inputs": {
                    "shift": 8,
                    "model": ["37", 0]
                },
                "class_type": "ModelSamplingSD3"
            },
            "55": {
                "inputs": {
                    "width": 1280,
                    "height": 704,
                    "length": 121,
                    "batch_size": 1,
                    "vae": ["39", 0]
                },
                "class_type": "Wan22ImageToVideoLatent"
            },
            "57": {
                "inputs": {
                    "fps": 24,
                    "bit_depth": "auto",
                    "color_space": "sRGB",
                    "chroma_subsampling": "auto",
                    "codec": "none",
                    "images": ["8", 0]
                },
                "class_type": "CreateVideo"
            },
            "58": {
                "inputs": {
                    "filename_prefix": "video/ComfyUI",
                    "format": "auto",
                    "format.codec": "auto",
                    "codec": "auto",
                    "video": ["57", 0]
                },
                "class_type": "SaveVideo"
            }
        }

    def test_connection_success(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"system": "available"}

        self.client.session.get = Mock(return_value=response)

        result = self.client.check_connection()
        self.assertEqual(result, {"system": "available"})
        self.client.session.get.assert_called_once_with(
            "http://127.0.0.1:8188/system_stats",
            timeout=10
        )

    def test_connection_failure(self):
        import requests
        self.client.session.get = Mock(side_effect=requests.RequestException("Connection refused"))

        result = self.client.check_connection()
        self.assertIsNone(result)

    def test_connection_timeout(self):
        import requests
        self.client.session.get = Mock(side_effect=requests.Timeout("Timeout"))

        result = self.client.check_connection()
        self.assertIsNone(result)

    def test_job_submission_success(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(self.test_workflow, f)
            workflow_path = Path(f.name)

        try:
            response = Mock()
            response.raise_for_status.return_value = None
            response.json.return_value = {"prompt_id": "test-123"}

            self.client.session.post = Mock(return_value=response)

            prompt_id = self.client.generate_video(workflow_path)

            self.assertEqual(prompt_id, "test-123")
            self.client.session.post.assert_called_once()
            call_args = self.client.session.post.call_args
            self.assertEqual(call_args[0][0], "http://127.0.0.1:8188/prompt")
            self.assertIn("prompt", call_args[1]["json"])
        finally:
            workflow_path.unlink()

    def test_job_submission_missing_workflow(self):
        missing_path = Path("nonexistent_workflow.json")
        with self.assertRaises(FileNotFoundError):
            self.client.generate_video(missing_path)

    def test_job_submission_invalid_response(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(self.test_workflow, f)
            workflow_path = Path(f.name)

        try:
            response = Mock()
            response.raise_for_status.return_value = None
            response.json.return_value = {"error": "Invalid workflow"}

            self.client.session.post = Mock(return_value=response)

            with self.assertRaises(RuntimeError) as ctx:
                self.client.generate_video(workflow_path)
            self.assertIn("Unexpected response", str(ctx.exception))
        finally:
            workflow_path.unlink()

    def test_job_submission_http_error(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(self.test_workflow, f)
            workflow_path = Path(f.name)

        try:
            import requests
            response = Mock()
            response.raise_for_status.side_effect = requests.HTTPError("500 Server Error")

            self.client.session.post = Mock(return_value=response)

            with self.assertRaises(requests.HTTPError):
                self.client.generate_video(workflow_path)
        finally:
            workflow_path.unlink()

    @patch("video_client.requests.Session.get")
    def test_wait_for_completion_success(self, mock_get):
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "test-123": {
                "status": {
                    "status_str": "success",
                    "completed": True
                },
                "outputs": {
                    "58": {
                        "videos": [{"filename": "test.mp4", "subfolder": "", "type": "output"}]
                    }
                }
            }
        }
        mock_get.return_value = mock_response

        result = self.client.wait_for_completion("test-123", interval=0)

        self.assertIn("outputs", result)
        self.assertTrue(result["status"]["completed"])

    @patch("video_client.requests.Session.get")
    def test_wait_for_completion_failure(self, mock_get):
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "test-123": {
                "status": {
                    "status_str": "error",
                    "completed": True,
                    "error": "CUDA out of memory"
                },
                "outputs": {}
            }
        }
        mock_get.return_value = mock_response

        with self.assertRaises(RuntimeError) as ctx:
            self.client.wait_for_completion("test-123", interval=0)
        self.assertIn("Generation failed", str(ctx.exception))

    @patch("video_client.requests.Session.get")
    def test_wait_for_completion_timeout(self, mock_get):
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {}
        mock_get.return_value = mock_response

        with self.assertRaises(TimeoutError):
            self.client.wait_for_completion("test-123", interval=0, timeout=0.1)

    @patch("video_client.requests.Session.get")
    def test_wait_for_completion_http_error(self, mock_get):
        import requests
        mock_get.side_effect = requests.HTTPError("500 Server Error")

        with self.assertRaises(requests.HTTPError):
            self.client.wait_for_completion("test-123", interval=0)

    @patch("video_client.requests.Session.get")
    def test_download_outputs_success(self, mock_get):
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.content = b"fake video content"
        mock_get.return_value = mock_response

        job = {
            "outputs": {
                "58": {
                    "videos": [
                        {"filename": "test.mp4", "subfolder": "", "type": "output"}
                    ]
                }
            }
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            downloaded = self.client.download_outputs(job, output_folder=tmpdir)

            self.assertEqual(len(downloaded), 1)
            self.assertTrue(Path(downloaded[0]).exists())
            self.assertEqual(Path(downloaded[0]).read_bytes(), b"fake video content")

    @patch("video_client.requests.Session.get")
    def test_download_outputs_multiple_files(self, mock_get):
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.content = b"fake content"
        mock_get.return_value = mock_response

        job = {
            "outputs": {
                "58": {
                    "videos": [
                        {"filename": "video1.mp4", "subfolder": "", "type": "output"}
                    ]
                },
                "8": {
                    "images": [
                        {"filename": "frame.png", "subfolder": "", "type": "output"}
                    ]
                }
            }
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            downloaded = self.client.download_outputs(job, output_folder=tmpdir)

            self.assertEqual(len(downloaded), 2)

    @patch("video_client.requests.Session.get")
    def test_download_outputs_http_error(self, mock_get):
        import requests
        mock_get.side_effect = requests.HTTPError("404 Not Found")

        job = {
            "outputs": {
                "58": {
                    "videos": [
                        {"filename": "test.mp4", "subfolder": "", "type": "output"}
                    ]
                }
            }
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(requests.HTTPError):
                self.client.download_outputs(job, output_folder=tmpdir)


if __name__ == "__main__":
    unittest.main(verbosity=2)