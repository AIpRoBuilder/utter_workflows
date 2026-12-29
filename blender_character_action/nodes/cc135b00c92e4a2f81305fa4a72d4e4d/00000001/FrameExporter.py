from __future__ import annotations

from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput
from utter_core.service.media import media_space


class FrameExporter(WorkflowStepNode):
    STEP_ID = "FrameExporter"
    TITLE = "导出白模动作逐帧截图"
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
            frame_count = int(request_data["frame_count"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("CharacterRequest output is missing a valid frame_count.") from exc
        if frame_count <= 0:
            raise ValueError(f"CharacterRequest frame_count must be positive; got {frame_count}.")
        space = media_space(self.STEP_ID, session_state)
        frames = space.extract_video_frames(
            video_path,
            stem="frame",
            expected_count=frame_count,
            timeout=600.0,
        )
        if len(frames) != frame_count:
            raise RuntimeError(f"FrameExporter produced {len(frames)} frames, expected {frame_count}.")
        first = frames[0]
        frames_dir = Path(first.abspath).parent
        summary = f"白模动作逐帧截图：{frame_count} 张 PNG，{first.width or request_data.get('width')}×{first.height or request_data.get('height')}"
        card = {
            "kind": "image",
            "label": "逐帧截图已导出",
            "summary": summary,
            "media": first.relpath,
            "mime": first.mime,
            "width": first.width,
            "height": first.height,
        }
        derived = {
            "frame_count": len(frames),
            "frame_paths": [str(item.abspath) for item in frames],
            "frame_relpaths": [item.relpath for item in frames],
            "frame_files": [
                {
                    "path": str(item.abspath),
                    "relpath": item.relpath,
                    "filename": Path(item.abspath).name,
                    "width": item.width,
                    "height": item.height,
                    "bytes": item.bytes_size,
                }
                for item in frames
            ],
            "frames_dir": str(frames_dir),
            "frames_dir_relpath": frames_dir.relative_to(space.workflow_root).as_posix(),
            "video_path": str(video_path),
            "video_relpath": str(blender_data.get("video_relpath") or ""),
            "fps": int(request_data.get("fps") or 0),
            "duration_seconds": float(request_data.get("duration_seconds") or 0),
            "dry_run": bool(space.dry_run),
        }
        return StepRunOutput(card=card, derived=derived)
