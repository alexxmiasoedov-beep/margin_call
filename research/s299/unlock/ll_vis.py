"""Какие разовые разлоки DefiLlama бот мог видеть заранее. Раздел = (проект, получатель из description).
«Задним числом» (after-the-fact) — раздел, у которого все cliff-события kind == "continuous", в файле нет ни одного будущего
события (timestamp > момента загрузки), событий ≥ 3 и объёмы непостоянны (коэффициент вариации > 5%): так выглядят
учёт фактических выплат в сети (казначейские выводы, эмиссии стимулов, разблокировки Chainlink). Для каждого события-суток
считаем долю без таких разделов (share_vis). Выход out/ll_vis.pkl: (slug, who, day) → share_vis, aft_part; out/ll_aft.pkl —
список разделов «задним числом»."""
import glob
import json
import os
import re

import numpy as np
import pandas as pd

D = "/home/user/mc_audit/r_unlock"
DAY = 86400
INS = ("insiders", "privateSale")
NOT = ("noncirculating", "burned")
H = json.load(open(f"{D}/cache/ll_hdr.json"))
R1 = re.compile(r"unlocked from (.+?) on \{timestamp\}")
R2 = re.compile(r"of (.+?) tokens (?:were|will be) unlocked")


def recip(desc):
    m = R1.search(desc) or R2.search(desc)
    return m.group(1) if m else desc


rows, aft_rows, nokind = [], [], 0
for f in sorted(glob.glob(f"{D}/cache/ll/*.json")):
    slug = os.path.basename(f)[:-5]
    E = json.load(open(f))
    now = H[slug]["fetched"]
    evs = []
    for ev in (E.get("metadata") or {}).get("events") or []:
        if not isinstance(ev, dict) or ev.get("unlockType") != "cliff":
            continue
        try:
            t = int(float(ev["timestamp"])); n = sum(float(x) for x in (ev.get("noOfTokens") or [0]))
        except (KeyError, TypeError, ValueError):
            continue
        if n <= 0:
            continue
        if ev.get("kind") is None:
            nokind += 1
        evs.append((t, n, ev.get("category"), ev.get("kind"), recip(str(ev.get("description") or ""))))
    if not evs:
        continue
    d = pd.DataFrame(evs, columns=["t", "n", "cat", "kind", "rec"])
    aft = set()
    for rec, g in d.groupby("rec"):
        if (g.kind == "continuous").all() and (g.t > now).sum() == 0 and len(g) >= 3 and g.n.std() / g.n.mean() > 0.05:
            ongoing = bool(g.t.max() > now - 120 * DAY)       # раздел «живой», а будущих событий нет — учёт по факту
            if ongoing:
                aft.add(rec)
            aft_rows.append(dict(slug=slug, rec=rec, ongoing=ongoing, cat="|".join(sorted(set(map(str, g.cat)))), n=len(g),
                                 first=pd.Timestamp(g.t.min(), unit="s").strftime("%Y-%m-%d"),
                                 last=pd.Timestamp(g.t.max(), unit="s").strftime("%Y-%m-%d"), med=g.n.median(), mx=g.n.max()))
    d["aft"] = d.rec.isin(aft); d["day"] = d.t // DAY
    for who in ("ins", "all"):
        x = d[d.cat.isin(INS)] if who == "ins" else d[~d.cat.isin(NOT)]
        for day, g in x.groupby("day"):
            rows.append(dict(slug=slug, who=who, day=int(day), n_all=g.n.sum(), n_vis=g[~g.aft].n.sum(), aft_part=bool(g.aft.any())))
V = pd.DataFrame(rows)
V.to_pickle(f"{D}/out/ll_vis.pkl")
A = pd.DataFrame(aft_rows)
A.to_pickle(f"{D}/out/ll_aft.pkl")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); pd.set_option("display.max_colwidth", 60)
print("cliff-событий без поля kind:", nokind)
print("разделов «задним числом»:", len(A), "в проектах:", A.slug.nunique())
print(A.sort_values(["slug", "rec"]).to_string())
