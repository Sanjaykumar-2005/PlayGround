"""
generate_harder_invoices.py
==========================
Tier-2 robustness fixtures — the cases that actually break OCR in production:
perspective / phone-photo warp, crumpled paper, wrong orientation, faded
thermal receipts, stamp/watermark occlusion, camera glare + vignette, and a
bilingual (CJK) scan. All produced as image-only PDFs (no text layer).

Output: tests/invoices_harder/*.pdf
"""

from __future__ import annotations

import io
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Reuse the invoice drawer + helpers from the tier-1 generator.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_hard_invoices import (  # noqa: E402
    W, H, add_noise, draw_invoice, jpeg_artifacts, reg, bold, FONTS,
)

OUT = Path(__file__).resolve().parent / "invoices_harder"
OUT.mkdir(exist_ok=True)


def img_to_pdf(img: Image.Image, name: str):
    import fitz
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    doc = fitz.open()
    # page aspect follows the image so 90deg/landscape cases don't get squashed
    iw, ih = img.size
    pw, ph = (595, 595 * ih / iw)
    page = doc.new_page(width=pw, height=ph)
    page.insert_image(fitz.Rect(0, 0, pw, ph), stream=buf.getvalue())
    path = OUT / name
    doc.save(str(path))
    doc.close()
    print(f"  [ok] {path.relative_to(OUT.parent)}")


# --- distortion primitives -------------------------------------------------
def find_coeffs(dst, src):
    """Perspective coeffs mapping output `dst` corners back to source `src`."""
    A = []
    for (xd, yd), (xs, ys) in zip(dst, src):
        A.append([xs, ys, 1, 0, 0, 0, -xd * xs, -xd * ys])
        A.append([0, 0, 0, xs, ys, 1, -yd * xs, -yd * ys])
    A = np.array(A, dtype=float)
    B = np.array(dst, dtype=float).reshape(8)
    res = np.linalg.solve(A, B)
    return res.tolist()


def perspective(img, dst_quad, fill=(255, 255, 255)):
    """Warp image so its corners move to dst_quad (TL, TR, BR, BL)."""
    src = [(0, 0), (img.width, 0), (img.width, img.height), (0, img.height)]
    coeffs = find_coeffs(src, dst_quad)
    return img.transform(img.size, Image.PERSPECTIVE, coeffs,
                         Image.BICUBIC, fillcolor=fill)


def wave_warp(img, amp=14, period=70):
    """Vertical sinusoidal column shift — simulates page curl / crumple."""
    arr = np.asarray(img)
    out = np.empty_like(arr)
    for x in range(arr.shape[1]):
        out[:, x] = np.roll(arr[:, x], int(amp * math.sin(x / period)), axis=0)
    return Image.fromarray(out)


def vignette(img, strength=0.55):
    """Darken the corners like a phone photo."""
    w, h = img.size
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w / 2, h / 2
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    mask = np.clip(1 - strength * (r ** 2), 0.2, 1.0)[..., None]
    return Image.fromarray((np.asarray(img) * mask).astype(np.uint8))


def glare(img, center, radius, intensity=120):
    """Add a blown-out highlight (overhead light / flash)."""
    w, h = img.size
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx - center[0]) ** 2 + (yy - center[1]) ** 2)
    blob = np.clip(intensity * (1 - d / radius), 0, intensity)[..., None]
    return Image.fromarray(np.clip(np.asarray(img) + blob, 0, 255).astype(np.uint8))


# --- 11. Perspective / phone-photo from an angle --------------------------
def perspective_photo():
    img = draw_invoice()
    # bottom wider than top, tilted right -> shot from above-left at an angle
    dst = [(150, 60), (W - 40, 150), (W - 120, H - 40), (40, H - 160)]
    img = perspective(img, dst)
    img = vignette(img, 0.4)
    img = add_noise(img, 8)
    img = img.filter(ImageFilter.GaussianBlur(0.5))
    img_to_pdf(img, "11_perspective_photo.pdf")


