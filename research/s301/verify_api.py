"""s301 — сверка архива метрик data.binance.vision с живым API (www.binance.com/futures/data — тот же API, что
fapi.binance.com, который из облака отвечает 451) за последние 30 сут:
1) настоящая scanner._c4_metrics (копия бота на 78d98e9, адрес узла заменён на www.binance.com) для отметки сетки 4 ч
   «сейчас» — какое окно часов она получает и равны ли значения часовым строкам архива (HH:00:00);
2) tkr бота (5-мин строка API на T − 1 ч − 5 мин) против строки архива на T − 1 ч — на нескольких отметках прошлых суток.
Запуск: python3 -I verify_api.py [перп …]"""
import datetime
import io
import json
import os
import sys
import tempfile
import time
import urllib.request
import zipfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402

os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="s301_"), "state.json")
os.environ.pop("TG_BOT_TOKEN", None)
sys.dont_write_bytecode = True
sys.path.insert(0, cfg.BOT)
import scanner  # noqa: E402

H, DAY = cfg.H, cfg.DAY
_http = scanner.http
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(map(str, a)))


def http(url, data=None, timeout=30, ctype=None):
    time.sleep(0.4)
    return _http(url.replace("https://fapi.binance.com", "https://www.binance.com"), data=data, timeout=timeout, ctype=ctype)


scanner.http = http
scanner.UA = "research-script/1.0"


def archive_day(s, day):
    url = f"https://data.binance.vision/data/futures/um/daily/metrics/{s}USDT/{s}USDT-metrics-{day}.zip"
    with urllib.request.urlopen(urllib.request.Request(url, headers=cfg.UA), timeout=60) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    out = {}
    for ln in z.read(z.namelist()[0]).decode().splitlines()[1:]:
        p = ln.split(",")
        t = int(datetime.datetime.strptime(p[0].strip('"'), "%Y-%m-%d %H:%M:%S").replace(tzinfo=cfg.UTC).timestamp())
        out[t] = [float(x.strip('"')) if x.strip('"') else np.nan for x in p[2:8]]
    return out


def api_top(x):
    """Отношение топ-трейдеров по позициям, как его отдаёт API: архивное значение, округлённое до 4 знаков."""
    return round(x, 4)


def api_acc(x):
    """Отношение всех счетов, как его отдаёт API: доли лонга и шорта округляются до 4 знаков, затем делятся."""
    lo, sh = round(x / (1 + x), 4), round(1 / (1 + x), 4)
    return round(lo / sh, 4) if sh > 0 else x


def main(syms):
    now = time.time()
    T = int(now // cfg.G4 * cfg.G4)
    res = []
    for s in syms:
        t_call = time.time()
        met, tkr = scanner._c4_metrics(s, T, t_call)
        if met is None:
            print(s, "— _c4_metrics вернула None:", LOG[-2:]); continue
        hs = sorted(met)
        a0 = max(T - H - 31 * DAY, int(t_call) - 30 * DAY + 300)          # как в scanner._c4_metrics
        want = list(range(-(-a0 // H) * H, T - H + 1, H))
        on_time = list(range(T - 30 * DAY + H, T - H + 1, H))
        print(f"{s}: T = {cfg.iso(T)}, вызов в T + {(t_call - T) / 60:.0f} мин; строк {len(hs)}: {cfg.iso(hs[0])} … {cfg.iso(hs[-1])}; "
              f"все часы от a0 до T − 1 ч: {'да' if hs == want else 'НЕТ'}"
              + ("" if hs == want else f" (нет {len(set(want) - set(hs))}, лишних {len(set(hs) - set(want))})")
              + f"; при вызове в T + 1…20 мин окно было бы [T − 30 сут + 1 ч, T − 1 ч] = {len(on_time)} строк; tkr {tkr}")
        days = [cfg.iso(T - k * DAY, "%Y-%m-%d") for k in (2, 9, 20)]
        A = {}
        for d in days:
            A.update(archive_day(s, d)); time.sleep(0.3)
        st = {k: [0, 0, 0.0, 0] for k in ("OI", "OI $", "топ-позиции", "все счета")}   # значений, не равны, наиб. отн., равны после округления
        for h, v in met.items():
            if h in A:
                a = A[h]
                for k, x, y, em in (("OI", v[0], a[0], None), ("OI $", v[1], a[1], None), ("топ-позиции", v[2], a[3], api_top),
                                    ("все счета", v[3], a[4], api_acc)):
                    if x is None or y != y:
                        continue
                    d = abs(x - y) / max(abs(y), 1e-12)
                    st[k][0] += 1; st[k][1] += d > 1e-9; st[k][2] = max(st[k][2], d)
                    st[k][3] += (abs(x - (em(y) if em else y)) <= 1e-9 * max(1, abs(y)))
        print(f"   архив (сутки {', '.join(days)}) против API: " + "; ".join(
            f"{k}: {v[0]} значений, не равны {v[1]} (наиб. отн. {v[2]:.1e}), равны с округлением API {v[3]}" for k, v in st.items()))
        nt = 0; dt = []
        for d in days[:2]:
            d0 = cfg.ts(d)
            for T2 in range(d0 + 4 * H, d0 + DAY, cfg.G4):
                T1 = T2 - H
                j = scanner.http_json(f"https://fapi.binance.com/futures/data/takerlongshortRatio?symbol={s}USDT&period=5m"
                                      f"&startTime={(T1 - 900) * 1000}&endTime={T1 * 1000}&limit=5", 20)
                api = {int(x["timestamp"]) // 1000: float(x["buySellRatio"]) for x in j} if isinstance(j, list) else {}
                x, y = api.get(T1 - 300), A.get(T1, [np.nan] * 6)[5]
                nt += 1
                if x is not None and y == y:
                    dt.append(abs(x - y) / abs(y))
        print(f"   tkr (строка API на T1 − 5 мин против строки архива на T1): отметок {nt}, найдено {len(dt)}, "
              f"наиб. отн. расхождение {max(dt):.1e}, медиана {np.median(dt):.1e}")
        res.append(dict(s=s, rows=len(hs), window_ok=hs == want, cmp={k: v for k, v in st.items()}, tkr_n=len(dt), tkr_max=max(dt)))
    json.dump(res, open(f"{cfg.OUT}/meta/verify_api.json", "w"), ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1:] or ["DOGE", "1000PEPE", "ENA", "ZEC"])
