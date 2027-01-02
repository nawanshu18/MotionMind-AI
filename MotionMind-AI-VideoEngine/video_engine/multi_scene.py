"""
video_engine/multi_scene.py
============================

Multi-scene batch generation pipeline — Phase 10.

Iterates over a ProjectScenes object and generates each scene
independently using TextToVideoGenerator or ImageToVideoGenerator.
Clips are never merged here — that is Jayesh's responsibility.

Design: sequential execution
-----------------------------
Scenes are generated one at a time. ComfyUI is single-GPU and queues
jobs internally, so parallel Python submissions would not reduce wall
time and would complicate error isolation. Parallel execution may be
revisited in Phase 11 after hardware profiling.
"""

from __future__ import annotations

import time
from typing import Optional

from video_engine.logger import get_logger
from video_engine.models import (
    GenerationResult,
    GenerationStatus,
    MultiSceneResult,
    ProjectScenes,
    SceneInput,
)

log = get_logger(__name__)


class MultiSceneGenerator:
    """
    Generates independent video clips for each scene in a project.

    Output is a list of individual GenerationResult objects.
    Clips are NOT merged — merging, transitions, and audio are Jayesh's scope.

    Parameters
    ----------
    text_to_video_generator:   TextToVideoGenerator instance.
    image_to_video_generator:  ImageToVideoGenerator instance.
    """

    def __init__(
        self,
        text_to_video_generator,
        image_to_video_generator,
    ) -> None:
        self._t2v = text_to_video_generator
        self._i2v = image_to_video_generator
        log.debug("MultiSceneGenerator initialised.")

    def generate(self, project: ProjectScenes) -> MultiSceneResult:
        """
        Generate all scenes sequentially.

        Parameters
        ----------
        project:
            Validated ProjectScenes with all scene inputs.

        Returns
        -------
        MultiSceneResult
            One GenerationResult per scene. Failed scenes are included —
            generation never stops early due to a single scene failure.
            Output paths are individual clip files, never merged.
        """
        multi = MultiSceneResult(
            project_id=project.project_id,
            total_scenes=len(project.scenes),
        )

        log.info(
            "Multi-scene start | project=%s | scenes=%d",
            project.project_id,
            len(project.scenes),
        )
        wall_start = time.monotonic()

        for i, scene in enumerate(project.scenes, start=1):
            log.info(
                "Scene %d/%d | id=%d | mode=%s",
                i,
                len(project.scenes),
                scene.scene_id,
                "i2v" if scene.image_path else "t2v",
            )
            result = self._generate_scene(scene, project)
            multi.results.append(result)

            if result.is_successful():
                multi.completed_scenes += 1
                log.info(
                    "Scene %d OK | output=%s",
                    scene.scene_id,
                    result.output_path,
                )
            else:
                multi.failed_scenes += 1
                log.warning(
                    "Scene %d FAILED | error=%s",
                    scene.scene_id,
                    result.error,
                )

        elapsed = time.monotonic() - wall_start
        log.info(
            "Multi-scene done | project=%s | ok=%d | failed=%d | wall=%.1fs",
            project.project_id,
            multi.completed_scenes,
            multi.failed_scenes,
            elapsed,
        )
        return multi

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _generate_scene(
        self,
        scene: SceneInput,
        project: ProjectScenes,
    ) -> GenerationResult:
        """
        Route a single scene to T2V or I2V and return its result.
        Captures any unexpected exception so multi-scene never aborts.
        """
        try:
            if scene.image_path:
                from video_engine.models import ImageToVideoRequest
                request = ImageToVideoRequest(
                    image_path=scene.image_path,
                    motion_prompt=scene.prompt,
                    negative_prompt=scene.negative_prompt,
                    duration=scene.duration,
                    seed=scene.seed,
                )
                result = self._i2v.generate(
                    request,
                    scene_id=scene.scene_id,
                    project_id=project.project_id,
                )
            else:
                from video_engine.models import GenerationRequest
                request = GenerationRequest(
                    prompt=scene.prompt,
                    negative_prompt=scene.negative_prompt,
                    duration=scene.duration,
                    width=scene.width or project.default_width,
                    height=scene.height or project.default_height,
                    fps=scene.fps or project.default_fps,
                    seed=scene.seed,
                )
                result = self._t2v.generate(
                    request,
                    scene_id=scene.scene_id,
                    project_id=project.project_id,
                )

        except Exception as exc:
            import uuid
            log.exception(
                "Unexpected error generating scene %d: %s",
                scene.scene_id,
                exc,
            )
            result = GenerationResult(
                job_id=str(uuid.uuid4()),
                scene_id=scene.scene_id,
                project_id=project.project_id,
                status=GenerationStatus.FAILED,
                error=f"Unexpected error: {exc}",
            )

        # Always stamp scene/project on result
        result.scene_id = scene.scene_id
        result.project_id = project.project_id
        return result
