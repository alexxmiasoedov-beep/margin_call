"""s309 — позиция дилеров опционов Deribit (BTC, ETH) и их гамма по часам.
Дилер — мейкер каждой сделки: позиция дилеров в опционе = −Σ чистого потока тейкеров с 21.11.2024 (раньше истории
у history.deribit.com нет; позиции, открытые до этой даты, не видны — см. ВЫВОДЫ.md).
На закрытии каждого часа: цена F — закрытие 15-мин свечи перпа Binance (s303), IV опциона — IV его последней сделки,
гамма и дельта — Блэк-76; dlx — дельта дилеров в опционах, которые истекают в ближайший час. GEX — Σ позиция × Γ × F² × 1% (долларов хеджа на ход 1%; < 0 — дилеры в короткой гамме: хедж
разгоняет ход). Итог — /home/user/mc_data/s309/gex_<CUR>.npz."""
import glob
import math
import re
import sys
import datetime as dt
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
import mj

D = "/home/user/mc_data/s309"
MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
RX = re.compile(r"^[A-Z]+-(\d{1,2})([A-Z]{3})(\d{2})-([\dd\.]+)-([CP])$")


def ncdf(x):
    """Нормальная функция распределения (Абрамовиц — Стиган 7.1.26, ошибка < 1,5e-7)."""
    z = np.abs(x) / math.sqrt(2)
    t = 1 / (1 + 0.3275911 * z)
    y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-z * z)
    return 0.5 * (1 + np.sign(x) * y)


def parse(inst):
    m = RX.match(inst)
    if not m:
        return None
    d, mon, y, k, cp = m.groups()
    exp = dt.datetime(2000 + int(y), MON[mon], int(d), 8, tzinfo=dt.timezone.utc).timestamp()
    return exp, float(k.replace("d", ".")), 1.0 if cp == "C" else -1.0


def load(cur):
    fs = sorted(glob.glob(f"{D}/drb/{cur}/*.csv.gz"))
    df = pd.concat([pd.read_csv(f, header=None, names=["h", "inst", "net", "n", "iv", "F"]) for f in fs if
                    __import__("os").path.getsize(f) > 30], ignore_index=True)
    return df, fs


def build(cur, G):
    df, fs = load(cur)
    insts = df["inst"].unique()
    meta = [parse(s) for s in insts]
    ok = np.array([m is not None for m in meta])
    exp = np.array([m[0] if m else 0 for m in meta]); K = np.array([m[1] if m else 1 for m in meta])
    cp = np.array([m[2] if m else 0 for m in meta])
    df["i"] = df["inst"].map({s: i for i, s in enumerate(insts)})
    df = df[ok[df["i"].values]]
    h0 = int(df["h"].min()); h1 = int(df["h"].max())
    hours = np.arange(h0, h1 + 3600, 3600)
    grp = {h: (g["i"].values, g["net"].values, g["iv"].values) for h, g in df.groupby("h")}
    inv = np.zeros(len(insts)); iv = np.full(len(insts), np.nan)
    c = G[cur]["c"]
    rec = {k: np.full(len(hours), np.nan) for k in ("F", "gex", "gex7", "gexc", "gexp", "dl", "dl1", "dlx", "nlive", "absinv")}
    for k, h in enumerate(hours):
        if h in grp:
            i, net, v = grp[h]
            np.subtract.at(inv, i, net)
            vv = v > 0
            iv[i[vv]] = v[vv]
        te = h + 3600
        j = (te - mj.G0) // mj.BAR - 1
        F = c[j] if 0 <= j < mj.N else np.nan
        if not np.isfinite(F):
            continue
        live = (exp > te) & (inv != 0) & np.isfinite(iv)
        T = (exp[live] - te) / (365 * 86400.0)
        s = iv[live] / 100
        x = inv[live]; KK = K[live]; cc = cp[live]
        sq = s * np.sqrt(T)
        d1 = (np.log(F / KK) + 0.5 * s * s * T) / sq
        pdf = np.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi)
        gam = pdf / (F * sq)
        dg = x * gam * F * F * 0.01
        cdf = ncdf(d1)
        dlt = cdf - (cc < 0)
        rec["F"][k] = F
        rec["gex"][k] = dg.sum()
        rec["gex7"][k] = dg[T <= 7 / 365].sum()
        rec["gexc"][k] = dg[cc > 0].sum(); rec["gexp"][k] = dg[cc < 0].sum()
        rec["dl"][k] = (x * dlt).sum()
        rec["dl1"][k] = (x * dlt)[T <= 1.01 / 365].sum()
        rec["dlx"][k] = (x * dlt)[T <= 1.0 / (365 * 24) + 1e-12].sum()  # истекают в ближайший час
        rec["nlive"][k] = live.sum(); rec["absinv"][k] = np.abs(x).sum()
    np.savez(f"{D}/gex_{cur}.npz", t=hours + 3600, **rec)
    print(cur, "часов", len(hours), "опционов", len(insts), "файлов", len(fs), "строк", len(df))


if __name__ == "__main__":
    G = mj.grid()
    for cur in (sys.argv[1:] or ["BTC", "ETH"]):
        build(cur, G)
