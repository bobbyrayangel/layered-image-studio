---
name: layered-image-studio
description: Edit, generate and restyle images with Google's Gemini Nano Banana 3 image model, remove or replace backgrounds, combine up to 14 images, make same-scene series (dawn, day, sunset, night), and slice one photo into transparent depth layers that stack into a 2.5D parallax animation (GIF, MP4 or a web page). Use when the user asks to make, edit, restyle, cut out, layer, or add depth or parallax to an image. Needs the user's own paid-tier GEMINI_API_KEY.
---

# Layered Image Studio

This skill runs two Python scripts in `scripts/`:

- `nb3.py` calls Google's Gemini API (model `gemini-nano-banana-3`). Each call costs the user money on their own Google account.
- `depth_stack.py` runs only on the local computer. It stacks layers and makes a parallax still, GIF or MP4. It costs nothing.

## Before the first call

1. Check that `GEMINI_API_KEY` is set: `test -n "$GEMINI_API_KEY" && echo set`. Never print, echo, log or save the key itself. If it is not set, tell the user to make a paid-tier key at https://aistudio.google.com/apikey and set it. Do not ask them to paste the key into the chat.
2. Check the library: `python3 -c "import google.genai, PIL"`. If it fails, run `python3 -m pip install -r requirements.txt` from the skill folder, after the user says yes.
3. Tell the user the cost before a large job. From Google's pricing page (read 2026-12-29, per output image, standard rate): 1K $0.0336, 2K $0.0504, 4K $0.113, 8K $0.3402. Prices change; the buyer guide links the page.
4. Run any command with `--dry-run` first if you are unsure. It prints the request and makes no call.

All commands: `python3 scripts/nb3.py <command> [options]`. Common options: `--out file.png`, `--outdir folder`, `--aspect 16:9`, `--size 1K|2K|4K|8K` (1K default, cheapest), `--previous <interaction id>` to keep editing the last result.

## Tasks

**Generate a new image**
`nb3.py generate --prompt "..." --aspect 16:9 --size 2K --out hero.png`
Add `--transparent` for a sticker, logo or icon on a clear background. Do not write "checkerboard" or "white background" in a transparent prompt.

**Edit one image**
`nb3.py edit --image photo.jpg --prompt "Remove the power lines. Change nothing else." --out fixed.png`
Say what to keep as well as what to change.

**Change the style**
`nb3.py style --image photo.jpg --style "a 1950s travel poster" --out poster.png`

**Remove or replace the background**
Remove (transparent PNG): `nb3.py background --image product.jpg --out product-cutout.png`
Replace: `nb3.py background --image product.jpg --replace "a marble kitchen counter in soft morning light" --out product-kitchen.png`

**Combine several images (2 to 14)**
`nb3.py combine --image person.png --image jacket.png --prompt "Show the person from image 1 wearing the jacket from image 2, studio light" --out tryon.png`
Google's docs list up to 10 object images and up to 4 character images.

**Same scene, new time of day (image series)**
`nb3.py relight --image lake.jpg --when "sunset with an orange sky" --out lake-sunset.png`
Make every version from the same original, not from the last output, so the scene stays the same. Open all of them side by side and check that nothing moved. Websites use a series like this as a full-screen background that fades from one time to the next as the visitor scrolls.

**Slice and stack for depth (2.5D parallax)**
1. Split the photo: `nb3.py layers --image street.jpg --names "buildings,cyclist,lamp post" --outdir layers --size 2K`
   This asks for one opaque backdrop (Layer 0, with the hidden areas filled in) plus one transparent layer per name, back to front. Files save as `layers/layer_0.png`, `layer_1.png`, ...
2. Open every layer and check it. Confirm the order is back to front, the backdrop has no ghost of the removed objects, and the edges are clean. Layer order in the response is not guaranteed; rename the files if it is wrong.
3. If a layer is bad, make it again by itself: `nb3.py cutout --image street.jpg --element "the cyclist" --out layers/layer_2.png`. For a bad backdrop: `nb3.py edit --image street.jpg --prompt "Remove the cyclist and the lamp post and fill in the street behind them naturally. Change nothing else." --out layers/layer_0.png`
4. Stack: `python3 scripts/depth_stack.py layers/layer_0.png layers/layer_1.png layers/layer_2.png layers/layer_3.png --still stack.png --gif parallax.gif --mp4 parallax.mp4 --motion sway --blur 3`
   Options: `--motion sway|orbit|push`, `--amount` (side shift, default 0.03 of width), `--depths 0,0.4,0.7,1` (0 far, 1 near), `--blur` (depth-of-field), `--focus` (depth that stays sharp), `--erode` and `--feather` (edge cleanup), `--frames`, `--fps`.
   MP4 needs `imageio` and `imageio-ffmpeg`.
5. For a website: `python3 scripts/depth_stack.py layers/*.png --html web-hero` makes a folder with `index.html` and WebP layers. The layers move with the mouse and with page scroll, and they stay still for visitors who set "reduce motion". Copy the folder to the site, or give the code to the site builder.

**Floating-object hero (product sites)**
A common web look: one cut-out product in the middle, a big title behind it, and cut-out ingredients or props that float at different depths in front of and behind it, on a flat color. To make the parts:
1. Product: `nb3.py background --image product.jpg --out product.png`
2. Each prop, one file each: `nb3.py generate --transparent --prompt "a single fresh lime wedge, studio light, sharp focus" --out lime.png`. Make a blurred copy for the far props with `--prompt "... soft focus, slightly blurred"`.
3. Stack them in this order: color backdrop, far props, title text (as real web text, not in the image), product, near props. Far items move least, near items most.
4. `depth_stack.py` needs every layer at full canvas size. Props made one by one are small images, so place them on the page with the site builder, or first put each prop on a transparent canvas the size of the backdrop in an image editor. Do not pass small props straight to `depth_stack.py`: it stretches them to the canvas.

## Rules

- Use only images the user has the right to use. Refuse to make intimate images of real people, to impersonate a real person in order to deceive, or to make fake documents or records. Google's Generative AI Prohibited Use Policy forbids these.
- Google says every generated image carries an invisible SynthID watermark. Do not try to remove it, and do not tell the user an output is made by a human.
- Tell the user the model can return no image (safety block or refusal). Show the model's text if it gives one.
- Report each saved file path. Do not claim a result looks good without opening it.

## Known limits (tell the user when it matters)

- The model is paid-tier only. A free-tier key fails.
- Fine edges (hair, fur, glass, smoke) can come out rough or with a halo. Increase `--erode` and `--feather` in `depth_stack.py`, or redo the cutout.
- Filled-in areas behind removed objects are invented by the model. They may not match from one call to the next, so make the backdrop in one call and keep it.
- Parallax is a 2.5D trick. Large `--amount` values show stretched or missing areas at layer edges.
- Hard-mask editing, SVG layering, upscaling and depth maps exist in Google's API but this skill does not use them yet.
