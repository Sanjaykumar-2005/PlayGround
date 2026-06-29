"""
generate_invoices.py
====================
Produce a variety of realistic invoice PDFs (different layouts, lengths,
currencies, densities) so you can exercise the OCR hover viewer against
diverse documents. Pure PyMuPDF — no network, no templates.

Output: tests/invoices/*.pdf
"""

from __future__ import annotations

import sys
from pathlib import Path

import fitz  # PyMuPDF

OUT = Path(__file__).resolve().parent / "invoices"
OUT.mkdir(exist_ok=True)

A4 = (595, 842)  # points


# --- small drawing helpers -------------------------------------------------
def text(page, xy, s, size=11, bold=False, color=(0, 0, 0)):
    font = "Helvetica-Bold" if bold else "Helvetica"
    page.insert_text(xy, s, fontsize=size, fontname=font, color=color)


def line(page, x0, y0, x1, y1, width=0.8, color=(0.7, 0.7, 0.7)):
    page.draw_line((x0, y0), (x1, y1), color=color, width=width)


def rect(page, x0, y0, x1, y1, fill=None, color=None, width=1):
    page.draw_rect(fitz.Rect(x0, y0, x1, y1), fill=fill, color=color, width=width)


def save(doc, name):
    path = OUT / name
    doc.save(str(path))
    doc.close()
    print(f"  [ok] {path.relative_to(OUT.parent)}")


# --- 1. Minimal / clean invoice -------------------------------------------
def minimal_invoice():
    doc = fitz.open()
    p = doc.new_page(width=A4[0], height=A4[1])
    text(p, (72, 80), "INVOICE", size=26, bold=True, color=(0.1, 0.3, 0.6))
    text(p, (72, 120), "Acme Supplies Ltd.", size=12, bold=True)
    text(p, (72, 138), "12 Market Street, London EC1A 1BB")
    text(p, (72, 154), "VAT: GB123456789")

    text(p, (380, 120), "Invoice No:  INV-2026-0001", bold=True)
    text(p, (380, 138), "Date:        2026-06-29")
    text(p, (380, 156), "Due Date:    2026-07-29")

    text(p, (72, 210), "Bill To:", bold=True)
    text(p, (72, 228), "Globex Corporation")
    text(p, (72, 244), "44 Industrial Park, Manchester M1 2AB")

    y = 300
    line(p, 72, y, 523, y, width=1.2, color=(0.1, 0.3, 0.6))
    text(p, (76, y + 16), "Description", bold=True)
    text(p, (320, y + 16), "Qty", bold=True)
    text(p, (380, y + 16), "Unit", bold=True)
    text(p, (460, y + 16), "Amount", bold=True)
    line(p, 72, y + 26, 523, y + 26)

    rows = [
        ("Consulting services", "10", "£120.00", "£1,200.00"),
        ("Software license (annual)", "1", "£480.00", "£480.00"),
        ("On-site support", "3", "£90.00", "£270.00"),
    ]
    ry = y + 44
    for d, q, u, a in rows:
        text(p, (76, ry), d)
        text(p, (320, ry), q)
        text(p, (380, ry), u)
        text(p, (460, ry), a)
        ry += 22

    line(p, 320, ry + 6, 523, ry + 6)
    text(p, (380, ry + 26), "Subtotal:", bold=True)
    text(p, (460, ry + 26), "£1,950.00")
    text(p, (380, ry + 46), "VAT (20%):", bold=True)
    text(p, (460, ry + 46), "£390.00")
    text(p, (380, ry + 70), "TOTAL:", size=13, bold=True)
    text(p, (460, ry + 70), "£2,340.00", size=13, bold=True)

    text(p, (72, 760), "Payment terms: Net 30. Thank you for your business.",
         size=9, color=(0.4, 0.4, 0.4))
    save(doc, "1_minimal_invoice.pdf")


