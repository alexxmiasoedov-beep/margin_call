import pickle, sys
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as sw
K = pickle.load(open(sys.argv[1], "rb"))
gaps = []
for s, a in K.items():
    nz = np.flatnonzero(a["qv"] > 0)
    if len(nz) < 200: continue
    c = a["c"][nz[0]:nz[-1] + 1].astype(np.float64); h = a["h"][nz[0]:nz[-1] + 1].astype(np.float64); n = len(c)
    calm = np.zeros(n, bool); calm[8:] = np.abs(c[8:] / c[:-8] - 1) <= 0.05
    hit = np.zeros(n, bool)
    for L in range(1, 9):
        rm = np.full(n, -np.inf); rm[L - 1:] = sw(h, L).max(1)
        i = np.arange(n) - L; ic = np.clip(i, 0, n - 1)
        hit |= (i >= 8) & calm[ic] & (rm >= c[ic] * 1.15)
    last = -10 ** 9; acc = []
    for j in np.flatnonzero(hit):
        if j >= 9 and j - last >= 96:
            acc.append(j); last = j
    gaps += list(np.diff(acc))
g = np.array(gaps)
print("пар соседних пампов одной монеты:", len(g), "| ровно 96 свечей (24 ч):", int((g == 96).sum()), "| 96–100:", int(((g >= 96) & (g <= 100)).sum()),
      "| < 192 (48 ч):", int((g < 192).sum()), "| ровно 192:", int((g == 192).sum()))
