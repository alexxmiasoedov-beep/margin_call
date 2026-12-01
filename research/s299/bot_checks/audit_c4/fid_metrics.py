"""Сверка признаков позиций (OI, лонг/шорт, тейкеры и их отклонения за 30 сут) на настоящих данных одной монеты:
исследование (s216.metric_features + блок позиций s225.main на строках архива data.binance.vision) против бота
(c4_features на тех же строках архива и на строках живого API futures/data, загруженных исправленной постраничной загрузкой).
Лёгкая загрузка: 34 суточных файла метрик одной монеты (~12 КБ каждый) и ~8 запросов API."""
import datetime, importlib.util, io, os, sys, tempfile, time, zipfile, json, urllib.request, urllib.error
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["MC_F"] = "s2/fund2y.pkl"
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_fm_"), "state.json"); os.environ.pop("TG_BOT_TOKEN", None)
import numpy as np, pandas as pd
SYM = sys.argv[1] if len(sys.argv) > 1 else "DOGE"
UA = {"User-Agent": "research-script/1.0"}; UTC = datetime.timezone.utc; H, DAY = 3600, 86400
now = time.time()
T_LAST = int((now - 2 * DAY) // (4 * H) * 4 * H)              # отметки сетки за позавчера–вчера (архив за эти дни уже выложен)
TS = [T_LAST - k * 4 * H for k in range(6)]
d0 = datetime.datetime.fromtimestamp(min(TS) - 33 * DAY, UTC).date(); d1 = datetime.datetime.fromtimestamp(max(TS), UTC).date()
os.makedirs(f"s22/metrics_full/{SYM}", exist_ok=True)
d = d0; got = 0
while d <= d1:
    day = d.strftime("%Y-%m-%d"); path = f"s22/metrics_full/{SYM}/{day}.npy"
    if not os.path.exists(path):
        url = f"https://data.binance.vision/data/futures/um/daily/metrics/{SYM}USDT/{SYM}USDT-metrics-{day}.zip"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            rows = []
            for ln in z.read(z.namelist()[0]).decode().splitlines()[1:]:      # как research/s22/h12_fetch.full_day
                p = ln.split(",")
                if len(p) >= 8 and p[0].endswith(":00:00"):
                    t = datetime.datetime.strptime(p[0], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC).timestamp()
                    rows.append([t] + [float(x) if x else np.nan for x in p[2:8]])
            np.save(path, np.array(rows) if rows else np.zeros((0, 7))); got += 1
        except urllib.error.HTTPError as e:
            print("нет файла", day, e.code)
        time.sleep(0.25)
    d += datetime.timedelta(days=1)
print(f"{SYM}: суточных файлов метрик загружено {got}; отметки T:", [datetime.datetime.fromtimestamp(t, UTC).strftime("%m-%d %H:%M") for t in TS])

R = "/home/user/mc_research/research"
for p in ("s225", "s187", "s216", "s15"):
    sys.path.insert(0, os.path.join(R, p))
import common, features as F216
spec = importlib.util.spec_from_file_location("f225", os.path.join(R, "s225", "features.py")); F225 = importlib.util.module_from_spec(spec); spec.loader.exec_module(F225)
G = pd.DataFrame({"s": SYM, "T": sorted(TS), "bor": 1e6, "rep": 1e5})
for k in ("r4", "r24", "qv24", "f8"):
    G[k] = np.nan
for k, v in F216.metric_features(G).items():
    G[k] = v
G.to_pickle("in_m.pkl"); os.environ["IN"], os.environ["OUT"] = "in_m.pkl", "out_m.pkl"
F225.main()
FR = pd.read_pickle("out_m.pkl")

sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
scanner.log = lambda *a: None
scanner.UA = "research-script/1.0"
trader.contract = lambda s: {"onboard": 1}
A = np.vstack([np.load(os.path.join(f"s22/metrics_full/{SYM}", f)) for f in sorted(os.listdir(f"s22/metrics_full/{SYM}"))]); A = A[np.argsort(A[:, 0])]


def met_archive(T):                                         # как research/s225/c4_fidelity.metrics
    m = (A[:, 0] <= T - H) & (A[:, 0] >= T - H - 32 * DAY)
    met = {int(r[0]): tuple(None if x != x else float(x) for x in (r[1], r[2], r[4], r[5])) for r in A[m]}
    met = {k: v for k, v in met.items() if v[0] is not None}
    row = A[A[:, 0] == T - H]
    return met, (float(row[0, 6]) if len(row) and row[0, 6] == row[0, 6] else None)


_http = scanner.http
def http(url, data=None, timeout=30, ctype=None):
    time.sleep(0.35)
    return _http(url.replace("https://fapi.binance.com", "https://www.binance.com"), data=data, timeout=timeout, ctype=ctype)
scanner.http = http


def met_api(T):                                             # исправленная постраничная загрузка (страницы назад) и тейкеры до T − 1 ч
    T1 = T - H; a0 = max(T1 - 31 * DAY, int(time.time()) - 30 * DAY + 300); base = "https://fapi.binance.com/futures/data"; out = {}
    for path, key in (("openInterestHist", "oi"), ("topLongShortPositionRatio", "top"), ("globalLongShortAccountRatio", "acc")):
        end = T1
        for _ in range(3):
            j = scanner.http_json(f"{base}/{path}?symbol={SYM}USDT&period=1h&startTime={a0 * 1000}&endTime={end * 1000}&limit=500", 20)
            if not isinstance(j, list):
                return None, None
            for x in j:
                t = int(x["timestamp"]) // 1000
                if key == "oi":
                    out.setdefault(t, [None] * 4)[0:2] = [float(x["sumOpenInterest"]), float(x["sumOpenInterestValue"])]
                else:
                    out.setdefault(t, [None] * 4)[2 if key == "top" else 3] = float(x["longShortRatio"])
            if len(j) < 500:
                break
            end = int(j[0]["timestamp"]) // 1000 - 1
            if end < a0:
                break
    j = scanner.http_json(f"{base}/takerlongshortRatio?symbol={SYM}USDT&period=5m&startTime={(T1 - 300) * 1000}&endTime={T1 * 1000}&limit=1", 20)
    tkr = float(j[0]["buySellRatio"]) if isinstance(j, list) and j and int(j[0]["timestamp"]) // 1000 == T1 - 300 else None
    return {t: tuple(v) for t, v in out.items() if v[0] is not None}, tkr


st = {"rows": {}, "hours": {}}
NAMES = ("doi4", "doi24", "lsr_top", "lsr_acc", "dlsr24", "tkr", "zoi4", "zoi24", "zlsr", "zlsrt")
pd.set_option("display.width", 250)
rows = []
for n, T in enumerate(sorted(TS)):
    st["rows"][str(T)] = {SYM: [T - 60, 1e6, 1e5, 1, 1]}
    r = FR[FR["T"] == T].iloc[0]
    m1, k1 = met_archive(T)
    Fa = scanner.c4_features(T, SYM, SYM, st, None, None, None, m1, k1, [], None, None, 0)
    Fb = None
    if n >= len(TS) - 2:                                    # живой API — для двух последних отметок (по 7 запросов)
        m2, k2 = met_api(T)
        Fb = scanner.c4_features(T, SYM, SYM, st, None, None, None, m2, k2, [], None, None, 0) if m2 else None
        nrows = len(m2) if m2 else 0
    for f in NAMES:
        rows.append({"T": datetime.datetime.fromtimestamp(T, UTC).strftime("%m-%d %H:%M"), "признак": f, "исследование (архив)": float(r[f]),
                     "бот (архив)": Fa.get(f), "бот (API)": (Fb or {}).get(f) if Fb else None})
X = pd.DataFrame(rows)
X["архив: бот = исследование"] = [(a is None and b != b) or (a is not None and abs(a - b) <= 1e-6 * max(1, abs(b))) for a, b in zip(X["бот (архив)"], X["исследование (архив)"])]
print("бот на строках архива против исследования: совпало", int(X["архив: бот = исследование"].sum()), "из", len(X))
print(X[X["бот (API)"].notna()].drop(columns=["архив: бот = исследование"]).to_string(index=False))
