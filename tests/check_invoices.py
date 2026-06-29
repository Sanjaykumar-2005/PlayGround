import glob
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.viewer import build_view_data  # noqa: E402

for p in sorted(glob.glob(str(Path(__file__).resolve().parent / "invoices" / "*.pdf"))):
    d = build_view_data(open(p, "rb").read())
    pages = len(d["pages"])
    regions = sum(len(x["words"]) for x in d["pages"])
    print(f"{Path(p).name:34s} pages={pages:2d}  regions={regions:3d}")
