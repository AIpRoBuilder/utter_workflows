from __future__ import annotations

from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_TORSO_HEAD_CONTROLS = ("CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head")
_LOCATION_CONTROLS = ("CTRL_root", "CTRL_pelvis")
_GROUPS = {
    "torso": ("CTRL_root", "CTRL_pelvis", "CTRL_spine"),
    "head": ("CTRL_head",),
}
_GROUP_OF = {control: group for group, controls in _GROUPS.items() for control in controls}
_EPSILON = 0.01


def _scale_for(value: Any) -> dict[str, float]:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
        return {"torso": number, "head": number}
    if isinstance(value, dict):
        result = {}
        for group in ("torso", "head"):
            raw = value.get(group, 1.0)
            if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0.0 <= float(raw) <= 2.0:
                raise ValueError("TorsoHeadMotion amplitude_scale values must be numbers between 0 and 2.")
            result[group] = float(raw)
        return result
    raise ValueError("TorsoHeadMotion amplitude_scale must be a number or an object with torso/head.")


def _include(value: Any) -> set[str]:
    if value is None:
        return set(_TORSO_HEAD_CONTROLS)
    if not isinstance(value, list):
        raise ValueError("TorsoHeadMotion include must be a list of control names or null.")
    controls: set[str] = set()
    for item in value:
        name = str(item or "").strip()
        if name not in _TORSO_HEAD_CONTROLS:
            raise ValueError(f"TorsoHeadMotion include contains an unknown control: {name}")
        controls.add(name)
    return controls or set(_TORSO_HEAD_CONTROLS)


def _overrides(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError("TorsoHeadMotion overrides must be an object.")
    result: dict[str, Any] = {}
    for control, spec in value.items():
        if control not in _TORSO_HEAD_CONTROLS:
            raise ValueError(f"TorsoHeadMotion overrides contains an unknown control: {control}")
        if not isinstance(spec, dict):
            raise ValueError(f"TorsoHeadMotion overrides[{control}] must be an object.")
        normalized: dict[str, Any] = {}
        for kind in ("rotations", "locations"):
            if kind not in spec:
                continue
            if kind == "locations" and control not in _LOCATION_CONTROLS:
                raise ValueError(f"TorsoHeadMotion overrides[{control}] cannot override locations.")
            points_raw = spec[kind]
            if not isinstance(points_raw, list) or not points_raw:
                raise ValueError(f"TorsoHeadMotion overrides[{control}].{kind} must be a non-empty array.")
            points: list[dict[str, Any]] = []
            for index, point in enumerate(points_raw):
                if not isinstance(point, dict) or set(point) != {"at", "value"}:
                    raise ValueError(f"TorsoHeadMotion overrides[{control}].{kind}[{index}] must contain at and value.")
                at = point["at"]
                value_raw = point["value"]
                if isinstance(at, bool) or not isinstance(at, (int, float)) or not 0.0 <= float(at) <= 1.0:
                    raise ValueError(f"TorsoHeadMotion overrides[{control}].{kind}[{index}].at must be between 0 and 1.")
                if not isinstance(value_raw, list) or len(value_raw) != 3 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in value_raw):
                    raise ValueError(f"TorsoHeadMotion overrides[{control}].{kind}[{index}].value must be three numbers.")
                points.append({"at": float(at), "value": [float(x) for x in value_raw]})
            normalized[kind] = sorted(points, key=lambda item: item["at"])
        if not normalized:
            raise ValueError(f"TorsoHeadMotion overrides[{control}] must contain rotations or locations.")
        result[control] = normalized
    return result


def _sample_curve(points: list[dict[str, Any]], at: float) -> list[float]:
    if at <= points[0]["at"]:
        return list(points[0]["value"])
    if at >= points[-1]["at"]:
        return list(points[-1]["value"])
    for left, right in zip(points, points[1:]):
        if left["at"] <= at <= right["at"]:
            span = right["at"] - left["at"]
            if span <= 0:
                return list(left["value"])
            fraction = (at - left["at"]) / span
            return [round(left["value"][i] + (right["value"][i] - left["value"][i]) * fraction, 4) for i in range(3)]
    return list(points[-1]["value"])


def _override_frames(overrides: dict[str, Any], total_frames: int, base_frames: list[int] | None = None) -> list[int]:
    frames: set[int] = set(base_frames or []) | {1, total_frames}
    for spec in overrides.values():
        for kind in ("rotations", "locations"):
            for point in spec.get(kind, []):
                at = float(point["at"])
                frame = int(round(1 + at * (total_frames - 1)))
                frames.add(max(1, min(total_frames, frame)))
    return sorted(frames)


def _axis_report(rows: list[list[float]], control: str, kind: str, group: str) -> dict[str, Any]:
    axes: dict[str, dict[str, float]] = {}
    moved = False
    for axis, name in enumerate(("x", "y", "z")):
        vals = [row[axis] for row in rows]
        amplitude = max(vals) - min(vals)
        if amplitude > _EPSILON:
            moved = True
        axes[name] = {"min": round(min(vals), 4), "max": round(max(vals), 4), "amplitude": round(amplitude, 4)}
    return {"control": control, "kind": kind, "group": group, "axes": axes, "moved": moved}


