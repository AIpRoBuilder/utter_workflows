from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "BaseMotion.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("BaseMotion.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("BaseMotion_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _deps(frame_count=96, duration=4.0, fps=24, name="小岚", action="挥手", plan=None):
    plan = plan if plan is not None else {"preset": "wave"}
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={
            "duration_seconds": duration, "fps": fps, "frame_count": frame_count,
            "name": name, "action": action,
        }),
        "ActionLibrary": StepRunOutput(card={}, derived={
            "action_label": action,
            "action_type": "daily_action",
            "plan": plan,
        }),
    }


def _run(plan: dict, deps=None):
    if deps is None:
        deps = _deps(plan=plan)
    else:
        deps = dict(deps)
        deps["ActionLibrary"] = StepRunOutput(card={}, derived={"action_label": "测试动作", "action_type": "daily_action", "plan": plan})
    return NODE.BaseMotion().process_input("", deps, {})


def test_identity():
    node = NODE.BaseMotion
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["CharacterRequest", "ActionLibrary"]
    assert node.INPUT_REQUIRED is False
    assert node.PROMPT == "no need for ext data"


def test_preset_wave_has_full_controls_and_decoded_frames():
    out = _run({"preset": "wave"})
    d = out.derived
    assert d["mode"] == "preset"
    assert d["preset"] == "wave"
    assert d["action_label"] == "挥手"
    assert d["needs_seat"] is False
    frames = d["keyframes"]
    assert frames[0]["frame"] == 1
    assert frames[-1]["frame"] == 96
    assert len(frames) >= 4
    first = frames[0]
    last = frames[-1]
    assert first["rotations"]["CTRL_hand_R"] == [0.0, 0.0, 0.0]
    assert last["rotations"]["CTRL_upper_arm_R"] == [0.0, 0.0, 0.0]
    assert all(len(k["rotations"]) == 16 for k in frames)
    assert all(set(k["locations"]) == {"CTRL_root", "CTRL_pelvis"} for k in frames)
    assert any(k["rotations"]["CTRL_upper_arm_R"][1] > 90 for k in frames)


def test_wave_is_slower_and_has_natural_secondary_motion():
    spec = NODE._PRESET_SPECS["wave"]
    assert spec["seconds"] == 4.0
    assert NODE._cycles_for(spec, 4.0) == 1
    frames = _run({"preset": "wave"}).derived["keyframes"]
    raised = [k for k in frames if k["rotations"]["CTRL_upper_arm_R"][1] > 90]
    assert 2 <= len(raised) <= 4
    assert any(k["rotations"]["CTRL_upper_arm_L"][1] < -4 for k in frames)
    assert any(k["rotations"]["CTRL_thigh_R"][0] < 0 for k in frames)
    assert any(abs(k["rotations"]["CTRL_hand_R"][1]) >= 8 for k in frames)


def test_all_builtin_presets_are_valid_and_recognizable():
    deps = _deps()
    for preset in NODE._PRESET_SPECS:
        out = _run({"preset": preset}, deps)
        d = out.derived
        assert d["mode"] == "preset"
        assert d["keyframes"][0]["frame"] == 1
        assert d["keyframes"][-1]["frame"] == 96
        assert d["preset"] == preset
        if preset == "sit":
            assert d["needs_seat"] is True
        if preset in {"turn", "sit"}:
            frames = [k["frame"] for k in d["keyframes"]]
            assert frames[0] == 1 and frames[-1] == 96


def test_chinese_preset_alias_and_turn_endpoint():
    out = _run({"preset": "挥手"})
    assert out.derived["preset"] == "wave"
    out2 = _run({"preset": "转身"})
    frames = out2.derived["keyframes"]
    assert frames[0]["rotations"]["CTRL_root"] == [0.0, 0.0, 0.0]
    assert frames[-1]["rotations"]["CTRL_root"] == [0.0, 0.0, 360.0]


