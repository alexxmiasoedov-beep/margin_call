"""CoinMarketCap data-api (без ключа): список монет с разлоками, прошлые события разлока (до 01.12.2022), дневная история
цены и монет в обращении 11.2022–11.2026 — для монет, чей тикер (с приставками 1000…) есть среди перпов хранилищ aud.
Кэш: cache/cmc_listing.json, cache/cmc_ev/<id>.json, cache/cmc_hist/<id>.json. Запуск: python3 -I cmc_fetch.py"""
import glob
import json
import os
import sys

sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import net  # noqa: E402

D = "/home/user/mc_audit/r_unlock/cache"
API = "https://api.coinmarketcap.com/data-api/v3"
OLDEST = "2022-12-01"
PREF = ("", "1000", "10000", "100000", "1000000", "1M")
RANGES = ((1667260800, 1698796800), (1698796800, 1730419200), (1730419200, 1761955200), (1761955200, 1796083200))
# 01.11.2022–01.11.2023–01.11.2024–01.11.2025–01.12.2026: не длиннее ~13 мес., иначе API прореживает до 2 сут


def perps():
    out = set()
    for d in ("/home/user/mc_data/audit/k15_p3", "/home/user/mc_data/audit/k15"):
        out |= {os.path.basename(f)[:-8] for f in glob.glob(f"{d}/*USDT.npz")}
    return out


def listing():
    p = f"{D}/cmc_listing.json"
    if os.path.exists(p):
        return json.load(open(p))
    rows, page, pages = [], 1, 1
    while page <= min(pages, 40):
        j = net.get_json(f"{API}/token-unlock/listing?start={page}&limit=100")
        d = (j or {}).get("data") or {}
        x = d.get("tokenUnlockList")
        if not isinstance(x, list):
            raise SystemExit(f"список: сбой на странице {page}")
        if not x:
            break
        pages = -(-int(d.get("totalCount") or 0) // 100)
        rows += x; page += 1
    json.dump(rows, open(p, "w"))
    return rows


def events(cid):
    p = f"{D}/cmc_ev/{cid}.json"
    if os.path.exists(p):
        return
    ev, page, total = [], 1, None
    while page <= 40:
        j = net.get_json(f"{API}/token-unlock/event?cryptoId={cid}&type=past&page={page}&limit=100", pause=0.3)
        if j is None or "data" not in j or not isinstance(j["data"], dict):
            print("события: сбой", cid, page, flush=True)
            return                                           # сбой — не кэшируем
        x = j["data"].get("tokenEvent") or []
        total = j["data"].get("totalCount", total)
        ev += x
        if len(x) < 100 or x[-1]["time"][:10] < OLDEST:
            break
        page += 1
    json.dump({"total": total, "pages": page, "ev": ev}, open(p + ".tmp", "w"))
    os.replace(p + ".tmp", p)


def hist(cid):
    p = f"{D}/cmc_hist/{cid}.json"
    if os.path.exists(p):
        return
    out = []
    for a, b in RANGES:
        j = net.get_json(f"{API}/cryptocurrency/historical?id={cid}&convertId=2781&timeStart={a}&timeEnd={b}&interval=1d", pause=0.3)
        if j is None or "data" not in j or not isinstance(j["data"], dict):
            print("история: сбой", cid, a, flush=True)
            return
        for q in j["data"].get("quotes") or []:
            u = q["quote"]
            out.append([q["timeClose"][:10], u.get("close"), u.get("volume"), u.get("marketCap"), u.get("circulatingSupply")])
    json.dump(out, open(p + ".tmp", "w"))
    os.replace(p + ".tmp", p)


def tokens():
    P = perps()
    out = []
    for r in listing():
        sym = str(r.get("symbol") or "").strip().upper()
        fut = next((p + sym for p in PREF if p + sym in P), None)
        if sym and fut:
            out.append((int(r["cryptoId"]), sym, fut))
    return out


if __name__ == "__main__":
    T = tokens()
    print("монет в списке", len(listing()), "с перпом", len(T), flush=True)
    for n, (cid, sym, fut) in enumerate(T):
        events(cid)
        if n % 25 == 0:
            print("события", n, sym, flush=True)
    for n, (cid, sym, fut) in enumerate(T):
        hist(cid)
        if n % 25 == 0:
            print("история", n, sym, flush=True)
    print("готово", flush=True)
