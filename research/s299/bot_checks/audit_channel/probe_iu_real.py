import json, time, datetime
from harness import *
E = json.load(open("../ll_arbitrum.json"))
import time as _t
real_now = 1796106000.0   # ~2026-12-01
for who in ("ins", "all"):
    for now in (real_now, real_now - 40 * 86400, real_now - 400 * 86400):
        c = scanner._iu_candidates(E, now, who)
        print(who, datetime.datetime.utcfromtimestamp(now).strftime("%Y-%m-%d"), [(datetime.datetime.utcfromtimestamp(x["T"]).strftime("%Y-%m-%d %H:%M"), x["share"], x["names"]) for x in c])
