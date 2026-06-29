"""
ocr_engine.py
=============
Thin, robust wrapper around PaddleOCR.

Responsibilities
----------------
1. Load PaddleOCR exactly once (it is expensive to construct).
2. Run OCR on a rasterised page (numpy RGB image).
3. Normalise PaddleOCR's many possible output shapes into ONE simple schema:

       {
           "page":       1,
           "text":       "Invoice Number",
           "confidence": 0.998,
           "bbox":       [x0, y0, x1, y1],   # axis-aligned, in *image pixels*
           "nbox":       [nx0, ny0, nx1, ny1] # same box normalised to 0..1
       }

The normalised `nbox` is what makes zoom/resize "just work" in the browser:
the front-end never deals in raw pixels, only fractions of the page. PaddleOCR
returns a 4-point polygon; we collapse it to an axis-aligned rectangle, which
is exactly the left/right/top/bottom the hover-test needs.

Note on performance: OCR is the ONLY heavy step and it runs once per upload
(Streamlit caches the result). Hovering never touches this file.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from .pdf_renderer import RenderedPage


@lru_cache(maxsize=1)
def _get_ocr():
    """Construct PaddleOCR once and reuse it (model load is slow)."""
    from paddleocr import PaddleOCR

    # use_angle_cls handles rotated text; lang="en" for invoices.
    # try/except keeps us compatible across PaddleOCR 2.x and 3.x kwargs.
    try:
        return PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    except TypeError:
        # Newer PaddleOCR dropped show_log / renamed kwargs.
        return PaddleOCR(use_textline_orientation=True, lang="en")


def _poly_to_aabb(poly) -> list[float]:
    """4-point polygon -> axis-aligned [x0, y0, x1, y1]."""
    xs = [float(p[0]) for p in poly]
    ys = [float(p[1]) for p in poly]
    return [min(xs), min(ys), max(xs), max(ys)]


def _iter_lines(raw):
    """
    Yield (poly, text, score) from whatever PaddleOCR returned.

    Handles two families of output:
      * Classic .ocr():  [[ [poly, (text, score)], ... ]]
      * New 3.x pipeline: list of dicts with rec_texts / rec_scores / rec_polys
    """
    if not raw:
        return

    first = raw[0]

    # --- New 3.x dict-style result ---
    if isinstance(first, dict):
        for res in raw:
            texts = res.get("rec_texts", [])
            scores = res.get("rec_scores", [])
            polys = res.get("rec_polys") or res.get("dt_polys") or []
            for poly, text, score in zip(polys, texts, scores):
                yield poly, text, float(score)
        return

    # --- Classic list-style result ---
    # raw == [page_lines]; page_lines == [ [poly, (text, score)], ... ]
    page_lines = first if isinstance(first, list) else raw
    for line in page_lines:
        if not line:
            continue
        poly, (text, score) = line[0], line[1]
        yield poly, text, float(score)


def ocr_page(page: RenderedPage) -> list[dict]:
    """Run OCR on one rendered page and return normalised word/line records."""
    ocr = _get_ocr()

    # PaddleOCR expects BGR or RGB numpy; .ocr() accepts numpy directly.
    try:
        raw = ocr.ocr(page.image, cls=True)        # classic API
    except TypeError:
        raw = ocr.predict(page.image)              # 3.x API

    w, h = float(page.width), float(page.height)
    records: list[dict] = []

    for poly, text, score in _iter_lines(raw):
        text = (text or "").strip()
        if not text:
            continue
        x0, y0, x1, y1 = _poly_to_aabb(poly)
        records.append(
            {
                "page": page.page_number,
                "text": text,
                "confidence": round(score, 4),
                "bbox": [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)],
                # Normalised 0..1 box — the front-end uses ONLY this for hover
                # + highlight, so zoom and resize never break alignment.
                "nbox": [x0 / w, y0 / h, x1 / w, y1 / h],
            }
        )

    return records


def ocr_document(pages: list[RenderedPage]) -> list[list[dict]]:
    """OCR every page; returns one list of records per page (page order)."""
    return [ocr_page(p) for p in pages]
