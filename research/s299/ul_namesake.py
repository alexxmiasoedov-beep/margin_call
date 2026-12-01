"""Перепроверка 🔓: монеты списка разлоков CoinMarketCap без цены, чей тикер совпадает с перпом Binance (сверка цены
в боте для них не работает: scanner.py, ratio = … if px > 0 else 1.0), и их будущие разлоки по правилу 🔓.
Запуск: python3 -I ul_namesake.py"""
import json
import math
import sys
import time
import urllib.request

API = "https://api.coinmarketcap.com/data-api/v3/token-unlock"
UA = {"User-Agent": "research-script/1.0"}


def get(u):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception:
            time.sleep(1 + 2 * i)
    return None


def main():
    rows, page, pages = [], 1, 1
    while page <= min(pages, 40):
        d = (get(f"{API}/listing?start={page}&limit=100") or {}).get("data") or {}
        rs = d.get("tokenUnlockList") or []
        if not rs:
            break
        pages = math.ceil(int(d.get("totalCount") or 0) / 100)
        rows += rs; page += 1
    print("монет в списке разлоков:", len(rows))
    perps = set(json.load(open(sys.argv[1]))) if len(sys.argv) > 1 else None
    nopx = []
    for r in rows:
        px = float(((r.get("quotes") or [{}])[0] or {}).get("price") or 0)
        if px <= 0:
            nopx.append(r)
    print("без цены CMC:", len(nopx))
    out = []
    now = time.time()
    for r in nopx:
        sym = str(r.get("symbol", "")).upper()
        if perps is not None and not any(p + sym in perps for p in ("", "1000", "10000", "100000", "1000000")):
            continue
        cid = r["cryptoId"]
        ev = []
        for pg in (1, 2):
            d = (get(f"{API}/event?cryptoId={cid}&type=upcoming&page={pg}&limit=100") or {}).get("data") or {}
            e = d.get("tokenEvent") or []
            ev += e
            if len(e) < 100:
                break
            time.sleep(0.2)
        out.append((sym, r.get("name"), cid, float(r.get("circulatingSupply") or 0), float(r.get("totalSupply") or 0) if r.get("totalSupply") else 0.0, ev))
        time.sleep(0.2)
    for sym, name, cid, circ, tot, ev in out:
        near = [e for e in ev if 0 < int(e.get("unlockDate", 0)) / 1000 - now < 60 * 86400]
        print(f"{sym:10s} {str(name)[:28]:28s} id {cid}: в обращении {circ:.3g}, будущих событий {len(ev)}, в ближайшие 60 сут {len(near)}")
        for e in near[:4]:
            amt = sum(float(a.get("tokenAmount") or a.get("unlockAmount") or 0) for a in (e.get("allocations") or [])) or float(e.get("tokenAmount") or e.get("unlockAmount") or 0)
            print("      ", time.strftime("%d.%m.%Y %H:%M", time.gmtime(int(e["unlockDate"]) / 1000)), "| объём", f"{amt:.4g}",
                  "|", f"{amt / circ * 100:.1f}% обращения" if circ > 0 else "обращение 0",
                  "|", [(a.get("allocationName"), a.get("vestingType")) for a in (e.get("allocations") or [])][:3])
    json.dump([(s, n, c) for s, n, c, *_ in out], open("namesakes.json", "w"), ensure_ascii=False)


main()
