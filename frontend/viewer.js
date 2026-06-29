/* viewer.js — client-side hover engine (NO OCR runs here, ever).
 *
 * Data contract: Python injects a global `OCR_DATA`:
 *   {
 *     pages: [
 *       {
 *         page: 1,
 *         image: "data:image/png;base64,...",
 *         width: 1240, height: 1754,        // natural pixel size of the raster
 *         words: [
 *           { text, confidence, bbox:[x0,y0,x1,y1], nbox:[nx0,ny0,nx1,ny1] }
 *         ]
 *       }, ...
 *     ]
 *   }
 *
 * Everything below works in NORMALISED space (0..1). The mouse position is
 * normalised against the overlay's current on-screen rectangle, then compared
 * to each word's nbox. Because both sides are fractions of the page, zoom and
 * window-resize need ZERO recomputation — alignment is scale-invariant.
 */
(function () {
  "use strict";

  const DATA = window.OCR_DATA || { pages: [] };

  // ---- Zoom state -----------------------------------------------------------
  // `zoom` multiplies each page's natural width to get its CSS display width.
  // Highlights use % positioning, so they follow the zoom automatically.
  let zoom = 1.0;
  const ZOOM_MIN = 0.25, ZOOM_MAX = 4.0, ZOOM_STEP = 0.2;

  const viewer = document.getElementById("viewer");
  const tooltip = document.getElementById("tooltip");
  const zoomLabel = document.getElementById("zoom-label");

  // Per-page runtime objects: { el, overlay, highlight, words }
  const pages = [];

  // ---- Build the DOM once ---------------------------------------------------
  function build() {
    for (const p of DATA.pages) {
      const pageEl = document.createElement("div");
      pageEl.className = "page";
      pageEl.dataset.naturalWidth = p.width;

      const img = document.createElement("img");
      img.className = "page-img";
      img.src = p.image;
      img.draggable = false;

      const overlay = document.createElement("div");
      overlay.className = "overlay";

      const highlight = document.createElement("div");
      highlight.className = "highlight";
      overlay.appendChild(highlight);

      pageEl.appendChild(img);
      pageEl.appendChild(overlay);
      viewer.appendChild(pageEl);

      const rec = { el: pageEl, overlay, highlight, words: p.words || [] };
      pages.push(rec);

      attachHover(rec);
    }
    applyZoom();
  }

  // ---- Zoom: set each page's pixel width = naturalWidth * zoom --------------
  function applyZoom() {
    for (const rec of pages) {
      const natW = parseFloat(rec.el.dataset.naturalWidth);
      rec.el.style.width = Math.round(natW * zoom) + "px";
    }
    zoomLabel.textContent = Math.round(zoom * 100) + "%";
  }

  function setZoom(z) {
    zoom = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, z));
    applyZoom();
  }

  // ---- Hover detection (the core loop) -------------------------------------
  function attachHover(rec) {
    let queued = false;        // rAF throttle flag
    let lastEvent = null;

    function process() {
      queued = false;
      const e = lastEvent;
      if (!e) return;

      const r = rec.overlay.getBoundingClientRect();
      // Normalise the cursor to 0..1 within the displayed page.
      const nx = (e.clientX - r.left) / r.width;
      const ny = (e.clientY - r.top) / r.height;

      // Find the first word whose normalised box contains the cursor.
      // (Boxes rarely overlap in invoices; first hit is fine and fast.)
      let hit = null;
      const words = rec.words;
      for (let i = 0; i < words.length; i++) {
        const b = words[i].nbox; // [nx0, ny0, nx1, ny1]
        if (nx >= b[0] && nx <= b[2] && ny >= b[1] && ny <= b[3]) {
          hit = words[i];
          break;
        }
      }

      if (hit) {
        showHighlight(rec, hit);
        showTooltip(e, hit);
      } else {
        hideHighlight(rec);
        hideTooltip();
      }
    }

    rec.overlay.addEventListener("mousemove", function (e) {
      lastEvent = e;
      if (!queued) {           // coalesce bursts of mousemove into one frame
        queued = true;
        requestAnimationFrame(process);
      }
    });

    rec.overlay.addEventListener("mouseleave", function () {
      lastEvent = null;
      hideHighlight(rec);
      hideTooltip();
    });
  }

  // ---- Highlight (positioned in % so it scales with zoom/resize) -----------
  function showHighlight(rec, word) {
    const b = word.nbox;
    const h = rec.highlight;
    h.style.left = (b[0] * 100) + "%";
    h.style.top = (b[1] * 100) + "%";
    h.style.width = ((b[2] - b[0]) * 100) + "%";
    h.style.height = ((b[3] - b[1]) * 100) + "%";
    h.style.display = "block";
  }
  function hideHighlight(rec) { rec.highlight.style.display = "none"; }

  // ---- Tooltip (follows the cursor) ----------------------------------------
  function showTooltip(e, word) {
    tooltip.innerHTML =
      '<div class="tt-text"></div><div class="tt-conf"></div>';
    tooltip.querySelector(".tt-text").textContent = word.text;
    tooltip.querySelector(".tt-conf").textContent =
      "Confidence: " + (word.confidence * 100).toFixed(1) + "%";
    tooltip.style.display = "block";

    // Offset from cursor; flip left/up near the viewport edges.
    const pad = 14;
    const tw = tooltip.offsetWidth, th = tooltip.offsetHeight;
    let x = e.clientX + pad, y = e.clientY + pad;
    if (x + tw > window.innerWidth) x = e.clientX - tw - pad;
    if (y + th > window.innerHeight) y = e.clientY - th - pad;
    tooltip.style.left = x + "px";
    tooltip.style.top = y + "px";
  }
  function hideTooltip() { tooltip.style.display = "none"; }

  // ---- Toolbar wiring -------------------------------------------------------
  document.getElementById("zoom-in").onclick = () => setZoom(zoom + ZOOM_STEP);
  document.getElementById("zoom-out").onclick = () => setZoom(zoom - ZOOM_STEP);
  document.getElementById("zoom-reset").onclick = () => setZoom(1.0);
  // Ctrl + mouse-wheel zoom, like a real document viewer.
  viewer.addEventListener("wheel", function (e) {
    if (!e.ctrlKey) return;
    e.preventDefault();
    setZoom(zoom + (e.deltaY < 0 ? ZOOM_STEP : -ZOOM_STEP));
  }, { passive: false });

  build();
})();
