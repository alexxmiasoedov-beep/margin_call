import json, time, urllib.request, urllib.error, sys, re
exec(open("probe_eth.py").read().split("for u in URLS")[0])
LAB = "/home/user/margin_call/bot/cex_labels.tsv"
CUST = re.compile(r"prime|anchorage|falconx|bitcoin suisse|copper|bitgo|fireblocks|cumberland|galaxy|wintermute|amber|matrixport|ceffu|hex trust|komainu|cobo|paxos|custody", re.I)
cex = {}
for ln in open(LAB, encoding="utf-8"):
    p = ln.rstrip("\n").split("\t")
    if len(p) >= 2 and p[0].startswith("0x") and len(p[0]) == 42:
        cex[p[0].lower()] = (p[1], p[2] if len(p) > 2 else "")
binance = sorted(a for a, (ex, nm) in cex.items() if ex == "Binance" and not CUST.search(f"{ex} {nm}"))
print("labels", len(cex), "binance", len(binance))
TOK = {"LINK": "0x514910771af9ca656af840dff83e8264ecf986ca", "UNI": "0x1f9840a85d5af5bf1d1762f925bdaddc4201f984",
       "AAVE": "0x7fc66500c84a76ad7e9c93437bfc5ac33e2ddae9", "SHIB": "0x95ad61b0a150d79219dcf64e1e6cc01f0b64c4ce",
       "PEPE": "0x6982508145454ce325ddbe47a25d4ec3d2311933", "ENA": "0x57e114b691db790c35207b2e685d4a43181e6061",
       "ONDO": "0xfaba6f8e4a5e8ab82f62fe7c39859fa577269be3", "LDO": "0x5a98fcbea516cf06857215779fd812ca3bef1b32"}
T0 = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
head, _, _ = rpc(URLS[0], "eth_blockNumber", [])
head = int(head["result"], 16) - 3
frm = head - 299
flt = {"fromBlock": hex(frm), "toBlock": hex(head), "address": sorted(TOK.values()), "topics": [T0, None, ["0x" + "0" * 24 + a[2:] for a in binance]]}
for u in (URLS[0], URLS[2]):
    j, dt, n = rpc(u, "eth_getLogs", [flt], 30)
    res = j.get("result") if isinstance(j, dict) else None
    if not isinstance(res, list):
        print(u, "ERR", str(j)[:300]); continue
    print(u, "logs", len(res), f"{dt:.2f}s", n, "bytes; keys:", sorted(res[0].keys()) if res else None)
    tos = {}
    frm_cex = 0
    for x in res:
        to = "0x" + x["topics"][2][-40:]
        f = "0x" + x["topics"][1][-40:]
        tos[cex[to][1][:40]] = tos.get(cex[to][1][:40], 0) + 1
        frm_cex += f in cex
    print("  by recipient:", sorted(tos.items(), key=lambda kv: -kv[1])[:8], "| from labelled cex:", frm_cex)
    if res:
        print("  sample:", json.dumps(res[0])[:600])
    json.dump(res, open(f"logs_{URLS.index(u)}.json", "w"))
