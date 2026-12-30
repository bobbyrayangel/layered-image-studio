# Layered Image Studio: buyer guide

Dec 29, 2026 · Bobby Angel

## What it does

Layered Image Studio is a Claude skill that makes and edits images with Google’s Gemini Nano Banana 3 model (`gemini-nano-banana-3`), and turns one photo into depth layers for a 2.5D parallax effect. You talk to Claude in plain words, and Claude runs the skill’s Python scripts for you.

| Task | What you get |
| --- | --- |
| Generate | A new image from a text prompt, optional transparent background |
| Edit | One image changed by a text instruction |
| Style | The same picture redrawn in a new style |
| Background | Background removed (transparent PNG) or replaced |
| Combine | One new image made from 2 to 14 input images |
| Relight | The same scene at another time of day, for an image series |
| Cutout | One element kept on a transparent canvas |
| Layers | One photo split into a filled backdrop plus transparent layers |
| Depth stack | Layers stacked into a still, a GIF, an MP4 or a small web page that moves with mouse and scroll |

The depth stack step runs on your computer and costs nothing. Every other task calls Google and costs money on your own Google account.

This product is not made, sold or endorsed by Google.

## Setup

You need Python 3.10 or newer, Claude Code (or another Claude setup that can run Python on your computer with internet access), and your own paid Gemini API key. You must be 18 or older to use Google’s Gemini API.

