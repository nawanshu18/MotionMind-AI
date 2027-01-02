"""
comfyui/history.py
==================

ComfyUI generation history retrieval and output discovery.

After a job completes, GET /history/{prompt_id} returns a structure like:

    {
      "<prompt_id>": {
        "outputs": {
          "<node_id>": {
            "videos": [
              {"filename": "ComfyUI_00001_.mp4", "subfolder": "", "type": "output"}
            ]
          }
        },
        "status": {
          "completed": true,
          "messages": [["execution_start", {...}], ["execution_success", {...}]]
        }
      }
    }

This module parses that structure to locate generated video files
and detect execution errors.
"""

from __future__ import annotations

from typing import Optional

from video_engine.logger import get_logger

log = get_logger(__name__)


class HistoryManager:
    """
    Parses ComfyUI history responses to locate generated output files
    and detect execution errors.

    Parameters
    ----------
    comfyui_client:
        An initialised ComfyUIClient instance.
    """

    def __init__(self, comfyui_client) -> None:
        self._client = comfyui_client
        log.debug("HistoryManager initialised.")

    def get_output_videos(self, prompt_id: str) -> list[dict]:
        """
        Retrieve a list of generated video files for a completed job.

        Parameters
        ----------
        prompt_id:
            The ComfyUI prompt ID for the completed job.

        Returns
        -------
        list[dict]
            Each dict: {"filename": str, "subfolder": str, "type": str}

        Raises
        ------
        KeyError
            If prompt_id is not found in history.
        RuntimeError
            If the job completed with execution errors.
        """
        history = self._client.get_history(prompt_id)

        if self.job_had_errors(history):
            error_detail = self._extract_error_message(history)
            raise RuntimeError(
                f"Job '{prompt_id}' completed with errors: {error_detail}"
            )

        outputs = history.get("outputs", {})
        videos = []

        for node_id, node_output in outputs.items():
            for v in node_output.get("videos", []):
                fname = v.get("filename", "")
                if fname:
                    videos.append({
                        "filename": fname,
                        "subfolder": v.get("subfolder", ""),
                        "type": v.get("type", "output"),
                        "node_id": node_id,
                    })

        if not videos:
            log.warning(
                "No video outputs found in history for prompt_id=%s. "
                "Node outputs: %s",
                prompt_id,
                list(outputs.keys()),
            )

        log.debug("Found %d video(s) for prompt_id=%s", len(videos), prompt_id)
        return videos

    def job_had_errors(self, history_entry: dict) -> bool:
        """
        Return True if the history entry contains execution errors.

        ComfyUI marks a job as not completed when it errors, but also
        sometimes marks it completed with error messages in the messages list.
        Both cases are checked.
        """
        status = history_entry.get("status", {})

        # Not completed at all
        if not status.get("completed", True):
            return True

        # Scan messages for error indicators
        messages = status.get("messages", [])
        for msg in messages:
            if isinstance(msg, list) and len(msg) >= 1:
                msg_type = str(msg[0]).lower()
                if "error" in msg_type or "exception" in msg_type:
                    return True
            elif isinstance(msg, dict):
                if "error" in str(msg).lower():
                    return True

        return False

    def _extract_error_message(self, history_entry: dict) -> str:
        """
        Extract a human-readable error message from a history entry.
        """
        status = history_entry.get("status", {})
        messages = status.get("messages", [])
        error_msgs = []

        for msg in messages:
            msg_str = str(msg)
            if "error" in msg_str.lower() or "exception" in msg_str.lower():
                error_msgs.append(msg_str[:200])

        return "; ".join(error_msgs) if error_msgs else "Unknown error"

    def get_first_video(self, prompt_id: str) -> Optional[dict]:
        """
        Convenience method — return the first video output for a job,
        or None if no videos were generated.
        """
        videos = self.get_output_videos(prompt_id)
        return videos[0] if videos else None
