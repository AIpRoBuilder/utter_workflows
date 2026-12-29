from __future__ import annotations

from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput
from utter_core.service.media import media_space

_PROVIDER = "WaveSpeedAI"
_MODEL = "bytedance/seedance-2.5/reference-to-video"
_ASPECT_RATIOS = {
    "1:1": 1.0,
    "4:3": 4.0 / 3.0,
    "3:4": 0.75,
    "16:9": 16.0 / 9.0,
    "9:16": 9.0 / 16.0,
    "21:9": 21.0 / 9.0,
}
_FRAME_SAMPLE_COUNT = 8


def _aspect_ratio(width: int, height: int) -> str:
    ratio = float(width) / float(height)
    for name, value in _ASPECT_RATIOS.items():
        if abs(ratio - value) <= 0.012:
            return name
    allowed = ", ".join(_ASPECT_RATIOS)
    raise ValueError(
        f"Seedance 2.5 does not support aspect ratio {width}x{height}; use one of: {allowed}. "
        "请修改 CharacterRequest 的分辨率。"
    )


def _resolution(width: int, height: int) -> str:
    largest = max(int(width), int(height))
    if largest <= 480:
        return "480p"
    if largest <= 720:
        return "720p"
    if largest <= 1080:
        return "1080p"
    return "4k"


def _sample_times(duration: float, count: int = _FRAME_SAMPLE_COUNT) -> list[float]:
    safe_count = max(1, int(count))
    return [float(duration) * (index + 0.5) / safe_count for index in range(safe_count)]


def _reference_prompt(initial_image: Path, frame_samples: int, action_text: str) -> str:
    frame_range = ""
    if frame_samples:
        frame_range = f" @Image 2 through @Image {frame_samples + 1} are key poses sampled from the same action; use them only to align the pose and timing."
    action = action_text.strip() or "the reference action"
    return (
        "Use @Image 1 as the character and visual identity: preserve the exact face, hairstyle, body proportions, outfit, "
        "lighting, and setting of @Image 1. Use @Video 1 as the action and timing reference: recreate its motion, poses, "
        "steps, gestures, and transitions on the character from @Image 1, with the same timing and rhythm."
        + frame_range
        + " The reference video shows a stylized 3D stand-in; transfer only its motion and do not copy its character, "
        "clothing, 3D style, or studio background. Keep one continuous shot, natural proportions, and no text or watermark. "
        f"Action: {action}."
    )


