"""s301 — сверка своего расчёта сделки (trades.trade) с движком перепроверки mc_audit/aud.trade (= research/s299/aud.py)
на случайных отметках сетки 4 ч монет канала за 04–09.2026: шорт 4 ч, стоп +10%, без тейка. Запуск: python3 -I engine_check.py"""
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/home/user/mc_audit" if os.path.exists("/home/user/mc_audit/aud.py") else os.path.join(HERE, "..", "s299"))
import cfg  # noqa: E402
import aud  # noqa: E402
import trades as TR  # noqa: E402


def main():
    st = aud.Store("P3")
    syms = open(f"{cfg.OUT}/meta/obs_perps.txt").read().split()
    random.seed(301)
    n = bad = none = stops = 0
    for s in random.sample(syms, 60):
        a = cfg.k15(s); k = st.k(s)
        if a is None or k is None:
            continue
        ft, fr = cfg.fund(s)
        for _ in range(40):
            T = random.randrange(cfg.C0, cfg.ts("2026-09-25"), cfg.G4)
            i = int(np.searchsorted(a["t"], T - 900))
            if i >= len(a["t"]) or a["t"][i] != T - 900:
                continue
            x = TR.trade(a, ft, fr, i, 16)
            y = aud.trade(st, s, aud.idx_close_at(k, T), side=-1, tp=None, sl=0.10, bars=16)
            n += 1
            if x is None or y is None:
                none += 1; bad += (x is None) != (y is None); continue
            stops += x[3]
            if abs(x[0] - y["net"]) > 1e-9 or x[5] != y["t1"] or x[3] != (y["why"] == "стоп"):
                bad += 1
                if bad <= 5:
                    print("расхождение:", s, cfg.iso(T), x, y)
    print(f"сделок сверено {n}, расхождений {bad}, без сделки у обоих {none}, стопов {stops}")


if __name__ == "__main__":
    main()
