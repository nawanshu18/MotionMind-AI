"""
video_engine/workflow_manager.py
=================================

ComfyUI workflow loading, validation, and parameterisation.

A workflow JSON in this project uses ComfyUI API format:
  - Top-level keys are node ID strings ("3", "6", "37", ...)
  - Each value has "class_type" and "inputs"
  - Node connections are ["source_node_id", output_index] references

The "_metadata" top-level key (if present) is a non-ComfyUI annotation
that documents injectable fields. It is stripped before submission.

Workflow files live in: workflows/
They are committed to version control. Model weights are not.
"""

from __future__ import annotations

import copy
import json
import random
from pathlib import Path
from typing import Optional

from video_engine.config import settings
from video_engine.logger import get_logger
from video_engine.model_config import ACTIVE_MODEL, ModelProfile, get_active_model
from video_engine.models import GenerationRequest, ImageToVideoRequest

log = get_logger(__name__)

# Default negative prompt used by the Wan models (matches official example)
_WAN_DEFAULT_NEGATIVE = (
    "blurry, low quality, static, text, watermark, logo, "
    "worst quality, low quality, deformed, distorted"
)


class WorkflowManager:
    """
    Loads, validates, and parameterises ComfyUI workflow JSON files.

    Responsibilities
    ----------------
    - Scanning workflows/ directory for available workflow files
    - Loading and parsing workflow JSON (API format)
    - Validating that required node types are present
    - Injecting generation parameters (prompt, resolution, seed, fps, frames)
      into the correct node inputs using the _metadata map
    - Returning a clean workflow dict ready for POST /prompt

    Does NOT:
      - Submit workflows to ComfyUI (GenerationManager's job)
      - Track job status or output files (GenerationManager / OutputManager)
    """

    # Maps fps to approximate frame count for target duration.
    # ComfyUI Wan workflows use frame count, not seconds.
    # Formula: frames = round(duration * fps), then round up to nearest odd
    # (ComfyUI requires odd frame count for temporal VAE)
    _REQUIRED_INPUTS = {
        "UNETLoader": ("unet_name", "weight_dtype"),
        "CLIPLoader": ("clip_name", "type", "device"),
        "VAELoader": ("vae_name",),
        "ModelSamplingSD3": ("model", "shift"),
        "CLIPTextEncode": ("clip", "text"),
        "KSampler": (
            "model", "positive", "negative", "latent_image", "seed",
            "control_after_generate", "steps", "cfg", "sampler_name",
            "scheduler", "denoise",
        ),
        "VAEDecode": ("samples", "vae"),
        "WanImageToVideo": (
            "positive", "negative", "vae", "clip_vision_output",
            "start_image", "width", "height", "length", "batch_size",
        ),
        "Wan22ImageToVideoLatent": (
            "vae", "width", "height", "length", "batch_size",
        ),
        "LoadImage": ("image",),
        "VHS_VideoCombine": ("images", "frame_rate", "filename_prefix", "format"),
    }
    _STRING_INPUTS = {
        "UNETLoader": ("unet_name", "weight_dtype"),
        "CLIPLoader": ("clip_name", "type", "device"),
        "VAELoader": ("vae_name",),
        "CLIPTextEncode": ("text",),
        "LoadImage": ("image",),
        "KSampler": ("control_after_generate", "sampler_name", "scheduler"),
        "VHS_VideoCombine": ("filename_prefix", "format"),
    }
    _INTEGER_INPUTS = {
        "KSampler": ("seed", "steps"),
        "VHS_VideoCombine": ("loop_count",),
    }
    _NUMERIC_INPUTS = {
        "ModelSamplingSD3": ("shift",),
        "KSampler": ("cfg", "denoise"),
    }
    _REQUIRED_CONNECTION_TYPES = {
        "ModelSamplingSD3": {"model": {"UNETLoader", "CheckpointLoaderSimple"}},
        "CLIPTextEncode": {"clip": {"CLIPLoader", "CheckpointLoaderSimple"}},
        "KSampler": {
            "model": {"ModelSamplingSD3"},
            "positive": {"CLIPTextEncode", "WanImageToVideo"},
            "negative": {"CLIPTextEncode", "WanImageToVideo"},
            "latent_image": {
                "EmptyHunyuanLatentVideo",
                "WanImageToVideo",
                "Wan22ImageToVideoLatent",
            },
        },
        "VAEDecode": {
            "samples": {"KSampler"},
            "vae": {"VAELoader", "CheckpointLoaderSimple"},
        },
        "WanImageToVideo": {
            "positive": {"CLIPTextEncode"},
            "negative": {"CLIPTextEncode"},
            "vae": {"VAELoader", "CheckpointLoaderSimple"},
            "clip_vision_output": {"CLIPVisionEncode"},
            "start_image": {"LoadImage"},
        },
        "Wan22ImageToVideoLatent": {
            "vae": {"VAELoader", "CheckpointLoaderSimple"},
        },
        "CLIPVisionEncode": {
            "clip_vision": {"CLIPVisionLoader"},
            "image": {"LoadImage"},
        },
        "VHS_VideoCombine": {"images": {"VAEDecode"}},
    }

    def __init__(
        self,
        workflow_dir: Optional[Path] = None,
        model: Optional[ModelProfile] = None,
    ) -> None:
        self._workflow_dir = workflow_dir or settings.workflow_dir
        self._model = model or get_active_model()
        log.debug(
            "WorkflowManager ready | dir=%s | model=%s",
            self._workflow_dir,
            self._model.name,
        )

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------

    def list_available_workflows(self) -> list[str]:
        """Return stem names of all .json workflow files in workflows/."""
        if not self._workflow_dir.exists():
            return []
        return sorted(f.stem for f in self._workflow_dir.glob("*.json"))

    def get_default_t2v_workflow(self) -> str:
        """Return the default text-to-video workflow name for the active model."""
        name = self._model.default_workflow_t2v
        if not name:
            raise RuntimeError(
                f"Active model '{self._model.name}' has no default T2V workflow configured."
            )
        return Path(name).stem

    def get_default_i2v_workflow(self) -> str:
        """Return the default image-to-video workflow name for the active model."""
        name = self._model.default_workflow_i2v
        if not name:
            raise RuntimeError(
                f"Active model '{self._model.name}' has no I2V workflow configured. "
                "This model may not support image-to-video."
            )
        return Path(name).stem

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def load_workflow(self, workflow_name: str) -> dict:
        """
        Load a workflow JSON file by stem name (no .json extension needed).

        Returns the full parsed dict including _metadata if present.

        Raises
        ------
        FileNotFoundError  — workflow file does not exist
        ValueError         — JSON parse failure
        """
        path = self._workflow_dir / f"{workflow_name}.json"
        if not path.exists():
            available = self.list_available_workflows()
            raise FileNotFoundError(
                f"Workflow '{workflow_name}' not found in {self._workflow_dir}. "
                f"Available: {available}"
            )

        log.debug("Loading workflow: %s", path)
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in workflow '{workflow_name}': {exc}")

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def validate_workflow(self, workflow: dict) -> list[str]:
        """
        Check that a workflow dict has the minimum required node types.

        Returns a list of warning strings. Empty list means no issues.
        Does not raise — callers decide whether warnings are fatal.
        """
        issues = []

        # Strip metadata before inspecting
        nodes = {k: v for k, v in workflow.items() if k != "_metadata"}

        if not nodes:
            issues.append("Workflow is empty — no nodes found.")
            return issues

        node_types = set()
        node_types_by_id = {}
        for node_id, node in nodes.items():
            if not isinstance(node, dict):
                issues.append(f"Node '{node_id}' must be an object.")
                continue
            node_type = node.get("class_type")
            inputs = node.get("inputs")
            if not isinstance(node_type, str) or not node_type.strip():
                issues.append(f"Node '{node_id}' has a missing or invalid class_type.")
                continue
            node_types.add(node_type)
            node_types_by_id[node_id] = node_type
            if not isinstance(inputs, dict):
                issues.append(f"Node '{node_id}' ({node_type}) has missing or invalid inputs.")
                continue
            for input_name in self._REQUIRED_INPUTS.get(node_type, ()):
                value = inputs.get(input_name)
                if value is None or (isinstance(value, str) and not value.strip()):
                    issues.append(
                        f"Node '{node_id}' ({node_type}) is missing required input '{input_name}'."
                    )
            for input_name in self._STRING_INPUTS.get(node_type, ()):
                value = inputs.get(input_name)
                if not isinstance(value, str) or not value.strip():
                    issues.append(
                        f"Node '{node_id}' ({node_type}) input '{input_name}' must be a non-empty string."
                    )

            for input_name, value in inputs.items():
                if isinstance(value, list):
                    if (
                        len(value) != 2
                        or not isinstance(value[0], str)
                        or value[0] not in nodes
                        or not isinstance(value[1], int)
                        or isinstance(value[1], bool)
                        or value[1] < 0
                    ):
                        issues.append(
                            f"Node '{node_id}' input '{input_name}' has an invalid node connection."
                        )

            for input_name in ("width", "height", "length", "batch_size", "frame_rate"):
                value = inputs.get(input_name)
                if value is not None and (
                    not isinstance(value, int) or isinstance(value, bool) or value <= 0
                ):
                    issues.append(
                        f"Node '{node_id}' input '{input_name}' must be a positive integer."
                    )
            for input_name in self._INTEGER_INPUTS.get(node_type, ()):
                value = inputs.get(input_name)
                if value is not None and (
                    not isinstance(value, int) or isinstance(value, bool)
                ):
                    issues.append(
                        f"Node '{node_id}' input '{input_name}' must be an integer."
                    )
                elif input_name == "steps" and value is not None and value <= 0:
                    issues.append(
                        f"Node '{node_id}' input '{input_name}' must be a positive integer."
                    )
                elif input_name == "loop_count" and value is not None and value < 0:
                    issues.append(
                        f"Node '{node_id}' input '{input_name}' cannot be negative."
                    )
            for input_name in self._NUMERIC_INPUTS.get(node_type, ()):
                value = inputs.get(input_name)
                if value is not None and (
                    not isinstance(value, (int, float)) or isinstance(value, bool)
                ):
                    issues.append(
                        f"Node '{node_id}' input '{input_name}' must be numeric."
                    )

        for node_id, node in nodes.items():
            if not isinstance(node, dict) or not isinstance(node.get("inputs"), dict):
                continue
            for input_name, allowed_types in self._REQUIRED_CONNECTION_TYPES.get(
                node.get("class_type"), {}
            ).items():
                connection = node["inputs"].get(input_name)
                if (
                    isinstance(connection, list)
                    and len(connection) == 2
                    and isinstance(connection[0], str)
                    and connection[0] in node_types_by_id
                    and node_types_by_id[connection[0]] not in allowed_types
                ):
                    issues.append(
                        f"Node '{node_id}' input '{input_name}' must connect to one of "
                        f"{sorted(allowed_types)}, not '{node_types_by_id[connection[0]]}'."
                    )

        metadata = workflow.get("_metadata", {})
        if not isinstance(metadata, dict):
            issues.append("Workflow _metadata must be an object when present.")
            metadata = {}
        workflow_fps = metadata.get("fps")
        if workflow_fps is not None and (
            not isinstance(workflow_fps, int)
            or isinstance(workflow_fps, bool)
            or workflow_fps <= 0
        ):
            issues.append("Workflow metadata fps must be a positive integer.")

        required_types = {"KSampler", "VAEDecode", "CLIPTextEncode"}
        for req in required_types:
            if req not in node_types:
                issues.append(f"Required node type '{req}' not found in workflow.")

        if "UNETLoader" not in node_types and "CheckpointLoaderSimple" not in node_types:
            issues.append(
                "No model loader found (expected UNETLoader or CheckpointLoaderSimple)."
            )

        if "VAELoader" not in node_types and "CheckpointLoaderSimple" not in node_types:
            issues.append("No VAE loader found (expected VAELoader).")

        # Check for a video output node
        video_output_types = {
            "VHS_VideoCombine", "SaveAnimatedWEBP", "SaveWEBM", "SaveVideo"
        }
        if not node_types.intersection(video_output_types):
            issues.append(
                f"No video output node found. Expected one of: {video_output_types}"
            )

        model_name = str(metadata.get("model", "")).lower()
        mode = metadata.get("mode")
        is_wan22 = "wan 2.2" in model_name or "Wan22ImageToVideoLatent" in node_types
        if is_wan22 and "Wan22ImageToVideoLatent" not in node_types:
            issues.append("Wan 2.2 workflow requires a Wan22ImageToVideoLatent node.")
        if is_wan22 and mode == "image_to_video":
            image_nodes = [
                (node_id, node)
                for node_id, node in nodes.items()
                if isinstance(node, dict) and node.get("class_type") == "LoadImage"
            ]
            if not image_nodes:
                issues.append("Wan 2.2 I2V workflow requires a LoadImage node.")
            latent_nodes = [
                node for node in nodes.values()
                if isinstance(node, dict)
                and node.get("class_type") == "Wan22ImageToVideoLatent"
            ]
            image_ids = {node_id for node_id, _ in image_nodes}
            if not any(
                isinstance(node.get("inputs"), dict)
                and isinstance(node["inputs"].get("start_image"), list)
                and len(node["inputs"]["start_image"]) == 2
                and node["inputs"]["start_image"][0] in image_ids
                for node in latent_nodes
            ):
                issues.append(
                    "Wan 2.2 I2V Wan22ImageToVideoLatent.start_image must connect to LoadImage."
                )
        if is_wan22 and mode not in {"text_to_video", "image_to_video"}:
            issues.append("Wan 2.2 workflow metadata mode must be text_to_video or image_to_video.")

        if workflow_fps is not None:
            for node_id, node in nodes.items():
                if (
                    isinstance(node, dict)
                    and node.get("class_type") == "VHS_VideoCombine"
                    and isinstance(node.get("inputs"), dict)
                    and node["inputs"].get("frame_rate") != workflow_fps
                ):
                    issues.append(
                        f"VHS_VideoCombine node '{node_id}' frame_rate must match workflow fps "
                        f"({workflow_fps})."
                    )

        if issues:
            log.warning("Workflow validation issues: %s", issues)
        else:
            log.debug("Workflow validation passed.")

        return issues

    # ------------------------------------------------------------------
    # Payload building — Text-to-Video
    # ------------------------------------------------------------------

    def build_text_to_video_payload(
        self,
        request: GenerationRequest,
        client_id: str,
        workflow_name: Optional[str] = None,
    ) -> dict:
        """
        Build a ComfyUI API payload for a text-to-video generation request.

        Loads the workflow, injects all parameters from the request,
        and returns a payload dict ready for POST /prompt.

        Parameters
        ----------
        request:       Validated GenerationRequest from VideoEngine.
        client_id:     UUID string for this ComfyUI session.
        workflow_name: Override workflow. If None, uses the active model default.

        Returns
        -------
        dict  — {"prompt": <workflow_dict>, "client_id": <str>}
        """
        name = workflow_name or self.get_default_t2v_workflow()
        raw = self.load_workflow(name)

        issues = self.validate_workflow(raw)
        if issues:
            raise ValueError(f"T2V workflow is not structurally valid: {issues}")

        fps = self._workflow_fps(raw, request.fps)
        workflow = self._inject_t2v_params(raw, request, fps)

        log.info(
            "T2V payload built | workflow=%s | size=%dx%d | frames=%d | seed=%d",
            name,
            request.width,
            request.height,
            self._duration_to_frames(request.duration, fps),
            request.seed if request.seed >= 0 else -1,
        )

        return {"prompt": workflow, "client_id": client_id}

    def build_image_to_video_payload(
        self,
        request: ImageToVideoRequest,
        uploaded_image_name: str,
        client_id: str,
        workflow_name: Optional[str] = None,
    ) -> dict:
        """
        Build a ComfyUI API payload for an image-to-video generation request.

        Parameters
        ----------
        request:              Validated ImageToVideoRequest.
        uploaded_image_name:  Filename returned by ComfyUI after /upload/image.
        client_id:            UUID string for this ComfyUI session.
        workflow_name:        Override workflow. If None, uses the active model default.

        Returns
        -------
        dict  — {"prompt": <workflow_dict>, "client_id": <str>}
        """
        name = workflow_name or self.get_default_i2v_workflow()
        raw = self.load_workflow(name)

        issues = self.validate_workflow(raw)
        if issues:
            raise ValueError(f"I2V workflow is not structurally valid: {issues}")

        fps = self._workflow_fps(raw, self._workflow_output_fps(raw))
        workflow = self._inject_i2v_params(raw, request, uploaded_image_name, fps)

        log.info(
            "I2V payload built | workflow=%s | image=%s | seed=%d",
            name,
            uploaded_image_name,
            request.seed if request.seed >= 0 else -1,
        )

        return {"prompt": workflow, "client_id": client_id}

    # ------------------------------------------------------------------
    # Injection helpers
    # ------------------------------------------------------------------

    def _inject_t2v_params(
        self, raw: dict, request: GenerationRequest, fps: int
    ) -> dict:
        """
        Inject T2V generation parameters into the workflow using _metadata map.
        """
        workflow = copy.deepcopy(raw)
        meta = workflow.pop("_metadata", {})
        injectable = meta.get("injectable_nodes", {})

        frames = self._duration_to_frames(request.duration, fps)
        seed = self._resolve_seed(request.seed)

        injections = {
            "positive_prompt": request.prompt,
            "negative_prompt": request.negative_prompt or _WAN_DEFAULT_NEGATIVE,
            "width": request.width,
            "height": request.height,
            "frames": frames,
            "seed": seed,
        }

        for field, value in injections.items():
            if field in injectable:
                node_id = injectable[field]["node_id"]
                input_key = injectable[field]["input"]
                if node_id in workflow:
                    workflow[node_id]["inputs"][input_key] = value
                    log.debug("Injected %s=%r into node %s.%s", field, value, node_id, input_key)
                else:
                    log.warning("Injectable node '%s' not found in workflow.", node_id)

        self._set_output_fps(workflow, fps)
        return workflow

    def _inject_i2v_params(
        self,
        raw: dict,
        request: ImageToVideoRequest,
        uploaded_image_name: str,
        fps: int,
    ) -> dict:
        """
        Inject I2V generation parameters into the workflow using _metadata map.
        """
        workflow = copy.deepcopy(raw)
        meta = workflow.pop("_metadata", {})
        injectable = meta.get("injectable_nodes", {})

        frames = self._duration_to_frames(request.duration, fps=fps)
        seed = self._resolve_seed(request.seed)

        injections = {
            "positive_prompt": request.motion_prompt,
            "negative_prompt": request.negative_prompt or _WAN_DEFAULT_NEGATIVE,
            "frames": frames,
            "seed": seed,
            "input_image": uploaded_image_name,
        }

        for field, value in injections.items():
            if field in injectable:
                node_id = injectable[field]["node_id"]
                input_key = injectable[field]["input"]
                if node_id in workflow:
                    workflow[node_id]["inputs"][input_key] = value
                    log.debug("Injected %s=%r into node %s.%s", field, value, node_id, input_key)
                else:
                    log.warning("Injectable node '%s' not found in workflow.", node_id)

        self._set_output_fps(workflow, fps)
        return workflow

    @staticmethod
    def _workflow_fps(workflow: dict, fallback: int) -> int:
        """Return the workflow's declared FPS, or the generation request fallback."""
        metadata = workflow.get("_metadata", {})
        fps = metadata.get("fps") if isinstance(metadata, dict) else None
        if fps is None:
            fps = fallback
        if not isinstance(fps, int) or isinstance(fps, bool) or fps <= 0:
            raise ValueError(f"Workflow FPS must be a positive integer, got {fps!r}.")
        return fps

    @staticmethod
    def _workflow_output_fps(workflow: dict) -> int:
        """Find the initial output-node FPS as the fallback for custom I2V workflows."""
        for node in workflow.values():
            if (
                isinstance(node, dict)
                and node.get("class_type") == "VHS_VideoCombine"
                and isinstance(node.get("inputs"), dict)
            ):
                return node["inputs"].get("frame_rate", 16)
        return 16

    @staticmethod
    def _set_output_fps(workflow: dict, fps: int) -> None:
        """Keep all VHS output nodes at the same FPS used for latent frame counts."""
        for node in workflow.values():
            if (
                isinstance(node, dict)
                and node.get("class_type") == "VHS_VideoCombine"
                and isinstance(node.get("inputs"), dict)
            ):
                node["inputs"]["frame_rate"] = fps

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------

    @staticmethod
    def _duration_to_frames(duration: float, fps: int) -> int:
        """
        Convert duration in seconds to a frame count.

        ComfyUI Wan models require an odd frame count (temporal VAE constraint).
        The nearest odd number >= the calculated frames is used.
        Minimum 9 frames (enough for ~0.5s at 16fps).
        """
        frames = round(duration * fps)
        frames = max(frames, 9)
        if frames % 2 == 0:
            frames += 1
        return frames

    @staticmethod
    def _resolve_seed(seed: int) -> int:
        """
        Return a concrete seed value.
        A seed of -1 generates a random integer in [0, 2^32).
        """
        if seed < 0:
            return random.randint(0, 2**32 - 1)
        return seed
