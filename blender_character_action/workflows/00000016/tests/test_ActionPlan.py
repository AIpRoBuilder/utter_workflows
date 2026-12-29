from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "ActionPlan.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("ActionPlan.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("ActionPlan_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _base_rotations():
    return {
        "CTRL_root": [0.0, 0.0, 0.0], "CTRL_pelvis": [0.0, 0.0, 0.0],
        "CTRL_spine": [0.0, 0.0, 0.0], "CTRL_head": [0.0, 0.0, 0.0],
        "CTRL_upper_arm_R": [0.0, 0.0, 0.0], "CTRL_forearm_R": [0.0, 0.0, 0.0], "CTRL_hand_R": [0.0, 0.0, 0.0],
        "CTRL_upper_arm_L": [0.0, 0.0, 0.0], "CTRL_forearm_L": [0.0, 0.0, 0.0], "CTRL_hand_L": [0.0, 0.0, 0.0],
        "CTRL_thigh_R": [0.0, 0.0, 0.0], "CTRL_shin_R": [0.0, 0.0, 0.0], "CTRL_foot_R": [0.0, 0.0, 0.0],
        "CTRL_thigh_L": [0.0, 0.0, 0.0], "CTRL_shin_L": [0.0, 0.0, 0.0], "CTRL_foot_L": [0.0, 0.0, 0.0],
    }


def _limb_frame(frame, arm=0.0):
    rots = {name: list(value) for name, value in _base_rotations().items() if name.startswith(("CTRL_upper_arm", "CTRL_forearm", "CTRL_hand", "CTRL_thigh", "CTRL_shin", "CTRL_foot"))}
    rots["CTRL_upper_arm_R"] = [0.0, arm, 0.0]
    return {"frame": frame, "rotations": rots, "locations": {}}


def _torso_frame(frame, head=0.0, z=0.0):
    rots = {name: list(_base_rotations()[name]) for name in ("CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head")}
    rots["CTRL_head"] = [0.0, head, 0.0]
    return {"frame": frame, "rotations": rots, "locations": {"CTRL_root": [0.0, 0.0, z], "CTRL_pelvis": [0.0, 0.0, 0.0]}}


def _deps():
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={"duration_seconds": 4.0, "fps": 24, "frame_count": 96}),
        "ActionInterpreter": StepRunOutput(card={}, derived={"base_action": "wave", "comfort": {"support": ["双脚"], "balance": "站立支撑", "notes": ""}}),
        "BaseMotion": StepRunOutput(card={}, derived={
            "mode": "preset", "preset": "wave", "action_label": "挥手", "description": "测试", "action_text": "挥手",
            "character_name": "white_model", "duration_seconds": 4.0, "fps": 24, "frame_count": 96,
            "needs_seat": False, "segments": [], "keyframes": [
                {"frame": 1, "rotations": _base_rotations(), "locations": {"CTRL_root": [0.0, 0.0, 0.0], "CTRL_pelvis": [0.0, 0.0, 0.0]}},
                {"frame": 96, "rotations": _base_rotations(), "locations": {"CTRL_root": [0.0, 0.0, 0.0], "CTRL_pelvis": [0.0, 0.0, 0.0]}},
            ],
        }),
        "LimbMotion": StepRunOutput(card={}, derived={
            "keyframes": [_limb_frame(1), _limb_frame(96)],
            "moved_joints": ["CTRL_upper_arm_R"], "joint_summary": "CTRL_upper_arm_R: Y 90°",
            "amplitude_scale": {"arms": 1.0, "legs": 1.0}, "include": ["CTRL_upper_arm_R"], "intent": "挥手",
        }),
        "TorsoHeadMotion": StepRunOutput(card={}, derived={
            "keyframes": [_torso_frame(1), _torso_frame(96)],
            "moved_joints": ["CTRL_head"], "joint_summary": "CTRL_head: Y 10°",
            "amplitude_scale": {"torso": 1.0, "head": 0.8}, "include": ["CTRL_head"], "intent": "头部跟随",
        }),
    }


def test_identity():
    meta = NODE.ActionPlan().step_meta()
    assert meta["id"] == "ActionPlan"
    assert meta["dependencies"] == ["CharacterRequest", "ActionInterpreter", "BaseMotion", "LimbMotion", "TorsoHeadMotion"]
    assert NODE.ActionPlan.INPUT_REQUIRED is False


def test_merges_channels_into_full_final_plan():
    out = NODE.ActionPlan().process_input("", _deps(), {})
    d = out.derived
    assert d["mode"] == "composed"
    assert d["action_label"] == "挥手"
    assert d["base_action"] == "wave"
    assert len(d["keyframes"]) == 2
    first = d["keyframes"][0]
    assert set(first["rotations"]) == {
        "CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head",
        "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
        "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
        "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
        "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
    }
    assert set(first["locations"]) == {"CTRL_root", "CTRL_pelvis"}
    assert d["channels"]["limbs"]["joint_summary"] == "CTRL_upper_arm_R: Y 90°"
    assert d["channels"]["torso_head"]["joint_summary"] == "CTRL_head: Y 10°"
    assert out.card["label"] == "四肢与躯干头部动作已合成"


def test_rejects_frame_mismatch_and_missing_controls():
    deps = _deps()
    deps["LimbMotion"].derived["keyframes"] = deps["LimbMotion"].derived["keyframes"][:1]
    with pytest.raises(ValueError, match="do not match BaseMotion"):
        NODE.ActionPlan().process_input("", deps, {})
    deps = _deps()
    del deps["LimbMotion"].derived["keyframes"][0]["rotations"]["CTRL_upper_arm_R"]
    with pytest.raises(ValueError, match="do not cover"):
        NODE.ActionPlan().process_input("", deps, {})


def test_action_plan_uses_interpreter_label_override():
    deps = _deps()
    deps["ActionInterpreter"].derived["label"] = "躺在地上从双腿合并再张开双腿"
    out = NODE.ActionPlan().process_input("", deps, {})
    assert out.derived["action_label"] == "躺在地上从双腿合并再张开双腿"
    assert out.derived["channels"]["limbs"]["overrides"] == []


def test_action_plan_propagates_comfort_plan():
    out = NODE.ActionPlan().process_input("", _deps(), {})
    assert out.derived["comfort"]["support"] == ["双脚"]
    assert out.card["rows"]
    assert any(row["name"] == "重力支撑" for row in out.card["rows"])
