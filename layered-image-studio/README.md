# Layered Image Studio

A Claude skill that edits and makes images with Google's Gemini Nano Banana 3 model
(`gemini-nano-banana-3`), and turns one photo into depth layers for a 2.5D parallax
still, GIF, MP4 or web page.

This product is not made, sold or endorsed by Google. "Gemini" and "Nano Banana"
are Google's names for its own products.

## What you need
- Python 3.10 or newer.
- Your own Google Gemini API key on the paid tier. Nano Banana 3 does not work on
  the free tier. You pay Google for each image. This skill contains no key.
- You must be 18 or older to use Google's Gemini API (Google's terms).

## Install
1. `python3 -m pip install -r requirements.txt`
2. Set your key in the terminal: `export GEMINI_API_KEY="your-key"`
   (Windows PowerShell: `$env:GEMINI_API_KEY="your-key"`). Do not put the key in
   any file you share.
3. Add the skill to Claude:
   - Claude app: in Settings, find the Skills section and upload `layered-image-studio.zip`
     (menu names change; Anthropic's help pages show the current place).
   - Claude Code: copy the `layered-image-studio` folder to `~/.claude/skills/`.
   The image calls run on your computer, so use Claude Code or another Claude
   setup that can run Python with internet access and your key.

## Try it without cost
`python3 scripts/nb3.py generate --prompt "a red cube" --dry-run`
prints the request and calls nothing.

## Commands
See SKILL.md. Short list: generate, edit, style, background, combine, cutout,
layers, relight (nb3.py), and depth_stack.py for the depth effect.

## Your responsibility
Use only images you have the right to use. Follow Google's Generative AI
Prohibited Use Policy: no intimate images of real people without consent, no
impersonation to deceive, no fake records. Google adds an invisible SynthID
watermark to generated images.
