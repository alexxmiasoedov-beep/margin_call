"""s301 — прежние окна позиций против полных (метод — ВЫВОДЫ.md): сравнение прогонов replay.py
  old (прежний бэктест: неполный кэш метрик) → oldfull (то же, но все сутки окна) → live00 (признаки бота, строки HH:00)
  → live (как живой бот: строки API, округление).
Для zoi4, zoi24, zlsr, zlsrt: заполненность, корреляция, сколько условий правил меняется; совпадение решения «голосов ≥ 3»;
доход наборов сигналов; якорь — прежний набор на C по 18.10.2026 20:00 (заявлено 2784 сделки, +0,33%).
Запуск: python3 -I compare.py"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cfg  # noqa: E402
import stats as S  # noqa: E402
from panel import scanner  # noqa: E402

Z = ("zoi4", "zoi24", "zlsr", "zlsrt")
K = 3
T_OLD_END = cfg.KEND - 4 * cfg.H + 900                        # последняя отметка входа прежних данных: 18.10.2026 20:00


def conds(f):
    return sorted({(f_, op, q) for r in scanner.C4_RULES for f_, op, q in r if f_ == f})


def holds(x, op, q):
    x = np.asarray(x, float)
    with np.errstate(invalid="ignore"):
        return np.isfinite(x) & ((x <= q) if op == "le" else (x >= q))


def pair(A, B, na, nb, label):
    M = A.merge(B, on=["s", "T"], suffixes=("_a", "_b"))
    M = M[(M.votes_a >= 0) & (M.votes_b >= 0)]
    print(f"\n=== {label}: общих наблюдений {len(M)} (только в «{na}» {len(A) - len(M)}, только в «{nb}» {len(B) - len(M)})")
    feats = sorted({f for r in scanner.C4_RULES for f, _, _ in r})
    rows = []
    for f in feats:
        x, y = M[f + "_a"].to_numpy(float), M[f + "_b"].to_numpy(float)
        both = np.isfinite(x) & np.isfinite(y)
        same = (np.isnan(x) & np.isnan(y)) | (both & (np.abs(x - y) <= 1e-6 * np.maximum(1, np.abs(y))))
        flips = sum(int((holds(x, op, q) != holds(y, op, q)).sum()) for _, op, q in conds(f))
        nrules = sum(1 for r in scanner.C4_RULES if any(c[0] == f for c in r))
        cc = np.corrcoef(x[both], y[both])[0, 1] if both.sum() > 10 and np.std(x[both]) > 0 and np.std(y[both]) > 0 else np.nan
        sp = pd.Series(x[both]).rank().corr(pd.Series(y[both]).rank()) if both.sum() > 10 else np.nan   # Спирмен без scipy
        rows.append(dict(признак=f, правил=nrules, есть_a=np.isfinite(x).mean(), есть_b=np.isfinite(y).mean(), равны=same.mean(),
                         корр=cc, ранг_корр=sp, медиана_разн=np.median(np.abs(x - y)[both]) if both.any() else np.nan,
                         условий=len(conds(f)), смен=flips, смен_доля=flips / max(1, len(conds(f)) * len(M))))
    R = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    d = R[(R["равны"] < 0.9995)].sort_values("равны")
    print(f"признаки, совпавшие не полностью ({len(d)} из {len(R)}; «{na}» → «{nb}»):")
    print(d.to_string(index=False, formatters={"есть_a": "{:.1%}".format, "есть_b": "{:.1%}".format, "равны": "{:.1%}".format,
                                               "корр": "{:.3f}".format, "ранг_корр": "{:.3f}".format,
                                               "медиана_разн": "{:.3g}".format, "смен_доля": "{:.2%}".format}))
    va, vb = M.votes_a.to_numpy(), M.votes_b.to_numpy()
    a, b = va >= K, vb >= K
    print(f"голоса: равны у {np.mean(va == vb):.1%}; решение «≥ {K}»: «{na}» {int(a.sum())}, «{nb}» {int(b.sum())}, оба {int((a & b).sum())}, "
          f"только «{na}» {int((a & ~b).sum())}, только «{nb}» {int((~a & b).sum())}; совпало решений {np.mean(a == b):.1%}; "
          f"из сигналов «{na}» осталось {(a & b).sum() / max(a.sum(), 1):.0%}")
    return M


def ret_line(name, X, sel, T0, T1, mid):
    r = S.row(X, sel, "hed_a", T0, T1, mid, "pl_a")
    print(S.fmt(name, r))
    return r



def _fix(R):
    """У наблюдений есть признак net (займ − отдача) — в имени совпадает с доходом сделки; признак переименован."""
    return R.rename(columns={"net": "f_net"})


def main():
    X = pd.read_pickle(f"{cfg.OUT}/trades.pkl")
    O = {m: pd.read_pickle(f"{cfg.OUT}/obs_{m}.pkl") for m in ("old", "oldfull", "live00", "live")
         if os.path.exists(f"{cfg.OUT}/obs_{m}.pkl")}
    for m in O:
        O[m] = O[m][(O[m]["T"] >= cfg.C0) & (O[m]["T"] < cfg.END)]
    # якорь
    A = O["old"].pipe(_fix).merge(X, on=["s", "T"], how="left")
    print("=== ЯКОРЬ: прежний набор сигналов (режим old) на C по 18.10.2026 20:00; заявлено в s225: 2784 сделки (417 в мес.), "
          "+0,33% с хеджем (t 3,1), половины +0,40 / +0,21%, сверх плацебо +0,45%")
    selC = (A.votes >= K) & (A["T"] >= cfg.C0) & (A["T"] <= T_OLD_END)
    r = ret_line("old: C по 18.10", A, selC, cfg.C0, cfg.ts("2026-10-21"), cfg.MID_C)
    print(f"   отклонение от заявленного: сделок {r['n'] / 2784 - 1:+.1%}, доход {(r['m'] - 0.0033) * 100:+.2f} п. п. "
          f"→ якорь {'сошёлся' if abs(r['n'] / 2784 - 1) <= 0.10 and abs(r['m'] - 0.0033) <= 0.0010 else 'НЕ сошёлся'} (допуск ±10% и ±0,10 п. п.)")
    d = A[selC & A.hed_a.notna()].copy(); d["mon"] = pd.to_datetime(d["T"], unit="s").dt.strftime("%Y-%m")
    print("   по месяцам (заявлено: 04 +0,66; 05 −0,04; 06 +0,23; 07 +0,89; 08 +0,42; 09 −0,27; 10 −0,34%): "
          + "; ".join(f"{m[5:]} {S.pct(g.hed_a.mean())} (n {len(g)})" for m, g in d.groupby("mon")))
    for k in (3, 5, 10, 20):
        print(f"   голосов ≥ {k}: {S.pct(A[selC & (A.votes >= k)].hed_a.mean())} (n {int((selC & (A.votes >= k) & A.hed_a.notna()).sum())})"
              + {3: " [заявлено +0,33%]", 5: " [+0,50%]", 10: " [+0,64%]", 20: " [+0,73%]"}[k])
    print(f"   все наблюдения C (old) с хеджем: {S.pct(A[(A.votes >= 0) & (A['T'] <= T_OLD_END)].hed_a.mean())}")
    selD = (A.votes >= K) & (A["T"] >= cfg.D0)
    ret_line("old: D [заявл. 149, +0,32%]", A, selD, cfg.D0, cfg.END, None)
    ret_line("old: C + D", A, (A.votes >= K), cfg.C0, cfg.END, cfg.MID_CD)
    # цепочка наборов
    print("\n=== Наборы сигналов на одних и тех же данных (хедж (а), основная сделка)")
    for m in O:
        B = O[m].pipe(_fix).merge(X, on=["s", "T"], how="left")
        for name, a, b, mid in (("C", cfg.C0, cfg.D0, cfg.MID_C), ("D", cfg.D0, cfg.END, None), ("C + D", cfg.C0, cfg.END, cfg.MID_CD)):
            ret_line(f"{m:8s} {name}", B, (B.votes >= K) & (B["T"] >= a) & (B["T"] < b), a, b, mid)
    # попарно
    P1 = pair(O["old"], O["oldfull"], "old", "oldfull", "неполные окна → полные (остальное как в прежнем бэктесте)")
    for seg, a, b in (("C", cfg.C0, cfg.D0), ("D", cfg.D0, cfg.END)):
        m = P1[(P1["T"] >= a) & (P1["T"] < b)]
        va, vb = m.votes_a >= K, m.votes_b >= K
        print(f"  {seg}: сигналов old {int(va.sum())}, oldfull {int(vb.sum())}, общих {int((va & vb).sum())}")
    # доход по группам: общие, только прежние, только новые
    Y = P1.pipe(_fix).merge(X, on=["s", "T"], how="left")
    a, b = Y.votes_a >= K, Y.votes_b >= K
    for name, sel in (("в обоих наборах", a & b), ("только неполные окна", a & ~b), ("только полные окна", ~a & b)):
        ret_line(f"  {name}", Y, sel, cfg.C0, cfg.END, cfg.MID_CD)
    if "live00" in O:
        pair(O["oldfull"], O["live00"], "oldfull", "live00", "прежний расчёт на полных окнах → признаки бота (свечи без заглушек, "
             "капитализация по правилу бота, отбор монет бота), строки HH:00")
    if "live" in O and "live00" in O:
        P3 = pair(O["live00"], O["live"], "live00", "live", "строки архива HH:00 → строки API (сдвиг 5 мин до 16.11.2026, округление)")
    if "live" in O:
        P4 = pair(O["old"], O["live"], "old", "live", "ИТОГО: прежний бэктест → живой бот")
        Y = P4.pipe(_fix).merge(X, on=["s", "T"], how="left")
        a, b = Y.votes_a >= K, Y.votes_b >= K
        for name, sel in (("в обоих наборах", a & b), ("только прежний бэктест", a & ~b), ("только живой бот", ~a & b)):
            ret_line(f"  {name}", Y, sel, cfg.C0, cfg.END, cfg.MID_CD)


if __name__ == "__main__":
    main()
