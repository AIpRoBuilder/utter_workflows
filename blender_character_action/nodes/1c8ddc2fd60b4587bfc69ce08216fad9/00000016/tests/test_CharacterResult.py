from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "CharacterResult.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("CharacterResult.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("CharacterResult_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _deps(tmp_path: Path, duration: float = 4.0, screenshot_count: int = 2):
    fps = 24
    frame_count = round(duration * fps)
    video = tmp_path / "white.mp4"
    video.write_bytes(b"video")
    shots = []
    for index in range(screenshot_count):
        path = tmp_path / f"screenshot_{index + 1:04d}.png"
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
        shots.append({
            "path": str(path), "relpath": f"runs/r/media/FrameExporter/screenshot_frames/{path.name}",
            "filename": path.name, "at_seconds": index * 2.0, "width": 720, "height": 720, "bytes": 40,
        })
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={
            "name": "white_model", "action": "挥手", "duration_seconds": duration,
            "fps": fps, "frame_count": frame_count, "width": 720, "height": 720,
        }),
        "ActionLibrary": StepRunOutput(card={}, derived={
            "query": "挥手", "action_type": "daily_action", "action_id": "wave", "action_label": "挥手",
            "pose_ids": [], "pose_names": [], "library_root": str(tmp_path), "plan": {"preset": "wave"},
        }),
        "ActionPlan": StepRunOutput(card={}, derived={
            "action_text": "挥手", "action_label": "挥手", "action_mode": "preset", "preset": "wave",
            "duration_seconds": duration, "fps": fps, "frame_count": frame_count,
        }),
        "BlenderAnimator": StepRunOutput(card={}, derived={
            "video_path": str(video), "video_relpath": "runs/r/media/BlenderAnimator/character_action.mp4",
            "video_width": 720, "video_height": 720, "video_duration": duration,
            "duration_seconds": duration, "fps": fps, "frame_count": frame_count,
            "width": 720, "height": 720, "source_blend": str(tmp_path / "white_model.blend"),
            "dry_run": False,
        }),
        "FrameExporter": StepRunOutput(card={"kind": "image", "media": shots[0]["relpath"]}, derived={
            "screenshot_interval_seconds": 2.0, "screenshot_count": screenshot_count,
            "screenshot_times": [index * 2.0 for index in range(screenshot_count)],
            "screenshot_files": shots,
            "screenshots_dir": str(tmp_path), "screenshots_dir_relpath": "runs/r/media/FrameExporter/screenshot_frames",
            "dry_run": False,
        }),
    }


def test_identity():
    meta = NODE.CharacterResult().step_meta()
    assert meta["id"] == "CharacterResult"
    assert meta["dependencies"] == ["CharacterRequest", "ActionLibrary", "ActionPlan", "BlenderAnimator", "FrameExporter"]
    assert NODE.CharacterResult.INPUT_REQUIRED is False
    assert "2 秒" in NODE.CharacterResult.TITLE


def test_result_has_only_video_and_two_second_screenshots(tmp_path):
    out = NODE.CharacterResult().process_input("", _deps(tmp_path), {})
    d = out.derived
    assert d["action_label"] == "挥手"
    assert d["video_path"].endswith("white.mp4")
    assert d["frame_count"] == 96
    assert d["screenshot_count"] == 2
    assert d["screenshots"] and len(d["screenshots"]) == 2
    assert len(d["screenshot_paths"]) == 2
    assert d["screenshot_times"] == [0.0, 2.0]
    assert d["white_model_path"].endswith("white_model.blend")
    assert "frames" not in d
    assert not any("blend_path" in key for key in d)
    assert not any(key.startswith("ai_") for key in d)
    assert out.card["kind"] == "video"
    assert out.card["media"].endswith("character_action.mp4")
    assert out.card["poster"] == d["screenshots"][0]["relpath"]


def test_missing_video_or_screenshots_fails(tmp_path):
    deps = _deps(tmp_path)
    deps["BlenderAnimator"].derived["video_path"] = str(tmp_path / "missing.mp4")
    with pytest.raises(ValueError, match="白模 MP4"):
        NODE.CharacterResult().process_input("", deps, {})
    deps = _deps(tmp_path)
    deps["FrameExporter"].derived["screenshot_count"] = 1
    with pytest.raises(ValueError, match="expected"):
        NODE.CharacterResult().process_input("", deps, {})


def test_result_propagates_channel_joint_breakdown(tmp_path):
    deps = _deps(tmp_path)
    deps["ActionPlan"].derived["channels"] = {
        "limbs": {"joint_summary": "CTRL_upper_arm_R: Y 92°"},
        "torso_head": {"joint_summary": "CTRL_spine: Y 2.4°"},
    }
    deps["ActionPlan"].derived["base_action"] = "wave"
    deps["ActionPlan"].derived["comfort"] = {"support": ["双脚"], "balance": "站立支撑"}
    out = NODE.CharacterResult().process_input("", deps, {})
    assert out.derived["base_action"] == "wave"
    assert out.derived["channels"]["limbs"]["joint_summary"] == "CTRL_upper_arm_R: Y 92°"
    assert out.card["rows"][0]["name"] == "四肢动作"


def test_result_propagates_comfort_support(tmp_path):
    deps = _deps(tmp_path)
    deps["ActionPlan"].derived["comfort"] = {"support": ["臀部", "双脚"], "balance": "坐姿支撑"}
    deps["ActionPlan"].derived["channels"] = {"limbs": {"joint_summary": "CTRL_thigh_R: Y 28°"}, "torso_head": {"joint_summary": ""}}
    out = NODE.CharacterResult().process_input("", deps, {})
    assert out.derived["comfort"]["support"] == ["臀部", "双脚"]
    assert any(row["name"] == "重力支撑" for row in out.card.get("rows", []))
