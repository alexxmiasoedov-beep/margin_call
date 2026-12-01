"""s301 — общая 15-мин сетка цен и оборотов всех перпов (20.02.2026 – 30.11.2026) для хеджа:
(а) индекс альтов прежнего бэктеста — s141/flow_test.alt_index: равный вес, оборот за прошлые 24 ч ≥ 5 млн $ и оборот
    свечи > 0, ход свечи ±50%, цепное произведение. В него попадали только перпы с ПОЛНОЙ сеткой архива s2/k2y.pkl
    (условие len(K[s]["t"]) == len(K["BTC"]["t"])): 302 перпа, запущенных до 01.10.2024, — перпы 2025–2026 гг. в индекс
    не входили. Список — s301/meta/k2y_names.json (длины массивов k2y). После 18.10.2026 — те же перпы (как s224);
(б) корзина бота — см. trades.py (цены и оборот за 24 ч из этой же сетки, перпы типа PERPETUAL, включая новые).
Итог — s301/grid.npz: syms, T (открытия свечей), C (закрытия, NaN вне торгов), Q (оборот), full (перп из индекса (а)),
perp (тип PERPETUAL), IA (индекс (а)), IC (тот же индекс по всем криптоперпам — для отчёта). Запуск: python3 -I grid.py"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402
import panel  # noqa: E402

G0 = cfg.ts("2026-02-20")


def alt_index(C, Q, use):
    """Как s141/flow_test.alt_index на сетке: C — закрытия (NaN вне торгов), Q — оборот; use — маска перпов."""
    C = C[use]; Q = np.nan_to_num(Q[use], nan=0.0)
    R = np.full(C.shape, np.nan, np.float32)
    with np.errstate(all="ignore"):
        R[:, 1:] = C[:, 1:] / C[:, :-1] - 1
    cs = np.cumsum(Q, axis=1, dtype=np.float64)
    v24 = np.zeros_like(cs); v24[:, 96:] = cs[:, 96:] - cs[:, :-96]
    ok = np.zeros(C.shape, bool); ok[:, 1:] = (v24[:, :-1] >= 5e6) & (Q[:, 1:] > 0)
    R = np.where(ok & np.isfinite(R), np.clip(R, -0.5, 0.5), np.nan)
    with np.errstate(all="ignore"):
        m = np.nan_to_num(np.nanmean(R, axis=0), nan=0.0)
    return np.cumprod(1 + m.astype(np.float64)), np.isfinite(R).sum(axis=0)


def main():
    t0 = time.time()
    CT = panel.Contracts()
    syms = sorted(CT.lv)
    full = set(json.load(open(f"{cfg.OUT}/meta/k2y_names.json"))["full"])
    T = np.arange(G0, cfg.KL_END, 900, dtype=np.int64)
    C = np.full((len(syms), len(T)), np.nan, np.float32); Q = np.zeros((len(syms), len(T)), np.float32)
    old = np.zeros(len(syms), bool); perp = np.zeros(len(syms), bool)
    for n, s in enumerate(syms):
        a = cfg.k15(s)
        i = (a["t"] - G0) // 900
        ok = (i >= 0) & (i < len(T))
        C[n, i[ok]] = a["c"][ok]; Q[n, i[ok]] = a["qv"][ok]
        old[n] = s in full; perp[n] = s in CT.perp
        cfg.drop(s)
    is_btc = np.array([s == "BTC" for s in syms])
    IA, nA = alt_index(C, Q, old & ~is_btc)
    IC, nC = alt_index(C, Q, perp & ~is_btc)                 # для отчёта: тот же индекс только по криптоперпам (тип PERPETUAL)
    np.savez_compressed(f"{cfg.OUT}/grid.npz", syms=np.array(syms), T=T, C=C, Q=Q, full=old, perp=perp, IA=IA, nA=nA, IC=IC, nC=nC)
    k = np.searchsorted(T, [cfg.C0, cfg.MID_CD, cfg.D0, cfg.END - 900])
    print(f"перпов {len(syms)} (с полной сеткой архива {int(old.sum())}, типа PERPETUAL {int(perp.sum())}), свечей {len(T)}; "
          f"в индексе на 01.04 / 26.07 / 22.10 / 19.11: (а) {nA[k].tolist()}, все криптоперпы {nC[k].tolist()}; "
          f"уровень (а) {np.round(IA[k], 4).tolist()}, все криптоперпы {np.round(IC[k], 4).tolist()}; {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    main()
