import sys, numpy as np, glob, os, zipfile
tot_live = tot_to_end = tot_full = 0; n = 0
END = 1792367100  # 18.10.2026 23:45
GRID0 = 1727740800
for p in glob.glob("/home/user/mc_data/audit/k15_p3/*USDT.npz"):
    with np.load(p) as z:
        t = z["t"]
    n += 1
    tot_live += len(t); tot_to_end += (END - t[0]) // 900 + 1; tot_full += (END - GRID0) // 900 + 1
print(n, "files; live", tot_live / 1e6, "M; first→END", tot_to_end / 1e6, "M; full", tot_full / 1e6, "M")
print("k2y.pkl bytes / 36:", 1450238269 / 36 / 1e6, "M candles (if 8 columns: t int64 + 7 float32)")
