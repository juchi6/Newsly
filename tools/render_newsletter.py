"""Render a newsletter content JSON into two purpose-built HTML variants.

  standalone -> output/newsletter_<slug>_<date>.html
                A real, modern one-page website: sticky nav with tabs that smooth-scroll
                to sections and highlight as you scroll (vanilla JS IntersectionObserver),
                grid/hover/backdrop-filter CSS. Logo/infographic images are embedded as
                base64 data URIs so the file is fully self-contained. Not run through
                premailer -- there's no email client to accommodate here.
  email      -> .tmp/newsletter_email_<slug>.html
                A plain table-based, premailer-inlined layout with no JS -- email clients
                strip both, so this is a deliberately simpler, different template, not
                just a re-skinned version of the standalone page. Images are left as
                cid: references for tools/send_email.py to attach inline (keeps the
                message body small -- Gmail clips messages over ~102KB).

Usage:
    python tools/render_newsletter.py --content-file .tmp/content_topic.json --mode both

Importable:
    from tools.render_newsletter import render_newsletter
    paths = render_newsletter(content_dict, mode="both")
"""
import argparse
import base64
import datetime
import json
import logging
import os
from pathlib import Path

import cssutils
import premailer
from jinja2 import Environment, FileSystemLoader

# cssutils' CSS2.1 validator logs spurious errors for valid CSS3 (gradients,
# font-display, etc.) that premailer still inlines correctly regardless -- quiet it.
cssutils.log.setLevel(logging.CRITICAL)

try:
    from tools.common import REPO_ROOT, brand_dir, load_env, output_dir, slugify, tmp_dir
except ImportError:
    from common import REPO_ROOT, brand_dir, load_env, output_dir, slugify, tmp_dir

TOOLS_DIR = Path(__file__).resolve().parent
WEB_TEMPLATE = "templates/newsletter_web.html.jinja"
EMAIL_TEMPLATE = "templates/newsletter.html.jinja"


def _load_brand():
    return json.loads((brand_dir() / "brand.json").read_text(encoding="utf-8"))


def _b64_data_uri(path):
    data = Path(path).read_bytes()
    return f"data:image/png;base64,{base64.b64encode(data).decode('ascii')}"


def _build_env():
    return Environment(loader=FileSystemLoader(str(TOOLS_DIR)), autoescape=False)


def _render_variant(content, brand, mode):
    env = _build_env()

    logo_path = REPO_ROOT / brand["logoPath"]
    infographics = content.get("infographics", [])

    physical_address = os.environ.get("NEWSLETTER_PHYSICAL_ADDRESS", "")
    unsubscribe_email = os.environ.get("RESEND_FROM_EMAIL", "")

    if mode == "standalone":
        template = env.get_template(WEB_TEMPLATE)
        logo_src = _b64_data_uri(logo_path)
        image_src_map = {img["id"]: _b64_data_uri(img["path"]) for img in infographics}
        google_fonts_url = brand["fonts"].get("googleFontsUrl")
        # Read at render time (not import time) so a .env change is picked up on the next
        # render without restarting anything -- must match archive_server.py's own port.
        archive_port = int(os.environ.get("ARCHIVE_SERVER_PORT") or 8765)
        html = template.render(
            content=content, brand=brand, logo_src=logo_src, image_src_map=image_src_map,
            google_fonts_url=google_fonts_url, physical_address=physical_address,
            unsubscribe_email=unsubscribe_email, archive_port=archive_port,
        )
        return html  # real webpage -- no premailer, JS/hover/grid must survive as-is

    if mode == "email":
        template = env.get_template(EMAIL_TEMPLATE)
        logo_src = "cid:brand_logo"
        image_src_map = {img["id"]: f"cid:{img['id']}" for img in infographics}
        html = template.render(
            content=content, brand=brand, logo_src=logo_src, image_src_map=image_src_map,
            google_fonts_url=None, physical_address=physical_address,
            unsubscribe_email=unsubscribe_email,
        )
        return premailer.transform(html, keep_style_tags=True, remove_classes=False)

    raise ValueError(f"Unknown mode: {mode}")


def render_newsletter(content, mode="both"):
    """Render the newsletter content dict into HTML file(s).

    Returns {"standalone": path|None, "email": path|None} depending on mode.
    """
    load_env()
    brand = _load_brand()
    slug = slugify(content.get("title") or content.get("subject") or "newsletter")
    # content["date"] is the human-readable display date shown in the newsletter body;
    # the filename always uses today's ISO date regardless of that display format.
    file_date = datetime.date.today().isoformat()

    results = {"standalone": None, "email": None}

    if mode in ("standalone", "both"):
        html = _render_variant(content, brand, "standalone")
        out_path = output_dir() / f"newsletter_{slug}_{file_date}.html"
        out_path.write_text(html, encoding="utf-8")
        results["standalone"] = str(out_path)

    if mode in ("email", "both"):
        html = _render_variant(content, brand, "email")
        out_path = tmp_dir() / f"newsletter_email_{slug}.html"
        out_path.write_text(html, encoding="utf-8")
        results["email"] = str(out_path)

    return results


def main():
    parser = argparse.ArgumentParser(description="Render newsletter content into branded HTML")
    parser.add_argument("--content-file", required=True)
    parser.add_argument("--mode", choices=["standalone", "email", "both"], default="both")
    args = parser.parse_args()

    content = json.loads(Path(args.content_file).read_text(encoding="utf-8"))
    results = render_newsletter(content, mode=args.mode)
    for key, path in results.items():
        if path:
            print(f"{key}: {path}")


if __name__ == "__main__":
    main()
