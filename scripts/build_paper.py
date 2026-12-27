"""Build paper/main.pdf. Run scripts/analyze.py first, since the paper reads its results.

Usage: uv run python scripts/build_paper.py
"""

import typst

from truthandway.bible import ROOT

typst.compile(ROOT / "paper" / "main.typ", output=ROOT / "paper" / "main.pdf", root=ROOT)
print("wrote paper/main.pdf")
