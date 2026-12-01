import pickle, sys, time
import numpy as np
K = pickle.load(open(sys.argv[1], "rb"))
for s in ("BOB", "1000000BOB", "CAT", "1000CAT", "X", "1000X", "WHY", "1000WHY"):
    if s not in K:
        print(s, "нет в архиве"); continue
    a = K[s]; nz = np.flatnonzero(a["qv"] > 0)
    if not len(nz):
        print(s, "нет торгов"); continue
    f = lambda t: time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(t)))
    print(f"{s:12s} торги {f(a['t'][nz[0]])} … {f(a['t'][nz[-1]])}, цена первая {a['c'][nz[0]]:.6g}, последняя {a['c'][nz[-1]]:.6g}, "
          f"оборот в последние сутки {a['qv'][nz[-96:]].sum() / 1e6:.1f} млн $")
