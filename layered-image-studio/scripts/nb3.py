#!/usr/bin/env python3
"""Layered Image Studio: image work with Google's Gemini Nano Banana 3 model.

The API key comes only from the GEMINI_API_KEY environment variable.
This script never prints, logs or saves the key.

Commands:
  generate    make a new image from a text prompt
  edit        change an image with a text instruction
  style       redraw an image in a new style
  background  remove the background (transparent PNG) or replace it
  combine     mix 2 to 14 images into one new image
  cutout      keep one element on a transparent background (one layer)
  layers      split one photo into a clean backdrop plus transparent layers
  relight     same scene at another time of day or season (for image series)

Add --dry-run to any command to see the request without calling the API.
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
from pathlib import Path

DEFAULT_MODEL = "gemini-nano-banana-3"
ASPECT_RATIOS = [
    "1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9",
    "21:9", "1:8", "8:1", "1:4", "4:1",
]
IMAGE_SIZES = ["512", "1K", "2K", "4K", "8K"]
INPUT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".webp": "image/webp"}
MAX_INPUT_IMAGES = 14
TIMEOUT_MS = 300_000


class UserError(Exception):
    """A problem the user can fix (bad path, missing key, bad option)."""


# ---------------------------------------------------------------- prompts
def style_prompt(style: str, extra: str) -> str:
    text = (f"Redraw this image in the style of {style}. Keep the same "
            "composition, subjects, poses and layout. Change only the style.")
    return f"{text} {extra}".strip()


def background_prompt(replace: str | None, extra: str) -> str:
    if replace:
        text = (f"Replace the background with {replace}. Keep the main subject "
                "exactly the same: same pose, edges, colors and size. Match the "
                "light and shadows on the subject to the new background.")
    else:
        text = ("Remove the background. Keep only the main subject, unchanged, "
                "with clean edges.")
    return f"{text} {extra}".strip()


def relight_prompt(when: str, extra: str) -> str:
    text = (f"Show this exact scene at {when}. Keep the camera angle, framing, "
            "composition and every object in the same place and size. Change only "
            "the light, sky, shadows, colors and weather that fit the new time.")
    return f"{text} {extra}".strip()


def cutout_prompt(element: str, extra: str) -> str:
    text = (f"Keep only {element}. Remove everything else. Keep {element} at its "
            "exact position and size on the full canvas, unchanged.")
    return f"{text} {extra}".strip()


def layers_prompt(count: int, names: list[str] | None, extra: str) -> str:
    if names:
        order = "; ".join(f"Layer {i + 1}: {n}" for i, n in enumerate(names))
    else:
        order = ("order the foreground layers from back to front, for example "
                 "midground, then main subject, then near foreground")
    text = (
        f"Decompose this photo into {count} full-canvas, pixel-registered layers. "
        "Layer 0 is an opaque, inpainted clean backdrop: remove every foreground "
        "element and fill in the areas behind them so the backdrop looks whole. "
        f"Layers 1 to {count - 1} are transparent RGBA images, one element each, "
        f"at their exact canvas position and size. {order}. Return the layers in "
        "order, Layer 0 first."
    )
    return f"{text} {extra}".strip()


# ---------------------------------------------------------------- helpers
def read_image_part(path: str) -> dict:
    p = Path(path).expanduser()
    if not p.is_file():
        raise UserError(f"Image not found: {p}")
    mime = INPUT_TYPES.get(p.suffix.lower()) or mimetypes.guess_type(p.name)[0]
    if mime not in INPUT_TYPES.values():
        raise UserError(f"Unsupported image type for {p.name}. Use PNG, JPEG or WebP.")
    data = base64.b64encode(p.read_bytes()).decode("ascii")
    return {"type": "image", "mime_type": mime, "data": data}


def build_input(images: list[str], prompt: str | None):
    if len(images) > MAX_INPUT_IMAGES:
        raise UserError(f"Too many images: {len(images)}. The limit is {MAX_INPUT_IMAGES}.")
    if not images:
        if not prompt:
            raise UserError("A prompt is required.")
        return prompt
    parts = [read_image_part(i) for i in images]
    if prompt:
        parts.append({"type": "text", "text": prompt})
    return parts


def build_request(args, images: list[str], prompt: str | None, *,
                  transparent: bool = False, task: str | None = None,
                  thinking: str | None = None) -> dict:
    response_format: dict = {"type": "image", "mime_type": "image/png"}
    if args.aspect and task != "upscale":
        response_format["aspect_ratio"] = args.aspect
    if args.size:
        response_format["image_size"] = args.size
    if transparent:
        response_format["background"] = "transparent"
    if args.jpeg:
        if transparent:
            raise UserError("Transparent output needs PNG. Remove --jpeg.")
        response_format["mime_type"] = "image/jpeg"
    request = {
        "model": args.model,
        "input": build_input(images, prompt),
        "response_format": response_format,
    }
    gen: dict = {}
    if thinking or args.thinking:
        gen["thinking_level"] = args.thinking or thinking
    if task:
        gen["image_config"] = {"task": task}
    if gen:
        request["generation_config"] = gen
    if getattr(args, "previous", None):
        request["previous_interaction_id"] = args.previous
    return request


def redact(request: dict) -> dict:
    """Copy of the request with image data shortened, for --dry-run."""
    shown = json.loads(json.dumps(request))
    if isinstance(shown["input"], list):
        for part in shown["input"]:
            if part.get("type") == "image":
                part["data"] = f"<{len(part['data'])} base64 characters>"
    return shown


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def collect_images(interaction) -> list[tuple[bytes, str]]:
    """Every image the model returned in this turn, in order."""
    found: list[tuple[bytes, str]] = []
    for step in _get(interaction, "steps") or []:
        if _get(step, "type") != "model_output":
            continue
        for item in _get(step, "content") or []:
            if _get(item, "type") != "image" or not _get(item, "data"):
                continue
            found.append((base64.b64decode(_get(item, "data")),
                          _get(item, "mime_type") or "image/png"))
    if not found:
        single = _get(interaction, "output_image")
        if single is not None and _get(single, "data"):
            found.append((base64.b64decode(_get(single, "data")),
                          _get(single, "mime_type") or "image/png"))
    return found


def extension_for(mime: str) -> str:
    return {"image/png": ".png", "image/jpeg": ".jpg",
            "image/svg+xml": ".svg"}.get(mime, ".bin")


def save_images(images, out: str | None, outdir: str | None, stem: str) -> list[Path]:
    saved: list[Path] = []
    if out and len(images) == 1:
        target = Path(out).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(images[0][0])
        return [target]
    folder = Path(outdir or (Path(out).expanduser().parent if out else ".")).expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    base = Path(out).stem if out else stem
    for n, (data, mime) in enumerate(images):
        target = folder / f"{base}_{n}{extension_for(mime)}"
        target.write_bytes(data)
        saved.append(target)
    return saved


def call_api(request: dict):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise UserError(
            "GEMINI_API_KEY is not set. Make a paid-tier key at "
            "https://aistudio.google.com/apikey and set it in your terminal, "
            "for example: export GEMINI_API_KEY=\"your-key\"")
    try:
        from google import genai
    except ImportError as exc:
        raise UserError("The google-genai library is missing. Run: "
                        "python3 -m pip install -r requirements.txt") from exc
    client = genai.Client(api_key=key,
                          http_options={"api_version": "v1beta", "timeout": TIMEOUT_MS})
    return client.interactions.create(**request)


# ---------------------------------------------------------------- commands
def plan(args) -> tuple[dict, str]:
    """Turn the command line into (request, default file stem)."""
    extra = args.prompt or ""
    if args.command == "generate":
        if args.image:
            raise UserError("generate takes no --image. Use edit or combine.")
        return build_request(args, [], args.prompt, transparent=args.transparent), "generated"
    if args.command == "edit":
        need(args, 1, 1, "edit")
        if not args.prompt:
            raise UserError("edit needs --prompt.")
        return build_request(args, args.image, args.prompt,
                             transparent=args.transparent), "edited"
    if args.command == "style":
        need(args, 1, 1, "style")
        return build_request(args, args.image, style_prompt(args.style, extra)), "styled"
    if args.command == "background":
        need(args, 1, 1, "background")
        transparent = args.replace is None
        return build_request(args, args.image, background_prompt(args.replace, extra),
                             transparent=transparent), "background"
    if args.command == "combine":
        need(args, 2, MAX_INPUT_IMAGES, "combine")
        if not args.prompt:
            raise UserError("combine needs --prompt that says how to mix the images.")
        return build_request(args, args.image, args.prompt), "combined"
    if args.command == "relight":
        need(args, 1, 1, "relight")
        return build_request(args, args.image, relight_prompt(args.when, extra)), "relight"
    if args.command == "cutout":
        need(args, 1, 1, "cutout")
        return build_request(args, args.image, cutout_prompt(args.element, extra),
                             transparent=True), "cutout"
    if args.command == "layers":
        need(args, 1, 1, "layers")
        names = [n.strip() for n in args.names.split(",")] if args.names else None
        count = len(names) + 1 if names else args.count
        if not 3 <= count <= 6:
            raise UserError("layers needs 3 to 6 layers in total (backdrop included).")
        # The developer guide leaves background unset for multi-layer output.
        return build_request(args, args.image, layers_prompt(count, names, extra),
                             thinking="high"), "layer"
    raise UserError(f"Unknown command {args.command}")


def need(args, low: int, high: int, name: str) -> None:
    n = len(args.image or [])
    if not low <= n <= high:
        want = f"{low}" if low == high else f"{low} to {high}"
        raise UserError(f"{name} needs {want} --image value(s); you gave {n}.")


def make_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--image", action="append", default=[],
                        help="input image path (repeat for more images)")
    common.add_argument("--prompt", help="instruction, or extra words for preset commands")
    common.add_argument("--out", help="output file (one image) or name stem")
    common.add_argument("--outdir", help="folder for several output images")
    common.add_argument("--aspect", choices=ASPECT_RATIOS, help="aspect ratio, e.g. 16:9")
    common.add_argument("--size", choices=IMAGE_SIZES,
                        help="output size; 1K is the API default, 8K costs the most")
    common.add_argument("--jpeg", action="store_true", help="JPEG output instead of PNG")
    common.add_argument("--thinking", choices=["minimal", "medium", "high"])
    common.add_argument("--previous", help="interaction id to continue a multi-turn edit")
    common.add_argument("--model", default=os.environ.get("NB3_MODEL", DEFAULT_MODEL))
    common.add_argument("--dry-run", action="store_true",
                        help="print the request and stop; no API call, no cost")

    parser = argparse.ArgumentParser(
        description="Image work with Google's Gemini Nano Banana 3 model.")
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate", parents=[common], help="new image from text")
    g.add_argument("--transparent", action="store_true", help="transparent PNG background")
    e = sub.add_parser("edit", parents=[common], help="change one image")
    e.add_argument("--transparent", action="store_true")
    s = sub.add_parser("style", parents=[common], help="redraw in a new style")
    s.add_argument("--style", required=True, help='e.g. "watercolor painting"')
    b = sub.add_parser("background", parents=[common], help="remove or replace background")
    b.add_argument("--replace", help="new background; leave out to remove it")
    sub.add_parser("combine", parents=[common], help="mix 2 to 14 images")
    r = sub.add_parser("relight", parents=[common], help="same scene, new time of day")
    r.add_argument("--when", required=True, help='e.g. "sunset", "night with stars"')
    c = sub.add_parser("cutout", parents=[common], help="one element on transparent PNG")
    c.add_argument("--element", required=True, help='e.g. "the woman in the red coat"')
    l = sub.add_parser("layers", parents=[common], help="split a photo into depth layers")
    l.add_argument("--count", type=int, default=4, help="total layers, 3 to 6 (default 4)")
    l.add_argument("--names", help='back-to-front names, e.g. "trees,dog,flowers"')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    try:
        request, stem = plan(args)
        if args.dry_run:
            print(json.dumps(redact(request), indent=2))
            return 0
        interaction = call_api(request)
        images = collect_images(interaction)
        if not images:
            text = _get(interaction, "output_text") or ""
            print("The model returned no image.", file=sys.stderr)
            if text:
                print(f"Model text: {text}", file=sys.stderr)
            return 2
        for path in save_images(images, args.out, args.outdir, stem):
            print(f"Saved {path}")
        print(f"Interaction id (use with --previous): {_get(interaction, 'id')}")
        return 0
    except UserError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    except Exception as err:  # API errors: show the message, never the key
        print(f"API error: {type(err).__name__}: {err}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
