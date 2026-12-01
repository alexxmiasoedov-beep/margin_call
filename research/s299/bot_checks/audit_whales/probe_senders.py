import json, collections
exec(open("probe_eth.py").read().split("for u in URLS")[0])
rows = json.load(open("logs_4h.json"))
HOT = "0x690c3eebf6ee237f00fc96f9766282f096c191cc"
c = collections.Counter("0x" + x["topics"][1][-40:] for x in rows if "0x" + x["topics"][2][-40:] == HOT)
print("разных отправителей на горячий кошелёк:", len(c), "из", sum(c.values()), "переводов; топ:", c.most_common(8))
T0 = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
toks = sorted({x["address"] for x in rows})
blocks = [int(x["blockNumber"], 16) for x in rows]
lo, hi = min(blocks), max(blocks)
for snd, _ in c.most_common(3):
    # входящие переводы тех же токенов на адрес отправителя за те же 1200 блоков
    j, dt, n = rpc(URLS[0], "eth_getLogs", [{"fromBlock": hex(lo), "toBlock": hex(hi), "address": toks, "topics": [T0, None, "0x" + "0" * 24 + snd[2:]]}], 30)
    r = j.get("result") if isinstance(j, dict) else None
    if not isinstance(r, list):
        print(snd, "ERR", str(j)[:200]); continue
    src = collections.Counter("0x" + x["topics"][1][-40:] for x in r)
    print(snd, "входящих переводов:", len(r), "| разных источников:", len(src), "| топ:", src.most_common(4))