# --- 2. Dense itemised invoice (many line items) --------------------------
def itemised_invoice():
    doc = fitz.open()
    p = doc.new_page(width=A4[0], height=A4[1])
    rect(p, 0, 0, A4[0], 70, fill=(0.12, 0.16, 0.22))
    text(p, (40, 45), "TechParts Wholesale", size=20, bold=True, color=(1, 1, 1))
    text(p, (430, 30), "TAX INVOICE", size=12, bold=True, color=(1, 1, 1))
    text(p, (430, 48), "INV-998877", color=(0.8, 0.85, 0.9))

    text(p, (40, 100), "Sold To: Nimbus Electronics Pvt Ltd", bold=True)
    text(p, (40, 116), "GSTIN: 29ABCDE1234F1Z5   |   Place of Supply: Karnataka")
    text(p, (40, 132), "Order #: PO-44521        Date: 29-Jun-2026")

    y = 170
    rect(p, 40, y, 555, y + 22, fill=(0.90, 0.92, 0.95))
    for tx, lbl in [(46, "#"), (80, "Item"), (300, "HSN"),
                    (360, "Qty"), (410, "Rate"), (480, "Amount")]:
        text(p, (tx, y + 15), lbl, bold=True)

    items = [
        ("USB-C Cable 1m", "8544", "50", "45.00", "2,250.00"),
        ("HDMI Adapter", "8536", "30", "120.00", "3,600.00"),
        ("Wireless Mouse", "8471", "25", "350.00", "8,750.00"),
        ("Mechanical Keyboard", "8471", "15", "1,200.00", "18,000.00"),
        ("Laptop Stand", "7616", "20", "650.00", "13,000.00"),
        ("Webcam 1080p", "8525", "12", "1,500.00", "18,000.00"),
        ("USB Hub 4-port", "8517", "40", "299.00", "11,960.00"),
        ("Screen Cleaner Kit", "3402", "60", "85.00", "5,100.00"),
        ("Cable Organizer", "3926", "100", "25.00", "2,500.00"),
        ("Power Bank 10000mAh", "8507", "18", "999.00", "17,982.00"),
    ]
    ry = y + 40
    for i, (it, hsn, qty, rate, amt) in enumerate(items, 1):
        if i % 2 == 0:
            rect(p, 40, ry - 12, 555, ry + 6, fill=(0.97, 0.97, 0.98))
        text(p, (46, ry), str(i))
        text(p, (80, ry), it)
        text(p, (300, ry), hsn)
        text(p, (360, ry), qty)
        text(p, (410, ry), rate)
        text(p, (480, ry), amt)
        ry += 20

    line(p, 40, ry + 4, 555, ry + 4, width=1)
    text(p, (360, ry + 24), "Sub Total", bold=True)
    text(p, (480, ry + 24), "1,01,142.00")
    text(p, (360, ry + 42), "CGST 9%")
    text(p, (480, ry + 42), "9,102.78")
    text(p, (360, ry + 60), "SGST 9%")
    text(p, (480, ry + 60), "9,102.78")
    rect(p, 350, ry + 72, 555, ry + 96, fill=(0.12, 0.16, 0.22))
    text(p, (360, ry + 88), "GRAND TOTAL", bold=True, color=(1, 1, 1))
    text(p, (470, ry + 88), "1,19,347.56", bold=True, color=(1, 1, 1))
    save(doc, "2_itemised_gst_invoice.pdf")


# --- 3. Multi-page invoice (3 pages) --------------------------------------
def multipage_invoice():
    doc = fitz.open()
    products = [
        ("SKU-%04d" % n, "Product line item number %d" % n,
         str((n % 9) + 1), "$%.2f" % (9.99 + n))
        for n in range(1, 46)
    ]
    per_page = 16
    pages = [products[i:i + per_page] for i in range(0, len(products), per_page)]
    n_pages = len(pages)

    for pi, chunk in enumerate(pages, 1):
        p = doc.new_page(width=A4[0], height=A4[1])
        text(p, (72, 70), "ANNUAL SUPPLY INVOICE", size=18, bold=True)
        text(p, (430, 60), f"Page {pi} of {n_pages}", bold=True)
        text(p, (72, 92), "Invoice: INV-MP-2026-77   Customer: Orion Retail Group")

        y = 130
        line(p, 72, y, 523, y, width=1.2)
        text(p, (76, y + 16), "SKU", bold=True)
        text(p, (170, y + 16), "Description", bold=True)
        text(p, (400, y + 16), "Qty", bold=True)
        text(p, (460, y + 16), "Price", bold=True)
        line(p, 72, y + 24, 523, y + 24)
        ry = y + 42
        for sku, desc, qty, price in chunk:
            text(p, (76, ry), sku)
            text(p, (170, ry), desc)
            text(p, (400, ry), qty)
            text(p, (460, ry), price)
            ry += 24
        text(p, (72, 800), "Continued..." if pi < n_pages else "End of invoice.",
             size=9, color=(0.4, 0.4, 0.4))
    save(doc, "3_multipage_invoice.pdf")


