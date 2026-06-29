"""
generate_hard_invoices.py
=========================
Robustness fixtures: image-based ("scanned") invoice PDFs that degrade OCR the
way real-world documents do. Each invoice is DRAWN to a raster with PIL, then
distorted (rotation/skew, noise, low-res, binarisation, handwriting), then
embedded as a full-page image in a PDF — i.e. there is NO selectable text, just
pixels, so PaddleOCR must actually read them.

Output: tests/invoices_hard/*.pdf
"""

from __future__ import annotations

import io
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent / "invoices_hard"
OUT.mkdir(exist_ok=True)

# Base raster size (~150 DPI A4). Big enough that degraded text is still legible.
W, H = 1240, 1754
FONTS = Path("C:/Windows/Fonts")


def _font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    """First available system font from `candidates`, else PIL default."""
    for name in candidates:
        fp = FONTS / name
        if fp.exists():
            return ImageFont.truetype(str(fp), size)
    return ImageFont.load_default()


def reg(size):  # regular
    return _font(["arial.ttf", "segoeui.ttf", "calibri.ttf"], size)


def bold(size):
    return _font(["arialbd.ttf", "segoeuib.ttf", "calibrib.ttf"], size)


def hand(size):  # handwriting-style
    return _font(["segoesc.ttf", "Inkfree.ttf", "comic.ttf", "comici.ttf"], size)


# --------------------------------------------------------------------------
def draw_invoice(handwriting: bool = False, bg=(255, 255, 255)) -> Image.Image:
    """Draw a clean invoice onto a white raster; return the PIL image."""
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    f_title = hand(72) if handwriting else bold(64)
    f_h = hand(40) if handwriting else bold(34)
    f_b = hand(38) if handwriting else reg(32)
    ink = (20, 20, 30)

    d.text((150, 120), "INVOICE", font=f_title, fill=(20, 60, 120))
    d.text((150, 250), "Riverside Trading Co.", font=f_h, fill=ink)
    d.text((150, 305), "88 Harbour Road, Bristol BS1 5TT", font=f_b, fill=ink)

    d.text((780, 250), "Invoice No: INV-7741", font=f_b, fill=ink)
    d.text((780, 305), "Date: 2026-06-29", font=f_b, fill=ink)
    d.text((780, 360), "Due: 2026-07-29", font=f_b, fill=ink)

    d.text((150, 440), "Bill To: Harbour Lights Ltd", font=f_h, fill=ink)

    y = 540
    d.line((150, y, 1090, y), fill=(60, 90, 140), width=3)
    d.text((160, y + 14), "Description", font=f_h, fill=ink)
    d.text((660, y + 14), "Qty", font=f_h, fill=ink)
    d.text((780, y + 14), "Unit", font=f_h, fill=ink)
    d.text((940, y + 14), "Amount", font=f_h, fill=ink)
    d.line((150, y + 70, 1090, y + 70), fill=(180, 180, 180), width=2)

    rows = [
        ("Marine rope (50m)", "4", "45.00", "180.00"),
        ("Anchor chain", "2", "120.00", "240.00"),
        ("Safety buoy", "6", "33.50", "201.00"),
        ("Deck cleaning kit", "3", "29.00", "87.00"),
    ]
    ry = y + 90
    for desc, q, u, a in rows:
        d.text((160, ry), desc, font=f_b, fill=ink)
        d.text((660, ry), q, font=f_b, fill=ink)
        d.text((780, ry), u, font=f_b, fill=ink)
        d.text((940, ry), a, font=f_b, fill=ink)
        ry += 58

    d.line((660, ry + 10, 1090, ry + 10), fill=(180, 180, 180), width=2)
    d.text((780, ry + 30), "Subtotal:", font=f_h, fill=ink)
    d.text((940, ry + 30), "708.00", font=f_b, fill=ink)
    d.text((780, ry + 80), "VAT 20%:", font=f_h, fill=ink)
    d.text((940, ry + 80), "141.60", font=f_b, fill=ink)
    d.text((780, ry + 140), "TOTAL:", font=bold(40) if not handwriting else hand(46),
           fill=(20, 60, 120))
    d.text((940, ry + 140), "849.60", font=bold(40) if not handwriting else hand(46),
           fill=(20, 60, 120))
    d.text((150, 1640), "Thank you for your business.", font=f_b, fill=(120, 120, 120))
    return img


