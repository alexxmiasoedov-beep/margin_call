"""s301 — дневная история CoinMarketCap (data-api без ключа, cryptocurrency/historical) для монет с тикером фьючерсов
наблюдений комитета: цена закрытия, монеты в обращении, капитализация. Монеты CMC с тем же тикером — из снимка
`s167/cmc_map_all.json` (все статусы, как в s171/k3.py и s216). Два окна, как у s171/k3.hist: 15.01.2025–31.12.2025
и 31.12.2025–21.11.2026 (первое нужно только прежнему выбору монеты CMC по медиане цены).
Кэш — s301/cmc/<id>.json: [[дата закрытия, монет в обращении, цена закрытия, капитализация], …].
Запуск: python3 -I fetch_cmc.py"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402

API = "https://api.coinmarketcap.com/data-api/v3"
UA = {"User-Agent": "research-script/1.0", "Accept": "application/json"}
EDGES = [cfg.ts("2025-01-15"), cfg.ts("2025-12-31"), cfg.ts("2026-11-21")]
_lock = threading.Lock()
_next = [0.0]


def get(url):
    for i in range(6):
        with _lock:
            now = time.time(); t = max(now, _next[0]); _next[0] = t + 0.5       # не чаще 2 запросов в секунду
        if t > now:
            time.sleep(t - now)
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("  429 — пауза 60 с", flush=True)
            time.sleep(60 if e.code == 429 else 4 + 4 * i)
        except Exception:
            time.sleep(4 + 4 * i)
    return None


def hist(cid):
    path = f"{cfg.OUT}/cmc/{cid}.json"
    if os.path.exists(path):
        return 0
    out = []
    for t0, t1 in zip(EDGES[:-1], EDGES[1:]):
        d = get(f"{API}/cryptocurrency/historical?id={cid}&convertId=2781&timeStart={t0}&timeEnd={t1}&interval=1d")
        if d is None:
            return -1                                              # сбой — файл не пишем, повтор при следующем запуске
        for q in (d.get("data") or {}).get("quotes") or []:
            u = q["quote"]
            out.append([q["timeClose"][:10], u.get("circulatingSupply"), u.get("close"), u.get("marketCap")])
    json.dump(out, open(path + ".tmp", "w")); os.replace(path + ".tmp", path)
    return 1


def main():
    import panel
    os.makedirs(f"{cfg.OUT}/cmc", exist_ok=True)
    posts, _ = panel.load_posts()
    st = panel.build_st(posts)
    CT = panel.Contracts(); CT.install()
    obs = sorted(set(panel.observations(st, CT, cfg.C0, cfg.END)) | set(panel.observations_research(st, CT, cfg.C0, cfg.END)))
    perps = sorted({fs for _, _, fs in obs})
    by = {}
    for c in json.load(open(f"{cfg.D}/s167/cmc_map_all.json")):
        by.setdefault(str(c.get("symbol") or "").upper(), []).append(c)
    ids = sorted({c["id"] for fs in perps for c in by.get(cfg.base_mult(fs)[0], [])})
    json.dump({fs: [c["id"] for c in by.get(cfg.base_mult(fs)[0], [])] for fs in perps}, open(f"{cfg.OUT}/meta/cmc_ids.json", "w"))
    todo = [i for i in ids if not os.path.exists(f"{cfg.OUT}/cmc/{i}.json")]
    print(f"перпов {len(perps)}, без монеты CMC с тем же тикером {sum(1 for fs in perps if not by.get(cfg.base_mult(fs)[0]))}, "
          f"монет CMC {len(ids)}, докачать {len(todo)}", flush=True)
    t0, done, bad = time.time(), 0, 0
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(hist, todo):
            done += 1; bad += r == -1
            if done % 200 == 0:
                print(f"  {done}/{len(todo)} за {time.time() - t0:.0f} с, сбоев {bad}", flush=True)
    print(f"готово: {done}, сбоев {bad}, {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    main()
