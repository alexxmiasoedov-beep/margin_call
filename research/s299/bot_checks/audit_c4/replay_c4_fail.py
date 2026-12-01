"""Прогон НАСТОЯЩЕГО цикла 🗳 (scanner.c4_rule → trader.virt_manage, порядок как в scanner.cycle) на архиве за месяц:
панель — из постов s7/margin.pkl через scanner._c4_add; свечи, фандинг и ставки — из архива в виде ответов API. Метрик
позиций и капитализации в папке данных нет (futures/data и CMC «не отвечают» данными), поэтому голосуют только правила без
них. Сверяется: (1) решения бота «голосов ≥ 3» с голосами по признакам кода исследования; (2) сколько сигналов бот не смог
открыть из-за ещё не закрытой сделки прошлого окна. Запуск: cd fid && python3 ../replay_c4.py [начало ГГГГ-ММ-ДД] [суток]"""
import os, pickle, sys, tempfile, time, re
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["MC_F"] = "s2/fund2y.pkl"
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_replay_"), "state.json"); os.environ["POSITION_USDT"] = "1"
os.environ.pop("TG_BOT_TOKEN", None)
import numpy as np, pandas as pd
R = "/home/user/mc_research/research"
sys.path.insert(0, os.path.join(R, "s15"))
import common
K = common.K; H, DAY = 3600, 86400
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
START = pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2026-06-01", tz="UTC").timestamp(); NDAYS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
CLOCK = [START]
scanner.time.time = lambda: CLOCK[0]; trader.time.time = lambda: CLOCK[0]; scanner.time.sleep = lambda s: None
LOG = []; scanner.log = lambda *a: LOG.append(" ".join(map(str, a))); trader.log = scanner.log
scanner._c4_save = lambda: None
LIVE = {}
for s, a in K.items():
    nz = np.flatnonzero(a["qv"] > 0)
    if len(nz):
        LIVE[s] = (int(a["t"][nz[0]]), int(a["t"][nz[-1]]))
TT = {s: K[s]["t"].astype(np.int64) for s in LIVE}
_rc = {}


