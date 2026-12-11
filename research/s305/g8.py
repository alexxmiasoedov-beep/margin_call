"""s305 — Г8 «выпуск стейблкоинов» (s304): выпуски USDT (Ethereum, Tron) и USDC (Ethereum) одного часа складываются;
час с суммой ≥ 250 млн $ → лонг всех пяти монет по закрытию часа на 72 ч, стоп −15%; новое событие — не раньше чем через
72 ч после прошлого. Запуск: python3 -I g8.py"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/user/mc_research/research/s303")
from mj import BAR, COINS, G0, H, N, PER, grid, report, trade  # noqa: E402

G = grid()
M = pd.read_csv("/home/user/mc_data/s305/mints.csv")
M["h"] = M.t // H * H
print("выпусков:", M.groupby(["chain", "coin"]).usd.agg(["size", "sum"]).assign(sum=lambda d: (d["sum"] / 1e9).round(1)).to_dict("index"))
hs = M.groupby("h").usd.sum()
big = hs[hs >= 250e6]
ev, last = [], -10 ** 12
for h, usd in big.items():
    if h - last < 72 * H:
        continue
    last = h; ev.append((int(h), float(usd)))
print(f"часов с выпуском ≥ 250 млн $: {len(big)}, событий (через 72 ч): {len(ev)}")
for p, (a, b) in PER.items():
    print(f"  {p}: событий {sum(a <= h < b for h, _ in ev)}")
rows = []
for h, usd in ev:
    j = (h + H - G0) // BAR - 1                                                # свеча, закрывающаяся в конце часа выпуска
    for c in COINS:
        x = trade(G[c], j, 1, 288, 0.15)
        if not x:
            continue
        pl = [trade(G[c], j + d * 96, 1, 288, 0.15) for d in (-21, -14, -7, 7, 14, 21) if 0 <= j + d * 96 < N - 300]
        pl = [y[0] for y in pl if y]
        rows.append(dict(c=c, T=int(h + H), usd=usd, r=x[0], pl=np.mean(pl) if pl else np.nan))
R = pd.DataFrame(rows)
R.to_pickle("/home/user/mc_data/s305/g8.pkl")
ok = report(R, "r", "pl", "Г8 основная: выпуск стейблкоинов ≥ 250 млн $ за час → лонг пяти монет 72 ч, стоп −15%")
report(R[R.usd >= 1e9], "r", "pl", "Г8 для отчёта: выпуск ≥ 1 млрд $")
for c in COINS:
    x = R[R.c == c]
    print(f"     {c}: n {len(x)}, среднее {x.r.mean():+.2%}")
print("Г8:", "ПОДХОДИТ" if ok else "нет")
