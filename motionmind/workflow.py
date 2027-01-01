"""
MotionMind AI - Workflow Management
"""
import json
import random
from pathlib import Path
from typing import Dict, Any, Optional, List
from enum import Enum
import logging

from .config import VideoConfig, ImageConfig, GenerationConfig
from .exceptions import WorkflowError, ConfigurationError, ModelNotFoundError

logger = logging.getLogger(__name__)


class WorkflowType(Enum):
    """Supported workflow types."""
    TEXT_TO_VIDEO = "text_to_video"
    IMAGE_TO_VIDEO = "image_to_video"
    TEXT_TO_IMAGE = "text_to_image"


# Required nodes for each workflow type
WORKFLOW_REQUIREMENTS = {
    WorkflowType.TEXT_TO_VIDEO: {
        "required_nodes": {
            "sampler": "KSampler",
            "positive_prompt": "CLIPTextEncode",
            "negative_prompt": "CLIPTextEncode",
            "unet_loader": "UNETLoader",
            "clip_loader": "CLIPLoader",
            "vae_loader": "VAELoader",
            "latent": "Wan22TextToVideoLatent",  # or similar
            "vae_decode": "VAEDecode",
            "create_video": "CreateVideo",
            "save_video": "SaveVideo",
        },
        "models": [
            "wan2.2_t2v_5B_fp16.safetensors",  # Text-to-video model
            "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
            "wan2.2_vae.safetensors",
        ],
    },
    WorkflowType.IMAGE_TO_VIDEO: {
        "required_nodes": {
            "sampler": "KSampler",
            "positive_prompt": "CLIPTextEncode",
            "negative_prompt": "CLIPTextEncode",
            "unet_loader": "UNETLoader",
            "clip_loader": "CLIPLoader",
            "vae_loader": "VAELoader",
            "latent": "Wan22ImageToVideoLatent",
            "vae_decode": "VAEDecode",
            "create_video": "CreateVideo",
            "save_video": "SaveVideo",
        },
        "models": [
            "wan2.2_ti2v_5B_fp16.safetensors",  # Text+Image-to-video model
            "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
            "wan2.2_vae.safetensors",
        ],
    },
    WorkflowType.TEXT_TO_IMAGE: {
        "required_nodes": {
            "sampler": "KSampler",
            "positive_prompt": "CLIPTextEncode",
            "negative_prompt": "CLIPTextEncode",
            "unet_loader": "UNETLoader",
            "clip_loader": "CLIPLoader",
            "vae_loader": "VAELoader",
            "latent": "EmptyLatentImage",  # Standard latent for images
            "vae_decode": "VAEDecode",
            "save_image": "SaveImage",
        },
        "models": [
            "wan2.2_ti2v_5B_fp16.safetensors",  # Can use same model
            "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
            "wan2.2_vae.safetensors",
        ],
    },
}


