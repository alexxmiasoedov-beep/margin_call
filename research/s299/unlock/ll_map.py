"""Сопоставление проектов DefiLlama с перпами: тикер и цена токена по coins.llama.fi/prices/current (ключ metadata.token,
запасной — coingecko:<gecko_id>), как в боте (_iu_price); перп — тикер с приставками 1000… в хранилищах aud.
Кэш cache/ll_px_current.json; выход out/ll_map.pkl."""
import glob
import json
import os
import pickle
import re
import sys
import urllib.parse

import pandas as pd

sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import net  # noqa: E402

D = "/home/user/mc_audit/r_unlock"
PREF = ("", "1000", "10000", "100000", "1000000")           # как _fut_sym бота


def main():
    meta = {}
    for f in sorted(glob.glob(f"{D}/cache/ll/*.json")):
        slug = os.path.basename(f)[:-5]
        try:
            E = json.load(open(f))
        except Exception:                                    # noqa: BLE001
            continue
        md = E.get("metadata") or {}
        meta[slug] = dict(name=E.get("name"), token=md.get("token"), gecko=E.get("gecko_id"), ticker=md.get("ticker"))
    keys = []
    for m in meta.values():
        if m["token"]:
            keys.append(str(m["token"]))
        if m["gecko"]:
            keys.append(f"coingecko:{m['gecko']}")
    keys = list(dict.fromkeys(keys))
    cp = f"{D}/cache/ll_px_current.json"
    C = json.load(open(cp)) if os.path.exists(cp) else {}
    todo = [k for k in keys if k not in C]
    for i in range(0, len(todo), 20):
        part = todo[i:i + 20]
        j = net.get_json("https://coins.llama.fi/prices/current/" + ",".join(urllib.parse.quote(k, safe=":") for k in part))
        got = (j or {}).get("coins") or {}
        low = {k.lower(): v for k, v in got.items()}
        for k in part:
            C[k] = got.get(k) or low.get(k.lower()) or None
        json.dump(C, open(cp, "w"))
        print(i, len(todo), flush=True)
    P3 = pickle.load(open(f"{D}/out/daily_P3.pkl", "rb")); P1 = pickle.load(open(f"{D}/out/daily_P1.pkl", "rb"))
    rows = []
    for slug, m in meta.items():
        sym = px = src = None
        for k in (m["token"], f"coingecko:{m['gecko']}" if m["gecko"] else None):
            c = C.get(str(k)) if k else None
            if c and c.get("symbol") and float(c.get("price") or 0) > 0:
                sym, px, src = re.sub(r"[^A-Z0-9]", "", str(c["symbol"]).upper()), float(c["price"]), ("token" if k == m["token"] else "gecko")
                break
        f3 = next((p + sym for p in PREF if sym and p + sym in P3), None)
        f1 = next((p + sym for p in PREF if sym and p + sym in P1), None)
        rows.append(dict(slug=slug, name=m["name"], token=m["token"], gecko=m["gecko"], ticker=m["ticker"], sym=sym, px_now=px,
                         src=src, fut3=f3, fut1=f1))
    M = pd.DataFrame(rows)
    M.to_pickle(f"{D}/out/ll_map.pkl")
    print("проектов", len(M), "с тикером", M.sym.notna().sum(), "перп P3", M.fut3.notna().sum(), "перп P1/P2", M.fut1.notna().sum(),
          "любой", (M.fut3.notna() | M.fut1.notna()).sum())
    print("без тикера:", M[M.sym.isna()].slug.tolist())
    d = M[M.fut3.notna() | M.fut1.notna()]
    dup = d[d.duplicated("sym", keep=False)].sort_values("sym")
    print("один тикер у нескольких проектов:\n", dup[["slug", "sym", "token", "gecko", "px_now"]].to_string())


if __name__ == "__main__":
    main()
