import sys
import numpy as np, pandas as pd
R = pd.read_pickle(sys.argv[1])
for lab, m in (("возраст фьючерса 1–2 сут", (R.j >= 96) & (R.j < 192)), ("2–7 сут", (R.j >= 192) & (R.j < 672)), ("7–30 сут", (R.j >= 672) & (R.j < 2880)), ("старше 30 сут", R.j >= 2880)):
    g = R[m]; hs = g[g.share >= 0.26]
    print(f"{lab:26s} пампов {len(g):5d} | со спотом {g.share.notna().mean():4.0%} | доля спота ≥ 26%: {len(hs):4d} ({len(hs) / max(len(g), 1):4.1%})"
          + (f" | 🛒 10/25/48 на них {hs.J.mean():+.2%} (в плюсе {(hs.J > 0).mean():.0%})" if len(hs) >= 5 else ""))
