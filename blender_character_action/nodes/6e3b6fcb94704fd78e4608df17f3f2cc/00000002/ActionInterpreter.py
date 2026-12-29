from __future__ import annotations

import json
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_LIMB_CONTROLS = (
    "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
    "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
    "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
    "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
)
_TORSO_HEAD_CONTROLS = ("CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head")
_LIMB_GROUPS = {"arms", "legs"}
_TORSO_GROUPS = {"torso", "head"}


def _payload(user_input: Any) -> dict[str, Any]:
    if isinstance(user_input, dict):
        raw: Any = user_input
    elif isinstance(user_input, str):
        text = user_input.strip()
        if not text:
            raise ValueError("ActionInterpreter needs a JSON interpretation.")
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError("ActionInterpreter input must be valid JSON.") from exc
    else:
        raise ValueError("ActionInterpreter input must be JSON text or an object.")
    if not isinstance(raw, dict):
        raise ValueError("ActionInterpreter input must be a JSON object.")
    interpretation = raw.get("interpretation")
    if isinstance(interpretation, dict):
        return interpretation
    if "base_action" in raw:
        return raw
    raise ValueError("ActionInterpreter input must contain an 'interpretation' object.")


def _scale(value: Any, groups: set[str], label: str) -> dict[str, float]:
    if value is None:
        return {group: 1.0 for group in sorted(groups)}
    if isinstance(value, bool):
        raise ValueError(f"{label}.amplitude_scale must be a number or an object.")
    if isinstance(value, (int, float)):
        number = float(value)
        if not 0.0 <= number <= 2.0:
            raise ValueError(f"{label}.amplitude_scale must be between 0 and 2.")
        return {group: number for group in sorted(groups)}
    if not isinstance(value, dict):
        raise ValueError(f"{label}.amplitude_scale must be a number or an object.")
    unknown = sorted(set(value) - groups)
    if unknown:
        raise ValueError(f"{label}.amplitude_scale has unknown groups: {', '.join(unknown)}")
    result: dict[str, float] = {group: 1.0 for group in sorted(groups)}
    for group, raw in value.items():
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError(f"{label}.amplitude_scale.{group} must be a number.")
        number = float(raw)
        if not 0.0 <= number <= 2.0:
            raise ValueError(f"{label}.amplitude_scale.{group} must be between 0 and 2.")
        result[group] = number
    return result


def _overrides(value: Any, allowed: tuple[str, ...], location_allowed: bool, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{label}.overrides must be an object.")
    result: dict[str, Any] = {}
    for control, spec in value.items():
        if control not in allowed:
            raise ValueError(f"{label}.overrides contains an unknown control: {control}")
        if not isinstance(spec, dict):
            raise ValueError(f"{label}.overrides[{control}] must be an object.")
        unknown = sorted(set(spec) - {"rotations", "locations"})
        if unknown:
            raise ValueError(f"{label}.overrides[{control}] has unknown fields: {', '.join(unknown)}")
        normalized: dict[str, Any] = {}
        for kind in ("rotations", "locations"):
            if kind not in spec:
                continue
            if kind == "locations" and not location_allowed:
                raise ValueError(f"{label}.overrides[{control}] cannot override locations.")
            points_raw = spec[kind]
            if not isinstance(points_raw, list) or not points_raw:
                raise ValueError(f"{label}.overrides[{control}].{kind} must be a non-empty array.")
            points: list[dict[str, Any]] = []
            seen: set[float] = set()
            for index, point in enumerate(points_raw):
                if not isinstance(point, dict) or set(point) != {"at", "value"}:
                    raise ValueError(f"{label}.overrides[{control}].{kind}[{index}] must contain at and value.")
                at = point["at"]
                if isinstance(at, bool) or not isinstance(at, (int, float)) or not 0.0 <= float(at) <= 1.0:
                    raise ValueError(f"{label}.overrides[{control}].{kind}[{index}].at must be between 0 and 1.")
                value_raw = point["value"]
                if not isinstance(value_raw, list) or len(value_raw) != 3 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in value_raw):
                    raise ValueError(f"{label}.overrides[{control}].{kind}[{index}].value must be three numbers.")
                at_value = float(at)
                if at_value in seen:
                    raise ValueError(f"{label}.overrides[{control}].{kind} has duplicate at={at_value}.")
                seen.add(at_value)
                points.append({"at": at_value, "value": [float(x) for x in value_raw]})
            normalized[kind] = sorted(points, key=lambda item: item["at"])
        if not normalized:
            raise ValueError(f"{label}.overrides[{control}] must contain rotations or locations.")
        result[control] = normalized
    return result