class AIVideo(WorkflowStepNode):
    STEP_ID = "AIVideo"
    TITLE = "用初始图与 Blender 动作生成 AI 视频"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest", "CharacterLookup", "ActionPlan", "BlenderAnimator"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input
        request = dependency_results.get("CharacterRequest")
        lookup = dependency_results.get("CharacterLookup")
        action = dependency_results.get("ActionPlan")
        blender = dependency_results.get("BlenderAnimator")
        if request is None or lookup is None or action is None or blender is None:
            raise ValueError("AIVideo requires CharacterRequest, CharacterLookup, ActionPlan and BlenderAnimator outputs.")
        request_data = request.derived
        lookup_data = lookup.derived
        action_data = action.derived
        blender_data = blender.derived
        initial_value = str(lookup_data.get("initial_image_path") or "").strip()
        if not initial_value:
            raise ValueError("CharacterLookup output is missing initial_image_path.")
        initial_image = Path(initial_value).expanduser().resolve()
        if not initial_image.is_file():
            raise ValueError(f"Character initial image is missing: {initial_image}")
        reference_value = str(blender_data.get("video_path") or "").strip()
        if not reference_value:
            raise ValueError("BlenderAnimator output is missing the reference video_path.")
        reference_video = Path(reference_value).expanduser().resolve()
        if not reference_video.is_file() or reference_video.suffix.lower() != ".mp4":
            raise ValueError(f"Blender action reference video is missing or invalid: {reference_video}")
        try:
            duration = float(request_data["duration_seconds"])
            width = int(request_data["width"])
            height = int(request_data["height"])
            fps = int(request_data["fps"])
            frame_count = int(request_data["frame_count"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("CharacterRequest output is missing valid duration/width/height/fps/frame_count.") from exc
        if not duration.is_integer():
            raise ValueError(f"Seedance 2.5 requires a whole-second duration; got {duration:g}s. 请调整时长。")
        duration_seconds = int(duration)
        if not 4 <= duration_seconds <= 30:
            raise ValueError(
                f"Seedance 2.5 supports 4–30 seconds; got {duration_seconds}s. 请把时长设为 4–10 秒。"
            )
        aspect_ratio = _aspect_ratio(width, height)
        resolution = _resolution(width, height)
        character_name = str(lookup_data.get("name") or request_data.get("name") or "").strip()
        action_label = str(action_data.get("action_label") or action_data.get("mode") or "").strip()
        action_text = str(request_data.get("action") or action_data.get("action_text") or action_label).strip()
        space = media_space(self.STEP_ID, session_state)
        frames: list[Any] = []
        for index, time_value in enumerate(_sample_times(duration)):
            frame = space.ffmpeg(
                ["-ss", f"{time_value:.3f}", "-i", str(reference_video), "-frames:v", "1"],
                stem=f"motion_keyframe_{index + 1:02d}",
                ext=".png",
                timeout=60.0,
            )
            frames.append(frame)
        reference_images = [str(initial_image), *[str(item.abspath) for item in frames]]
        prompt = _reference_prompt(initial_image, len(frames), action_text)
        try:
            ai_asset = space.wavespeed_generate_reference_video(
                prompt,
                reference_images=reference_images,
                reference_videos=[str(reference_video)],
                duration=duration_seconds,
                resolution=resolution,
                aspect_ratio=aspect_ratio,
                generate_audio=False,
                timeout=900.0,
                stem="ai_character_action",
            )
        except Exception as exc:
            raise RuntimeError(f"AI 图生视频（{_PROVIDER} / {_MODEL}）失败：{exc}") from exc
        ai_path = Path(ai_asset.abspath)
        if not ai_path.is_file() or ai_path.stat().st_size <= 0:
            raise RuntimeError("AI 图生视频没有生成可用的 MP4。")
        poster_path = ai_asset.poster_abspath
        if poster_path is None or not Path(poster_path).is_file():
            raise RuntimeError("AI 图生视频没有生成可用的 PNG 预览。")
        summary = (
            f"{character_name} · {action_text or action_label} · "
            f"{duration_seconds}s / {aspect_ratio} / {resolution}"
        )
        card = {
            "kind": "video",
            "label": "AI 图生视频已生成",
            "summary": summary,
            "media": ai_asset.relpath,
            "poster": ai_asset.poster_relpath,
            "mime": ai_asset.mime,
            "duration": ai_asset.duration,
            "width": ai_asset.width,
            "height": ai_asset.height,
        }
        derived = {
            "ai_video_path": str(ai_path),
            "ai_video_relpath": ai_asset.relpath,
            "ai_video_mime": ai_asset.mime,
            "ai_video_width": ai_asset.width,
            "ai_video_height": ai_asset.height,
            "ai_video_duration": ai_asset.duration,
            "ai_video_poster_path": str(poster_path),
            "ai_video_poster_relpath": ai_asset.poster_relpath,
            "ai_video_provider": _PROVIDER,
            "ai_video_model": _MODEL,
            "ai_video_prompt": prompt,
            "ai_video_dry_run": bool(space.dry_run),
            "reference_video_path": str(reference_video),
            "reference_video_relpath": str(blender_data.get("video_relpath") or ""),
            "initial_image_path": str(initial_image),
            "initial_image_relpath": str(lookup_data.get("initial_image_relpath") or ""),
            "frame_samples": [item.relpath for item in frames],
            "frame_sample_count": len(frames),
            "reference_image_count": len(reference_images),
            "reference_video_count": 1,
            "aspect_ratio": aspect_ratio,
            "resolution": resolution,
            "duration_seconds": duration_seconds,
            "fps": fps,
            "frame_count": frame_count,
            "width": width,
            "height": height,
            "character_name": character_name,
            "action_label": action_label,
            "action_text": action_text,
            "generate_audio": False,
        }
        return StepRunOutput(card=card, derived=derived)
