"""Shared helpers used by every tools/*.py script: env loading, slugs, paths."""
import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
_ENV_LOADED = False


def load_env():
    global _ENV_LOADED
    if not _ENV_LOADED:
        load_dotenv(REPO_ROOT / ".env")
        _ENV_LOADED = True


def require_env(name):
    load_env()
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name} (set it in .env)")
    return value


def slugify(text, max_len=40):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len] or "untitled"


def timestamp():
    return time.strftime("%Y%m%d-%H%M%S")


def tmp_dir():
    d = REPO_ROOT / ".tmp"
    d.mkdir(exist_ok=True)
    return d


def output_dir():
    d = REPO_ROOT / "output"
    d.mkdir(exist_ok=True)
    return d


def brand_dir():
    return REPO_ROOT / "brand"
