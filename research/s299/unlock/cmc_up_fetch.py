"""Будущие разлоки CMC (type=upcoming) — как видит бот: до 3 страниц на монету, пока события не уйдут дальше +45 сут.
Нужны для проверки: так же ли часты крупные разлоки сразу после «сейчас», как в прошлом (иначе прошлое дописано задним
числом). Кэш cache/cmc_up/<id>.json."""
import datetime
import json
import os
import sys
import time

sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import cmc_fetch as c  # noqa: E402
import net  # noqa: E402

D = "/home/user/mc_audit/r_unlock/cache"
horizon = time.time() + 45 * 86400
for n, (cid, sym, fut) in enumerate(c.tokens()):
    p = f"{D}/cmc_up/{cid}.json"
    if os.path.exists(p):
        continue
    ev, total, ok = [], None, True
    for page in (1, 2, 3, 4, 5):
        j = net.get_json(f"{c.API}/token-unlock/event?cryptoId={cid}&type=upcoming&page={page}&limit=100", pause=0.3)
        d = (j or {}).get("data")
        if not isinstance(d, dict):
            ok = False; break
        x = d.get("tokenEvent") or []
        total = d.get("totalCount", total)
        ev += x
        if len(x) < 100:
            break
        last = datetime.datetime.fromisoformat(x[-1]["time"].replace("Z", "+00:00")).timestamp()
        if last > horizon:
            break
    if ok:
        json.dump({"total": total, "fetched": int(time.time()), "ev": ev}, open(p, "w"))
    if n % 50 == 0:
        print(n, sym, len(ev), flush=True)
print("готово", flush=True)
