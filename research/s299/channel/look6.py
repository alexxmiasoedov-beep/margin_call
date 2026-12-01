import numpy as np, glob, os, time
f = lambda x: time.strftime('%Y-%m-%d %H:%M', time.gmtime(x))
bad = []
for p in sorted(glob.glob("/home/user/mc_data/audit/k15_p3/*USDT.npz")):
    with np.load(p) as z:
        t = z["t"]; qv = z["qv"]
    d = np.diff(t)
    if (d != 900).any():
        i = np.flatnonzero(d != 900)
        bad.append((os.path.basename(p)[:-8], len(i), [(f(t[j]), int(d[j] // 900)) for j in i[:4]]))
    # нулевой объём внутри
print("символов с разрывами сетки:", len(bad))
for b in bad[:60]: print("  ", b)
