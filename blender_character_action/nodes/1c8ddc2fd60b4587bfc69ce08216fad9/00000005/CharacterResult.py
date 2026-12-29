from __future__ import annotations

from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput


def _require_file(value: Any, label: str, field_name: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} 路径缺失（{field_name}）。")
    path = Path(value)
    if not path.is_file():
        raise ValueError(f"{label} 文件不存在：{path}")
    if path.stat().st_size <= 0:
        raise ValueError(f"{label} 文件为空：{path}")
    return path


class CharacterResult(WorkflowStepNode):
    STEP_ID = "CharacterResult"
    TITLE = "核对并交付白模动作视频与逐帧截图"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest", "ActionLibrary", "ActionPlan", "BlenderAnimator", "FrameExporter"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        required = ("CharacterRequest", "ActionLibrary", "ActionPlan", "BlenderAnimator", "FrameExporter")
        for name in required:
            if dependency_results.get(name) is None:
                raise ValueError(f"CharacterResult requires the {name} output.")
        request = dependency_results["CharacterRequest"].derived
        library = dependency_results["ActionLibrary"].derived
        action = dependency_results["ActionPlan"].derived
        blender = dependency_results["BlenderAnimator"].derived
        frames = dependency_results["FrameExporter"].derived
        query = str(request.get("action") or library.get("query") or "").strip()
        action_text = str(library.get("action_label") or action.get("action_text") or query).strip()
        action_label = str(action.get("action_label") or action_text).strip()
        action_type = str(library.get("action_type") or "").strip()
        action_id = str(library.get("action_id") or "").strip()
        duration = float(request.get("duration_seconds") or action.get("duration_seconds") or 0)
        fps = int(request.get("fps") or action.get("fps") or 0)
        frame_count = int(request.get("frame_count") or action.get("frame_count") or 0)
        width = int(request.get("width") or blender.get("width") or 0)
        height = int(request.get("height") or blender.get("height") or 0)
        if duration <= 0 or fps <= 0 or frame_count <= 0 or width <= 0 or height <= 0:
            raise ValueError("CharacterResult received invalid output dimensions or timing.")
        if abs(float(action.get("duration_seconds", duration)) - duration) > 1e-6:
            raise ValueError("ActionPlan duration does not match CharacterRequest duration.")
        if abs(float(blender.get("duration_seconds", duration)) - duration) > 1e-6:
            raise ValueError("BlenderAnimator duration does not match CharacterRequest duration.")
        if int(action.get("fps", fps)) != fps or int(blender.get("fps", fps)) != fps:
            raise ValueError("ActionPlan/BlenderAnimator fps does not match CharacterRequest fps.")
        if int(action.get("frame_count", frame_count)) != frame_count or int(blender.get("frame_count", frame_count)) != frame_count:
            raise ValueError("ActionPlan/BlenderAnimator frame_count does not match CharacterRequest.")

        video = _require_file(blender.get("video_path"), "白模 MP4", "video_path")
        if video.suffix.lower() != ".mp4":
            raise ValueError(f"白模动作输出不是 .mp4：{video}")
        if int(frames.get("frame_count") or 0) != frame_count:
            raise ValueError(
                f"FrameExporter produced {frames.get('frame_count')} frames, expected {frame_count}."
            )
        frame_files = frames.get("frame_files")
        if not isinstance(frame_files, list) or len(frame_files) != frame_count:
            raise ValueError("FrameExporter did not return a complete per-frame file list.")
        frame_paths: list[str] = []
        for index, item in enumerate(frame_files):
            if not isinstance(item, dict):
                raise ValueError(f"FrameExporter frame_files[{index}] must be an object.")
            frame_path = _require_file(item.get("path"), f"逐帧截图 {index + 1}", "frame_files.path")
            if frame_path.suffix.lower() != ".png":
                raise ValueError(f"逐帧截图 {index + 1} 不是 PNG：{frame_path}")
            frame_paths.append(str(frame_path))
        first_frame = Path(frame_paths[0])
        video_relpath = str(blender.get("video_relpath") or "")
        frames_dir = str(frames.get("frames_dir") or first_frame.parent)
        frames_dir_relpath = str(frames.get("frames_dir_relpath") or "")
        dry_run = bool(blender.get("dry_run")) or bool(frames.get("dry_run"))
        summary = (
            f"白模 · {action_label} · {duration:g} 秒 / {fps} fps / {width}x{height} · "
            f"{frame_count} 张逐帧 PNG"
        )
        card = {
            "kind": "video",
            "label": "白模动作视频已生成（附逐帧截图）",
            "summary": summary,
            "media": video_relpath,
            "poster": str(frame_files[0].get("relpath") or ""),
            "mime": "video/mp4",
            "duration": blender.get("video_duration", duration),
            "width": blender.get("video_width", width),
            "height": blender.get("video_height", height),
        }
        derived = {
            "model": "standard_white_model",
            "query": query,
            "action_text": action_text,
            "action_label": action_label,
            "action_type": action_type,
            "action_id": action_id,
            "action_mode": str(action.get("mode") or ""),
            "preset": str(action.get("preset") or ""),
            "pose_ids": list(library.get("pose_ids") or []),
            "pose_names": list(library.get("pose_names") or []),
            "library_root": str(library.get("library_root") or ""),
            "duration_seconds": duration,
            "fps": fps,
            "frame_count": frame_count,
            "width": width,
            "height": height,
            "video_path": str(video),
            "video_relpath": video_relpath,
            "video_width": blender.get("video_width", width),
            "video_height": blender.get("video_height", height),
            "video_duration": blender.get("video_duration", duration),
            "frames": frame_files,
            "frame_paths": frame_paths,
            "frames_dir": frames_dir,
            "frames_dir_relpath": frames_dir_relpath,
            "white_model_path": str(blender.get("source_blend") or ""),
            "dry_run": dry_run,
        }
        return StepRunOutput(card=card, derived=derived)
