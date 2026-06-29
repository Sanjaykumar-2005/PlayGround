import glob
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.viewer import build_view_data  # noqa: E402

for p in sorted(glob.glob(str(Path(__file__).resolve().parent / "invoices_harder" / "*.pdf"))):
    d = build_view_data(open(p, "rb").read())
    words = [w["text"] for pg in d["pages"] for w in pg["words"]]
    sample = " | ".join(words[:8])
    print(f"\n{Path(p).name}  -> {len(words)} regions")
    print(f"   sample: {sample}")
