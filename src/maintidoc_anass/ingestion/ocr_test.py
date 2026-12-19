import time
from pathlib import Path

from rapidocr import RapidOCR

engine = RapidOCR()

for png in sorted(Path("data/processed").glob("*/*.png")):
    start = time.time()
    out = engine(str(png))
    texts = [
        t for t, s in zip(out.txts or [], out.scores or []) if s >= 0.6
    ]
    print(f"\n{png.parent.name}/{png.name} ({time.time() - start:.1f} s)")
    print("  " + " | ".join(texts))