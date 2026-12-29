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
        candidate = parent / "FrameExporter.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("FrameExporter.py not found next to the test module")


def _load_node():
    path = _node_path()
    spec = importlib.util.spec_from_file_location("FrameExporter_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


NODE = _load_node()


def _run(monkeypatch, tmp_path, frame_count=4):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    video = tmp_path / "white_action.mp4"
    video.write_bytes(b"fake mp4 for dry-run")
    deps = {
        "CharacterRequest": StepRunOutput(card={}, derived={
            "frame_count": frame_count, "fps": 24, "duration_seconds": frame_count / 24,
            "width": 720, "height": 720,
        }),
        "BlenderAnimator": StepRunOutput(card={}, derived={
            "video_path": str(video), "video_relpath": "runs/r/media/BlenderAnimator/character_action.mp4",
        }),
    }
    state = {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "frames-test"}
    return NODE.FrameExporter().process_input("", deps, state)


def test_identity():
    meta = NODE.FrameExporter().step_meta()
    assert meta["id"] == "FrameExporter"
    assert meta["dependencies"] == ["CharacterRequest", "BlenderAnimator"]
    assert NODE.FrameExporter.INPUT_REQUIRED is False


def test_dry_run_extracts_every_frame(monkeypatch, tmp_path):
    out = _run(monkeypatch, tmp_path, 4)
    d = out.derived
    assert d["frame_count"] == 4
    assert len(d["frame_files"]) == 4
    assert len(d["frame_paths"]) == 4
    assert all(Path(item).is_file() for item in d["frame_paths"])
    assert all(Path(item).with_suffix(".png").is_file() for item in d["frame_paths"])
    assert out.card["kind"] == "image"
    assert d["frames_dir"].endswith("frame_frames")
    assert [Path(p).name for p in d["frame_paths"]] == ["frame_0001.png", "frame_0002.png", "frame_0003.png", "frame_0004.png"]


def test_missing_video_fails(monkeypatch, tmp_path):
    monkeypatch.setenv("UTTER_MEDIA_DRY_RUN", "1")
    deps = {
        "CharacterRequest": StepRunOutput(card={}, derived={"frame_count": 4}),
        "BlenderAnimator": StepRunOutput(card={}, derived={"video_path": ""}),
    }
    with pytest.raises(ValueError, match="video_path"):
        NODE.FrameExporter().process_input("", deps, {WORKFLOW_ROOT_KEY: str(tmp_path), REQUEST_ID_KEY: "frames-test"})
