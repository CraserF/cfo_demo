"""Fold the built bundle into one HTML file that can be emailed.

Vite emits index.html plus separate JS, CSS and font files. This inlines all of them —
scripts and styles as text, fonts and images as data: URIs — so the result is a single
file with no external references at all. It opens from a Downloads folder, from an email
attachment, on a machine with no network and no Python.

Deliberately not a plugin. It is forty lines of string handling, and a build-time
dependency is still a dependency.
"""

from __future__ import annotations

import base64
import mimetypes
import re
from pathlib import Path

from fincon import config

BUNDLE_DIR = config.STATIC_DIR / "app"
OUTPUT = config.OUT_DIR / "fincon-dashboard.html"


def _data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def _inline_css_assets(css: str, css_dir: Path) -> str:
    """Replace url(...) references — fonts, images — with data: URIs."""

    def repl(m: re.Match[str]) -> str:
        ref = m.group(1).strip("'\"")
        if ref.startswith(("data:", "http:", "https:")):
            return m.group(0)
        target = (css_dir / ref.split("?")[0].split("#")[0]).resolve()
        if not target.exists():
            return m.group(0)
        return f"url({_data_uri(target)})"

    return re.sub(r"url\(([^)]+)\)", repl, css)


def build() -> dict:
    index = BUNDLE_DIR / "index.html"
    if not index.exists():
        raise FileNotFoundError(
            f"{index} not found. Run `make dashboard` first — this folds what that produced."
        )
    html = index.read_text()

    inlined = {"css": 0, "js": 0}

    def css_repl(m: re.Match[str]) -> str:
        href = m.group(1)
        path = (BUNDLE_DIR / href.lstrip("./")).resolve()
        if not path.exists():
            return m.group(0)
        inlined["css"] += 1
        return f"<style>{_inline_css_assets(path.read_text(), path.parent)}</style>"

    def js_repl(m: re.Match[str]) -> str:
        src = m.group(1)
        path = (BUNDLE_DIR / src.lstrip("./")).resolve()
        if not path.exists():
            return m.group(0)
        inlined["js"] += 1
        # No escaping games: the bundle is minified JS with no literal </script>.
        return f'<script type="module">{path.read_text()}</script>'

    html = re.sub(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"[^>]*>', css_repl, html)
    html = re.sub(r'<script[^>]+src="([^"]+)"[^>]*></script>', js_repl, html)

    # Scan the markup only. Inlined bundles contain src=/href= inside JS string literals
    # (ECharts builds HTML for tooltips), and those are not external references.
    markup = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", html, flags=re.S)
    remaining = re.findall(r'(?:src|href)="(?!data:|#)([^"]+)"', markup)
    if remaining:
        raise RuntimeError(
            f"Not self-contained — still references {remaining}. "
            "Emailing this file would produce a broken page."
        )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(html)
    return {
        "path": str(OUTPUT),
        "bytes": len(html.encode()),
        "css_inlined": inlined["css"],
        "js_inlined": inlined["js"],
    }
