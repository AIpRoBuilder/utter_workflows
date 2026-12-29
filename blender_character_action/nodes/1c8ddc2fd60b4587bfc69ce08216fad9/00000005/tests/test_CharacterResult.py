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


def _deps(tmp_path: Path, frame_count: int = 4):
    video = tmp_path / "white.mp4"
    video.write_bytes(b"video")
    frames = []
    for index in range(1, frame_count + 1):
        path = tmp_path / f"frame_{index:04d}.png"
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
        frames.append({
            "path": str(path), "relpath": f"runs/r/media/FrameExporter/frame_frames/{path.name}",
            "filename": path.name, "width": 720, "height": 720, "bytes": 40,
        })
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={
            "name": "white_model", "action": "挥手", "duration_seconds": frame_count / 24,
            "fps": 24, "frame_count": frame_count, "width": 720, "height": 720,
        }),
        "ActionLibrary": StepRunOutput(card={}, derived={
            "query": "挥手", "action_type": "daily_action", "action_id": "wave", "action_label": "挥手",
            "pose_ids": [], "pose_names": [], "library_root": str(tmp_path), "plan": {"preset": "wave"},
        }),
        "ActionPlan": StepRunOutput(card={}, derived={
            "action_text": "挥手", "action_label": "挥手", "action_mode": "preset", "preset": "wave",
            "duration_seconds": frame_count / 24, "fps": 24, "frame_count": frame_count,
        }),
        "BlenderAnimator": StepRunOutput(card={}, derived={
            "video_path": str(video), "video_relpath": "runs/r/media/BlenderAnimator/character_action.mp4",
            "video_width": 720, "video_height": 720, "video_duration": frame_count / 24,
            "duration_seconds": frame_count / 24, "fps": 24, "frame_count": frame_count,
            "width": 720, "height": 720, "source_blend": str(tmp_path / "white_model.blend"),
            "dry_run": False,
        }),
        "FrameExporter": StepRunOutput(card={"kind": "image", "media": frames[0]["relpath"]}, derived={
            "frame_count": frame_count, "frame_files": frames,
            "frames_dir": str(tmp_path), "frames_dir_relpath": "runs/r/media/FrameExporter/frame_frames",
            "dry_run": False,
        }),
    }


def test_identity():
    meta = NODE.CharacterResult().step_meta()
    assert meta["id"] == "CharacterResult"
    assert meta["dependencies"] == ["CharacterRequest", "ActionLibrary", "ActionPlan", "BlenderAnimator", "FrameExporter"]
    assert NODE.CharacterResult.INPUT_REQUIRED is False


def test_result_has_only_white_video_and_frames(tmp_path):
    out = NODE.CharacterResult().process_input("", _deps(tmp_path), {})
    d = out.derived
    assert d["action_label"] == "挥手"
    assert d["video_path"].endswith("white.mp4")
    assert d["frame_count"] == 4
    assert len(d["frames"]) == 4
    assert len(d["frame_paths"]) == 4
    assert d["white_model_path"].endswith("white_model.blend")
    assert not any("blend_path" in key for key in d)
    assert not any("ai_" in key for key in d)
    assert out.card["kind"] == "video"
    assert out.card["media"].endswith("character_action.mp4")
    assert out.card["poster"] == d["frames"][0]["relpath"]


def test_missing_video_or_frames_fails(tmp_path):
    deps = _deps(tmp_path)
    deps["BlenderAnimator"].derived["video_path"] = str(tmp_path / "missing.mp4")
    with pytest.raises(ValueError, match="白模 MP4"):
        NODE.CharacterResult().process_input("", deps, {})
    deps = _deps(tmp_path)
    deps["FrameExporter"].derived["frame_count"] = 3
    with pytest.raises(ValueError, match="expected"):
        NODE.CharacterResult().process_input("", deps, {})
