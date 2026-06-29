"""
app.py — Streamlit entry point
==============================
Azure Document Intelligence Studio-style OCR hover viewer, 100% local.

Flow:
    upload PDF
      -> render pages + run OCR  (ONCE, cached by file content)
      -> embed an interactive HTML component
      -> hover happens entirely in the browser (no OCR, no server round-trips)

Run:
    streamlit run app.py
"""

from __future__ import annotations

import hashlib

import streamlit as st
import streamlit.components.v1 as components

from src.viewer import build_view_data, estimate_height, render_html

st.set_page_config(page_title="Local OCR Hover Viewer", layout="wide")


@st.cache_data(show_spinner="Rendering pages and running OCR (one time)...")
def get_view_data(_pdf_bytes: bytes, file_key: str) -> dict:
    """
    Cached pipeline. Keyed on `file_key` (a hash of the bytes), so OCR runs
    exactly once per distinct PDF — reruns, zooming, and hovering all hit the
    cache. The leading underscore on `_pdf_bytes` tells Streamlit not to hash
    the (large) bytes itself; `file_key` is the cache key.
    """
    return build_view_data(_pdf_bytes)


def main() -> None:
    st.title("📄 Local OCR Hover Viewer")
    st.caption(
        "Upload an invoice PDF. OCR runs once. Then hover any word to see it "
        "highlighted with its text and confidence — like Azure Document "
        "Intelligence Studio, fully offline."
    )

    uploaded = st.file_uploader("Upload an invoice PDF", type=["pdf"])
    if uploaded is None:
        st.info("⬆️ Upload a PDF to begin.")
        return

    pdf_bytes = uploaded.getvalue()
    file_key = hashlib.sha256(pdf_bytes).hexdigest()

    view_data = get_view_data(pdf_bytes, file_key)

    n_pages = len(view_data["pages"])
    n_words = sum(len(p["words"]) for p in view_data["pages"])
    st.success(f"OCR complete · {n_pages} page(s) · {n_words} regions detected.")

    html = render_html(view_data)
    components.html(html, height=estimate_height(view_data), scrolling=True)

    with st.expander("🔍 Inspect raw OCR JSON"):
        st.json(
            [w for p in view_data["pages"] for w in p["words"]][:200],
            expanded=False,
        )


if __name__ == "__main__":
    main()
