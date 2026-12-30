#!/usr/bin/env python3
"""Stack image layers to make depth: a still composite and a parallax animation.

Give the layers from back to front. The first layer is the backdrop.
This script runs on your computer only. It calls no API and costs nothing.

Examples:
  python3 depth_stack.py layer_0.png layer_1.png layer_2.png layer_3.png \
      --still stack.png --gif parallax.gif
  python3 depth_stack.py layers/*.png --mp4 parallax.mp4 --motion orbit --blur 4
  python3 depth_stack.py layers/*.png --html web-hero   (a folder with index.html)
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

try:
    from PIL import Image, ImageFilter
except ImportError:  # pragma: no cover
    sys.exit("Pillow is missing. Run: python3 -m pip install -r requirements.txt")

ALPHA_FLOOR = 16  # Google's guide: treat alpha below 16 as empty.


def load_layers(paths: list[str]) -> list[Image.Image]:
    if len(paths) < 2:
        sys.exit("Give at least 2 layers: a backdrop and one foreground layer.")
    layers: list[Image.Image] = []
    size = None
    for raw in paths:
        p = Path(raw).expanduser()
        if not p.is_file():
            sys.exit(f"Layer not found: {p}")
        img = Image.open(p).convert("RGBA")
        if size is None:
            size = img.size
        elif img.size != size:
            print(f"Warning: {p.name} is {img.size}, backdrop is {size}. "
                  "Resizing it, so it may not line up.", file=sys.stderr)
            img = img.resize(size, Image.LANCZOS)
        layers.append(img)
    return layers


def clean_alpha(img: Image.Image, erode: int, feather: float) -> Image.Image:
    """Drop faint pixels, shrink the edge to cut halos, soften the edge."""
    r, g, b, a = img.split()
    a = a.point(lambda v: 0 if v < ALPHA_FLOOR else v)
    if erode > 0:
        a = a.filter(ImageFilter.MinFilter(erode * 2 + 1))
    if feather > 0:
        a = a.filter(ImageFilter.GaussianBlur(feather))
    return Image.merge("RGBA", (r, g, b, a))


def depths_for(count: int, given: str | None) -> list[float]:
    if given:
        values = [float(v) for v in given.split(",")]
        if len(values) != count:
            sys.exit(f"--depths has {len(values)} values; there are {count} layers.")
        return values
    # 0.0 = far (backdrop), 1.0 = nearest layer.
    return [i / (count - 1) for i in range(count)]


def place(layer: Image.Image, canvas: tuple[int, int], dx: float, dy: float,
          scale: float) -> Image.Image:
    w, h = canvas
    lw, lh = max(1, round(w * scale)), max(1, round(h * scale))
    resized = layer.resize((lw, lh), Image.BICUBIC) if (lw, lh) != layer.size else layer
    out = Image.new("RGBA", canvas, (0, 0, 0, 0))
    x = round((w - lw) / 2 + dx)
    y = round((h - lh) / 2 + dy)
    out.paste(resized, (x, y), resized)
    return out


def blur_for(depth: float, focus: float, strength: float) -> float:
    return abs(depth - focus) * strength


def compose(layers, depths, args, t: float) -> Image.Image:
    """One frame. t runs 0..1 over the loop."""
    w, h = layers[0].size
    angle = 2 * math.pi * t
    if args.motion == "sway":
        mx, my = math.sin(angle), 0.0
    elif args.motion == "orbit":
        mx, my = math.sin(angle), math.cos(angle) * 0.6
    else:  # push: slow zoom in and out, no side motion
        mx, my = 0.0, 0.0
    zoom_wave = (1 - math.cos(angle)) / 2 if args.motion == "push" else 0.0
    frame = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    for layer, depth, blurred in zip(layers, depths, args._blurred):
        shift = args.amount * w * depth
        scale = 1 + args.overscan + args.zoom * depth * zoom_wave
        frame.alpha_composite(place(blurred, (w, h), mx * shift, my * shift, scale))
    return frame.convert("RGB")


def build_blurred(layers, depths, args) -> list[Image.Image]:
    out = []
    for layer, depth in zip(layers, depths):
        radius = blur_for(depth, args.focus, args.blur)
        out.append(layer.filter(ImageFilter.GaussianBlur(radius)) if radius > 0.05 else layer)
    return out


HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Depth layers</title>
<style>
  html, body {{ margin: 0; background: #111; }}
  .depth {{ position: relative; width: 100%; aspect-ratio: {w} / {h};
           overflow: hidden; max-height: 100vh; }}
  .depth img {{ position: absolute; inset: 0; width: 100%; height: 100%;
               object-fit: cover; will-change: transform;
               transform: scale({scale}); pointer-events: none; }}
</style>
</head>
<body>
<section class="depth" aria-label="Layered picture">
{images}
</section>
<script>
// Each layer moves by its depth: 0 = far (moves least), 1 = near (moves most).
(() => {{
  const box = document.querySelector('.depth');
  const layers = [...box.querySelectorAll('img')];
  const amount = {amount};   // share of the width the nearest layer can move
  const scrollAmount = {scroll};
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let tx = 0, ty = 0, x = 0, y = 0;
  box.addEventListener('pointermove', e => {{
    const r = box.getBoundingClientRect();
    tx = ((e.clientX - r.left) / r.width - 0.5) * 2;
    ty = ((e.clientY - r.top) / r.height - 0.5) * 2;
  }});
  box.addEventListener('pointerleave', () => {{ tx = 0; ty = 0; }});
  function frame() {{
    x += (tx - x) * 0.08; y += (ty - y) * 0.08;
    const r = box.getBoundingClientRect();
    const s = Math.max(-1, Math.min(1, -r.top / Math.max(1, r.height)));
    for (const img of layers) {{
      const d = parseFloat(img.dataset.depth);
      const px = still ? 0 : -x * d * amount * r.width;
      const py = still ? 0 : (-y * d * amount * 0.6 + s * d * scrollAmount) * r.height;
      img.style.transform = `translate3d(${{px}}px, ${{py}}px, 0) scale({scale})`;
    }}
    requestAnimationFrame(frame);
  }}
  requestAnimationFrame(frame);
}})();
</script>
</body>
</html>
"""


