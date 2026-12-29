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
    TITLE = "核对并交付角色动作与 AI 视频"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest", "CharacterLookup", "ActionPlan", "BlenderAnimator", "AIVideo"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        required = ("CharacterRequest", "CharacterLookup", "ActionPlan", "BlenderAnimator", "AIVideo")
        for name in required:
            if dependency_results.get(name) is None:
                raise ValueError(f"CharacterResult requires the {name} output.")
        request = dependency_results["CharacterRequest"].derived
        lookup = dependency_results["CharacterLookup"].derived
        action = dependency_results["ActionPlan"].derived
        blender = dependency_results["BlenderAnimator"].derived
        ai_video = dependency_results["AIVideo"].derived

        found = bool(lookup.get("found"))
        character_source = str(lookup.get("character_source") or ("library" if found else "generated"))
        name = str(lookup.get("name") or request.get("name") or "").strip()
        requested_name = str(lookup.get("requested_name") or request.get("name") or name).strip()
        library_id = str(lookup.get("library_id") or "").strip()
        library_root = str(lookup.get("library_root") or "").strip()
        appearance = lookup.get("appearance")
        if not isinstance(appearance, dict):
            raise ValueError("CharacterLookup output is missing appearance.")
        initial_image_text = str(lookup.get("initial_image_path") or "").strip()
        initial_image_relpath = str(lookup.get("initial_image_relpath") or "").strip()
        initial_image_source = str(lookup.get("initial_image_source") or "").strip()
        action_text = str(request.get("action") or action.get("action_text") or "").strip()
        action_label = str(action.get("action_label") or "").strip()
        action_mode = str(action.get("mode") or "").strip()
        preset = str(action.get("preset") or "").strip()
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

        blender_dry_run = bool(blender.get("dry_run"))
        ai_dry_run = bool(ai_video.get("ai_video_dry_run"))
        dry_run = blender_dry_run or ai_dry_run
        initial_image = _require_file(initial_image_text, "初始图", "initial_image_path")
        reference_video = _require_file(blender.get("video_path"), "Blender 参考 MP4", "video_path")
        reference_preview = _require_file(blender.get("preview_path"), "Blender 预览 PNG", "preview_path")
        if reference_video.suffix.lower() != ".mp4":
            raise ValueError(f"Blender 参考视频不是 .mp4：{reference_video}")
        if reference_preview.suffix.lower() not in {".png", ".webp", ".jpg", ".jpeg"}:
            raise ValueError(f"Blender 预览输出不是图片：{reference_preview}")
        blend_path = ""
        if not blender_dry_run:
            blend_file = _require_file(blender.get("blend_path"), ".blend", "blend_path")
            if blend_file.suffix.lower() != ".blend":
                raise ValueError(f"场景输出不是 .blend：{blend_file}")
            blend_path = str(blend_file)
        else:
            blend_path = str(blender.get("blend_path") or "")

        ai_video_path = _require_file(ai_video.get("ai_video_path"), "AI MP4", "ai_video_path")
        ai_poster_path = _require_file(ai_video.get("ai_video_poster_path"), "AI PNG", "ai_video_poster_path")
        if ai_video_path.suffix.lower() != ".mp4":
            raise ValueError(f"AI 视频输出不是 .mp4：{ai_video_path}")
        if ai_poster_path.suffix.lower() not in {".png", ".webp", ".jpg", ".jpeg"}:
            raise ValueError(f"AI 视频预览不是图片：{ai_poster_path}")

        reference_video_relpath = str(blender.get("video_relpath") or "")
        reference_preview_relpath = str(blender.get("preview_relpath") or "")
        blend_relpath = str(blender.get("blend_relpath") or "")
        ai_video_relpath = str(ai_video.get("ai_video_relpath") or "")
        ai_poster_relpath = str(ai_video.get("ai_video_poster_relpath") or "")
        archive: dict[str, Any] | None = None
        archive_required = not found
        if archive_required:
            if not library_id:
                raise ValueError("New character result is missing library_id.")
            if not library_root:
                raise ValueError("New character result is missing library_root.")
            if not initial_image_relpath:
                raise ValueError("New character result is missing initial_image_relpath.")
            target_blend_rel = f"{library_id}/{library_id}.blend"
            target_preview_rel = f"{library_id}/preview.png"
            archive = {
                "library_id": library_id,
                "name": name,
                "aliases": [],
                "appearance": appearance,
                "action": action_text,
                "action_label": action_label,
                "source_blend_path": blend_path,
                "source_preview_path": str(reference_preview),
                "source_initial_image_path": str(initial_image),
                "initial_image_path": initial_image_relpath,
                "blend_path": target_blend_rel,
                "preview_path": target_preview_rel,
                "library_root": library_root,
                "library_entry": {
                    "library_id": library_id,
                    "name": name,
                    "aliases": [],
                    "appearance": appearance,
                    "initial_image_path": initial_image_relpath,
                    "blend_path": target_blend_rel,
                    "preview_path": target_preview_rel,
                    "created_from_action": action_text,
                },
            }

        source_label = "复用本地角色" if found else "新建角色（待登记）"
        summary = (
            f"{name} · {action_label or action_mode} · {duration:g} 秒 / {fps} fps / {width}x{height} · "
            f"AI 图生视频已生成，Blender 参考视频已保留 · {source_label}"
        )
        card = {
            "kind": "video",
            "label": "AI 图生视频已生成（Blender 参考已保留）",
            "summary": summary,
            "media": ai_video_relpath,
            "poster": ai_poster_relpath,
            "mime": "video/mp4",
            "duration": ai_video.get("ai_video_duration", duration),
            "width": ai_video.get("ai_video_width", width),
            "height": ai_video.get("ai_video_height", height),
        }
        if blend_relpath:
            card["blend"] = blend_relpath
        if reference_video_relpath:
            card["reference_video"] = reference_video_relpath
        derived = {
            "name": name,
            "requested_name": requested_name,
            "library_id": library_id,
            "character_source": character_source,
            "reused": found,
            "matched_by": str(lookup.get("matched_by") or ""),
            "library_root": library_root,
            "appearance": appearance,
            "initial_image_path": str(initial_image),
            "initial_image_relpath": initial_image_relpath,
            "initial_image_source": initial_image_source,
            "initial_image_archive_required": bool(lookup.get("initial_image_archive_required")),
            "action": action_text,
            "action_label": action_label,
            "action_mode": action_mode,
            "preset": preset,
            "duration_seconds": duration,
            "fps": fps,
            "width": width,
            "height": height,
            "frame_count": frame_count,
            "video_path": str(ai_video_path),
            "video_relpath": ai_video_relpath,
            "video_width": ai_video.get("ai_video_width", width),
            "video_height": ai_video.get("ai_video_height", height),
            "video_duration": ai_video.get("ai_video_duration", duration),
            "preview_path": str(ai_poster_path),
            "preview_relpath": ai_poster_relpath,
            "blend_path": blend_path,
            "blend_relpath": blend_relpath,
            "reference_video_path": str(reference_video),
            "reference_video_relpath": reference_video_relpath,
            "reference_video_width": blender.get("video_width", width),
            "reference_video_height": blender.get("video_height", height),
            "reference_video_duration": blender.get("video_duration", duration),
            "reference_preview_path": str(reference_preview),
            "reference_preview_relpath": reference_preview_relpath,
            "ai_video_path": str(ai_video_path),
            "ai_video_relpath": ai_video_relpath,
            "ai_video_width": ai_video.get("ai_video_width", width),
            "ai_video_height": ai_video.get("ai_video_height", height),
            "ai_video_duration": ai_video.get("ai_video_duration", duration),
            "ai_video_poster_path": str(ai_poster_path),
            "ai_video_poster_relpath": ai_poster_relpath,
            "ai_video_provider": str(ai_video.get("ai_video_provider") or ""),
            "ai_video_model": str(ai_video.get("ai_video_model") or ""),
            "needs_seat": bool(action.get("needs_seat")),
            "dry_run": dry_run,
            "archive_required": archive_required,
            "archive": archive,
        }
        return StepRunOutput(card=card, derived=derived)
