"""Разовые разлоки DefiLlama — своя реализация правила 🔑 (U2) и 🔑⁺ (U6) по описанию бота (_iu_candidates) и ВЫВОДЫ s139/s142:
- события metadata.events с unlockType == "cliff";
- U2: категория insiders или privateSale; U6: любая, кроме noncirculating и burned;
- события одних суток UTC проекта складываются, срок T — самое раннее;
- монеты в обращении по расписанию: сумма по разделам documentedData.data (кроме разделов, названных в
  categories.noncirculating) последнего значения unlocked с timestamp ≤ T − 1 сут;
- доля = токены / обращение ≥ 1%.
Выход: out/ll_events.pkl — строки (slug, who, day, T, n, circ, share, …) за всё время."""
import glob
import json
import os
import sys
from bisect import bisect_right

import pandas as pd

D = "/home/user/mc_audit/r_unlock"
DAY = 86400
INS = ("insiders", "privateSale")
NOT = ("noncirculating", "burned")


def sections(E):
    nonc = set((E.get("categories") or {}).get("noncirculating") or [])
    out = []
    for sec in (E.get("documentedData") or {}).get("data") or []:
        if not isinstance(sec, dict) or sec.get("label") in nonc:
            continue
        pts = []
        for p in sec.get("data") or []:
            try:
                pts.append((float(p["timestamp"]), float(p.get("unlocked") or 0)))
            except (KeyError, TypeError, ValueError):
                continue
        if pts:
            pts.sort()
            out.append(([a for a, _ in pts], [b for _, b in pts], sec.get("label")))
    return out


def circ_at(secs, lim):
    tot = 0.0
    for ts, un, _ in secs:
        i = bisect_right(ts, lim) - 1
        if i >= 0:
            tot += un[i]
    return tot


def day_events(E, who):
    """{сутки: dict(T, n, parts=[(t, n, category, kind, description)])}"""
    agg = {}
    for ev in (E.get("metadata") or {}).get("events") or []:
        if not isinstance(ev, dict) or ev.get("unlockType") != "cliff":
            continue
        cat = ev.get("category")
        if (cat not in INS) if who == "ins" else (cat in NOT):
            continue
        try:
            t = int(float(ev["timestamp"]))
            n = sum(float(x) for x in (ev.get("noOfTokens") or [0]))
        except (KeyError, TypeError, ValueError):
            continue
        if n <= 0:
            continue
        a = agg.setdefault(t // DAY, {"T": t, "n": 0.0, "parts": []})
        a["T"] = min(a["T"], t); a["n"] += n
        a["parts"].append((t, n, cat, ev.get("kind"), str(ev.get("description") or "")[:80]))
    return agg


def build():
    rows = []
    for f in sorted(glob.glob(f"{D}/cache/ll/*.json")):
        slug = os.path.basename(f)[:-5]
        try:
            E = json.load(open(f))
        except Exception:                                    # noqa: BLE001
            print("не разобрать", slug); continue
        if not isinstance(E, dict):
            continue
        secs = sections(E)
        for who in ("ins", "all"):
            for day, a in day_events(E, who).items():
                c = circ_at(secs, a["T"] - DAY)
                if c <= 0:
                    continue
                sh = a["n"] / c * 100
                if sh < 1.0:
                    continue
                n_ins = sum(p[1] for p in a["parts"] if p[2] in INS)
                kinds = sorted({str(p[3]) for p in a["parts"]})
                cats = sorted({str(p[2]) for p in a["parts"]})
                big = max(a["parts"], key=lambda p: p[1])
                rows.append(dict(slug=slug, who=who, day=day, T=a["T"], n=a["n"], circ=c, share=sh, ins_share=n_ins / c * 100,
                                 kinds="|".join(kinds), cats="|".join(cats), nparts=len(a["parts"]), big_cat=big[2],
                                 big_kind=big[3], big_desc=big[4]))
    X = pd.DataFrame(rows).sort_values(["T", "slug", "who"]).reset_index(drop=True)
    X.to_pickle(f"{D}/out/ll_events.pkl")
    return X


if __name__ == "__main__":
    X = build()
    print("событий-суток ≥ 1%:", X.groupby("who").size().to_dict(), "проектов:", X.groupby("who").slug.nunique().to_dict())
    for y in range(2019, 2028):
        a, b = pd.Timestamp(f"{y}-01-01", tz="UTC").timestamp(), pd.Timestamp(f"{y + 1}-01-01", tz="UTC").timestamp()
        print(y, X[(X["T"] >= a) & (X["T"] < b)].groupby("who").size().to_dict())
