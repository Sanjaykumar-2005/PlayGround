"""
viewer.py
=========
Assemble the self-contained HTML component that Streamlit embeds.

It reads the three front-end files (HTML / CSS / JS), splices in the OCR JSON
plus the page images, and returns one HTML string. Inlining everything means
the component has no external requests and works fully offline inside the
Streamlit iframe.

Placeholders in viewer.html:
    /* __CSS__ */    -> contents of viewer.css
    /* __JS__ */     -> contents of viewer.js
    /* __DATA__ */   -> the OCR_DATA JSON object
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

from .ocr_engine import ocr_document
from .pdf_renderer import RenderedPage, render_pdf

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


def _read(name: str) -> str:
    return (FRONTEND / name).read_text(encoding="utf-8")


def build_view_data(pdf_bytes: bytes) -> dict:
    """
    Run the ONE-TIME pipeline: render -> OCR -> pack into the JS data contract.
    This is the only function that touches OCR. Cache its result upstream so
    OCR never re-runs on rerender/hover.
    """
    rendered: list[RenderedPage] = render_pdf(pdf_bytes)
    per_page_records = ocr_document(rendered)

    pages = []
    for page, records in zip(rendered, per_page_records):
        b64 = base64.b64encode(page.png_bytes).decode("ascii")
        pages.append(
            {
                "page": page.page_number,
                "image": f"data:image/png;base64,{b64}",
                "width": page.width,
                "height": page.height,
                "words": records,   # each has text/confidence/bbox/nbox
            }
        )
    return {"pages": pages}


def render_html(view_data: dict) -> str:
    """Splice OCR data + assets into the HTML template."""
    html = _read("viewer.html")
    # `</` -> `<\/` so OCR text containing "</script>" can't close the tag.
    # This is still valid JSON when parsed as JS.
    data_json = json.dumps(view_data, ensure_ascii=False).replace("</", "<\\/")

    html = html.replace("/* __CSS__ */", _read("viewer.css"))
    html = html.replace("/* __JS__ */", _read("viewer.js"))
    # Replace the placeholder *and* the dummy default object next to it.
    html = html.replace('/* __DATA__ */ {"pages": []}', data_json)
    return html


def estimate_height(view_data: dict, max_height: int = 1000) -> int:
    """A sensible iframe height; the component scrolls internally beyond it."""
    return max_height