def _channel(value: Any, allowed: tuple[str, ...], groups: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object.")
    unknown = sorted(set(value) - {"intent", "amplitude_scale", "include", "notes", "overrides"})
    if unknown:
        raise ValueError(f"{label} has unknown fields: {', '.join(unknown)}")
    intent = str(value.get("intent") or "").strip()
    if not intent:
        raise ValueError(f"{label}.intent must be a non-empty string.")
    include_raw = value.get("include")
    include: list[str] | None = None
    if include_raw is not None:
        if not isinstance(include_raw, list):
            raise ValueError(f"{label}.include must be an array of control names.")
        include = []
        for item in include_raw:
            name = str(item or "").strip()
            if name not in allowed:
                raise ValueError(f"{label}.include contains an unknown control: {name}")
            if name not in include:
                include.append(name)
        if not include:
            include = None
    notes = str(value.get("notes") or "").strip()
    location_allowed = label == "torso_head"
    overrides = _overrides(value.get("overrides"), allowed, location_allowed, label)
    return {
        "intent": intent,
        "amplitude_scale": _scale(value.get("amplitude_scale"), groups, label),
        "include": include,
        "notes": notes,
        "overrides": overrides,
    }


class ActionInterpreter(WorkflowStepNode):
    STEP_ID = "ActionInterpreter"
    TITLE = "解释动作并拆分四肢/躯干头部"
    PROMPT = (
        "Use the ActionCatalog output and the action library to interpret the user's action. "
        "Select one base_action (daily action id/label/alias, pose id/name/category, or a pose transition such as P015→P002). "
        "Split it into limbs and torso/head directives. Submitted JSON: "
        '{"interpretation":{"base_action":"wave","limbs":{"intent":"右臂抬起挥动，左臂跟随","amplitude_scale":{"arms":1.0,"legs":0.5},"include":[],"notes":""},'
        '"torso_head":{"intent":"躯干轻微摆动，头部跟随","amplitude_scale":{"torso":0.8,"head":0.7},"include":[]},"summary":"..."}}. '
        "Optional label overrides the final action label. Optional per-control overrides compose custom movement, e.g. "
        '"overrides":{"CTRL_thigh_R":{"rotations":[{"at":0,"value":[0,0,0]},{"at":0.5,"value":[0,30,0]},{"at":1,"value":[0,30,0]}]}}. '
        "Override values are absolute degrees (root/pelvis may also override locations in metres); at is 0–1 over the action. "
        "amplitude_scale is 0–2 (a number or group object: arms/legs for limbs; torso/head for torso_head). "
        "include optionally lists only the controls that should move; omitted or empty means all controls in that channel. "
        "The limb controls are: " + ", ".join(_LIMB_CONTROLS) + ". The torso/head controls are: "
        + ", ".join(_TORSO_HEAD_CONTROLS) + ". The base action must exist in the library."
    )
    DEPENDENCIES = ["CharacterRequest", "ActionCatalog"]
    INPUT_REQUIRED = True

    def __init__(self) -> None:
        super().__init__()
        self.setWaitFunc(self.wait_function)

    def wait_function(self) -> bool:
        param = self.get_workflow_param()
        with param.condition:
            if not param.can_run(self.STEP_ID, self.DEPENDENCIES):
                return True
            ready = self.STEP_ID in param.inputs
            param.set_state(self.STEP_ID, "running" if ready else "awaiting_input")
            return ready

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del session_state
        request = dependency_results.get("CharacterRequest")
        catalog = dependency_results.get("ActionCatalog")
        if request is None or catalog is None:
            raise ValueError("ActionInterpreter requires CharacterRequest and ActionCatalog outputs.")
        raw = _payload(user_input)
        base_action = str(raw.get("base_action") or "").strip()
        if not base_action:
            raise ValueError("ActionInterpreter interpretation.base_action is required.")
        limbs = _channel(raw.get("limbs"), _LIMB_CONTROLS, _LIMB_GROUPS, "limbs")
        torso_head = _channel(raw.get("torso_head"), _TORSO_HEAD_CONTROLS, _TORSO_GROUPS, "torso_head")
        label = str(raw.get("label") or "").strip()
        summary = str(raw.get("summary") or "").strip()
        query = str(request.derived.get("action") or "").strip()
        if not summary:
            summary = f"{query or base_action} → 四肢：{limbs['intent']}；躯干/头部：{torso_head['intent']}"
        rows = [
            {"name": "用户动作", "value": query or base_action},
            {"name": "动作名称", "value": label or base_action},
            {"name": "基础动作", "value": base_action},
            {"name": "四肢", "value": limbs["intent"]},
            {"name": "躯干/头部", "value": torso_head["intent"]},
            {"name": "四肢幅度", "value": json.dumps(limbs["amplitude_scale"], ensure_ascii=False)},
            {"name": "躯干/头幅度", "value": json.dumps(torso_head["amplitude_scale"], ensure_ascii=False)},
        ]
        card = {
            "kind": "text",
            "label": "动作解释已拆分",
            "summary": summary,
            "rows": rows,
        }
        derived = {
            "base_action": base_action,
            "label": label or base_action,
            "limbs": limbs,
            "torso_head": torso_head,
            "summary": summary,
            "query": query,
            "interpretation": {
                "base_action": base_action,
                "label": label,
                "limbs": limbs,
                "torso_head": torso_head,
                "summary": summary,
            },
            "catalog": {
                "daily_action_count": catalog.derived.get("daily_action_count"),
                "pose_count": catalog.derived.get("pose_count"),
                "library_root": catalog.derived.get("library_root"),
            },
        }
        return StepRunOutput(card=card, derived=derived)
