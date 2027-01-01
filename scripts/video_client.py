import json
import time
import requests
from pathlib import Path


class MotionMindVideoClient:

    def __init__(self, server_url="http://127.0.0.1:8188"):
        self.server_url = server_url.rstrip("/")
        self.session = requests.Session()

    def check_connection(self):
        try:
            response = self.session.get(
                f"{self.server_url}/system_stats",
                timeout=10
            )
            response.raise_for_status()
            print("[SUCCESS] ComfyUI connected.")
            return response.json()

        except requests.RequestException as error:
            print(f"[ERROR] Connection failed: {error}")
            return None

    def generate_video(self, workflow_path):
        workflow_path = Path(workflow_path)

        if not workflow_path.exists():
            raise FileNotFoundError(workflow_path)

        with workflow_path.open(encoding="utf-8") as file:
            workflow = json.load(file)

        response = self.session.post(
            f"{self.server_url}/prompt",
            json={"prompt": workflow},
            timeout=60
        )
        response.raise_for_status()

        result = response.json()

        if "prompt_id" not in result:
            raise RuntimeError(f"Unexpected response: {result}")

        prompt_id = result["prompt_id"]
        print(f"[SUCCESS] Job submitted: {prompt_id}")
        return prompt_id

    def wait_for_completion(self, prompt_id, interval=5, timeout=1800):
        print("[INFO] Waiting for generation...")

        start = time.monotonic()

        while time.monotonic() - start < timeout:
            response = self.session.get(
                f"{self.server_url}/history/{prompt_id}",
                timeout=30
            )
            response.raise_for_status()

            history = response.json()

            if prompt_id in history:
                job = history[prompt_id]
                status = job.get("status", {})

                if status.get("status_str") == "error":
                    raise RuntimeError(f"Generation failed: {status}")

                if status.get("completed"):
                    print("[SUCCESS] Generation completed.")
                    return job

            time.sleep(interval)

        raise TimeoutError("Generation timed out.")

    def download_outputs(self, job, output_folder="outputs"):
        output_folder = Path(output_folder)
        output_folder.mkdir(parents=True, exist_ok=True)

        downloaded = []

        for node in job.get("outputs", {}).values():
            for output_type in ("videos", "gifs", "images"):
                for file_info in node.get(output_type, []):
                    response = self.session.get(
                        f"{self.server_url}/view",
                        params={
                            "filename": file_info["filename"],
                            "subfolder": file_info.get("subfolder", ""),
                            "type": file_info.get("type", "output")
                        },
                        timeout=120
                    )
                    response.raise_for_status()

                    destination = output_folder / Path(
                        file_info["filename"]
                    ).name

                    destination.write_bytes(response.content)
                    downloaded.append(str(destination))
                    print(f"[SAVED] {destination}")

        return downloaded


if __name__ == "__main__":
    client = MotionMindVideoClient()

    print("MOTIONMIND AI - VIDEO CLIENT")
    print("Checking local ComfyUI connection...")

    client.check_connection()