1. **Get a key.** Sign in at [Google AI Studio](https://aistudio.google.com/apikey), make an API key, and turn on billing for its project. Nano Banana 3 is paid tier only, so a free key fails.
2. **Set a spend limit.** In your Google Cloud billing settings, set a budget alert before your first big job.
3. **Install the libraries.** Unzip the package, open a terminal in the `layered-image-studio` folder and run the command below.
4. **Set the key in your terminal.** Never put the key in a file that you share, and never paste it into a chat.
5. **Add the skill to Claude.** Claude Code: copy the `layered-image-studio` folder to `~/.claude/skills/`. Claude app: in Settings, find Skills and upload `layered-image-studio.zip` (menu names change, so check Anthropic’s help pages). The scripts call Google from the computer that runs them, so Claude Code on your own computer is the setup the code is written for.
6. **Test with no cost.** Run the dry-run command below. It prints the request and calls nothing.

```
python3 -m pip install -r requirements.txt
```

```
export GEMINI_API_KEY="your-key"
```

Windows PowerShell uses `$env:GEMINI_API_KEY="your-key"` instead.

```
python3 scripts/nb3.py generate --prompt "a red cube on a white table" --dry-run
```

## Example prompts

Say these to Claude. Claude picks the command. Tell Claude what to keep, not only what to change.

1. “Make a 16:9 hero image of a sunny bakery counter with fresh bread, 2K.”
2. “Edit shop.jpg: remove the power lines and the parked van. Change nothing else.”
3. “Remove the background from sneaker.jpg and give me a transparent PNG.”
4. “Put sneaker.jpg on a clean marble counter in soft morning light.”
5. “Redraw team-photo.jpg as a 1950s travel poster.”
6. “Combine person.png and jacket.png: show the person wearing the jacket, studio light.”
7. “Make lake.jpg at dawn, sunset and night, all from the same original.”
8. “Split street.jpg into layers: buildings, cyclist, lamp post. Then make a parallax GIF and a web page version.”

The matching command for each task is in SKILL.md, if you want to run the scripts yourself.

## Slice and stack for depth

Depth comes from layers that move at different speeds: far layers move a little, near layers move a lot. The model makes the layers; the free `depth_stack.py` script moves them.

1. **Slice.** Ask for a backdrop plus 2 to 5 named layers, back to front. Prompt: “Split street.jpg into layers: buildings, cyclist, lamp post.” The model returns Layer 0 as an opaque backdrop with the hidden areas filled in, and each other layer as a transparent PNG on the full canvas.
2. **Check every layer.** Open each file. Confirm the order is back to front, the backdrop has no ghost of the removed objects, and the edges are clean. The response order is not guaranteed, so rename files if needed.
3. **Fix a bad layer by itself.** Prompt: “Cut out only the cyclist from street.jpg on a transparent background, same position and size.” For a bad backdrop: “Remove the cyclist and the lamp post from street.jpg and fill in the street behind them. Change nothing else.”
4. **Stack.** Prompt: “Stack the layers into a still, a sway GIF and an MP4 with light depth blur.” Motion choices are sway, orbit and push (slow zoom).
5. **Put it on a website.** Prompt: “Make the layers into a web page.” You get a folder with `index.html` and WebP layers. The layers follow the mouse and the page scroll, and stay still for visitors who turn on reduced motion.

**Two web looks you can build with this skill**

- **Floating-object hero:** one cut-out product in the middle, a big title behind it, and cut-out props floating in front and behind on a flat color. Make the product with background removal and each prop with a transparent generate. Place small props in your site builder, because `depth_stack.py` needs full-canvas layers and stretches small ones.
- **Time-of-day background:** one scene made at dawn, day, sunset and night with the relight task, then faded from one to the next as the visitor scrolls. Make every version from the same original so nothing moves between them.

**What the model does well and badly**

- Google’s guide says transparent PNG output is native, with full alpha from 0 to 255. You do not need a separate cut-out tool.
- Hair, fur, glass and smoke edges can come out rough or with a light halo. Raise the trim (`--erode`) and softening (`--feather`) settings, or redo that layer.
- Filled-in areas behind removed objects are invented. A second call can fill them differently, so make the backdrop once and keep it.
- Big movement shows the trick: stretched edges and empty gaps. Keep side movement near the default of 3% of the width.

## Costs

One 1K image from Nano Banana 3 costs about 3.4 US cents; Google bills you directly, and this skill adds no fee. Prices are from [Google’s Gemini API pricing page](https://aistudio.google.com/docs/pricing), read on 2026-12-29. Google can change them.

| Output size | Standard price per image (USD) | Batch price per image (USD) |
| --- | --- | --- |
| 1K (default) | 0.0336 | 0.0168 |
| 2K | 0.0504 | 0.0252 |
| 4K | 0.113 | 0.0567 |
| 8K | 0.3402 | 0.1701 |

Input images and the model’s thinking add a small token cost: $1.50 per million input tokens and $7.50 per million thinking and text tokens. This skill does not use the batch API yet. A layer split asks for high thinking and returns several images, so it costs more than one edit. There is no free tier for this model.

## Limits and rules

- **Your key, your account.** The skill reads the key only from `GEMINI_API_KEY` and never prints or saves it. All charges and account rules are between you and Google.
- **Age and region.** Google’s terms require users to be 18 or older and in a region where the Gemini API is available.
- **Your rights.** Use only images you own or may use. Google’s [Generative AI Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy) forbids non-consensual intimate images, impersonating a person in order to deceive, scams, and claiming AI images were made only by a human.
- **Watermark.** Google says every generated image carries an invisible SynthID watermark. Do not try to remove it.
- **Refusals.** The model can refuse a prompt or return no image. The script shows any text the model sends back.
- **Inputs.** Up to 14 input images per request. Google lists up to 10 object images and 4 character images for its Flash image models.
- **Data use.** On the paid tier, [Google’s terms](https://ai.google.dev/gemini-api/terms) say it does not use your prompts to improve its products, but logs them for a limited time to detect misuse.
- **Not used yet.** Hard-mask editing, SVG layering, upscaling and depth maps exist in Google’s API, but this version of the skill does not call them.

## Sources

Read on 2026-12-29:

- [Nano Banana 3 developer guide](https://aistudio.google.com/learn/nano-banana-3-developer-guide)
- [Gemini API pricing](https://aistudio.google.com/docs/pricing)
- [Gemini API Additional Terms of Service](https://ai.google.dev/gemini-api/terms)
- [Generative AI Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy)
- [Nano Banana image generation docs](https://aistudio.google.com/docs/image-generation)
