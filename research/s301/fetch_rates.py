"""s301 — ставки займа маржи Binance после конца s11/rates (22.10.2026) из источника бота (bapi сайта
`history-interest-rate`, scanner.C4_RATES) для монет наблюдений с 19.10.2026: окна по 31 сут до 01.12.2026.
Актив без файла в s11 или с пустым файлом — история с 01.08.2026. Итог — s301/rates/<актив>.csv (только новые записи:
«время, с; дневная ставка»). Не чаще запроса в секунду. Запуск: python3 -I fetch_rates.py"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402

B = "https://www.binance.com/bapi/margin/v1/public/margin/vip/spec/history-interest-rate"
_last = [0.0]


def q(asset, a, b):
    u = f"{B}?asset={urllib.parse.quote(asset)}&vipLevel=0&startTime={int(a * 1000)}&endTime={int(b * 1000)}"
    for k in range(5):
        wait = _last[0] + 1.0 - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=cfg.UA), timeout=40).read())
        except Exception:
            time.sleep(5 + 10 * k); continue
        if j.get("success") and isinstance(j.get("data"), list):
            return {int(x["timestamp"]) // 1000: float(x["dailyInterestRate"]) for x in j["data"]}
        if j.get("code") in ("051026", "000002"):          # актива в марже нет
            return {}
        time.sleep(5 + 10 * k)
    return None


def main():
    import panel
    os.makedirs(f"{cfg.OUT}/rates", exist_ok=True)
    posts, _ = panel.load_posts()
    st = panel.build_st(posts)
    CT = panel.Contracts(); CT.install()
    t19 = cfg.ts("2026-10-19")
    obs = sorted(set(panel.observations(st, CT, t19, cfg.END)) | set(panel.observations_research(st, CT, t19, cfg.END)))
    assets = sorted({cfg.rate_asset(fs) for _, _, fs in obs})
    print(f"наблюдений с 19.10: {len(obs)}, активов {len(assets)}", flush=True)
    t0, new, err = time.time(), 0, 0
    for n, c in enumerate(assets):
        dst = f"{cfg.OUT}/rates/{c}.csv"
        if os.path.exists(dst):
            continue
        src = f"{cfg.D}/s11/rates/{c}.csv"
        old = open(src).read().splitlines() if os.path.exists(src) else []
        last = int(float(old[-1].split(",")[0])) if old else cfg.ts("2026-08-01")
        res, ok, a = {}, True, last + 1
        while a < cfg.KL_END:
            b = min(cfg.KL_END, a + 31 * cfg.DAY - 1)
            r = q(c, a, b)
            if r is None:
                ok = False; break
            res.update(r); a = b + 1
        if not ok:
            err += 1; continue
        with open(dst, "w") as f:
            for t in sorted(res):
                if last < t < cfg.KL_END:
                    f.write(f"{t},{res[t]}\n")
        new += 1
        if n % 50 == 0:
            print(f"  {n}/{len(assets)} за {time.time() - t0:.0f} с", flush=True)
    print(f"готово: файлов {new}, сбоев {err}, {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    main()
