"""Offline tests: no API key, no network, no cost.

Run from the package folder:  python3 -m pytest tests -q
"""

import base64
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / "layered-image-studio" / "scripts"
sys.path.insert(0, str(ROOT))
import nb3  # noqa: E402
import depth_stack  # noqa: E402


def png(tmp_path, name, color=(200, 50, 50, 255), size=(64, 48), box=None):
    img = Image.new("RGBA", size, (0, 0, 0, 0) if box else color)
    if box:
        img.paste(Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), color), box[:2])
    path = tmp_path / name
    img.save(path)
    return str(path)


def run(argv, capsys):
    code = nb3.main(argv)
    out = capsys.readouterr()
    return code, out.out, out.err


def test_generate_dry_run(capsys):
    code, out, _ = run(["generate", "--prompt", "a red cube", "--aspect", "16:9",
                        "--size", "2K", "--transparent", "--dry-run"], capsys)
    req = json.loads(out)
    assert code == 0
    assert req["model"] == "gemini-nano-banana-3"
    assert req["input"] == "a red cube"
    assert req["response_format"] == {"type": "image", "mime_type": "image/png",
                                      "aspect_ratio": "16:9", "image_size": "2K",
                                      "background": "transparent"}


def test_edit_builds_parts_and_hides_data(tmp_path, capsys):
    img = png(tmp_path, "a.png")
    code, out, _ = run(["edit", "--image", img, "--prompt", "make it blue", "--dry-run"], capsys)
    req = json.loads(out)
    assert code == 0
    assert req["input"][0]["type"] == "image"
    assert req["input"][0]["data"].startswith("<")  # redacted in dry run
    assert req["input"][1] == {"type": "text", "text": "make it blue"}


def test_layers_request(tmp_path, capsys):
    img = png(tmp_path, "photo.png")
    code, out, _ = run(["layers", "--image", img, "--names", "trees,dog,flowers",
                        "--dry-run"], capsys)
    req = json.loads(out)
    assert code == 0
    assert "4 full-canvas" in req["input"][1]["text"]
    assert "Layer 2: dog" in req["input"][1]["text"]
    assert "background" not in req["response_format"]
    assert req["generation_config"] == {"thinking_level": "high"}


def test_background_remove_is_transparent(tmp_path, capsys):
    img = png(tmp_path, "a.png")
    _, out, _ = run(["background", "--image", img, "--dry-run"], capsys)
    assert json.loads(out)["response_format"]["background"] == "transparent"
    _, out, _ = run(["background", "--image", img, "--replace", "a beach", "--dry-run"], capsys)
    assert "background" not in json.loads(out)["response_format"]


@pytest.mark.parametrize("argv,msg", [
    (["edit", "--prompt", "x"], "needs 1"),
    (["combine", "--image", "a.png", "--prompt", "x"], "needs 2 to 14"),
    (["layers", "--image", "IMG", "--count", "8"], "3 to 6"),
    (["background", "--image", "IMG", "--jpeg"], "needs PNG"),
    (["edit", "--image", "missing.png", "--prompt", "x"], "not found"),
])
def test_bad_arguments(tmp_path, capsys, argv, msg):
    img = png(tmp_path, "a.png")
    argv = [img if a == "IMG" else a for a in argv] + ["--dry-run"]
    code, _, err = run(argv, capsys)
    assert code == 1 and msg in err


def test_missing_key_message(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    code, _, err = run(["generate", "--prompt", "x"], capsys)
    assert code == 1 and "GEMINI_API_KEY is not set" in err


def test_collect_and_save_with_real_sdk_model(tmp_path):
    from google.genai._gaos.types.interactions.interaction import Interaction
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (1, 2, 3, 255)).save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    inter = Interaction.model_validate({"id": "i1", "status": "completed", "steps": [
        {"type": "user_input", "content": [{"type": "text", "text": "hi"}]},
        {"type": "model_output", "content": [
            {"type": "image", "mime_type": "image/png", "data": b64},
            {"type": "image", "mime_type": "image/png", "data": b64}]}]})
    imgs = nb3.collect_images(inter)
    assert len(imgs) == 2
    saved = nb3.save_images(imgs, None, str(tmp_path / "out"), "layer")
    assert [p.name for p in saved] == ["layer_0.png", "layer_1.png"]
    assert Image.open(saved[0]).size == (8, 8)


def test_depth_stack_outputs(tmp_path):
    back = png(tmp_path, "l0.png", (30, 60, 120, 255), size=(120, 80))
    mid = png(tmp_path, "l1.png", (40, 160, 40, 255), size=(120, 80), box=(10, 40, 60, 80))
    near = png(tmp_path, "l2.png", (220, 200, 30, 255), size=(120, 80), box=(70, 20, 100, 70))
    still, gif, mp4 = (str(tmp_path / n) for n in ("s.png", "p.gif", "p.mp4"))
    assert depth_stack.main([back, mid, near, "--still", still, "--gif", gif, "--mp4", mp4,
                             "--frames", "12", "--blur", "3", "--motion", "orbit"]) == 0
    assert Image.open(still).size == (120, 80)
    g = Image.open(gif)
    assert g.n_frames == 12
    assert os.path.getsize(mp4) > 0


def test_depth_stack_layers_move_by_depth(tmp_path):
    back = png(tmp_path, "l0.png", (0, 0, 0, 255), size=(200, 100))
    near = png(tmp_path, "l1.png", (255, 255, 255, 255), size=(200, 100), box=(90, 40, 110, 60))
    gif = str(tmp_path / "p.gif")
    depth_stack.main([back, near, "--gif", gif, "--frames", "4", "--amount", "0.1",
                      "--erode", "0", "--feather", "0", "--overscan", "0"])
    g = Image.open(gif)
    xs = []
    for i in range(g.n_frames):
        g.seek(i)
        f = g.convert("L")
        xs.append(f.getbbox()[0] if f.getbbox() else None)
    assert len(set(xs)) > 1  # the near layer moved between frames


def test_cli_help_runs():
    for script in ("nb3.py", "depth_stack.py"):
        r = subprocess.run([sys.executable, str(ROOT / script), "--help"],
                           capture_output=True, text=True)
        assert r.returncode == 0 and "usage" in r.stdout


def test_relight_request(tmp_path, capsys):
    img = png(tmp_path, "lake.png")
    code, out, _ = run(["relight", "--image", img, "--when", "sunset", "--dry-run"], capsys)
    assert code == 0 and "at sunset" in json.loads(out)["input"][1]["text"]


def test_html_export(tmp_path):
    back = png(tmp_path, "l0.png", (30, 60, 120, 255), size=(120, 80))
    near = png(tmp_path, "l1.png", (220, 200, 30, 255), size=(120, 80), box=(40, 20, 80, 70))
    site = tmp_path / "site"
    assert depth_stack.main([back, near, "--html", str(site), "--blur", "2"]) == 0
    html = (site / "index.html").read_text()
    assert 'data-depth="0.000"' in html and 'data-depth="1.000"' in html
    assert "aspect-ratio: 120 / 80" in html and "{" in html
    assert Image.open(site / "layer_1.webp").mode == "RGBA"
