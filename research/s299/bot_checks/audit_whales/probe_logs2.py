import json, re, collections
exec(open("probe_eth.py").read().split("for u in URLS")[0])
CUST = re.compile(r"prime|anchorage|falconx|bitcoin suisse|copper|bitgo|fireblocks|cumberland|galaxy|wintermute|amber|matrixport|ceffu|hex trust|komainu|cobo|paxos|custody", re.I)
cex = {}
for ln in open("/home/user/margin_call/bot/cex_labels.tsv", encoding="utf-8"):
    p = ln.rstrip("\n").split("\t")
    if len(p) >= 2 and p[0].startswith("0x") and len(p[0]) == 42:
        cex[p[0].lower()] = (p[1], p[2] if len(p) > 2 else "")
binance = sorted(a for a, (ex, nm) in cex.items() if ex == "Binance" and not CUST.search(f"{ex} {nm}"))
HOT = "0x690c3eebf6ee237f00fc96f9766282f096c191cc"
TOK = {"LINK": ("0x514910771af9ca656af840dff83e8264ecf986ca", 18), "UNI": ("0x1f9840a85d5af5bf1d1762f925bdaddc4201f984", 18),
       "AAVE": ("0x7fc66500c84a76ad7e9c93437bfc5ac33e2ddae9", 18), "SHIB": ("0x95ad61b0a150d79219dcf64e1e6cc01f0b64c4ce", 18),
       "PEPE": ("0x6982508145454ce325ddbe47a25d4ec3d2311933", 18), "ENA": ("0x57e114b691db790c35207b2e685d4a43181e6061", 18),
       "ONDO": ("0xfaba6f8e4a5e8ab82f62fe7c39859fa577269be3", 18), "LDO": ("0x5a98fcbea516cf06857215779fd812ca3bef1b32", 18)}
by = {a: s for s, (a, d) in TOK.items()}
T0 = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
h, _, _ = rpc(URLS[0], "eth_blockNumber", [])
head = int(h["result"], 16) - 3
rows = []
for k in range(4):
    b, a = head - k * 300, head - k * 300 - 299
    j, dt, n = rpc(URLS[0], "eth_getLogs", [{"fromBlock": hex(a), "toBlock": hex(b), "address": sorted(by), "topics": [T0, None, ["0x" + "0" * 24 + x[2:] for x in binance]]}], 30)
    r = j.get("result") if isinstance(j, dict) else None
    if not isinstance(r, list):
        print("ERR", str(j)[:200]); continue
    rows += r
print("логов за 1200 блоков:", len(rows))
c_to = collections.Counter(); unl = []
for x in rows:
    to = "0x" + x["topics"][2][-40:]; f = "0x" + x["topics"][1][-40:]
    amt = int(x["data"], 16) / 1e18
    c_to[(cex[to][1][:30], "от биржи" if f in cex else "не от биржи")] += 1
    if to != HOT and f not in cex and amt > 0:
        unl.append((by[x["address"]], f, cex[to][1], round(amt, 2)))
for k, v in sorted(c_to.items(), key=lambda kv: -kv[1]):
    print(" ", k, v)
print("не от бирж на старые адреса Binance (не на горячий):")
for u in unl: print("  ", u)
json.dump(rows, open("logs_4h.json", "w"))
