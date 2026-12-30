# Layered Image Studio

A Claude skill that edits and makes images with Google's Gemini Nano Banana 3
model (`gemini-nano-banana-3`), and slices one photo into depth layers that stack
into a 2.5D parallax still, GIF, MP4 or web page.

This product is not made, sold or endorsed by Google. "Gemini" and "Nano Banana"
are Google's names for its own products.

## What is in this repo
- `layered-image-studio/`: the skill itself (`SKILL.md`, `scripts/nb3.py`,
  `scripts/depth_stack.py`, `requirements.txt`, `BUYER-GUIDE.md`, `README.md`).
- `tests/test_scripts.py`: offline tests. They make no API calls.
- `LICENSE.txt`: the license. This is **not** open-source code. Read the license
  before you use or share it.

## What you need
- Python 3.10 or newer.
- **Your own Google Gemini API key on the paid tier.** Nano Banana 3 has no free
  tier. Google bills you for each image. This repo contains no key.
- You must be 18 or older to use Google's Gemini API.

## Set up
1. `cd layered-image-studio`
2. `python3 -m pip install -r requirements.txt`
3. Set your key in the terminal, never in a file you share:
   `export GEMINI_API_KEY="your-key"`
   (Windows PowerShell: `$env:GEMINI_API_KEY="your-key"`).
4. Add the skill to Claude:
   - Claude Code: copy the `layered-image-studio` folder to `~/.claude/skills/`.
   - Claude app: make a zip of only the `layered-image-studio` folder, then upload
     it in the Skills part of your settings.
   The image calls run Python on your computer, so Claude needs a setup that can
   run Python with internet access and your key.

## Try it without cost
`python3 layered-image-studio/scripts/nb3.py generate --prompt "a red cube" --dry-run`
prints the request and calls nothing.

## Run the tests
`python3 -m pip install pytest` then `python3 -m pytest tests`

See `layered-image-studio/README.md` and `layered-image-studio/BUYER-GUIDE.md` for
all commands, costs and limits.
