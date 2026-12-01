import numpy as np, glob, os, time
f = lambda x: time.strftime('%Y-%m-%d %H:%M', time.gmtime(x))
lead = []; trail = []; n = 0
for p in sorted(glob.glob("/home/user/mc_data/audit/k15_p3/*USDT.npz")):
    with np.load(p) as z:
        t = z["t"]; qv = z["qv"]
    n += 1
    nz = np.flatnonzero(qv > 0)
    if not len(nz): print("no volume:", p); continue
    if nz[0] > 0: lead.append((os.path.basename(p)[:-8], int(nz[0]), f(t[0]), f(t[nz[0]])))
    if nz[-1] < len(t) - 1: trail.append((os.path.basename(p)[:-8], int(len(t) - 1 - nz[-1]), f(t[nz[-1]]), f(t[-1])))
print(n, "files; with leading zero-volume candles:", len(lead), "; trailing:", len(trail))
for x in lead[:40]: print("  lead", x)
for x in trail[:40]: print("  trail", x)
