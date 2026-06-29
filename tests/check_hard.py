import glob
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.viewer import build_view_data  # noqa: E402

# Ground-truth fields we hope to recover from each degraded scan.
KEYS = ["INVOICE", "INV-7741", "849.60", "Anchor", "Subtotal", "Riverside"]

for p in sorted(glob.glob(str(Path(__file__).resolve().parent / "invoices_hard" / "*.pdf"))):
    d = build_view_data(open(p, "rb").read())
    words = [w["text"] for pg in d["pages"] for w in pg["words"]]
    blob = " ".join(words).lower()
    regions = len(words)
    hits = [k for k in KEYS if k.lower() in blob]
    print(f"{Path(p).name:32s} regions={regions:3d}  "
          f"recovered {len(hits)}/{len(KEYS)}: {hits}")