# --- distortions -----------------------------------------------------------
def add_noise(img: Image.Image, sigma: float) -> Image.Image:
    arr = np.asarray(img).astype(np.float32)
    arr += np.random.normal(0, sigma, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def jpeg_artifacts(img: Image.Image, quality: int) -> Image.Image:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def img_to_pdf(img: Image.Image, name: str):
    """Embed the raster as a full-page image PDF (no selectable text)."""
    import fitz
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4 points
    page.insert_image(fitz.Rect(0, 0, 595, 842), stream=buf.getvalue())
    path = OUT / name
    doc.save(str(path))
    doc.close()
    print(f"  [ok] {path.relative_to(OUT.parent)}")


# --- 6. Rotated / skewed scan ---------------------------------------------
def rotated_scan():
    img = draw_invoice()
    img = img.rotate(-4.5, expand=True, fillcolor=(255, 255, 255),
                     resample=Image.BICUBIC)        # skew like a misfed scanner
    img = add_noise(img, sigma=10)                  # scanner sensor noise
    img = img.filter(ImageFilter.GaussianBlur(0.6))  # slight focus loss
    img_to_pdf(img, "6_rotated_skewed_scan.pdf")


# --- 7. Low-resolution noisy scan -----------------------------------------
def lowres_noisy():
    img = draw_invoice()
    small = img.resize((W // 3, H // 3), Image.BILINEAR)   # throw away detail
    small = add_noise(small, sigma=22)                      # heavy grain
    img = small.resize((W, H), Image.BILINEAR)             # blow back up (soft)
    img = jpeg_artifacts(img, quality=22)                  # blocky compression
    # mild contrast crush, like a faded photocopy
    arr = np.asarray(img).astype(np.float32)
    arr = (arr - 128) * 0.75 + 138
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    img_to_pdf(img, "7_lowres_noisy_scan.pdf")


# --- 8. Handwritten-style invoice -----------------------------------------
def handwritten():
    img = draw_invoice(handwriting=True, bg=(252, 250, 242))  # off-white paper
    img = img.rotate(1.5, expand=True, fillcolor=(252, 250, 242),
                     resample=Image.BICUBIC)
    img = add_noise(img, sigma=6)
    img_to_pdf(img, "8_handwritten_invoice.pdf")


# --- 9. Faxed / binarised (1-bit look) + salt & pepper --------------------
def faxed_binarized():
    img = draw_invoice().convert("L")
    img = img.rotate(-2.0, expand=True, fillcolor=255, resample=Image.BICUBIC)
    arr = np.asarray(img).astype(np.uint8)
    # threshold to black/white (the classic fax look)
    bw = (arr > 135).astype(np.uint8) * 255
    # salt & pepper speckle
    rnd = np.random.rand(*bw.shape)
    bw[rnd < 0.01] = 0
    bw[rnd > 0.99] = 255
    img = Image.fromarray(bw).convert("RGB")
    img_to_pdf(img, "9_faxed_binarized.pdf")


# --- 10. Stained / shadowed scan ------------------------------------------
def stained_scan():
    img = draw_invoice()
    d = ImageDraw.Draw(img, "RGBA")
    # coffee ring stain
    d.ellipse((820, 980, 1090, 1250), outline=(150, 110, 60, 120), width=10)
    d.ellipse((845, 1005, 1065, 1225), fill=(170, 130, 80, 35))
    # uneven page shadow on the left (scanner lid gap)
    shade = Image.new("L", img.size, 0)
    sd = ImageDraw.Draw(shade)
    for x in range(0, 180):
        sd.line((x, 0, x, H), fill=int(90 * (1 - x / 180)))
    img = Image.composite(Image.new("RGB", img.size, (0, 0, 0)), img, shade)
    img = add_noise(img, sigma=8)
    img = img.rotate(-1.2, expand=True, fillcolor=(255, 255, 255),
                     resample=Image.BICUBIC)
    img_to_pdf(img, "10_stained_shadowed_scan.pdf")


def main() -> int:
    np.random.seed(7)  # reproducible degradation
    print(f"Generating HARD invoices into {OUT} ...")
    rotated_scan()
    lowres_noisy()
    handwritten()
    faxed_binarized()
    stained_scan()
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