def rates_rows(asset, a, b):
    if asset not in _rc:
        p = f"s11/rates/{asset}.csv"
        _rc[asset] = np.loadtxt(p, delimiter=",", ndmin=2) if os.path.exists(p) and os.path.getsize(p) else np.zeros((0, 2))
    x = _rc[asset]
    if not len(x):
        return []
    m = (x[:, 0] >= a // DAY * DAY) & (x[:, 0] <= b)
    return [{"timestamp": str(int(t) * 1000), "dailyInterestRate": repr(float(r))} for t, r in x[m]]


import random as _rnd
_rng = _rnd.Random(3); FAILS = [0]
def fake_http_json(url, timeout=30):
    path, _, q = url.partition("?")
    if "klines" in path and "symbol=BTCUSDT" not in url and _rng.random() < 0.2:      # сбой 20% запросов свечей монет
        FAILS[0] += 1
        return None
    p = dict(x.split("=", 1) for x in q.split("&")) if q else {}
    if path == "https://fapi.binance.com/fapi/v1/klines":
        s = p["symbol"][:-4]; t = TT.get(s)
        if t is None:
            return None
        a = K[s]; end = (int(p["endTime"]) + 1) // 1000; n = int(p["limit"])
        i = int(np.searchsorted(t, end - 900, "right")) - 1
        if i < 0:
            return []
        lo = int(np.searchsorted(t, LIVE[s][0]))                      # до начала торгов API свечей не отдаёт
        if p["interval"] == "15m":
            return [[int(t[j]) * 1000, 0, 0, 0, float(a["c"][j]), 0, 0, float(a["qv"][j]), 0, 0, float(a["tb"][j]), 0] for j in range(max(lo, i - n + 1), i + 1)]
        out = []
        for j in range(max(lo, i - n * 4), i + 1):
            if (int(t[j]) + 900) % H == 0:
                out.append([(int(t[j]) + 900 - H) * 1000, 0, 0, 0, float(a["c"][j]), 0, 0, float(a["qv"][max(lo, j - 3):j + 1].sum()), 0, 0, 0, 0])
        return out[-n:]
    if path == "https://fapi.binance.com/fapi/v1/fundingRate":
        fr = common.funding(p["symbol"][:-4]); a0, b0 = int(p["startTime"]) / 1000, int(p["endTime"]) / 1000
        return [{"fundingTime": int(x) * 1000, "fundingRate": repr(float(y))} for x, y in fr if a0 <= x <= b0]
    if path.startswith("https://fapi.binance.com/futures/data/"):
        return []
    if path == scanner.C4_RATES:
        return {"success": True, "data": rates_rows(p["asset"], int(p["startTime"]) // 1000, int(p["endTime"]) // 1000)}
    return None                                                       # CMC, ticker/24hr — «не ответили»


def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return {"symbols": [{"symbol": f"{s}USDT", "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT",
                             "onboardDate": lo * 1000, "filters": []} for s, (lo, hi) in LIVE.items() if hi >= START - DAY]}
    if path == "/fapi/v1/premiumIndex":
        s = params["symbol"][:-4]; t = TT[s]; i = int(np.searchsorted(t, CLOCK[0] - 900, "right")) - 1
        return {"markPrice": repr(float(K[s]["c"][i])), "lastFundingRate": "0"}
    return []


scanner.http_json = fake_http_json; trader._request = fake_request
t0 = time.time()
M = pickle.load(open("s7/margin.pkl", "rb"))["G"]
posts = {}
lo_t, hi_t = START - 34 * DAY, START + (NDAYS + 1) * DAY
for coin, g in M.items():
    for t, b, r, br, rank in g[(g[:, 0] >= lo_t) & (g[:, 0] <= hi_t)]:
        posts.setdefault(float(t), []).append((coin, float(b), float(r), int(rank)))
st = scanner._c4_load(); st.update(back=True, gaps=[])
for pid, t in enumerate(sorted(posts)):
    scanner._c4_add(st, pid, t, sorted(posts[t], key=lambda x: x[3]))
print(f"панель бота: {len(st['rows'])} отметок часа, {time.time() - t0:.0f} с", flush=True)
state = {}; sig = []; ent = []; blocked = []
T = int(START)
while T < START + NDAYS * DAY:
    CLOCK[0] = T + 75
    LOG.clear()
    for k in range(8):                                                 # проходы раз в минуту, пока окно не закрыто
        CLOCK[0] = T + 75 + 60 * k
        scanner.c4_rule(state)
        trader.virt_manage(state)
    for ln in LOG:
        m = re.search(r"КОМИТЕТ (\S+): голосов (\d+) → вход(.*)", ln)
        if m:
            sig.append((m.group(1), T, int(m.group(2))))
            (blocked if "не открыт" in m.group(3) else ent).append((m.group(1), T))
    if not state["c4"]["done"]:
        print("окно не закрыто:", T, [l for l in LOG if "КОМИТЕТ" in l][-1:])
    CLOCK[0] = T + 80
    trader.virt_manage(state)
    T += 4 * H
tr = state.get("virtual_C4", {}).get("trades", [])
dups = len(tr) - len({(t["sym"], int(t["opened"] // (4 * H))) for t in tr})
print("сбоев свечей", FAILS[0], "| сделок в журнале", len(tr), "| двойных входов в одном окне:", dups, "| окон с «без данных» в итоговой строке:", "—")
print(f"окон {NDAYS * 6}; сигналов бота (голосов ≥ 3 по правилам без метрик позиций и bmc): {len(sig)}; открыто {len(ent)}; "
      f"отказов «занято» {len(blocked)} ({len(blocked) / max(len(sig), 1):.1%}); {time.time() - t0:.0f} с")
# сверка решений с голосами по признакам кода исследования (out225_all.pkl из proxy_persist.py)
FR = pd.read_pickle("out225_all.pkl")
FR = FR[(FR["T"] >= START) & (FR["T"] < START + NDAYS * DAY)]
MET = {"doi4", "doi24", "lsr_top", "lsr_acc", "dlsr24", "oiq", "zoi4", "zoi24", "zlsr", "zlsrt", "tkr", "bmc"}
RULES = [r for r in scanner.C4_RULES if not any(f in MET for f, _, _ in r)]
v = np.zeros(len(FR), int)
for r in RULES:
    m = np.ones(len(FR), bool)
    for f, op, q in r:
        x = FR[f].to_numpy(float)
        with np.errstate(invalid="ignore"):
            m &= np.isfinite(x) & ((x <= q) if op == "le" else (x >= q))
    v += m
res = {(s, int(t)) for s, t, k in zip(FR.s, FR["T"], v) if k >= 3 and s not in scanner.BL_SKIP}
bot = {(s, t) for s, t, _ in sig}
print(f"исследование (те же правила, признаки s216/s225): сигналов {len(res)}; общих с ботом {len(res & bot)}; только бот {len(bot - res)}; только исследование {len(res - bot)}")
print("   примеры расхождений:", sorted(bot - res)[:3], sorted(res - bot)[:3])
# «честные» сделки бэктеста: вход в каждом окне сигнала (выход T + 4 ч)
print(f"бэктест (honest) взял бы {len(res)} сделок; бот открыл {len(ent)} ({len(ent) / max(len(res), 1):.0%})")
