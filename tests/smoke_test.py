"""
smoke_test.py — exercises the non-OCR pipeline end to end.

It (1) generates a 2-page sample invoice PDF, (2) rasterises it,
(3) injects a MOCK OCR result, (4) builds the final HTML, and
(5) asserts the component assembled correctly. This validates rendering,
normalised-box plumbing, and HTML/JS/CSS splicing WITHOUT needing PaddleOCR.
"""

import sys
from pathlib import Path

import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.pdf_renderer import render_pdf            # noqa: E402
from src.viewer import render_html                 # noqa: E402


def make_sample_pdf() -> bytes:
    doc = fitz.open()
    for n in (1, 2):
        page = doc.new_page(width=595, height=842)  # A4 points
        page.insert_text((72, 80), "INVOICE", fontsize=28)
        page.insert_text((72, 130), f"Invoice Number: INV-000{n}", fontsize=14)
        page.insert_text((72, 160), "Date: 2026-06-29", fontsize=14)
        page.insert_text((72, 220), "Description        Qty   Amount", fontsize=12)
        page.insert_text((72, 245), "Widget A            2    $40.00", fontsize=12)
        page.insert_text((72, 700), f"Page {n} of 2", fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


def mock_view_data(pdf_bytes: bytes) -> dict:
    """Render real pages, attach a couple of fake normalised boxes each."""
    pages_out = []
    for p in render_pdf(pdf_bytes):
        import base64
        b64 = base64.b64encode(p.png_bytes).decode("ascii")
        words = [
            {"page": p.page_number, "text": "INVOICE", "confidence": 0.997,
             "bbox": [144, 110, 320, 170], "nbox": [0.12, 0.07, 0.42, 0.11]},
            {"page": p.page_number, "text": "Invoice Number: INV", "confidence": 0.984,
             "bbox": [144, 240, 520, 300], "nbox": [0.12, 0.14, 0.70, 0.18]},
        ]
        pages_out.append({
            "page": p.page_number,
            "image": f"data:image/png;base64,{b64}",
            "width": p.width, "height": p.height, "words": words,
        })
    return {"pages": pages_out}


def main() -> int:
    pdf = make_sample_pdf()
    pages = render_pdf(pdf)
    assert len(pages) == 2, "expected 2 rendered pages"
    assert pages[0].width > 0 and pages[0].height > 0
    print(f"[ok] rendered {len(pages)} pages "
          f"({pages[0].width}x{pages[0].height} px each)")

    vd = mock_view_data(pdf)
    html = render_html(vd)

    # Assert all placeholders were substituted.
    for leftover in ("/* __CSS__ */", "/* __JS__ */", '/* __DATA__ */ {"pages": []}'):
        assert leftover not in html, f"placeholder not replaced: {leftover}"
    assert "window.OCR_DATA = {" in html, "OCR_DATA not injected"
    assert "data:image/png;base64," in html, "page image not embedded"
    assert "attachHover" in html, "hover JS not inlined"
    assert "--azure-blue" in html, "CSS not inlined"

    out = ROOT / "tests" / "preview.html"
    out.write_text(html, encoding="utf-8")
    print(f"[ok] HTML assembled ({len(html):,} chars) -> {out}")
    print("[pass] smoke test OK — open tests/preview.html in a browser to hover.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
