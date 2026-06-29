"""
ocr_test.py — REAL end-to-end test: render -> PaddleOCR -> view data -> HTML.
Generates a sample invoice, runs the actual pipeline used by app.py.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.smoke_test import make_sample_pdf          # noqa: E402
from src.viewer import build_view_data, render_html   # noqa: E402


def main() -> int:
    pdf = make_sample_pdf()
    print("[..] running real render + PaddleOCR pipeline (first run downloads models)")
    vd = build_view_data(pdf)

    total = 0
    for p in vd["pages"]:
        print(f"\n--- Page {p['page']} ({p['width']}x{p['height']} px) "
              f"-> {len(p['words'])} regions ---")
        for w in p["words"][:8]:
            print(f"  {w['confidence']:.3f}  {w['nbox'][0]:.3f},{w['nbox'][1]:.3f}"
                  f"  '{w['text']}'")
        total += len(p["words"])

    assert total > 0, "OCR found no text — something is wrong"
    html = render_html(vd)
    out = ROOT / "tests" / "preview_ocr.html"
    out.write_text(html, encoding="utf-8")
    print(f"\n[pass] real OCR found {total} regions across {len(vd['pages'])} pages")
    print(f"[ok] wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