# --- 12. Crumpled / folded paper ------------------------------------------
def crumpled_folded():
    img = draw_invoice()
    img = wave_warp(img, amp=16, period=90)
    d = ImageDraw.Draw(img, "RGBA")
    # vertical + horizontal fold shadow lines
    for fx in (W // 3, 2 * W // 3):
        d.rectangle((fx - 3, 0, fx + 3, H), fill=(0, 0, 0, 40))
    for fy in (H // 2,):
        d.rectangle((0, fy - 3, W, fy + 3), fill=(0, 0, 0, 35))
    img = add_noise(img, 9)
    img = perspective(img, [(40, 30), (W - 30, 70), (W - 70, H - 30), (30, H - 70)])
    img_to_pdf(img, "12_crumpled_folded.pdf")


# --- 13. Upside-down (180deg) ---------------------------------------------
def upside_down():
    img = draw_invoice().rotate(180, expand=True, fillcolor=(255, 255, 255))
    img = add_noise(img, 7)
    img_to_pdf(img, "13_upside_down_180.pdf")


# --- 14. Faded thermal receipt (narrow, low contrast, fade-out) -----------
def faded_thermal():
    w, h = 520, 1300
    img = Image.new("RGB", (w, h), (250, 248, 245))
    d = ImageDraw.Draw(img)
    ink = (90, 90, 95)  # weak grey, like dying thermal paper
    d.text((150, 40), "QUICKMART", font=bold(46), fill=ink)
    d.text((120, 110), "Receipt / Tax Invoice", font=reg(26), fill=ink)
    d.text((30, 170), "No: TR-55821    29-06-2026", font=reg(24), fill=ink)
    d.line((30, 210, w - 30, 210), fill=(180, 180, 180), width=2)
    items = [("Milk 1L", "1.40"), ("Bread", "0.95"), ("Eggs x12", "2.30"),
             ("Coffee 200g", "4.75"), ("Sugar 1kg", "1.10"), ("Butter", "2.20")]
    y = 240
    for it, pr in items:
        d.text((30, y), it, font=reg(26), fill=ink)
        d.text((380, y), pr, font=reg(26), fill=ink)
        y += 46
    d.line((30, y + 10, w - 30, y + 10), fill=(180, 180, 180), width=2)
    d.text((30, y + 30), "TOTAL", font=bold(30), fill=ink)
    d.text((360, y + 30), "12.70", font=bold(30), fill=ink)
    d.text((60, y + 100), "Thank you - come again!", font=reg(22), fill=(150, 150, 150))
    # vertical fade (heat head wearing out toward the bottom)
    arr = np.asarray(img).astype(np.float32)
    fade = np.linspace(1.0, 0.55, h)[:, None, None]
    arr = 255 - (255 - arr) * fade
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    img = add_noise(img, 6)
    img_to_pdf(img, "14_faded_thermal_receipt.pdf")


# --- 15. "PAID" stamp + watermark occlusion -------------------------------
def stamp_overlay():
    img = draw_invoice()
    # diagonal grey watermark behind
    wm = Image.new("RGBA", img.size, (0, 0, 0, 0))
    wd = ImageDraw.Draw(wm)
    wd.text((250, 800), "ORIGINAL", font=bold(140), fill=(120, 120, 120, 45))
    wm = wm.rotate(28, expand=False)
    img = Image.alpha_composite(img.convert("RGBA"), wm).convert("RGB")
    # red PAID stamp over the totals
    stamp = Image.new("RGBA", (560, 240), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    sd.rounded_rectangle((10, 10, 550, 230), radius=18,
                         outline=(200, 30, 30, 220), width=10)
    sd.text((60, 70), "PAID", font=bold(120), fill=(200, 30, 30, 210))
    stamp = stamp.rotate(-15, expand=True)
    img = img.convert("RGBA")
    img.alpha_composite(stamp, (560, 980))
    img = add_noise(img.convert("RGB"), 7)
    img_to_pdf(img, "15_paid_stamp_overlay.pdf")


# --- 16. Harsh camera glare + vignette + shadow ---------------------------
def glare_photo():
    img = draw_invoice()
    img = glare(img, center=(W - 250, 300), radius=520, intensity=150)  # flash
    img = vignette(img, 0.6)
    # hand/edge shadow on the left
    arr = np.asarray(img).astype(np.float32)
    grad = np.clip(np.linspace(0.45, 1.0, W), 0, 1)[None, :, None]
    img = Image.fromarray((arr * grad).astype(np.uint8))
    img = add_noise(img, 10)
    img = img.filter(ImageFilter.GaussianBlur(0.7))
    img_to_pdf(img, "16_glare_vignette_photo.pdf")


# --- 17. Bilingual (CJK + English) scan -----------------------------------
def bilingual():
    def cjk(size):
        for n in ["msyh.ttc", "msyhbd.ttc", "simsun.ttc", "simhei.ttf",
                  "malgun.ttf", "YuGothM.ttc"]:
            fp = FONTS / n
            if fp.exists():
                return ImageFont.truetype(str(fp), size)
        return reg(size)

    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    ink = (20, 20, 30)
    d.text((150, 120), "发票 / INVOICE", font=cjk(70), fill=(20, 60, 120))
    d.text((150, 260), "上海环球贸易有限公司", font=cjk(40), fill=ink)
    d.text((150, 320), "Shanghai Global Trading Co., Ltd", font=reg(30), fill=ink)
    d.text((780, 260), "编号 No: CN-2026-3398", font=cjk(30), fill=ink)
    d.text((780, 315), "日期 Date: 2026-06-29", font=cjk(30), fill=ink)
    y = 440
    d.line((150, y, 1090, y), fill=(60, 90, 140), width=3)
    d.text((160, y + 14), "项目 Item", font=cjk(32), fill=ink)
    d.text((780, y + 14), "金额 Amount", font=cjk(32), fill=ink)
    rows = [("电缆 Cable", "¥320.00"), ("适配器 Adapter", "¥150.00"),
            ("键盘 Keyboard", "¥480.00")]
    ry = y + 80
    for it, amt in rows:
        d.text((160, ry), it, font=cjk(30), fill=ink)
        d.text((780, ry), amt, font=cjk(30), fill=ink)
        ry += 60
    d.text((780, ry + 30), "合计 Total: ¥950.00", font=cjk(34), fill=(20, 60, 120))
    img = add_noise(img, 6)
    img_to_pdf(img, "17_bilingual_cjk.pdf")


def main() -> int:
    np.random.seed(13)
    print(f"Generating HARDER invoices into {OUT} ...")
    perspective_photo()
    crumpled_folded()
    upside_down()
    faded_thermal()
    stamp_overlay()
    glare_photo()
    bilingual()
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
