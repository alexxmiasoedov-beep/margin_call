"""s301 — как архив метрик data.binance.vision ставит метку времени. Проверка по 5-мин свечам: отношение агрессивных
покупок к продажам строки архива с меткой X сравнивается с тем же отношением свечей [X, X + 5 мин) и [X − 5 мин, X)
(свечи — www.binance.com/fapi/v1/klines: покупки тейкеров / (объём − покупки тейкеров)). По одному дню в месяц с 03.2026
и дни вокруг 16.11.2026. Запуск: python3 -I stamp_check.py [перп …]"""
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402
import verify_api as V  # noqa: E402

DAYS = ("2026-03-05", "2026-04-15", "2026-05-15", "2026-06-15", "2026-07-15", "2026-08-15", "2026-09-15", "2026-10-15",
        "2026-11-05", "2026-11-14", "2026-11-15", "2026-11-16", "2026-11-17", "2026-11-28")


def get(u):
    time.sleep(0.4)
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=cfg.UA), timeout=40).read())


def main(syms):
    out = []
    for s in syms:
        for day in DAYS:
            d0 = cfg.ts(day)
            A = V.archive_day(s, day)
            kl = get(f"https://www.binance.com/fapi/v1/klines?symbol={s}USDT&interval=5m&startTime={(d0 - 300) * 1000}&limit=290")
            kr = {int(k[0]) // 1000: float(k[9]) / (float(k[5]) - float(k[9])) for k in kl if float(k[5]) > float(k[9]) > 0}
            n = {0: 0, -300: 0}; tot = 0
            for x, v in A.items():
                a = v[5]
                if a != a or a <= 0:
                    continue
                tot += 1
                for sh in n:
                    b = kr.get(x + sh)
                    n[sh] += b is not None and abs(a - b) <= 3e-3 * b
            lab = "начало интервала" if n[0] > 0.7 * tot else ("конец интервала" if n[-300] > 0.7 * tot else "?")
            print(f"{s} {day}: строк с тейкерами {tot}; метка X = свеча [X, X + 5 мин): {n[0]}; = свеча [X − 5 мин, X): {n[-300]} → {lab}",
                  flush=True)
            out.append((s, day, tot, n[0], n[-300], lab))
    json.dump(out, open(f"{cfg.OUT}/meta/stamp_check.json", "w"), ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1:] or ["DOGE", "ENA"])
