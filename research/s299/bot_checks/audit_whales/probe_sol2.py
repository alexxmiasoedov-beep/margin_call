import json, time
exec(open("probe_sol.py").read().split("out = {}")[0])
res = []
for rnd in range(3):
    j, dt = rpc("getSignaturesForAddress", [PAYER, {"limit": 4}], i=rnd % 2)
    now = time.time()
    sigs = [x for x in (j.get("result") or []) if not x.get("err")]
    if not sigs:
        print("round", rnd, "no sigs", str(j)[:200]); time.sleep(3); continue
    x = sigs[0]
    t, dt2 = rpc("getTransaction", [x["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}], i=(rnd + 1) % 2)
    r = t.get("result", "NO-RESULT-KEY") if isinstance(t, dict) else None
    print(f"round {rnd}: newest sig age {now - x['blockTime']:.0f}s status {x.get('confirmationStatus')} -> getTransaction on other node:",
          "NULL" if r is None else ("ok" if isinstance(r, dict) else str(t)[:200]))
    time.sleep(4)
