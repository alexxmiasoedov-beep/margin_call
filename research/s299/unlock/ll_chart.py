"""Недельные цены токенов проектов DefiLlama (coins.llama.fi/chart, без ключа) с 09.2020 — для сверки сопоставления
с перпами по цене. Только проекты с разлоками ≥ 1% в 10.2020–10.2026. Кэш cache/ll_chart/<slug>.json."""
import json
import os
import sys
import urllib.parse

import pandas as pd

sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import net  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
os.makedirs(f"{D}/cache/ll_chart", exist_ok=True)
M = pd.read_pickle(f"{D}/out/ll_map.pkl").set_index("slug")
X = pd.read_pickle(f"{D}/out/ll_events.pkl")
a, b = pd.Timestamp("2020-10-01", tz="UTC").timestamp(), pd.Timestamp("2026-10-19", tz="UTC").timestamp()
slugs = sorted(set(X[(X["T"] >= a) & (X["T"] < b)].slug))
for n, s in enumerate(slugs):
    p = f"{D}/cache/ll_chart/{s}.json"
    if os.path.exists(p):
        continue
    keys = [M.at[s, "token"], f"coingecko:{M.at[s, 'gecko']}" if isinstance(M.at[s, "gecko"], str) else None]
    out = {}
    for k in dict.fromkeys(k for k in keys if isinstance(k, str) and k):
        j = net.get_json(f"https://coins.llama.fi/chart/{urllib.parse.quote(k, safe=':')}?start=1598918400&span=330&period=1w"
                         "&searchWidth=3d", pause=0.3, tries=3, timeout=90)
        c = (j or {}).get("coins") or {}
        v = next(iter(c.values()), None) if c else None
        out[k] = v
        if v and len(v.get("prices") or []) >= 5:
            break
    json.dump(out, open(p, "w"))
    if n % 20 == 0:
        print(n, len(slugs), s, {k: (len(v["prices"]) if v else None) for k, v in out.items()}, flush=True)
print("готово", flush=True)
