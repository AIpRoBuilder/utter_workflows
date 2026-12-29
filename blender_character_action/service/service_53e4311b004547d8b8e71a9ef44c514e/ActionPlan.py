from __future__ import annotations

from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_ROTATION_CONTROLS = (
    "CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head",
    "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
    "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
    "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
    "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
)
_LIMB_CONTROLS = (
    "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
    "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
    "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
    "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
)
_TORSO_HEAD_CONTROLS = ("CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head")
_LOCATION_CONTROLS = ("CTRL_root", "CTRL_pelvis")


def _channel_keyframes(output: StepRunOutput, name: str) -> list[dict[str, Any]]:
    value = output.derived.get("keyframes")
    if not isinstance(value, list) or not value:
        raise ValueError(f"{name} output is missing channel keyframes.")
    return value


class ActionPlan(WorkflowStepNode):
    STEP_ID = "ActionPlan"
    TITLE = "合成四肢与躯干头部动作计划"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest", "ActionInterpreter", "BaseMotion", "LimbMotion", "TorsoHeadMotion"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        request = dependency_results.get("CharacterRequest")
        interpreter = dependency_results.get("ActionInterpreter")
        base = dependency_results.get("BaseMotion")
        limb = dependency_results.get("LimbMotion")
        torso = dependency_results.get("TorsoHeadMotion")
        if any(item is None for item in (request, interpreter, base, limb, torso)):
            raise ValueError("ActionPlan requires CharacterRequest, ActionInterpreter, BaseMotion, LimbMotion and TorsoHeadMotion outputs.")
        base_data = base.derived
        try:
            request_duration = float(request.derived["duration_seconds"])
            request_fps = int(request.derived["fps"])
            request_frame_count = int(request.derived["frame_count"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("CharacterRequest output is missing valid duration/fps/frame_count.") from exc
        if abs(float(base_data.get("duration_seconds", 0)) - request_duration) > 1e-6:
            raise ValueError("BaseMotion duration does not match CharacterRequest.")
        if int(base_data.get("fps", 0)) != request_fps or int(base_data.get("frame_count", 0)) != request_frame_count:
            raise ValueError("BaseMotion fps/frame_count does not match CharacterRequest.")
        base_frames = base_data.get("keyframes")
        if not isinstance(base_frames, list) or not base_frames:
            raise ValueError("BaseMotion output is missing full keyframes.")
        limb_frames = _channel_keyframes(limb, "LimbMotion")
        torso_frames = _channel_keyframes(torso, "TorsoHeadMotion")
        base_numbers = [int(frame.get("frame")) for frame in base_frames if isinstance(frame, dict)]
        if len(base_numbers) != len(base_frames):
            raise ValueError("BaseMotion keyframe is invalid.")
        limb_by_frame = {int(frame.get("frame")): frame for frame in limb_frames if isinstance(frame, dict)}
        torso_by_frame = {int(frame.get("frame")): frame for frame in torso_frames if isinstance(frame, dict)}
        for label, mapping in (("LimbMotion", limb_by_frame), ("TorsoHeadMotion", torso_by_frame)):
            for frame_number in mapping:
                if not (base_numbers[0] <= frame_number <= base_numbers[-1]):
                    raise ValueError(f"{label} keyframe {frame_number} is outside the BaseMotion range.")
        merged_frames: list[dict[str, Any]] = []
        for index, base_frame in enumerate(base_frames):
            base_number = base_frame.get("frame") if isinstance(base_frame, dict) else None
            limb_frame = limb_by_frame.get(int(base_number))
            torso_frame = torso_by_frame.get(int(base_number))
            if limb_frame is None or torso_frame is None:
                raise ValueError(f"Channel keyframes at index {index} do not match BaseMotion frame {base_number}.")
            if not isinstance(limb_frame, dict) or not isinstance(torso_frame, dict):
                raise ValueError("Channel keyframe is invalid.")
            if int(limb_frame.get("frame")) != int(base_number) or int(torso_frame.get("frame")) != int(base_number):
                raise ValueError(f"Channel keyframes at index {index} do not match BaseMotion frame {base_number}.")
            limb_rots = limb_frame.get("rotations")
            torso_rots = torso_frame.get("rotations")
            torso_locs = torso_frame.get("locations")
            if not isinstance(limb_rots, dict) or not isinstance(torso_rots, dict) or not isinstance(torso_locs, dict):
                raise ValueError("Channel keyframe is missing rotations/locations.")
            missing_limb = [name for name in _LIMB_CONTROLS if name not in limb_rots]
            missing_torso = [name for name in _TORSO_HEAD_CONTROLS if name not in torso_rots]
            missing_locs = [name for name in _LOCATION_CONTROLS if name not in torso_locs]
            if missing_limb or missing_torso or missing_locs:
                raise ValueError("Channel keyframes do not cover all limb and torso/head controls.")
            rotations = {name: [float(x) for x in limb_rots[name]] for name in _LIMB_CONTROLS}
            rotations.update({name: [float(x) for x in torso_rots[name]] for name in _TORSO_HEAD_CONTROLS})
            if set(rotations) != set(_ROTATION_CONTROLS):
                raise ValueError("Merged keyframe does not contain exactly the 16 rotation controls.")
            locations = {name: [float(x) for x in torso_locs[name]] for name in _LOCATION_CONTROLS}
            merged_frames.append({"frame": int(base_number), "rotations": rotations, "locations": locations})
        # If channel overrides introduced frames not in base, merge them too.
        extra_numbers = sorted((set(limb_by_frame) | set(torso_by_frame)) - set(base_numbers))
        for frame_number in extra_numbers:
            limb_frame = limb_by_frame.get(frame_number) or limb_frames[0]
            torso_frame = torso_by_frame.get(frame_number) or torso_frames[0]
            limb_rots = limb_frame.get("rotations")
            torso_rots = torso_frame.get("rotations")
            torso_locs = torso_frame.get("locations")
            if not isinstance(limb_rots, dict) or not isinstance(torso_rots, dict) or not isinstance(torso_locs, dict):
                raise ValueError("Channel keyframe is missing rotations/locations.")
            rotations = {name: [float(x) for x in limb_rots[name]] for name in _LIMB_CONTROLS}
            rotations.update({name: [float(x) for x in torso_rots[name]] for name in _TORSO_HEAD_CONTROLS})
            locations = {name: [float(x) for x in torso_locs[name]] for name in _LOCATION_CONTROLS}
            merged_frames.append({"frame": int(frame_number), "rotations": rotations, "locations": locations})
        merged_frames.sort(key=lambda item: item["frame"])
        comfort = interpreter.derived.get("comfort") if isinstance(interpreter.derived.get("comfort"), dict) else {}
        channel_limbs = {
            "intent": str(limb.derived.get("intent") or ""),
            "moved_joints": list(limb.derived.get("moved_joints") or []),
            "joint_summary": str(limb.derived.get("joint_summary") or ""),
            "amplitude_scale": limb.derived.get("amplitude_scale"),
            "include": list(limb.derived.get("include") or []),
            "overrides": list((limb.derived.get("overrides") or {}).keys()),
        }
        channel_torso = {
            "intent": str(torso.derived.get("intent") or ""),
            "moved_joints": list(torso.derived.get("moved_joints") or []),
            "joint_summary": str(torso.derived.get("joint_summary") or ""),
            "amplitude_scale": torso.derived.get("amplitude_scale"),
            "include": list(torso.derived.get("include") or []),
            "overrides": list((torso.derived.get("overrides") or {}).keys()),
        }
        label_override = str(interpreter.derived.get("label") or "").strip()
        base_action_value = str(interpreter.derived.get("base_action") or "").strip()
        action_label = label_override if label_override and label_override != base_action_value else str(base_data.get("action_label") or "")
        summary = (
            f"{action_label} · 四肢：{', '.join(channel_limbs['moved_joints']) or '静止'}；"
            f"躯干/头部：{', '.join(channel_torso['moved_joints']) or '静止'}"
        )
        card = {
            "kind": "text",
            "label": "四肢与躯干头部动作已合成",
            "summary": summary,
            "rows": [
                {"name": "基础动作", "value": str(base_data.get("action_label") or "")},
                {"name": "动作名称", "value": action_label},
                {"name": "四肢动作", "value": channel_limbs["joint_summary"] or "无"},
                {"name": "躯干头部动作", "value": channel_torso["joint_summary"] or "无"},
                {"name": "重力支撑", "value": "、".join(str(x) for x in (comfort.get("support") or []))},
                {"name": "重心/舒适度", "value": str(comfort.get("balance") or "")},
                {"name": "最终帧数", "value": str(len(merged_frames))},
            ],
        }
        derived = {
            "mode": "composed",
            "preset": str(base_data.get("preset") or ""),
            "action_label": action_label,
            "description": str(base_data.get("description") or ""),
            "action_text": str(base_data.get("action_text") or ""),
            "character_name": str(base_data.get("character_name") or "white_model"),
            "duration_seconds": base_data.get("duration_seconds"),
            "fps": base_data.get("fps"),
            "frame_count": base_data.get("frame_count"),
            "keyframes": merged_frames,
            "needs_seat": bool(base_data.get("needs_seat")),
            "segments": list(base_data.get("segments") or []),
            "channels": {"limbs": channel_limbs, "torso_head": channel_torso},
            "base_action": str(interpreter.derived.get("base_action") or ""),
            "comfort": comfort,
        }
        return StepRunOutput(card=card, derived=derived)
