from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput
from utter_core.service.media import media_space

SCREENSHOT_INTERVAL_SECONDS = 2.0


class FrameExporter(WorkflowStepNode):
    STEP_ID = "FrameExporter"
    TITLE = "每 2 秒导出白模动作截图"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest", "BlenderAnimator"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input
        request = dependency_results.get("CharacterRequest")
        blender = dependency_results.get("BlenderAnimator")
        if request is None or blender is None:
            raise ValueError("FrameExporter requires CharacterRequest and BlenderAnimator outputs.")
        request_data = request.derived
        blender_data = blender.derived
        video_value = str(blender_data.get("video_path") or "").strip()
        if not video_value:
            raise ValueError("BlenderAnimator output is missing video_path.")
        video_path = Path(video_value)
        if not video_path.is_file() or video_path.suffix.lower() != ".mp4":
            raise ValueError(f"White-model video is missing or invalid: {video_path}")
        try:
            duration = float(request_data["duration_seconds"])
            fps = int(request_data["fps"])
            video_frame_count = int(request_data["frame_count"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("CharacterRequest output is missing valid duration/fps/frame_count.") from exc
        if duration <= 0 or fps <= 0 or video_frame_count <= 0:
            raise ValueError("CharacterRequest duration/fps/frame_count must be positive.")
        interval = SCREENSHOT_INTERVAL_SECONDS
        screenshot_count = max(1, math.ceil(duration / interval - 1e-9))
        screenshot_times = [round(index * interval, 6) for index in range(screenshot_count)]
        space = media_space(self.STEP_ID, session_state)
        screenshots = space.extract_video_stills(
            video_path,
            interval_seconds=interval,
            stem="screenshot",
            expected_count=screenshot_count,
            timeout=600.0,
        )
        if len(screenshots) != screenshot_count:
            raise RuntimeError(
                f"FrameExporter produced {len(screenshots)} screenshots, expected {screenshot_count}."
            )
        first = screenshots[0]
        screenshots_dir = Path(first.abspath).parent
        summary = (
            f"白模动作每 2 秒截图：{screenshot_count} 张 PNG，"
            f"{first.width or request_data.get('width')}×{first.height or request_data.get('height')}"
        )
        card = {
            "kind": "image",
            "label": "每 2 秒截图已导出",
            "summary": summary,
            "media": first.relpath,
            "mime": first.mime,
            "width": first.width,
            "height": first.height,
        }
        derived = {
            "screenshot_interval_seconds": interval,
            "screenshot_count": len(screenshots),
            "screenshot_times": screenshot_times,
            "screenshot_paths": [str(item.abspath) for item in screenshots],
            "screenshot_relpaths": [item.relpath for item in screenshots],
            "screenshot_files": [
                {
                    "path": str(item.abspath),
                    "relpath": item.relpath,
                    "filename": Path(item.abspath).name,
                    "at_seconds": screenshot_times[index],
                    "width": item.width,
                    "height": item.height,
                    "bytes": item.bytes_size,
                }
                for index, item in enumerate(screenshots)
            ],
            "screenshots_dir": str(screenshots_dir),
            "screenshots_dir_relpath": screenshots_dir.relative_to(space.workflow_root).as_posix(),
            "video_path": str(video_path),
            "video_relpath": str(blender_data.get("video_relpath") or ""),
            "video_frame_count": video_frame_count,
            "fps": fps,
            "duration_seconds": duration,
            "dry_run": bool(space.dry_run),
        }
        return StepRunOutput(card=card, derived=derived)
