"""Цена DefiLlama на момент входа каждой сделки 🔑⁺ 2024–2026 (coins.llama.fi/batchHistorical, searchWidth 6h) — чтобы оценить,
как часто сверка цены бота (0,8–1,25 к цене перпа) отбросила бы сделку из-за данных DefiLlama. Кэш cache/ll_pxhist/<slug>.json."""
import json
import os
import sys
import urllib.parse

import pandas as pd

sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import net  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
M = pd.read_pickle(f"{D}/out/ll_map.pkl").set_index("slug")
X = pd.read_pickle(f"{D}/out/ll_trades_diag2.pkl")
X = X[(X.who == "all") & (X.per == "P3")]
for n, (slug, G) in enumerate(X.groupby("slug")):
    p = f"{D}/cache/ll_pxhist/{slug}.json"
    if os.path.exists(p):
        continue
    keys = [k for k in (M.at[slug, "token"], f"coingecko:{M.at[slug, 'gecko']}" if isinstance(M.at[slug, "gecko"], str) else None)
            if isinstance(k, str) and k]
    tt = sorted(set(int(t) for t in G.t0))
    out = {}
    for k in keys:
        res = []
        for i in range(0, len(tt), 30):
            q = urllib.parse.quote(json.dumps({k: tt[i:i + 30]}, separators=(",", ":")))
            j = net.get_json(f"https://coins.llama.fi/batchHistorical?coins={q}&searchWidth=6h", pause=0.3, tries=3)
            c = (j or {}).get("coins") or {}
            v = next(iter(c.values()), None) if c else None
            res += (v or {}).get("prices") or []
        out[k] = res
        if len(res) >= 0.8 * len(tt):
            break
    json.dump({"tt": tt, "px": out}, open(p, "w"))
    if n % 20 == 0:
        print(n, slug, len(tt), {k: len(v) for k, v in out.items()}, flush=True)
print("готово", flush=True)
