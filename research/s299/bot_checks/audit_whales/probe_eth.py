import json, time, urllib.request, urllib.error, sys
UA = {"User-Agent": "research-script/1.0", "Content-Type": "application/json"}
URLS = ["https://gateway.tenderly.co/public/mainnet", "https://rpc.mevblocker.io", "https://ethereum-rpc.publicnode.com", "https://eth.llamarpc.com"]
def rpc(url, method, params, timeout=20):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    t0 = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, data=body, headers=UA), timeout=timeout)
        raw = r.read()
        return json.loads(raw), time.time() - t0, len(raw)
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "body": e.read()[:300].decode("utf-8", "replace")}, time.time() - t0, 0
    except Exception as e:
        return {"exc": repr(e)[:200]}, time.time() - t0, 0
for u in URLS:
    j, dt, n = rpc(u, "eth_blockNumber", [])
    print(u, str(j)[:200], f"{dt:.2f}s")