def _joint_summary(joints: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for item in joints:
        if not item["moved"]:
            continue
        axes = []
        for axis in ("x", "y", "z"):
            value = item["axes"][axis]["amplitude"]
            if value > _EPSILON:
                unit = "°" if item["kind"] == "rotation" else "m"
                axes.append(f"{axis.upper()} {value:g}{unit}")
        if axes:
            parts.append(f"{item['control']} {item['kind']}: " + " / ".join(axes))
    return "；".join(parts)


class TorsoHeadMotion(WorkflowStepNode):
    STEP_ID = "TorsoHeadMotion"
    TITLE = "生成躯干头部动作计划"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest", "ActionInterpreter", "BaseMotion"]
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
        if request is None or interpreter is None or base is None:
            raise ValueError("TorsoHeadMotion requires CharacterRequest, ActionInterpreter and BaseMotion outputs.")
        base_data = base.derived
        base_keyframes = base_data.get("keyframes")
        if not isinstance(base_keyframes, list) or not base_keyframes:
            raise ValueError("BaseMotion output is missing full keyframes.")
        channel = interpreter.derived.get("torso_head")
        if not isinstance(channel, dict):
            raise ValueError("ActionInterpreter output is missing torso_head.")
        scale = _scale_for(channel.get("amplitude_scale"))
        active = _include(channel.get("include"))
        overrides = _overrides(channel.get("overrides"))
        total_frames = int(base_data.get("frame_count") or 0) or max(int(item.get("frame") or 0) for item in base_keyframes)
        if total_frames <= 1:
            total_frames = 2
        first = base_keyframes[0]
        if not isinstance(first, dict):
            raise ValueError("BaseMotion keyframe 1 is invalid.")
        baseline_rots = first.get("rotations")
        baseline_locs = first.get("locations")
        if not isinstance(baseline_rots, dict) or not isinstance(baseline_locs, dict):
            raise ValueError("BaseMotion keyframe 1 is missing rotations/locations.")
        missing_rots = [name for name in _TORSO_HEAD_CONTROLS if name not in baseline_rots]
        missing_locs = [name for name in _LOCATION_CONTROLS if name not in baseline_locs]
        if missing_rots or missing_locs:
            raise ValueError("BaseMotion keyframes are missing torso/head controls.")
        output_frames: list[dict[str, Any]] = []
        base_by_frame = {int(item.get("frame")): item for item in base_keyframes if isinstance(item, dict)}
        for frame_number in _override_frames(overrides, total_frames, [int(item.get("frame")) for item in base_keyframes if isinstance(item, dict)]):
            base_frame = base_by_frame.get(frame_number)
            if base_frame is None:
                base_frame = min(base_keyframes, key=lambda item: abs(int(item.get("frame") or 0) - frame_number))
            if not isinstance(base_frame, dict):
                raise ValueError("BaseMotion keyframe is invalid.")
            base_rots = base_frame.get("rotations")
            base_locs = base_frame.get("locations")
            if not isinstance(base_rots, dict) or not isinstance(base_locs, dict):
                raise ValueError("BaseMotion keyframe is missing rotations/locations.")
            rotations: dict[str, list[float]] = {}
            for name in _TORSO_HEAD_CONTROLS:
                base_value = [float(x) for x in base_rots[name]]
                base0 = [float(x) for x in baseline_rots[name]]
                if name in overrides and "rotations" in overrides[name]:
                    at = (frame_number - 1) / (total_frames - 1)
                    value = _sample_curve(overrides[name]["rotations"], at)
                elif name in active:
                    factor = scale[_GROUP_OF[name]]
                    value = [round(base0[i] + (base_value[i] - base0[i]) * factor, 4) for i in range(3)]
                else:
                    value = base0
                rotations[name] = value
            locations: dict[str, list[float]] = {}
            for name in _LOCATION_CONTROLS:
                base_value = [float(x) for x in base_locs[name]]
                base0 = [float(x) for x in baseline_locs[name]]
                if name in overrides and "locations" in overrides[name]:
                    at = (frame_number - 1) / (total_frames - 1)
                    value = _sample_curve(overrides[name]["locations"], at)
                elif name in active:
                    factor = scale[_GROUP_OF[name]]
                    value = [round(base0[i] + (base_value[i] - base0[i]) * factor, 4) for i in range(3)]
                else:
                    value = base0
                locations[name] = value
            output_frames.append({"frame": frame_number, "rotations": rotations, "locations": locations})
        joints: list[dict[str, Any]] = []
        for name in _TORSO_HEAD_CONTROLS:
            rows = [frame["rotations"][name] for frame in output_frames]
            joints.append(_axis_report(rows, name, "rotation", _GROUP_OF[name]))
        for name in _LOCATION_CONTROLS:
            rows = [frame["locations"][name] for frame in output_frames]
            joints.append(_axis_report(rows, name, "location", "torso"))
        moved_joints = [item["control"] for item in joints if item["moved"]]
        held = [name for name in _TORSO_HEAD_CONTROLS if name not in active and name not in overrides]
        summary = _joint_summary(joints)
        card = {
            "kind": "text",
            "label": "躯干头部动作计划",
            "summary": f"躯干/头部：{channel.get('intent') or ''}；运动关节：{', '.join(moved_joints) if moved_joints else '无'}",
            "rows": [
                {"name": "基础动作", "value": str(base_data.get("action_label") or interpreter.derived.get("base_action") or "")},
                {"name": "关节幅度", "value": summary or "无"},
                {"name": "幅度缩放", "value": f"torso={scale['torso']:g}, head={scale['head']:g}"},
            ],
        }
        derived = {
            "channel": "torso_head",
            "controls": list(_TORSO_HEAD_CONTROLS),
            "location_controls": list(_LOCATION_CONTROLS),
            "keyframes": output_frames,
            "joints": joints,
            "moved_joints": moved_joints,
            "held_controls": held,
            "joint_summary": summary,
            "amplitude_scale": scale,
            "include": sorted(active),
            "overrides": overrides,
            "intent": str(channel.get("intent") or ""),
            "notes": str(channel.get("notes") or ""),
            "base_action": str(interpreter.derived.get("base_action") or ""),
            "frame_count": len(output_frames),
        }
        return StepRunOutput(card=card, derived=derived)
