"""s301 — метрики позиций из архива data.binance.vision (futures/um/daily/metrics, 5-мин строки): для каждого наблюдения
комитета (монета канала с фьючерсом на отметке сетки 4 ч) — все сутки от T − 32 сут до T − 1 ч. Хранятся строки с метками
HH:00:00 и HH:55:00: s301/met2/<перп>/<день>.npy — [время, OI в монетах, OI $, топ по счетам, топ по позициям, все счета,
тейкеры]. HH:55 нужны потому, что до 16.11.2026 архив ставил метку на 5 мин раньше API (verify_api.py, stamp_check.py):
строка API на час h — это строка архива h − 5 мин. Нет файла в архиве (404) — пустой массив, чтобы не спрашивать снова.
16 потоков, при сбоях — паузы.
Запуск: python3 -I fetch_metrics.py [начало ГГГГ-ММ-ДД] [конец ГГГГ-ММ-ДД]  (отметки входа; по умолчанию C и D целиком)"""
import datetime
import io
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402

H, DAY = cfg.H, cfg.DAY


def day_str(t):
    return datetime.datetime.fromtimestamp(int(t), cfg.UTC).strftime("%Y-%m-%d")


def num(x):
    x = x.strip().strip('"')
    try:
        return float(x) if x else np.nan
    except ValueError:
        return np.nan


def parse(raw):
    rows = []
    for ln in raw.decode().splitlines()[1:]:
        p = ln.split(",")
        if len(p) >= 8 and p[0].strip('"')[-5:] in ("00:00", "55:00"):
            t = datetime.datetime.strptime(p[0].strip('"'), "%Y-%m-%d %H:%M:%S").replace(tzinfo=cfg.UTC).timestamp()
            rows.append([t] + [num(x) for x in p[2:8]])
    a = np.array(rows, dtype=np.float64).reshape(-1, 7)
    return a[np.argsort(a[:, 0], kind="stable")]


def one(job):
    s, day = job
    path = f"{cfg.OUT}/met2/{s}/{day}.npy"
    if os.path.exists(path):
        return 0
    url = urllib.parse.quote(f"https://data.binance.vision/data/futures/um/daily/metrics/{s}USDT/{s}USDT-metrics-{day}.zip",
                             safe=":/")                      # перпы с иероглифами в названии (币安人生) — %-кодировка
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=cfg.UA), timeout=60) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            a = parse(z.read(z.namelist()[0]))
            np.save(path + ".tmp.npy", a); os.replace(path + ".tmp.npy", path)
            return 1
        except urllib.error.HTTPError as e:
            if e.code == 404:
                np.save(path + ".tmp.npy", np.zeros((0, 7))); os.replace(path + ".tmp.npy", path)
                return 2
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(5 * (i + 1))
    return -1


def plan(t0, t1):
    import panel
    posts, _ = panel.load_posts()
    st = panel.build_st(posts)
    CT = panel.Contracts(); CT.install()
    obs = sorted(set(panel.observations(st, CT, t0, t1)) | set(panel.observations_research(st, CT, t0, t1)))
    need = set()
    for T, coin, fs in obs:
        d = (T - 32 * DAY) // DAY * DAY
        while d <= T - H:
            need.add((fs, day_str(d))); d += DAY
    return obs, sorted(need)


def main():
    t0 = cfg.ts(sys.argv[1]) if len(sys.argv) > 1 else cfg.C0
    t1 = cfg.ts(sys.argv[2]) if len(sys.argv) > 2 else cfg.END
    obs, need = plan(t0, t1)
    syms = sorted({x[0] for x in need})
    for s in syms:
        os.makedirs(f"{cfg.OUT}/met2/{s}", exist_ok=True)
    todo = [x for x in need if not os.path.exists(f"{cfg.OUT}/met2/{x[0]}/{x[1]}.npy")]
    print(f"наблюдений {len(obs)}, перпов {len(syms)}, монето-суток {len(need)}, докачать {len(todo)}", flush=True)
    t_start, done, got, miss, bad = time.time(), 0, 0, 0, 0
    with ThreadPoolExecutor(16) as ex:
        for r in ex.map(one, todo):
            done += 1; got += r == 1; miss += r == 2; bad += r == -1
            if done % 2000 == 0:
                print(f"  {done}/{len(todo)} за {time.time() - t_start:.0f} с: скачано {got}, нет в архиве {miss}, сбоев {bad}", flush=True)
    print(f"готово: скачано {got}, нет в архиве {miss}, сбоев {bad}, {time.time() - t_start:.0f} с", flush=True)


if __name__ == "__main__":
    main()
