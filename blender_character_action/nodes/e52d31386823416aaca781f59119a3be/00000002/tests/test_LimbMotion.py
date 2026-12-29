from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "LimbMotion.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("LimbMotion.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("LimbMotion_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _frame(frame, *, arm=0.0, leg=0.0):
    rotations = {
        "CTRL_root": [0.0, 0.0, 0.0], "CTRL_pelvis": [0.0, 0.0, 0.0],
        "CTRL_spine": [0.0, 0.0, 0.0], "CTRL_head": [0.0, 0.0, 0.0],
        "CTRL_upper_arm_R": [0.0, arm, 0.0], "CTRL_forearm_R": [0.0, arm * 0.4, 0.0], "CTRL_hand_R": [0.0, 0.0, 0.0],
        "CTRL_upper_arm_L": [0.0, 0.0, 0.0], "CTRL_forearm_L": [0.0, 0.0, 0.0], "CTRL_hand_L": [0.0, 0.0, 0.0],
        "CTRL_thigh_R": [leg, 0.0, 0.0], "CTRL_shin_R": [0.0, 0.0, 0.0], "CTRL_foot_R": [0.0, 0.0, 0.0],
        "CTRL_thigh_L": [0.0, 0.0, 0.0], "CTRL_shin_L": [0.0, 0.0, 0.0], "CTRL_foot_L": [0.0, 0.0, 0.0],
    }
    return {"frame": frame, "rotations": rotations, "locations": {"CTRL_root": [0.0, 0.0, 0.0], "CTRL_pelvis": [0.0, 0.0, 0.0]}}


def _deps(limbs=None):
    limbs = limbs or {"intent": "右臂挥手", "amplitude_scale": {"arms": 0.5, "legs": 1.0}, "include": None, "notes": ""}
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={"duration_seconds": 4.0, "fps": 24, "frame_count": 96}),
        "ActionInterpreter": StepRunOutput(card={}, derived={"limbs": limbs, "base_action": "wave"}),
        "BaseMotion": StepRunOutput(card={}, derived={
            "action_label": "挥手", "action_text": "挥手", "duration_seconds": 4.0, "fps": 24, "frame_count": 96,
            "keyframes": [_frame(1), _frame(48, arm=100.0, leg=10.0), _frame(96)],
        }),
    }


def test_identity():
    meta = NODE.LimbMotion().step_meta()
    assert meta["id"] == "LimbMotion"
    assert meta["dependencies"] == ["CharacterRequest", "ActionInterpreter", "BaseMotion"]
    assert NODE.LimbMotion.INPUT_REQUIRED is False


def test_limb_channel_scales_motion_around_first_frame():
    out = NODE.LimbMotion().process_input("", _deps(), {})
    d = out.derived
    mid = d["keyframes"][1]["rotations"]
    assert mid["CTRL_upper_arm_R"][1] == 50.0
    assert mid["CTRL_forearm_R"][1] == 20.0
    assert mid["CTRL_thigh_R"][0] == 10.0
    assert "CTRL_upper_arm_R" in d["moved_joints"]
    assert "CTRL_thigh_R" in d["moved_joints"]
    assert "upper_arm_R" in d["joint_summary"]
    assert out.card["label"] == "四肢动作计划"


def test_limb_channel_include_holds_other_limbs_at_start_pose():
    limbs = {"intent": "只动右臂", "amplitude_scale": {"arms": 1.0, "legs": 1.0}, "include": ["CTRL_upper_arm_R"], "notes": ""}
    out = NODE.LimbMotion().process_input("", _deps(limbs), {})
    d = out.derived
    mid = d["keyframes"][1]["rotations"]
    assert mid["CTRL_upper_arm_R"][1] == 100.0
    assert mid["CTRL_forearm_R"][1] == 0.0
    assert mid["CTRL_thigh_R"][0] == 0.0
    assert "CTRL_forearm_R" in d["held_controls"]
    assert "CTRL_upper_arm_R" in d["moved_joints"]


def test_limb_channel_rejects_unknown_include():
    limbs = {"intent": "错误", "amplitude_scale": 1.0, "include": ["CTRL_head"], "notes": ""}
    with pytest.raises(ValueError, match="unknown control"):
        NODE.LimbMotion().process_input("", _deps(limbs), {})


def test_limb_channel_overrides_take_priority_and_interpolate():
    limbs = {
        "intent": "双腿合并再张开",
        "amplitude_scale": 1.0,
        "include": ["CTRL_thigh_R"],
        "overrides": {
            "CTRL_thigh_R": {"rotations": [
                {"at": 0.0, "value": [0, 0, 0]},
                {"at": 0.5, "value": [0, 24, 0]},
                {"at": 1.0, "value": [0, 24, 0]},
            ]},
        },
    }
    deps = _deps(limbs)
    deps["BaseMotion"].derived["frame_count"] = 96
    out = NODE.LimbMotion().process_input("", deps, {})
    d = out.derived
    assert d["keyframes"][0]["rotations"]["CTRL_thigh_R"] == [0.0, 0.0, 0.0]
    mid = d["keyframes"][1]["rotations"]["CTRL_thigh_R"][1]
    assert 23.0 < mid <= 24.0
    assert "CTRL_thigh_R" in d["moved_joints"]
    assert "override" not in d["joint_summary"].lower()
    assert "CTRL_thigh_R" in d["overrides"]


def test_limb_channel_rejects_override_on_torso_control():
    limbs = {
        "intent": "错误",
        "amplitude_scale": 1.0,
        "overrides": {"CTRL_spine": {"rotations": [{"at": 0, "value": [0, 0, 0]}]}},
    }
    with pytest.raises(ValueError, match="unknown control"):
        NODE.LimbMotion().process_input("", _deps(limbs), {})
