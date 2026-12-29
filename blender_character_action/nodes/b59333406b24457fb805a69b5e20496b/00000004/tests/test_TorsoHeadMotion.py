from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "TorsoHeadMotion.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("TorsoHeadMotion.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("TorsoHeadMotion_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _frame(frame, *, spine=0.0, head=0.0, root_z=0.0):
    rotations = {
        "CTRL_root": [-90.0, 0.0, 0.0], "CTRL_pelvis": [0.0, 0.0, 0.0],
        "CTRL_spine": [0.0, spine, 0.0], "CTRL_head": [0.0, head, 0.0],
        "CTRL_upper_arm_R": [0.0, 0.0, 0.0], "CTRL_forearm_R": [0.0, 0.0, 0.0], "CTRL_hand_R": [0.0, 0.0, 0.0],
        "CTRL_upper_arm_L": [0.0, 0.0, 0.0], "CTRL_forearm_L": [0.0, 0.0, 0.0], "CTRL_hand_L": [0.0, 0.0, 0.0],
        "CTRL_thigh_R": [0.0, 0.0, 0.0], "CTRL_shin_R": [0.0, 0.0, 0.0], "CTRL_foot_R": [0.0, 0.0, 0.0],
        "CTRL_thigh_L": [0.0, 0.0, 0.0], "CTRL_shin_L": [0.0, 0.0, 0.0], "CTRL_foot_L": [0.0, 0.0, 0.0],
    }
    return {"frame": frame, "rotations": rotations, "locations": {"CTRL_root": [0.0, 0.0, root_z], "CTRL_pelvis": [0.0, 0.0, 0.0]}}


def _deps(channel=None):
    channel = channel or {"intent": "躯干摆动", "amplitude_scale": {"torso": 0.5, "head": 0.0}, "include": None, "notes": ""}
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={"duration_seconds": 4.0, "fps": 24, "frame_count": 96}),
        "ActionInterpreter": StepRunOutput(card={}, derived={"torso_head": channel, "base_action": "dance"}),
        "BaseMotion": StepRunOutput(card={}, derived={
            "action_label": "跳舞", "action_text": "跳舞", "duration_seconds": 4.0, "fps": 24, "frame_count": 96,
            "keyframes": [_frame(1, root_z=0.2), _frame(48, spine=20.0, head=10.0, root_z=0.25), _frame(96, root_z=0.2)],
        }),
    }


def test_identity():
    meta = NODE.TorsoHeadMotion().step_meta()
    assert meta["id"] == "TorsoHeadMotion"
    assert meta["dependencies"] == ["CharacterRequest", "ActionInterpreter", "BaseMotion"]
    assert NODE.TorsoHeadMotion.INPUT_REQUIRED is False


def test_torso_scaling_preserves_lying_root_and_scales_motion():
    out = NODE.TorsoHeadMotion().process_input("", _deps(), {})
    d = out.derived
    mid = d["keyframes"][1]
    assert mid["rotations"]["CTRL_root"][0] == -90.0
    assert mid["rotations"]["CTRL_spine"][1] == 10.0
    assert mid["rotations"]["CTRL_head"][1] == 0.0
    assert mid["locations"]["CTRL_root"][2] == 0.225
    assert "CTRL_spine" in d["moved_joints"]
    assert out.card["label"] == "躯干头部动作计划"


def test_torso_include_holds_unselected_controls():
    channel = {"intent": "只动头", "amplitude_scale": {"torso": 1.0, "head": 1.0}, "include": ["CTRL_head"], "notes": ""}
    out = NODE.TorsoHeadMotion().process_input("", _deps(channel), {})
    mid = out.derived["keyframes"][1]
    assert mid["rotations"]["CTRL_spine"][1] == 0.0
    assert mid["rotations"]["CTRL_head"][1] == 10.0
    assert mid["locations"]["CTRL_root"][2] == 0.2
    assert "CTRL_spine" in out.derived["held_controls"]


def test_torso_rejects_unknown_include():
    channel = {"intent": "错误", "amplitude_scale": 1.0, "include": ["CTRL_hand_R"], "notes": ""}
    with pytest.raises(ValueError, match="unknown control"):
        NODE.TorsoHeadMotion().process_input("", _deps(channel), {})


def test_torso_channel_overrides_rotation_and_location():
    channel = {
        "intent": "仰卧保持躯干",
        "amplitude_scale": 1.0,
        "overrides": {
            "CTRL_root": {
                "rotations": [{"at": 0.0, "value": [-90.0, 0.0, 0.0]}, {"at": 1.0, "value": [-90.0, 0.0, 0.0]}],
                "locations": [{"at": 0.0, "value": [0.0, 0.0, 0.2]}, {"at": 1.0, "value": [0.0, 0.0, 0.2]}],
            },
            "CTRL_head": {"rotations": [{"at": 0.0, "value": [0.0, 10.0, 0.0]}]},
        },
    }
    deps = _deps(channel)
    deps["BaseMotion"].derived["frame_count"] = 96
    out = NODE.TorsoHeadMotion().process_input("", deps, {})
    d = out.derived
    assert d["keyframes"][0]["rotations"]["CTRL_root"] == [-90.0, 0.0, 0.0]
    assert d["keyframes"][1]["rotations"]["CTRL_head"] == [0.0, 10.0, 0.0]
    assert d["keyframes"][1]["locations"]["CTRL_root"] == [0.0, 0.0, 0.2]
    assert d["joints"]
    assert d["joints"]


def test_torso_channel_rejects_location_override_on_non_location_control():
    channel = {
        "intent": "错误",
        "amplitude_scale": 1.0,
        "overrides": {"CTRL_spine": {"locations": [{"at": 0, "value": [0, 0, 0]}]}},
    }
    with pytest.raises(ValueError, match="cannot override locations"):
        NODE.TorsoHeadMotion().process_input("", _deps(channel), {})
