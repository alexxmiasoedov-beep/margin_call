"""Сколько событий 🌊 бэктеста (ставка ≤ −1%, интервал ≥ 4 ч, следующее начисление ≥ 2,5 ч) приходится на фьючерсы
моложе 24 ч / 48 ч — бот видит новый контракт только после суточной перезагрузки списка (_ul_listing)."""
import pickle, numpy as np, datetime
D = "/home/user/mc_data"
K = pickle.load(open(f"{D}/s2/k2y.pkl", "rb")); F = pickle.load(open(f"{D}/s2/fund2y.pkl", "rb"))
def first_live(s):
    a = K.get(s)
    if a is None: return None
    i = np.flatnonzero(a["qv"] > 0)
    return int(a["t"][i[0]]) if len(i) else None
tot = y24 = y48 = 0; ex = []
for s, f in F.items():
    if f is None or len(f) < 3: continue
    f = np.asarray(f, float); f = f[np.argsort(f[:, 0])]
    lo = first_live(s)
    if lo is None: continue
    for n in range(len(f) - 1):
        tf, ih, rate = f[n]
        if ih < 4 or rate > -0.01 or f[n + 1, 0] - tf < 2.5 * 3600: continue
        tot += 1; age = (tf - lo) / 3600
        if age < 24: y24 += 1; ex.append((s, datetime.datetime.utcfromtimestamp(tf).strftime("%Y-%m-%d %H:%M"), round(age, 1), rate))
        if age < 48: y48 += 1
print("eligible events:", tot, "| futures younger than 24 h:", y24, "| younger than 48 h:", y48)
print(ex[:15])
