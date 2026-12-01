"""Оценка расхождения M4/F4 на одной монете: признаки позиций за 30 сут по окну бэктеста A/B/C (в кэше метрик только сутки
наблюдений сетки 4 ч и сутки перед ними — research/s216/fetch_metrics.py) против полного окна, как у живого бота.
Формулы — блок позиций research/s225/features.py. Лёгкая загрузка: ~41 суточный файл метрик одной монеты."""
import datetime, io, os, sys, time, zipfile, urllib.request, urllib.error
import numpy as np, pandas as pd
SYM = sys.argv[1] if len(sys.argv) > 1 else "ONE"
UA = {"User-Agent": "research-script/1.0"}; UTC = datetime.timezone.utc; H, DAY, W = 3600, 86400, 30 * 86400
D = pd.read_pickle("s21/panel.pkl"); G = D[(D["T"] % (4 * H) == 0) & (D.s == SYM)]
t1 = pd.Timestamp("2026-10-18", tz="UTC").timestamp(); t0 = pd.Timestamp("2026-10-06", tz="UTC").timestamp()
obs = sorted(int(t) for t in G["T"] if t0 <= t < t1)
cached = set()
for T in G["T"]:
    for dt in (0, -DAY):
        cached.add(pd.Timestamp(int(T) + dt, unit="s").strftime("%Y-%m-%d"))
d = datetime.datetime.fromtimestamp(t0 - 33 * DAY, UTC).date(); dend = datetime.datetime.fromtimestamp(t1, UTC).date()
os.makedirs(f"f4/{SYM}", exist_ok=True); rows_by_day = {}
while d <= dend:
    day = d.strftime("%Y-%m-%d"); p = f"f4/{SYM}/{day}.npy"
    if not os.path.exists(p):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://data.binance.vision/data/futures/um/daily/metrics/{SYM}USDT/{SYM}USDT-metrics-{day}.zip", headers=UA), timeout=40) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            rows = []
            for ln in z.read(z.namelist()[0]).decode().splitlines()[1:]:
                q = ln.split(",")
                if len(q) >= 8 and q[0].endswith(":00:00"):
                    rows.append([datetime.datetime.strptime(q[0], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC).timestamp()] + [float(x) if x else np.nan for x in q[2:8]])
            np.save(p, np.array(rows) if rows else np.zeros((0, 7)))
        except urllib.error.HTTPError:
            np.save(p, np.zeros((0, 7)))
        time.sleep(0.2)
    rows_by_day[day] = np.load(p); d += datetime.timedelta(days=1)


def zfeat(M, T):
    T1 = T - H
    tm = M[:, 0].astype(np.int64); oi = M[:, 1]
    def v(x, col):
        i = int(np.searchsorted(tm, x, "right")) - 1
        return M[i, col] if i >= 0 and x - tm[i] < H else np.nan
    o, o4v, o24v = v(T1, 1), v(T1 - 4 * H, 1), v(T1 - DAY, 1)
    d4 = o / o4v - 1 if o4v > 0 else np.nan; d24 = o / o24v - 1 if o24v > 0 else np.nan
    o4 = np.full(len(tm), np.nan); o24 = np.full(len(tm), np.nan)
    okp = (tm[4:] - tm[:-4] == 4 * H) & (oi[:-4] > 0) & (oi[4:] > 0); o4[4:][okp] = np.log(oi[4:][okp] / oi[:-4][okp])
    okq = (tm[24:] - tm[:-24] == DAY) & (oi[:-24] > 0) & (oi[24:] > 0); o24[24:][okq] = np.log(oi[24:][okq] / oi[:-24][okq])
    a, b = int(np.searchsorted(tm, T1 - W, "left")), int(np.searchsorted(tm, T1, "left"))
    out = {"n": b - a, "zoi4": np.nan, "zoi24": np.nan, "zlsr": np.nan, "zlsrt": np.nan}
    if b - a < 48:
        return out
    zs = lambda x: (float(np.std(x[np.isfinite(x)])) if np.isfinite(x).sum() >= 48 else np.nan)
    s4, s24 = zs(o4[a:b]), zs(o24[a:b])
    if s4 and s4 > 0 and np.isfinite(d4) and d4 > -1: out["zoi4"] = np.log1p(d4) / s4
    if s24 and s24 > 0 and np.isfinite(d24) and d24 > -1: out["zoi24"] = np.log1p(d24) / s24
    for col, name in ((5, "zlsr"), (4, "zlsrt")):
        x = M[a:b, col]; x = x[np.isfinite(x)]; c = v(T1, col)
        if len(x) >= 48 and np.std(x) > 0 and np.isfinite(c): out[name] = (c - x.mean()) / x.std()
    return out


full = np.vstack([x for x in rows_by_day.values() if len(x)]); full = full[np.argsort(full[:, 0])]
part = np.vstack([x for dd, x in rows_by_day.items() if dd in cached and len(x)]); part = part[np.argsort(part[:, 0])]
print(f"{SYM}: наблюдений сетки 4 ч за 06–17.10.2026: {len(obs)}; суток в архиве {len(rows_by_day)}, из них в кэше бэктеста (сутки наблюдений и сутки перед ними): {sum(1 for dd in rows_by_day if dd in cached)}")
TH = {"zoi4": [0.6309575267], "zoi24": [1.4140015538], "zlsr": [-1.3181832104, 0.1980581847, 1.0493297498], "zlsrt": [-0.5956906616]}
rows = []
for T in obs:
    a, b = zfeat(part, T), zfeat(full, T)
    rows.append({"T": datetime.datetime.fromtimestamp(T, UTC).strftime("%m-%d %H:%M"), "строк окна: кэш": a["n"], "полное": b["n"],
                 **{f"{k} кэш/полное": f"{a[k]:+.2f} / {b[k]:+.2f}" for k in TH},
                 "смен условий": sum((a[k] >= q) != (b[k] >= q) for k in TH for q in TH[k] if np.isfinite(a[k]) and np.isfinite(b[k]))})
X = pd.DataFrame(rows); pd.set_option("display.width", 250)
print(X.to_string(index=False))
print("наблюдений, где хотя бы одно условие правил по этим признакам меняется:", int((X["смен условий"] > 0).sum()), "из", len(X))