def export_html(layers, depths, args, folder: str) -> Path:
    out = Path(folder).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    tags = []
    for n, (layer, depth) in enumerate(zip(layers, depths)):
        name = f"layer_{n}.webp"
        layer.save(out / name, "WEBP", quality=90, method=6)
        radius = blur_for(depth, args.focus, args.blur)
        style = f' style="filter: blur({radius:.1f}px)"' if radius > 0.05 else ""
        alt = ' alt=""' if n else ' alt="Background"'
        tags.append(f'  <img src="{name}" data-depth="{depth:.3f}"{alt}{style}>')
    w, h = layers[0].size
    page = HTML_PAGE.format(w=w, h=h, images="\n".join(tags), amount=args.amount,
                            scroll=args.scroll, scale=round(1 + args.overscan, 3))
    (out / "index.html").write_text(page, encoding="utf-8")
    return out / "index.html"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Stack layers for a 2.5D depth effect.")
    ap.add_argument("layers", nargs="+", help="layer PNGs, back to front")
    ap.add_argument("--depths", help="comma list 0..1 per layer (0 far, 1 near)")
    ap.add_argument("--amount", type=float, default=0.03,
                    help="max side shift of the nearest layer, as part of width (0.03)")
    ap.add_argument("--overscan", type=float, default=0.06,
                    help="extra scale on every layer so edges never show (0.06)")
    ap.add_argument("--zoom", type=float, default=0.08, help="extra zoom for push motion")
    ap.add_argument("--motion", choices=["sway", "orbit", "push"], default="sway")
    ap.add_argument("--blur", type=float, default=0.0,
                    help="depth-of-field blur strength in pixels (0 = off)")
    ap.add_argument("--focus", type=float, default=None,
                    help="depth that stays sharp, 0..1 (default: second-nearest layer)")
    ap.add_argument("--erode", type=int, default=1, help="pixels to trim from edges (1)")
    ap.add_argument("--feather", type=float, default=0.8, help="edge softening radius (0.8)")
    ap.add_argument("--frames", type=int, default=48)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--max-width", type=int, default=1280,
                    help="downscale for the animation to keep files small (1280)")
    ap.add_argument("--still", help="save the flat stacked image (PNG)")
    ap.add_argument("--gif", help="save a looping GIF")
    ap.add_argument("--mp4", help="save an MP4 (needs imageio and imageio-ffmpeg)")
    ap.add_argument("--html", help="folder for a web page: layers move with mouse and scroll")
    ap.add_argument("--scroll", type=float, default=0.08,
                    help="web page only: how far the nearest layer moves on scroll (0.08)")
    args = ap.parse_args(argv)

    if not (args.still or args.gif or args.mp4 or args.html):
        ap.error("Choose at least one output: --still, --gif, --mp4 or --html.")
    if args.frames < 2 or args.fps < 1:
        ap.error("--frames must be 2 or more and --fps 1 or more.")

    layers = load_layers(args.layers)
    if args.max_width and layers[0].width > args.max_width and (args.gif or args.mp4 or args.html):
        ratio = args.max_width / layers[0].width
        size = (args.max_width, round(layers[0].height * ratio))
        layers = [l.resize(size, Image.LANCZOS) for l in layers]
    # Backdrop stays opaque; only foreground layers get edge cleanup.
    layers = [layers[0].copy()] + [clean_alpha(l, args.erode, args.feather) for l in layers[1:]]
    depths = depths_for(len(layers), args.depths)
    if args.focus is None:
        args.focus = depths[-2] if len(depths) > 2 else depths[-1]
    args._blurred = build_blurred(layers, depths, args)

    if args.html:
        print(f"Saved {export_html(layers, depths, args, args.html)}")

    if args.still:
        still_args = argparse.Namespace(**vars(args))
        still_args.overscan = 0.0
        compose(layers, depths, still_args, 0.0).save(args.still)
        print(f"Saved {args.still}")

    if args.gif or args.mp4:
        frames = [compose(layers, depths, args, i / args.frames) for i in range(args.frames)]
        if args.gif:
            frames[0].save(args.gif, save_all=True, append_images=frames[1:],
                           duration=round(1000 / args.fps), loop=0, optimize=True)
            print(f"Saved {args.gif} ({len(frames)} frames)")
        if args.mp4:
            try:
                import imageio.v2 as imageio
                import numpy as np
            except ImportError:
                print("MP4 skipped: run python3 -m pip install imageio imageio-ffmpeg numpy",
                      file=sys.stderr)
                return 1
            even = [f.crop((0, 0, f.width - f.width % 2, f.height - f.height % 2))
                    for f in frames]
            imageio.mimsave(args.mp4, [np.asarray(f) for f in even], fps=args.fps,
                            codec="libx264", quality=8, macro_block_size=1)
            print(f"Saved {args.mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
