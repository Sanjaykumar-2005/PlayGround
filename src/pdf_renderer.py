"""
pdf_renderer.py
===============
Turn a PDF (bytes) into a list of rasterised page images using PyMuPDF (fitz).

Why rasterise instead of using PDF.js?
--------------------------------------
OCR works on a *raster* image. If we OCR the very same PNG that the browser
displays, the OCR bounding boxes live in exactly the same pixel space as the
picture the user sees. That means hover alignment is correct *by construction*
- we never have to translate between "PDF point space" and "rendered pixel
space". PyMuPDF also needs no external binary (unlike pdf2image, which needs
poppler), so the whole thing runs offline on a laptop.

Each page is returned as a numpy array (for the OCR engine) plus its pixel
dimensions. The Streamlit layer base64-encodes the PNG for the browser.
"""

from __future__ import annotations

from dataclasses import dataclass

import fitz  # PyMuPDF
import numpy as np

# Render scale. 2.0 ~= 144 DPI -> crisp enough for OCR, not too heavy.
# Higher = sharper text + better OCR, but bigger base64 payload to the browser.
DEFAULT_ZOOM = 2.0


@dataclass
class RenderedPage:
    page_number: int          # 1-based
    image: np.ndarray         # HxWx3 uint8 RGB, ready for PaddleOCR
    png_bytes: bytes          # the exact PNG shown in the browser
    width: int                # pixel width  of the raster
    height: int               # pixel height of the raster


def render_pdf(pdf_bytes: bytes, zoom: float = DEFAULT_ZOOM) -> list[RenderedPage]:
    """Rasterise every page of `pdf_bytes` to a RenderedPage."""
    matrix = fitz.Matrix(zoom, zoom)
    pages: list[RenderedPage] = []

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for i, page in enumerate(doc):
            pix = page.get_pixmap(matrix=matrix, alpha=False)  # no alpha -> RGB
            # PyMuPDF samples buffer -> numpy (height, width, 3)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                pix.height, pix.width, pix.n
            )
            # Drop alpha if a colourspace ever sneaks one in.
            if img.shape[2] == 4:
                img = img[:, :, :3]

            pages.append(
                RenderedPage(
                    page_number=i + 1,
                    image=np.ascontiguousarray(img),
                    png_bytes=pix.tobytes("png"),
                    width=pix.width,
                    height=pix.height,
                )
            )

    return pages
