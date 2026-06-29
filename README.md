# 📄 Local OCR Hover Viewer

A Streamlit app that reproduces **Azure Document Intelligence Studio's** OCR
hover experience — highlight + tooltip on every detected word — for invoice
PDFs, running **100% offline**. OCR runs **once** on upload; all hover,
highlight, and zoom happen client-side in the browser.

---

## ✨ Features

- **Hover to inspect** — move the cursor over any word to see it highlighted
  (semi-transparent blue fill + blue border) with a tooltip showing the
  extracted text and confidence %.
- **OCR runs once** — extraction happens a single time on upload (cached on the
  file's content hash). Hovering only compares mouse coordinates against
  precomputed boxes — no re-OCR, no server round-trips.
- **Zoom-safe alignment** — boxes are stored as normalised `[0..1]`
  coordinates, so highlights stay aligned at any zoom level or window size by
  construction (buttons + `Ctrl`+wheel).
- **Multi-page support** — each page gets its own image, overlay, and metadata.
- **Fully local** — PyMuPDF for rendering, PaddleOCR for recognition. No cloud,
  no paid APIs. (Model weights download once on first run.)

---

## 🏗️ Architecture

```
PDF
 └─ PyMuPDF raster (PNG per page)
     └─ PaddleOCR on that PNG
         └─ normalised boxes (0..1)  ── same raster pixel space as the image
             └─ base64 image + JSON injected into a self-contained HTML component
                 └─ browser: mousemove → normalise cursor → hit-test nbox
                     └─ highlight + tooltip
```

**Key idea:** OCR boxes live in the *same raster pixel space* as the displayed
image and are stored normalised, so zoom/resize alignment is correct without any
recomputation.

---

## 📁 Project layout

| Path | Purpose |
|------|---------|
| `app.py` | Streamlit entry. Upload → cached pipeline (keyed on file hash) → `components.html`. Shows stats + raw JSON expander. |
| `src/pdf_renderer.py` | `render_pdf(bytes)` → `RenderedPage` list (numpy RGB for OCR + PNG bytes for browser + pixel size). Uses PyMuPDF (no poppler). |
| `src/ocr_engine.py` | PaddleOCR wrapper, loaded once via `lru_cache`. Robust parser for classic `.ocr()` and 3.x dict output. Emits `{page, text, confidence, bbox, nbox}`. |
| `src/viewer.py` | `build_view_data` (render + OCR pipeline) and `render_html` (splices CSS/JS/JSON into the template). The only place that calls OCR. |
| `frontend/viewer.html` | Template with `__CSS__` / `__JS__` / `__DATA__` slots. |
| `frontend/viewer.css` | Azure-style toolbar, page, blue highlight, cursor-following tooltip. |
| `frontend/viewer.js` | Hover engine. rAF-throttled mousemove, normalised hit-test, %-positioned highlight, zoom. **No OCR here.** |
| `tests/` | Sample/synthetic invoice generators and OCR check scripts (see below). |

---

## 🚀 Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

First run downloads the PaddleOCR models (needs internet once); everything after
that is offline.

> **Dependencies are pinned** in `requirements.txt` to a known-good combo
> (`paddleocr==2.7.3` + `paddlepaddle==2.6.2` + `numpy==1.26.4` + `pandas<3`).
> Do not loosen blindly — PaddleOCR 3.x pulls in torch (breaks on Windows),
> paddle 3.x crashes in oneDNN, and paddle/opencv need the numpy 1.x ABI. See
> the comments in `requirements.txt` for details.

---

## 🧪 Tests & fixtures

Synthetic invoices for exercising the OCR pipeline live under `tests/`:

| Script | What it generates / checks |
|--------|----------------------------|
| `tests/generate_invoices.py` | 5 clean vector invoices → `tests/invoices/` (minimal, itemised+GST, 3-page, modern sidebar, utility receipt). |
| `tests/generate_hard_invoices.py` | 5 image-only "scanned" invoices → `tests/invoices_hard/` (rotated/skewed, low-res noisy, handwritten, faxed/binarised, stained/shadowed). |
| `tests/generate_harder_invoices.py` | 7 tier-2 fixtures → `tests/invoices_harder/` (perspective photo, crumpled, 180° flip, faded thermal, PAID stamp, glare+vignette, bilingual CJK). |
| `tests/check_invoices.py` / `check_hard.py` / `check_harder.py` | Run OCR over each fixture and report page/region counts and recovered key fields. |
| `tests/smoke_test.py` | Validates template placeholder substitution; writes `tests/preview.html`. |
| `tests/ocr_test.py` | Full render + OCR; writes `tests/preview_ocr.html`. |

Run, for example:

```bash
python tests/generate_hard_invoices.py
python tests/check_hard.py
```

### What the fixtures showed

PaddleOCR is remarkably robust to *visual* damage — perspective warp, 180°
flip (via angle classification), glare, fading, and stamp occlusion all read
fine. The main failure mode is **language**: the engine is configured with
`lang="en"`, so the bilingual CJK fixture only recovers the English/numeric
content. Switch `lang` in `src/ocr_engine.py` to read other scripts.

---

## ⚙️ How it works (the important bits)

1. **Render** — each PDF page is rasterised to a PNG at a fixed zoom matrix.
   That exact PNG is what both PaddleOCR sees and the browser displays.
2. **OCR** — PaddleOCR returns 4-point polygons; each is collapsed to an
   axis-aligned bbox and then normalised against the page's pixel size into an
   `nbox` of fractions in `[0..1]`.
3. **Embed** — page images (base64) + OCR JSON are spliced into a self-contained
   HTML/CSS/JS component and handed to `components.html()`.
4. **Hover** — on `mousemove` (rAF-throttled) the browser normalises the cursor
   position against the overlay's bounding rect and compares it to each `nbox`.
   A hit positions the highlight with `%` units and shows the tooltip.

Because both the cursor and the boxes are fractions of the page, zooming or
resizing needs zero coordinate recomputation.
