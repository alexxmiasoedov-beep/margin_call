"""s305 — выпуски стейблкоинов для Г8 (s304): USDT в Ethereum (событие Issue), USDT в Tron (Issue, TronGrid),
USDC в Ethereum (Transfer с нулевого адреса) за 09.2020–11.2026. Узлы без ключа. Выход: /home/user/mc_data/s305/mints.csv
(время, сеть, монета, сумма $). Повторный запуск продолжает по кэшу кусков. Запуск: python3 -I fetch_mints.py"""
import json
import os
import time
import urllib.parse
import urllib.request

OUT = "/home/user/mc_data/s305"
UA = {"User-Agent": "research-script/1.0", "Content-Type": "application/json"}
ETH = "https://gateway.tenderly.co/public/mainnet"
USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
ISSUE = "0xcb8241adb0c3fdb35b70c24ce35c5eb0c17af7431c99f827d44a445ca624176a"           # keccak256("Issue(uint256)")
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
ZERO = "0x" + "0" * 64
B0 = 10_770_000                                                                       # ≈ 01.09.2020
T0, T1 = 1598918400, 1796083200                                                       # 01.09.2020 – 01.12.2026


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(6):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(ETH, data=body, headers=UA), timeout=60))
            if "result" in j:
                return j["result"]
            if "error" in j and "range" in str(j["error"]).lower():
                return "small"
        except Exception:
            pass
        time.sleep(2 + 3 * i)
    raise RuntimeError(f"{method} {params}")


def eth_logs(tag, address, topics, step):
    """Логи по кускам блоков с кэшем на диск: [(блок, время, сумма)]."""
    cache = f"{OUT}/mints_{tag}.json"
    done = json.load(open(cache)) if os.path.exists(cache) else {}
    head = int(rpc("eth_blockNumber", []), 16)
    b = B0
    while b <= head:
        key = str(b)
        if key not in done:
            e = min(head, b + step - 1)
            r = rpc("eth_getLogs", [{"address": address, "topics": topics, "fromBlock": hex(b), "toBlock": hex(e)}])
            if r == "small":
                step //= 4; continue
            done[key] = [(int(x["blockNumber"], 16), int(x.get("blockTimestamp", "0x0"), 16), int(x["data"], 16)) for x in r]
            if len(done) % 20 == 0:
                json.dump(done, open(cache, "w"))
        b += step
    json.dump(done, open(cache, "w"))
    return [x for v in done.values() for x in v]


def block_times(blocks):
    out = {}
    for b in sorted(set(blocks)):
        r = rpc("eth_getBlockByNumber", [hex(b), False])
        out[b] = int(r["timestamp"], 16)
    return out


def tron_issue():
    rows, url = [], ("https://api.trongrid.io/v1/contracts/TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t/events?"
                     + urllib.parse.urlencode(dict(event_name="Issue", only_confirmed="true", limit=200,
                                                   min_block_timestamp=T0 * 1000, order_by="block_timestamp,asc")))
    while url:
        for i in range(6):
            try:
                j = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]}), timeout=60))
                break
            except Exception:
                time.sleep(3 + 5 * i)
        else:
            raise RuntimeError(url)
        for x in j.get("data") or []:
            rows.append((x["block_timestamp"] // 1000, int(x["result"]["amount"]) / 1e6, x["transaction_id"]))
        url = ((j.get("meta") or {}).get("links") or {}).get("next")
        time.sleep(0.4)
    return rows


if __name__ == "__main__":
    t0 = time.time(); out = []
    tr = tron_issue()
    print(f"Tron USDT Issue: {len(tr)}, {time.time() - t0:.0f} с", flush=True)
    out += [(t, "tron", "USDT", a) for t, a, _ in sorted(set(tr))]
    for tag, addr, topics, dec in (("usdt_eth", USDT, [ISSUE], 6), ("usdc_eth", USDC, [TRANSFER, ZERO], 6)):
        lg = eth_logs(tag, addr, topics, 100_000)
        need = [b for b, ts, _ in lg if not ts]
        bt = block_times(need) if need else {}
        out += [(ts or bt[b], "eth", tag[:4].upper(), a / 10 ** dec) for b, ts, a in lg]
        print(f"{tag}: событий {len(lg)} (времён блоков докачано {len(need)}), {time.time() - t0:.0f} с", flush=True)
    with open(f"{OUT}/mints.csv", "w") as f:
        f.write("t,chain,coin,usd\n" + "".join(f"{t},{ch},{c},{a:.2f}\n" for t, ch, c, a in sorted(out) if T0 <= t < T1))
    print("готово", len(out), flush=True)