class WorkflowManager:
    """Manages ComfyUI workflow loading, validation, and parameter application."""

    def __init__(self, workflow_path: Path, workflow_type: WorkflowType):
        self.workflow_path = Path(workflow_path)
        self.workflow_type = workflow_type
        self.workflow: Dict[str, Any] = {}
        self._node_mapping: Dict[str, str] = {}  # logical_name -> node_id

        self._load()
        self._discover_nodes()
        self.validate()

    def _load(self):
        """Load workflow from JSON file."""
        if not self.workflow_path.exists():
            raise WorkflowError(f"Workflow file not found: {self.workflow_path}")

        try:
            with self.workflow_path.open(encoding="utf-8") as f:
                self.workflow = json.load(f)
        except json.JSONDecodeError as e:
            raise WorkflowError(f"Invalid JSON in workflow: {e}")

        logger.info(f"Loaded workflow: {self.workflow_path} ({len(self.workflow)} nodes)")

    def _discover_nodes(self):
        """Discover and map node IDs by class type."""
        for node_id, node in self.workflow.items():
            class_type = node.get("class_type", "")
            for logical_name, expected_type in WORKFLOW_REQUIREMENTS[self.workflow_type]["required_nodes"].items():
                if class_type == expected_type:
                    if logical_name in self._node_mapping:
                        logger.warning(f"Multiple nodes found for {logical_name}: {self._node_mapping[logical_name]} and {node_id}")
                    else:
                        self._node_mapping[logical_name] = node_id

        logger.debug(f"Node mapping: {self._node_mapping}")

    def validate(self) -> bool:
        """Validate workflow structure and required nodes."""
        requirements = WORKFLOW_REQUIREMENTS[self.workflow_type]["required_nodes"]
        missing = []

        for logical_name, expected_type in requirements.items():
            if logical_name not in self._node_mapping:
                missing.append(f"{logical_name} ({expected_type})")

        if missing:
            raise WorkflowError(
                f"Workflow '{self.workflow_path.name}' missing required nodes for {self.workflow_type.value}: {missing}"
            )

        # Validate connections
        self._validate_connections()

        logger.info(f"[VALID] Workflow structure verified for {self.workflow_type.value}")
        return True

    def _validate_connections(self):
        """Validate node connections are valid."""
        errors = []
        for node_id, node in self.workflow.items():
            for key, value in node.get("inputs", {}).items():
                if isinstance(value, list) and len(value) == 2:
                    source_id = str(value[0])
                    if source_id not in self.workflow:
                        errors.append(f"Node {node_id}: invalid connection {key} -> {source_id}")

        if errors:
            raise WorkflowError(f"Invalid connections: {errors}")

    def apply_video_config(self, config: VideoConfig) -> "WorkflowManager":
        """Apply video generation configuration to workflow."""
        config.validate()

        # Update positive prompt
        if "positive_prompt" in self._node_mapping:
            node_id = self._node_mapping["positive_prompt"]
            self.workflow[node_id]["inputs"]["text"] = config.prompt

        # Update negative prompt
        if "negative_prompt" in self._node_mapping:
            node_id = self._node_mapping["negative_prompt"]
            if config.negative_prompt.strip():
                self.workflow[node_id]["inputs"]["text"] = config.negative_prompt

        # Update sampler
        if "sampler" in self._node_mapping:
            sampler = self.workflow[self._node_mapping["sampler"]]["inputs"]
            sampler["steps"] = config.steps
            sampler["cfg"] = config.cfg
            sampler["sampler_name"] = config.sampler_name
            sampler["scheduler"] = config.scheduler
            sampler["denoise"] = config.denoise
            sampler["seed"] = config.seed if config.seed is not None else random.randint(1, 2**32 - 1)

        # Update latent (video-specific)
        if "latent" in self._node_mapping:
            latent = self.workflow[self._node_mapping["latent"]]["inputs"]
            latent["width"] = config.width
            latent["height"] = config.height
            latent["length"] = config.frame_count
            if "batch_size" in latent:
                latent["batch_size"] = 1

        # Update video creation
        if "create_video" in self._node_mapping:
            self.workflow[self._node_mapping["create_video"]]["inputs"]["fps"] = config.fps

        logger.info(f"[SUCCESS] Video configuration applied (frames: {config.frame_count})")
        return self

    def apply_image_config(self, config: ImageConfig) -> "WorkflowManager":
        """Apply image generation configuration to workflow."""
        config.validate()

        # Update positive prompt
        if "positive_prompt" in self._node_mapping:
            node_id = self._node_mapping["positive_prompt"]
            self.workflow[node_id]["inputs"]["text"] = config.prompt

        # Update negative prompt
        if "negative_prompt" in self._node_mapping:
            node_id = self._node_mapping["negative_prompt"]
            if config.negative_prompt.strip():
                self.workflow[node_id]["inputs"]["text"] = config.negative_prompt

        # Update sampler
        if "sampler" in self._node_mapping:
            sampler = self.workflow[self._node_mapping["sampler"]]["inputs"]
            sampler["steps"] = config.steps
            sampler["cfg"] = config.cfg
            sampler["sampler_name"] = config.sampler_name
            sampler["scheduler"] = config.scheduler
            sampler["denoise"] = config.denoise
            sampler["seed"] = config.seed if config.seed is not None else random.randint(1, 2**32 - 1)

        # Update latent (image-specific)
        if "latent" in self._node_mapping:
            latent = self.workflow[self._node_mapping["latent"]]["inputs"]
            latent["width"] = config.width
            latent["height"] = config.height
            if "batch_size" in latent:
                latent["batch_size"] = config.batch_size

        logger.info(f"[SUCCESS] Image configuration applied ({config.width}x{config.height}, batch: {config.batch_size})")
        return self

    def apply_config(self, config: GenerationConfig) -> "WorkflowManager":
        """Apply generic configuration (dispatches to specific handler)."""
        if isinstance(config, VideoConfig):
            return self.apply_video_config(config)
        elif isinstance(config, ImageConfig):
            return self.apply_image_config(config)
        else:
            raise ConfigurationError(f"Unsupported config type: {type(config)}")

    def save(self, output_path: Path) -> Path:
        """Save configured workflow to file."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with output_path.open("w", encoding="utf-8") as f:
            json.dump(self.workflow, f, indent=2)

        logger.info(f"[SAVED] Configured workflow: {output_path}")
        return output_path

    def get_workflow(self) -> Dict[str, Any]:
        """Get the current workflow dictionary."""
        return self.workflow

    def get_node_mapping(self) -> Dict[str, str]:
        """Get the logical name to node ID mapping."""
        return self._node_mapping.copy()

    @classmethod
    def create_for_type(cls, workflow_type: WorkflowType, workflows_dir: Path) -> "WorkflowManager":
        """Create a WorkflowManager for the given type, finding the appropriate workflow file."""
        # Try to find a matching workflow file
        patterns = {
            WorkflowType.TEXT_TO_VIDEO: ["*text*video*.json", "*t2v*.json"],
            WorkflowType.IMAGE_TO_VIDEO: ["*image*video*.json", "*i2v*.json", "*ti2v*.json"],
            WorkflowType.TEXT_TO_IMAGE: ["*text*image*.json", "*t2i*.json"],
        }

        for pattern in patterns.get(workflow_type, []):
            matches = list(workflows_dir.glob(pattern))
            if matches:
                return cls(matches[0], workflow_type)

        # Fallback: try any .json file
        all_json = list(workflows_dir.glob("*.json"))
        if all_json:
            logger.warning(f"No specific workflow for {workflow_type.value}, using {all_json[0]}")
            return cls(all_json[0], workflow_type)

        raise WorkflowError(f"No workflow files found in {workflows_dir}")

    @classmethod
    def list_available_workflows(cls, workflows_dir: Path) -> Dict[WorkflowType, List[Path]]:
        """List all available workflow files by type."""
        result = {wt: [] for wt in WorkflowType}
        for wf in workflows_dir.glob("*.json"):
            # Try to guess type from filename
            name = wf.name.lower()
            if "t2v" in name or "text" in name and "video" in name:
                result[WorkflowType.TEXT_TO_VIDEO].append(wf)
            elif "i2v" in name or "ti2v" in name or "image" in name and "video" in name:
                result[WorkflowType.IMAGE_TO_VIDEO].append(wf)
            elif "t2i" in name or "text" in name and "image" in name:
                result[WorkflowType.TEXT_TO_IMAGE].append(wf)
            else:
                # Unknown, add to all
                for wt in WorkflowType:
                    result[wt].append(wf)
        return result