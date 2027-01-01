"""
MotionMind AI - ComfyUI API Client
"""
import time
import json
import requests
from pathlib import Path
from typing import Dict, Any, Optional, List
import logging

from .exceptions import ConnectionError, GenerationError, TimeoutError, OutputError

logger = logging.getLogger(__name__)


class ComfyUIClient:
    """Client for communicating with ComfyUI server."""

    def __init__(
        self,
        server_url: str = "http://127.0.0.1:8188",
        timeout: int = 60,
        max_retries: int = 3,
    ):
        self.server_url = server_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self._last_prompt_id: Optional[str] = None

    def check_connection(self) -> Optional[Dict[str, Any]]:
        """Check if ComfyUI server is reachable."""
        try:
            response = self.session.get(
                f"{self.server_url}/system_stats",
                timeout=10,
            )
            response.raise_for_status()
            logger.info("[SUCCESS] ComfyUI connected")
            return response.json()

        except requests.RequestException as e:
            logger.error(f"[ERROR] ComfyUI connection failed: {e}")
            return None

    def is_connected(self) -> bool:
        """Quick connection check returning boolean."""
        return self.check_connection() is not None

    def queue_prompt(self, workflow: Dict[str, Any]) -> str:
        """Submit a workflow for execution."""
        try:
            response = self.session.post(
                f"{self.server_url}/prompt",
                json={"prompt": workflow},
                timeout=self.timeout,
            )
            response.raise_for_status()

            result = response.json()

            if "prompt_id" not in result:
                raise GenerationError(f"Unexpected response: {result}")

            prompt_id = result["prompt_id"]
            self._last_prompt_id = prompt_id
            logger.info(f"[SUCCESS] Job submitted: {prompt_id}")
            return prompt_id

        except requests.RequestException as e:
            raise ConnectionError(f"Failed to submit job: {e}")

    def get_history(self, prompt_id: str) -> Optional[Dict[str, Any]]:
        """Get job history/status."""
        try:
            response = self.session.get(
                f"{self.server_url}/history/{prompt_id}",
                timeout=30,
            )
            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            logger.error(f"[ERROR] Failed to get history: {e}")
            return None

    def get_queue(self) -> Optional[Dict[str, Any]]:
        """Get current queue status."""
        try:
            response = self.session.get(
                f"{self.server_url}/queue",
                timeout=10,
            )
            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            logger.error(f"[ERROR] Failed to get queue: {e}")
            return None

    def wait_for_completion(
        self,
        prompt_id: str,
        interval: int = 5,
        timeout: int = 1800,
    ) -> Dict[str, Any]:
        """Wait for job completion and return job data."""
        logger.info("[INFO] Waiting for generation...")

        start_time = time.monotonic()

        while time.monotonic() - start_time < timeout:
            history = self.get_history(prompt_id)

            if history and prompt_id in history:
                job = history[prompt_id]
                status = job.get("status", {})

                if status.get("status_str") == "error":
                    error_msg = status.get("error", "Unknown error")
                    raise GenerationError(f"Generation failed: {error_msg}")

                if status.get("completed"):
                    logger.info("[SUCCESS] Generation completed")
                    return job

            time.sleep(interval)

        raise TimeoutError(f"Generation timed out after {timeout} seconds")

    def cancel_job(self, prompt_id: str) -> bool:
        """Cancel a running job."""
        try:
            response = self.session.post(
                f"{self.server_url}/queue",
                json={"delete": [prompt_id]},
                timeout=10,
            )
            response.raise_for_status()
            logger.info(f"[SUCCESS] Job cancelled: {prompt_id}")
            return True

        except requests.RequestException as e:
            logger.error(f"[ERROR] Failed to cancel job: {e}")
            return False

    def interrupt(self) -> bool:
        """Interrupt current execution."""
        try:
            response = self.session.post(
                f"{self.server_url}/interrupt",
                timeout=10,
            )
            response.raise_for_status()
            logger.info("[SUCCESS] Execution interrupted")
            return True

        except requests.RequestException as e:
            logger.error(f"[ERROR] Failed to interrupt: {e}")
            return False

    def download_output(
        self,
        filename: str,
        subfolder: str = "",
        output_type: str = "output",
        output_folder: Path = Path("outputs"),
    ) -> Path:
        """Download a single output file."""
        output_folder = Path(output_folder)
        output_folder.mkdir(parents=True, exist_ok=True)

        try:
            response = self.session.get(
                f"{self.server_url}/view",
                params={
                    "filename": filename,
                    "subfolder": subfolder,
                    "type": output_type,
                },
                timeout=120,
            )
            response.raise_for_status()

            destination = output_folder / Path(filename).name
            destination.write_bytes(response.content)

            logger.info(f"[SAVED] {destination}")
            return destination

        except requests.RequestException as e:
            raise OutputError(f"Failed to download {filename}: {e}")

    def download_outputs(
        self,
        job: Dict[str, Any],
        output_folder: Path = Path("outputs"),
    ) -> List[Path]:
        """Download all outputs from a completed job."""
        output_folder = Path(output_folder)
        output_folder.mkdir(parents=True, exist_ok=True)

        downloaded = []

        for node_id, node_outputs in job.get("outputs", {}).items():
            for output_type in ("videos", "gifs", "images"):
                for file_info in node_outputs.get(output_type, []):
                    try:
                        destination = self.download_output(
                            filename=file_info["filename"],
                            subfolder=file_info.get("subfolder", ""),
                            output_type=file_info.get("type", "output"),
                            output_folder=output_folder,
                        )
                        downloaded.append(destination)
                    except OutputError as e:
                        logger.error(f"[ERROR] Failed to download {file_info['filename']}: {e}")

        return downloaded

    def upload_image(
        self,
        image_path: Path,
        subfolder: str = "",
        overwrite: bool = True,
    ) -> Dict[str, Any]:
        """Upload an image to ComfyUI for image-to-video workflows."""
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")

        try:
            with image_path.open("rb") as f:
                files = {"image": (image_path.name, f, "image/png")}
                data = {"subfolder": subfolder, "overwrite": str(overwrite).lower()}

                response = self.session.post(
                    f"{self.server_url}/upload/image",
                    files=files,
                    data=data,
                    timeout=60,
                )
                response.raise_for_status()

            result = response.json()
            logger.info(f"[SUCCESS] Image uploaded: {result.get('name')}")
            return result

        except requests.RequestException as e:
            raise ConnectionError(f"Failed to upload image: {e}")

    def get_system_stats(self) -> Optional[Dict[str, Any]]:
        """Get system statistics from ComfyUI."""
        try:
            response = self.session.get(
                f"{self.server_url}/system_stats",
                timeout=10,
            )
            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            logger.error(f"[ERROR] Failed to get system stats: {e}")
            return None

    def get_object_info(self, node_type: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Get object information (node schemas)."""
        try:
            response = self.session.get(
                f"{self.server_url}/object_info",
                timeout=10,
            )
            response.raise_for_status()

            info = response.json()

            if node_type:
                return info.get(node_type)

            return info

        except requests.RequestException as e:
            logger.error(f"[ERROR] Failed to get object info: {e}")
            return None