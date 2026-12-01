import pickle, re, time, collections
A = pickle.load(open("/home/user/mc_data/s10/ann.pkl", "rb"))
print(type(A), len(A)); it = list(A.items())[:3]; print(it)
f = lambda x: time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(x / 1000))
ts = sorted(a["ts"] for a in A.values()); print(f(ts[0]), f(ts[-1]))
print(collections.Counter(a["cat"] for a in A.values()))
FAM = {"list": r"\bWill List\b", "hodler": r"HODLer Airdrops|Launchpool|Megadrop", "margin": r"Will Add .*\bMargin\b|^Binance Adds .*\bMargin\b"}
n = collections.Counter()
rows = []
for a in A.values():
    t = a["title"]
    if "Alpha" in t or "Futures" in t: continue
    for fam, p in FAM.items():
        if re.search(p, t): n[fam] += 1; rows.append((a["ts"], fam, t))
print(n)
rows.sort()
for r in rows[-25:]: print(f(r[0]), r[1], "|", r[2][:150])
# по годам
print(collections.Counter(time.gmtime(r[0] / 1000).tm_year for r in rows))
