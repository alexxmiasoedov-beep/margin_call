"""🌊 по архиву: события бэктеста g19_rule.py (ставка ≤ −1%, интервал ≥ 4 ч, шорт T+15 мин → T+2 ч 15 мин, комиссия 0,1%,
без стопа) до и после смены формулы фандинга 18.09.2025, отдельно 4-ч и 8-ч перпы. Только чтение архива."""
import pickle, numpy as np, datetime
D = "/home/user/mc_data"
K = pickle.load(open(f"{D}/s2/k2y.pkl", "rb")); F = pickle.load(open(f"{D}/s2/fund2y.pkl", "rb"))
CH = datetime.datetime(2025, 9, 18, tzinfo=datetime.timezone.utc).timestamp()
SKIP = {"BTCDOM", "DEFI", "XAU", "XAG", "XPT", "XPD", "PAXG", "XAUT", "COPPER", "CL", "BZ", "AAPL", "AMD", "AMZN", "COIN", "CRCL", "GOOGL",
        "HOOD", "INTC", "META", "MSFT", "MSTR", "NVDA", "PLTR", "QQQ", "SPY", "TSLA", "USDC", "USDE", "USD1", "FDUSD", "TUSD", "USDP", "BUSD", "DAI"}
rows = []
for s, f in F.items():
    if s in SKIP or f is None or len(f) < 3 or s not in K: continue
    f = np.asarray(f, float); f = f[np.argsort(f[:, 0])]
    a = K[s]; t = a["t"].astype(np.int64); cl = a["c"].astype(np.float64); hi = a["h"].astype(np.float64); live = a["qv"] > 0
    for n in range(len(f) - 1):
        tf, ih, rate = f[n]
        if ih < 4 or rate > -0.01: continue
        i = int(np.searchsorted(t, tf)); j = i + 8
        if i < 1 or j >= len(t) or t[i] != tf or not live[i:j + 1].all() or f[n + 1, 0] < t[j] + 1800: continue
        p0 = cl[i]; net = 1 - cl[j] / p0 - 0.001
        k = np.flatnonzero(hi[i + 1:j + 1] >= p0 * 1.15)
        net15 = (1 - max(p0 * 1.15, a["o"][i + 1 + k[0]]) * 1.002 / p0 - 0.001) if len(k) else net
        rows.append((tf, ih, rate, net, net15))
R = np.array(rows)
def st(x):
    return f"n={len(x):4d} mean {x.mean()*100:+.2f}% t {x.mean()/x.std(ddof=1)*np.sqrt(len(x)):+.1f}" if len(x) > 5 else f"n={len(x)}"
print("all:", st(R[:, 4]))
for nm, m in (("до 18.09.2025", R[:, 0] < CH), ("после 18.09.2025", R[:, 0] >= CH)):
    print(nm, "| все:", st(R[m, 4]), "| 4 ч:", st(R[m & (R[:, 1] == 4), 4]), "| 8 ч:", st(R[m & (R[:, 1] == 8), 4]))
    for lo, hi_ in ((-0.015, -0.01), (-0.02, -0.015), (-1, -0.02)):
        mm = m & (R[:, 2] > lo) & (R[:, 2] <= hi_) if lo > -1 else m & (R[:, 2] <= hi_)
        print(f"     ставка ({lo*100:g}%, {hi_*100:g}%]: {st(R[mm, 4])}")
print()
for nm, m in (("до", R[:, 0] < CH), ("после", R[:, 0] >= CH)):
    for ih in (4, 8):
        x = R[m & (R[:, 1] == ih)]
        q = np.percentile(x[:, 2] * 100, [0, 10, 25, 50, 75]) if len(x) else []
        print(nm, f"{ih} ч: n={len(x)}; ставка, перцентили 0/10/25/50/75: {np.round(q, 2)}; ≤−2%: {(x[:, 2] <= -0.02).sum()}; итог суммы net15: {x[:, 4].sum()*100:+.0f}%")
m = R[:, 0] < CH
print("вклад событий ≤ −2% в сумму до 18.09.2025:", round(R[m & (R[:, 2] <= -0.02), 4].sum() * 100), "из", round(R[m, 4].sum() * 100), "п. п.")
# по месяцам после смены формулы
import collections
mo = collections.defaultdict(list)
for r in R[R[:, 0] >= CH]:
    mo[datetime.datetime.utcfromtimestamp(r[0]).strftime("%Y-%m")].append(r[4])
print({k: (len(v), round(np.mean(v) * 100, 2)) for k, v in sorted(mo.items())})
print()
M5 = datetime.datetime(2025, 5, 1, tzinfo=datetime.timezone.utc).timestamp()
for nm, m in (("10.2024–04.2025", R[:, 0] < M5), ("05.2025–09.2026", R[:, 0] >= M5), ("18.09.2025–09.2026", R[:, 0] >= CH)):
    x = R[m]
    print(f"{nm}: все {st(x[:, 4])} | ставка ≤ −2%: {st(x[x[:, 2] <= -0.02, 4])} | ставка (−2%, −1%]: {st(x[x[:, 2] > -0.02, 4])}")
