import numpy as np, time
f = lambda x: time.strftime('%Y-%m-%d %H:%M', time.gmtime(x))
for s in ("0G", "KAITO", "SYS", "BTC", "ALPINE"):
    z = np.load(f"/home/user/mc_data/audit/k15_p3/{s}USDT.npz")
    t, o, h, l, c, qv = (z[x] for x in ("t", "o", "h", "l", "c", "qv"))
    nz = np.flatnonzero(qv > 0)
    print(s, z.files, len(t), f(t[0]), f(t[-1]), "dtype", c.dtype, "first vol", f(t[nz[0]]), "last vol", f(t[nz[-1]]), "grid ok", (np.diff(t) == 900).all())
    a = nz[0]
    print("   before listing: c[:3]", c[:3], "o[:3]", o[:3], "… c[a-2:a+2]", c[max(a-2,0):a+2], "o[a-2:a+2]", o[max(a-2,0):a+2], "qv", qv[max(a-2,0):a+2])
    b = nz[-1]
    print("   after last: c[b-1:b+3]", c[b-1:b+3], "qv", qv[b-1:b+3], "c[-2:]", c[-2:])