def test_segments_compose_and_pad_rest():
    out = _run({"segments": [{"preset": "wave", "seconds": 2.0}, {"preset": "bow", "seconds": 1.0}]})
    d = out.derived
    assert d["mode"] == "segments"
    assert d["segments"] == [{"preset": "wave", "seconds": 2.0}, {"preset": "bow", "seconds": 1.0}]
    assert d["keyframes"][-1]["frame"] == 96
    assert d["keyframes"][-1]["rotations"] == {name: [0.0, 0.0, 0.0] for name in NODE._ROTATION_CONTROLS}
    assert d["segments"][0]["preset"] == "wave"
    out2 = _run({"segments": [{"preset": "sit", "seconds": 3.0}]})
    assert out2.derived["needs_seat"] is True


def test_segment_errors():
    with pytest.raises(ValueError, match="超过"):
        _run({"segments": [{"preset": "walk", "seconds": 5.0}]})
    with pytest.raises(ValueError, match="正数"):
        _run({"segments": [{"preset": "wave", "seconds": 0}]})
    with pytest.raises(ValueError, match="未知"):
        _run({"segments": [{"preset": "moonwalk", "seconds": 1.0}]})


def test_custom_keyframes_convert_and_pad_rest():
    plan = {"keyframes": [
        {"at_seconds": 0.5, "rotations": {"CTRL_upper_arm_R": [0, 90, 0]}},
        {"at_seconds": 2.5, "rotations": {"CTRL_upper_arm_R": [0, 120, 0]}, "locations": {"CTRL_root": [0, 0, 0.2]}},
    ], "needs_seat": False}
    out = _run(plan)
    d = out.derived
    assert d["mode"] == "keyframes"
    frames = d["keyframes"]
    assert frames[0]["frame"] == 1
    assert frames[-1]["frame"] == 96
    assert frames[0]["rotations"]["CTRL_upper_arm_R"] == [0.0, 0.0, 0.0]
    assert any(k["rotations"]["CTRL_upper_arm_R"] == [0.0, 90.0, 0.0] for k in frames)
    assert any(k["locations"]["CTRL_root"] == [0.0, 0.0, 0.2] for k in frames)


def test_custom_keyframe_errors():
    with pytest.raises(ValueError, match="至少需要两个"):
        _run({"keyframes": [{"at_seconds": 0.0, "rotations": {}}]})
    with pytest.raises(ValueError, match="未知动作控制节点"):
        _run({"keyframes": [{"at_seconds": 0, "rotations": {"CTRL_wings": [0, 0, 0]}}, {"at_seconds": 1}]})
    with pytest.raises(ValueError, match="重复"):
        _run({"keyframes": [{"at_seconds": 0}, {"at_seconds": 1}, {"at_seconds": 1}]})
    with pytest.raises(ValueError, match="0–4"):
        _run({"keyframes": [{"at_seconds": 0}, {"at_seconds": 5}]})
    with pytest.raises(ValueError, match="未知字段"):
        _run({"keyframes": [{"at_seconds": 0}, {"at_seconds": 1, "rotation": {}}]})


def test_unknown_mode_and_conflicting_sources():
    with pytest.raises(ValueError, match="之一"):
        _run({})
    with pytest.raises(ValueError, match="不能同时"):
        _run({"segments": [{"preset": "wave", "seconds": 1.0}], "keyframes": [{"at_seconds": 0}, {"at_seconds": 1}]})
    with pytest.raises(ValueError, match="一种动作来源"):
        _run({"preset": "wave", "keyframes": [{"at_seconds": 0}, {"at_seconds": 1}]})
    with pytest.raises(ValueError, match="布尔"):
        _run({"preset": "wave", "needs_seat": "yes"})


def test_plan_label_is_used_for_pose_actions():
    out = _run({"keyframes": [
        {"at_seconds": 0, "rotations": {"CTRL_upper_arm_R": [0, 30, 0]}},
        {"at_seconds": 4, "rotations": {"CTRL_upper_arm_R": [0, 30, 0]}},
    ], "needs_seat": False, "label": "P015 · 站立测试", "description": "测试说明"})
    assert out.derived["action_label"] == "P015 · 站立测试"
    assert out.derived["description"] == "测试说明"


def test_sit_preset_and_custom_needs_seat():
    assert _run({"preset": "sit"}).derived["needs_seat"] is True
    out = _run({"keyframes": [
        {"at_seconds": 0, "rotations": {"CTRL_root": [0, 0, 0]}},
        {"at_seconds": 4, "rotations": {"CTRL_thigh_R": [-80, 0, 0]}},
    ], "needs_seat": True})
    assert out.derived["needs_seat"] is True


