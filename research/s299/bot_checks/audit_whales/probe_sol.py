import json, time, urllib.request, urllib.error, sys
UA = {"User-Agent": "research-script/1.0", "Content-Type": "application/json"}
RPC = ("https://api.mainnet-beta.solana.com", "https://api.mainnet.solana.com")
PAYER = "5JPAWfhLNsYVk3tPpD3gHvpHbvaXDbpUpy1wUfQVYRS2"
HOT0 = "8DfHuYFv7VQ6wgcGtVDN2vtFn5ezF52hHNtPWYcqm8hU"
def rpc(method, params, i=0, timeout=25):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    t0 = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(RPC[i], data=body, headers=UA), timeout=timeout)
        return json.loads(r.read()), time.time() - t0
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "body": e.read()[:300].decode("utf-8", "replace")}, time.time() - t0
    except Exception as e:
        return {"exc": repr(e)[:200]}, time.time() - t0
out = {}
j, dt = rpc("getSignaturesForAddress", [PAYER, {"limit": 10}])
print("payer sigs:", str(j)[:300], f"{dt:.2f}s")
out["payer_sigs"] = j
sigs = [x for x in (j.get("result") or []) if not x.get("err")][:3]
out["tx"] = []
for x in sigs:
    time.sleep(1.2)
    t, dt = rpc("getTransaction", [x["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}], i=1)
    out["tx"].append(t)
    r = t.get("result") if isinstance(t, dict) else None
    print("tx", x["signature"][:16], "blockTime", x.get("blockTime"), "->", "null" if r is None else "ok", str(t)[:120] if r is None else "", f"{dt:.2f}s")
json.dump(out, open("sol_probe1.json", "w"))
