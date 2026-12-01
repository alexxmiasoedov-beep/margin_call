import json, datetime
from harness import *
E = json.load(open("../ll_arbitrum.json"))
ev = [e for e in E["metadata"]["events"] if e["unlockType"] == "cliff"]
f = lambda t: datetime.datetime.utcfromtimestamp(t).strftime("%Y-%m-%d %H:%M")
print([ (f(e["timestamp"]), e["category"], e["noOfTokens"]) for e in ev[-9:]])
for d in ("2026-12-08", "2027-01-08", "2027-02-10"):
    now = datetime.datetime.fromisoformat(d + "T00:00:00+00:00").timestamp()
    for who in ("ins", "all"):
        c = scanner._iu_candidates(E, now, who)
        print(d, who, [(f(x["T"]), x["share"], x["names"]) for x in c])