def test_kneel_sway_preset_is_grounded_and_slow():
    out = _run({"preset": "kneel_sway"})
    d = out.derived
    assert d["mode"] == "preset"
    assert d["preset"] == "kneel_sway"
    assert d["action_label"] == "卧跪晃动"
    assert d["needs_seat"] is False
    frames = d["keyframes"]
    assert frames[0]["frame"] == 1
    assert frames[-1]["frame"] == 96
    assert len(frames) == 5
    for item in frames:
        assert item["rotations"]["CTRL_shin_R"] == [88.0, 0.0, 0.0]
        assert item["rotations"]["CTRL_shin_L"] == [88.0, 0.0, 0.0]
        assert item["rotations"]["CTRL_spine"][0] >= 55.0
        assert item["locations"]["CTRL_root"][2] == -0.48
    assert frames[0]["rotations"]["CTRL_pelvis"] != frames[2]["rotations"]["CTRL_pelvis"]
    assert frames[0]["rotations"]["CTRL_spine"] != frames[2]["rotations"]["CTRL_spine"]
    assert NODE._cycles_for(NODE._PRESET_SPECS["kneel_sway"], 4.0) == 1


def test_kneel_sway_chinese_alias():
    out = _run({"preset": "卧跪在地上晃动"})
    assert out.derived["preset"] == "kneel_sway"
    assert out.derived["action_label"] == "卧跪晃动"


def test_kneel_sit_is_grounded_seiza():
    out = _run({"preset": "kneel_sit"})
    d = out.derived
    assert d["mode"] == "preset"
    assert d["preset"] == "kneel_sit"
    assert d["action_label"] == "跪坐"
    assert d["needs_seat"] is False
    frames = d["keyframes"]
    assert len(frames) == 5
    for item in frames:
        assert item["rotations"]["CTRL_shin_R"] == [90.0, 0.0, 0.0]
        assert item["rotations"]["CTRL_shin_L"] == [90.0, 0.0, 0.0]
        assert item["rotations"]["CTRL_thigh_R"][0] == -20.0
        assert item["rotations"]["CTRL_foot_R"] == [80.0, 0.0, 0.0]
        assert item["locations"]["CTRL_root"][2] == -0.30
    assert frames[1]["rotations"]["CTRL_spine"] != frames[3]["rotations"]["CTRL_spine"]
    assert NODE._cycles_for(NODE._PRESET_SPECS["kneel_sit"], 4.0) == 1


def test_kneel_sit_chinese_alias():
    out = _run({"preset": "跪坐在地上"})
    assert out.derived["preset"] == "kneel_sit"
    assert out.derived["action_label"] == "跪坐"


def test_lie_open_is_supine_and_legs_spread():
    out = _run({"preset": "lie_open"})
    d = out.derived
    assert d["mode"] == "preset"
    assert d["preset"] == "lie_open"
    assert d["action_label"] == "躺地张开双腿"
    assert d["needs_seat"] is False
    frames = d["keyframes"]
    assert len(frames) == 5
    for item in frames:
        assert item["rotations"]["CTRL_root"] == [-90.0, 0.0, 0.0]
        assert item["rotations"]["CTRL_thigh_R"][1] >= 20.0
        assert item["rotations"]["CTRL_thigh_L"][1] <= -20.0
        assert item["rotations"]["CTRL_shin_R"] == [0.0, 0.0, 0.0]
        assert item["rotations"]["CTRL_shin_L"] == [0.0, 0.0, 0.0]
        assert item["locations"]["CTRL_root"][2] == 0.2
    assert frames[1]["rotations"]["CTRL_thigh_R"][1] == 22.0
    assert NODE._cycles_for(NODE._PRESET_SPECS["lie_open"], 4.0) == 1


def test_lie_open_chinese_alias():
    out = _run({"preset": "躺在地上张开双腿"})
    assert out.derived["preset"] == "lie_open"
    assert out.derived["action_label"] == "躺地张开双腿"
