import pickle, numpy as np, datetime, sys
K = pickle.load(open("/home/user/mc_data/s2/k2y.pkl", "rb"))
print("символов", len(K), "тип", type(K["BTC"]), getattr(K["BTC"], "dtype", None))
a = K["BTC"]; print("BTC свечей", len(a["t"]), datetime.datetime.utcfromtimestamp(int(a["t"][0])), "→", datetime.datetime.utcfromtimestamp(int(a["t"][-1])))
n = 0
for s, a in K.items():
    nz = np.flatnonzero(a["qv"] > 0)
    if len(nz) and nz[0] > 5000 and n < 4:
        i = nz[0]
        print(s, "первая свеча с оборотом №", i, datetime.datetime.utcfromtimestamp(int(a["t"][i])), "| длина", len(a["t"]),
              "| цены до листинга (5 шт.):", a["c"][i - 5:i].tolist(), "| первые после:", a["c"][i:i + 3].tolist(), "| qv до:", a["qv"][i - 3:i].tolist())
        n += 1
same = sum(len(a["t"]) == len(K["BTC"]["t"]) for a in K.values())
print("символов с полной сеткой:", same, "из", len(K))
# сколько наблюдений канала приходится на первые 7 сут фьючерса — оценка по s7/margin.pkl
M = pickle.load(open("/home/user/mc_data/s7/margin.pkl", "rb"))["G"]
print("монет канала", len(M))
young = tot = 0
for coin, g in M.items():
    s = next((p + coin for p in ("", "1000", "1000000") if p + coin in K), None)
    if s is None: continue
    nz = np.flatnonzero(K[s]["qv"] > 0)
    if not len(nz): continue
    lo = int(K[s]["t"][nz[0]])
    hrs = np.unique((g[:, 0] // 14400).astype(np.int64))      # отметки 4 ч с постами (грубо)
    t4 = hrs * 14400
    tot += len(t4); young += int(((t4 >= lo + 86400) & (t4 < lo + 7 * 86400 + 900)).sum())
print(f"грубо: отметок 4 ч с монетой в канале {tot}, из них на 2–7-е сутки фьючерса {young} ({young / max(tot,1):.2%})")
