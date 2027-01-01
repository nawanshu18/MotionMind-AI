import json
import random
from pathlib import Path
from generation_config import GenerationConfig


class WorkflowManager:

    def __init__(self, workflow_path):
        self.workflow_path = Path(workflow_path)

        with self.workflow_path.open(encoding="utf-8") as file:
            self.workflow = json.load(file)

        self.validate()

    def validate(self):
        required = {
            "3": "KSampler",
            "6": "CLIPTextEncode",
            "37": "UNETLoader",
            "38": "CLIPLoader",
            "39": "VAELoader",
            "55": "Wan22ImageToVideoLatent",
            "57": "CreateVideo",
            "58": "SaveVideo"
        }

        for node_id, expected in required.items():
            if node_id not in self.workflow:
                raise ValueError(f"Missing node: {node_id}")

            actual = self.workflow[node_id].get("class_type")

            if actual != expected:
                raise ValueError(
                    f"Node {node_id}: expected {expected}, got {actual}"
                )

        print("[VALID] Workflow structure verified.")

    def apply_config(self, config):
        config.validate()

        frames = config.duration * config.fps + 1

        if (frames - 1) % 4 != 0:
            raise ValueError("Frame count must follow the 4n+1 rule.")

        self.workflow["6"]["inputs"]["text"] = config.prompt

        if config.negative_prompt.strip():
            self.workflow["7"]["inputs"]["text"] = config.negative_prompt

        sampler = self.workflow["3"]["inputs"]
        sampler["steps"] = config.steps
        sampler["cfg"] = config.cfg
        sampler["seed"] = (
            config.seed
            if config.seed is not None
            else random.randint(1, 2**32 - 1)
        )

        latent = self.workflow["55"]["inputs"]
        latent["width"] = config.width
        latent["height"] = config.height
        latent["length"] = frames

        self.workflow["57"]["inputs"]["fps"] = config.fps

        print("[SUCCESS] Configuration applied.")

    def save_job(self, output_path):
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with output_path.open("w", encoding="utf-8") as file:
            json.dump(self.workflow, file, indent=2)

        print(f"[SAVED] {output_path}")


if __name__ == "__main__":

    config = GenerationConfig(
        prompt="A cinematic sports car driving through a futuristic city.",
        duration=5,
        fps=24,
        width=1280,
        height=704,
        steps=20,
        cfg=5.0
    )

    manager = WorkflowManager(
        "workflows/wan22_5b_text_to_video_api.json"
    )

    manager.apply_config(config)
    manager.save_job("outputs/test_workflow.json")

    print("[SUCCESS] Workflow preparation completed.")
