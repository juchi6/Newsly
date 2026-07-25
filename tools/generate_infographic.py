"""Generate an on-brand illustrative infographic image via Gemini's Nano Banana model.

IMPORTANT — this tool is for CONCEPTUAL / ILLUSTRATIVE visuals only. AI image models
can misdraw digits, bar heights, or axis labels. Any figure that must be exactly
right belongs in a stat_tile (plain HTML/CSS block), never baked into a generated
image. See workflows/create_newsletter.md for the rule on when to use which.

Usage:
    python tools/generate_infographic.py --prompt "three icons: solar, wind, hydro" --out .tmp/infographic_1.png

Importable:
    from tools.generate_infographic import generate_infographic
    path = generate_infographic("three icons: solar, wind, hydro")
"""
import argparse
import json
from pathlib import Path

from google import genai

try:
    from tools.common import require_env, tmp_dir, brand_dir
except ImportError:
    from common import require_env, tmp_dir, brand_dir

DEFAULT_MODEL = "gemini-2.5-flash-image"
# Swap to "gemini-3-pro-image-preview" ("Nano Banana Pro") if in-image text/number
# legibility is weak with the flash model — higher cost/latency, much better text rendering.


def _brand_context():
    brand_path = brand_dir() / "brand.json"
    brand = json.loads(brand_path.read_text(encoding="utf-8"))
    colors = brand["colors"]
    return (
        f"Brand: {brand['name']} — \"{brand['tagline']}\". "
        f"Visual style: {brand['style']}. "
        f"Color palette to use: primary purple {colors['primary']}, pink accent {colors['pink']}, "
        f"light purple {colors['lightPurple']}, light pink {colors['lightPink']}, "
        f"ink/text {colors['ink']}, on a white or very light background. "
        "Rounded, soft, friendly shapes with subtle gradients and soft shadows — no sharp "
        "edges, no photorealism. Simple, clean, modern icon/illustration style, consistent "
        "stroke weight, matching a claymorphism aesthetic."
    )


def generate_infographic(prompt_brief, data_summary=None, out_path=None, model=DEFAULT_MODEL):
    """Generate one on-brand infographic PNG and return its path.

    prompt_brief: what the image should convey (concept/illustration, not a precision chart).
    data_summary: optional short string of figures to render AS TEXT in the image (e.g.
        "label reads: '42% growth'"). Always spot-check legibility/accuracy before use —
        never trust this path for data that must be pixel-perfect.
    out_path: destination PNG path; defaults to .tmp/infographic.png
    model: Gemini image model id; see DEFAULT_MODEL note above for the Pro fallback.
    """
    api_key = require_env("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)

    prompt_parts = [_brand_context(), prompt_brief]
    if data_summary:
        prompt_parts.append(f"Include this exact text/labels in the image: {data_summary}")
    full_prompt = "\n\n".join(prompt_parts)

    response = client.models.generate_content(model=model, contents=[full_prompt])

    image_bytes = None
    for part in response.candidates[0].content.parts:
        if getattr(part, "inline_data", None) is not None:
            image_bytes = part.inline_data.data
            break

    if image_bytes is None:
        raise RuntimeError(
            "Nano Banana returned no image data for this prompt — try rewording it or "
            "switch to model='gemini-3-pro-image-preview'"
        )

    out_path = Path(out_path) if out_path else tmp_dir() / "infographic.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(image_bytes)
    return str(out_path)


def main():
    parser = argparse.ArgumentParser(description="Generate an on-brand infographic via Nano Banana")
    parser.add_argument("--prompt", required=True, help="What the infographic should depict")
    parser.add_argument("--data", default=None, help="Exact text/labels to include, if any")
    parser.add_argument("--out", default=None, help="Output PNG path (default .tmp/infographic.png)")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    path = generate_infographic(args.prompt, data_summary=args.data, out_path=args.out, model=args.model)
    print(f"Saved infographic to {path}")


if __name__ == "__main__":
    main()