# --- 4. Two-column / modern layout with totals box ------------------------
def modern_invoice():
    doc = fitz.open()
    p = doc.new_page(width=A4[0], height=A4[1])
    rect(p, 0, 0, 200, A4[1], fill=(0.95, 0.6, 0.1))  # orange sidebar
    text(p, (24, 90), "INVOICE", size=24, bold=True, color=(1, 1, 1))
    text(p, (24, 140), "Studio Fiore", size=13, bold=True, color=(1, 1, 1))
    text(p, (24, 160), "Design & Branding", color=(1, 1, 1))
    text(p, (24, 200), "hello@studiofiore.com", size=9, color=(1, 1, 1))
    text(p, (24, 216), "+39 02 1234 5678", size=9, color=(1, 1, 1))

    text(p, (230, 90), "Invoice #: SF-0420", bold=True)
    text(p, (230, 110), "Issued: 2026-06-29")
    text(p, (230, 130), "Client: Bella Vita Cafe")
    text(p, (230, 150), "Via Roma 9, Milano")

    y = 210
    line(p, 230, y, 555, y, width=1, color=(0.95, 0.6, 0.1))
    text(p, (234, y + 16), "Service", bold=True)
    text(p, (470, y + 16), "Amount", bold=True)
    rows = [
        ("Logo redesign", "€800.00"),
        ("Menu layout (12 pages)", "€600.00"),
        ("Social media kit", "€450.00"),
        ("Print-ready files", "€150.00"),
    ]
    ry = y + 40
    for s, a in rows:
        text(p, (234, ry), s)
        text(p, (470, ry), a)
        line(p, 230, ry + 8, 555, ry + 8, color=(0.9, 0.9, 0.9))
        ry += 28

    rect(p, 360, ry + 10, 555, ry + 70, fill=(0.97, 0.93, 0.85))
    text(p, (372, ry + 30), "Subtotal", bold=True)
    text(p, (470, ry + 30), "€2,000.00")
    text(p, (372, ry + 55), "Total Due", size=13, bold=True,
         color=(0.8, 0.45, 0.05))
    text(p, (470, ry + 55), "€2,000.00", size=13, bold=True,
         color=(0.8, 0.45, 0.05))
    text(p, (230, 790), "Payment within 14 days to IBAN IT60X0542811101000000123456",
         size=8, color=(0.4, 0.4, 0.4))
    save(doc, "4_modern_sidebar_invoice.pdf")


# --- 5. Utility / receipt style (small, narrow) ---------------------------
def receipt_invoice():
    doc = fitz.open()
    p = doc.new_page(width=300, height=520)  # narrow receipt
    text(p, (90, 40), "CITY POWER CO.", size=12, bold=True)
    text(p, (70, 58), "Electricity Bill / Receipt", size=9)
    line(p, 20, 72, 280, 72)
    text(p, (20, 92), "Account: 5567-2290")
    text(p, (20, 110), "Bill No: EB-2026-06-3391")
    text(p, (20, 128), "Period: May 2026")
    text(p, (20, 146), "Meter: 014477  Units: 312 kWh")
    line(p, 20, 162, 280, 162)
    pairs = [
        ("Energy charge", "$46.80"),
        ("Fixed charge", "$8.50"),
        ("Taxes & levies", "$5.51"),
        ("Previous balance", "$0.00"),
    ]
    ry = 184
    for k, v in pairs:
        text(p, (20, ry), k)
        text(p, (210, ry), v)
        ry += 22
    line(p, 20, ry, 280, ry)
    text(p, (20, ry + 22), "AMOUNT DUE", bold=True)
    text(p, (190, ry + 22), "$60.81", bold=True)
    text(p, (20, ry + 50), "Due by: 2026-07-15")
    text(p, (40, 490), "Thank you — pay online at citypower.example",
         size=7, color=(0.4, 0.4, 0.4))
    save(doc, "5_utility_receipt.pdf")


def main() -> int:
    print(f"Generating invoices into {OUT} ...")
    minimal_invoice()
    itemised_invoice()
    multipage_invoice()
    modern_invoice()
    receipt_invoice()
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
