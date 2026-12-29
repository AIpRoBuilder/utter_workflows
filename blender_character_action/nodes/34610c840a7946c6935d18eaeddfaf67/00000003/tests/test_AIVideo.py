from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from ag_ui_workflow.workflow_types import StepRunOutput

WORKFLOW_ROOT_KEY = "__utter_workflow_root__"
REQUEST_ID_KEY = "__utter_request_id__"


def _node_path() -> Path:
    for parent in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        candidate = parent / "AIVideo.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("AIVideo.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("AIVideo_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _source_video(tmp_path: Path) -> Path:
    path = tmp_path / "source.mp4"
    path.write_bytes(b"reference-video-placeholder")
    return path


def _deps(tmp_path: Path, video: Path, initial: Path | None = None):
    if initial is None:
        initial = tmp_path / "initial.jpg"
        initial.write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 64)
    return {
        "CharacterRequest": StepRunOutput(card={}, derived={
            "name": "小岚", "action": "挥手", "duration_seconds": 4.0, "fps": 24,
            "width": 720, "height": 720, "frame_count": 96,
        }),
        "CharacterLookup": StepRunOutput(card={}, derived={
            "name": "小岚", "initial_image_path": str(initial),
            "initial_image_relpath": "char_x/initial.jpg",
        }),
        "ActionPlan": StepRunOutput(card={}, derived={
            "mode": "preset", "preset": "wave", "action_label": "挥手",
            "action_text": "挥手", "description": "抬起右手挥动。",
        }),
        "BlenderAnimator": StepRunOutput(card={}, derived={
            "video_path": str(video), "video_relpath": "runs/test-run/media/BlenderAnimator/character_action.mp4",
        }),
    }


def test_identity():
    node = NODE.AIVideo
    meta = node().step_meta()
    assert meta["id"] == node.STEP_ID
    assert meta["dependencies"] == ["CharacterRequest", "CharacterLookup", "ActionPlan", "BlenderAnimator"]
    assert node.INPUT_REQUIRED is False
    assert "reference-to-video" in NODE._MODEL


def test_dry_run_uses_initial_image_and_video_only(monkeypatch, tmp_path):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    video = _source_video(tmp_path)
    state = {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "test-run"}
    out = NODE.AIVideo().process_input("", _deps(tmp_path, video), state)
    d = out.derived
    assert d["ai_video_dry_run"] is True
    assert d["aspect_ratio"] == "1:1"
    assert d["resolution"] == "720p"
    assert d["duration_seconds"] == 4
    assert d["reference_image_count"] == 1
    assert d["reference_video_count"] == 1
    assert "frame_sample_count" not in d
    assert "frame_samples" not in d
    assert Path(d["ai_video_path"]).is_file()
    assert Path(d["ai_video_poster_path"]).is_file()
    assert out.card["kind"] == "video"
    assert "@Video 1" in d["ai_video_prompt"]
    assert "@Image 1" in d["ai_video_prompt"]
    assert "@Image 2" not in d["ai_video_prompt"]
    assert "slower" in d["ai_video_prompt"]
    assert "frozen" in d["ai_video_prompt"]
    assert "follow-through" in d["ai_video_prompt"]
    sibling_names = [item.name for item in Path(d["ai_video_path"]).parent.iterdir()]
    assert not any(name.startswith("motion_keyframe") for name in sibling_names)


def test_aspect_ratio_and_duration_validation(monkeypatch, tmp_path):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    video = _source_video(tmp_path)
    deps = _deps(tmp_path, video)
    deps["CharacterRequest"].derived["width"] = 700
    deps["CharacterRequest"].derived["height"] = 721
    with pytest.raises(ValueError, match="aspect ratio"):
        NODE.AIVideo().process_input("", deps, {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "test-run"})
    deps = _deps(tmp_path, video)
    deps["CharacterRequest"].derived["duration_seconds"] = 2.0
    deps["CharacterRequest"].derived["frame_count"] = 48
    with pytest.raises(ValueError, match="4–30"):
        NODE.AIVideo().process_input("", deps, {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "test-run"})


def test_missing_initial_image(monkeypatch, tmp_path):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    video = _source_video(tmp_path)
    deps = _deps(tmp_path, video)
    deps["CharacterLookup"].derived["initial_image_path"] = str(tmp_path / "missing.jpg")
    with pytest.raises(ValueError, match="initial image"):
        NODE.AIVideo().process_input("", deps, {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "test-run"})
