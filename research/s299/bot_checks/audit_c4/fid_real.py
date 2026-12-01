"""Независимая сверка признаков 🗳 без метрик позиций и капитализации (их архива в папке данных нет):
исследование — код research/s21/borrow_study.py, s216/features.py, s225/features.py (чекаут mc_research, только чтение);
бот — scanner._c4_add, _c4_wave, c4_features (основной чекаут). Данные — /home/user/mc_data (s2/k2y.pkl, s2/fund2y.pkl,
s7/margin.pkl, s11/rates). Ставки займа боту подаются так, как их отдаёт НАСТОЯЩИЙ bapi (проба 01.12.2026): записи с начала
суток startTime, без «предыдущей» записи. Запуск: cd fid && python3 ../fid_real.py [число наблюдений]"""
import importlib.util, os, pickle, random, sys, tempfile, time
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["MC_F"] = "s2/fund2y.pkl"                       # без докачки фандинга: архив по 30.09.2026
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_fid_"), "state.json")
os.environ.pop("TG_BOT_TOKEN", None)
import numpy as np, pandas as pd
R = "/home/user/mc_research/research"
for p in ("s21", "s225", "s187", "s216", "s15"):
    sys.path.insert(0, os.path.join(R, p))
t00 = time.time()
import common                                              # s15: K, funding, live
import features as F216                                    # s216 (s15, s187 уже в пути)
print(f"K загружен: {len(common.K)} символов, {time.time() - t00:.0f} с", flush=True)
spec = importlib.util.spec_from_file_location("bs21", os.path.join(R, "s21", "borrow_study.py")); BS = importlib.util.module_from_spec(spec); spec.loader.exec_module(BS)
spec = importlib.util.spec_from_file_location("f225", os.path.join(R, "s225", "features.py")); F225 = importlib.util.module_from_spec(spec); spec.loader.exec_module(F225)
K = common.K
H, DAY = 3600, 86400
N = int(sys.argv[1]) if len(sys.argv) > 1 else 2500

# ---- 1. панель исследования (s21) и признаки s216/s225 на выборке наблюдений сетки 4 ч
if not os.path.exists("s21/panel.pkl"):
    grid, MK = BS.market_grid()
    rows = []
    for coin, g in BS.G.items():
        if coin in ("DAI", "USDC", "FDUSD", "TUSD", "USDP", "BUSD"):
            continue
        rows += BS.coin_rows(coin, g, grid, MK)
    pd.DataFrame(rows).to_pickle("s21/panel.pkl")
D = pd.read_pickle("s21/panel.pkl")
print(f"панель s21: {len(D)} монето-часов, {D.s.nunique()} фьючерсов, {time.time() - t00:.0f} с", flush=True)
G = D[D["T"] % (4 * H) == 0]
T_HI = pd.Timestamp("2026-09-29", tz="UTC").timestamp()    # фандинг в архиве — по 30.09.2026
G = G[G["T"] <= T_HI]
print("наблюдений сетки 4 ч (до 29.09.2026):", len(G), flush=True)
random.seed(11)
G = G.loc[sorted(random.sample(list(G.index), min(N, len(G))))].sort_values(["T", "s"]).reset_index(drop=True)
F = G[["s", "T", "bor", "rep"]].copy()
F["net"] = G.bor - G.rep
F["rb"] = np.where(G.bor > 0, G.rep / G.bor, np.nan)
F["r4x"] = np.where(G.in4 & (G.rep4 > 0), G.rep / G.rep4.where(G.rep4 > 0), np.nan)
for k, v in F216.loan_features(D, G).items():
    F[k] = v
F["hold"] = np.clip(F.net7 / np.maximum(G.rep, 1e3), -1000, 1000)
for k, v in F216.market_features(G).items():
    F[k] = v
F["bqv"] = F.bor / F.qv24.where(F.qv24 > 0)
for k, v in F216.rate_features(G).items():
    F[k] = v
bt = K["BTC"]["t"].astype(np.int64) + 900; bc = K["BTC"]["c"].astype(float)
F["btc24"] = [bc[i] / bc[j] - 1 if i >= 0 and j >= 0 else np.nan
              for i, j in zip(np.searchsorted(bt, F["T"], "right") - 1, np.searchsorted(bt, F["T"] - DAY, "right") - 1)]
acc = D[D.in4 & (D.bor >= 1.5 * D.bor4) & (D.bor >= 50e3)][["s", "T"]]
at = np.sort(acc["T"].to_numpy(np.int64)); sa = acc.sort_values("T").s.to_numpy()
F["wave"] = [len(set(sa[np.searchsorted(at, T - DAY, "right"):np.searchsorted(at, T, "right")])) for T in F["T"]]
for c in ("doi4", "doi24", "lsr_acc", "lsr_top"):
    F[c] = np.nan
F.to_pickle("in225.pkl")
os.environ["IN"], os.environ["OUT"] = "in225.pkl", "out225.pkl"
F225.main()
FR = pd.read_pickle("out225.pkl")
print(f"признаки исследования готовы: {FR.shape}, {time.time() - t00:.0f} с", flush=True)

# ---- 2. бот
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
scanner.log = lambda *a: None
LIVE = {s: common.live(s)[0] for s in K}
LIVE = {s: v for s, v in LIVE.items() if np.isfinite(v)}
trader.contract = lambda fs: {"onboard": int(LIVE[fs])} if fs in LIVE else None


def fut_of(coin):
    for p in ("", "1000", "1000000"):
        if p + coin in K:
            return p + coin
    return None


M = pickle.load(open("s7/margin.pkl", "rb"))["G"]
posts = {}
for coin, g in M.items():
    for t, b, r, br, rank in g:
        posts.setdefault(float(t), []).append((coin, float(b), float(r), int(rank)))
st = {"rows": {}, "hours": {}, "lo": None, "hi": None, "back": True, "gaps": [], "dirty": False}
for pid, t in enumerate(sorted(posts)):
    scanner._c4_add(st, pid, t, sorted(posts[t], key=lambda x: x[3]))
del posts
inv = {}
for coin in st["hours"]:
    fs = fut_of(coin)
    if fs:
        inv.setdefault(fs, coin)
print(f"панель бота: отметок часа {len(st['rows'])}, монет {len(st['hours'])}, {time.time() - t00:.0f} с", flush=True)


def klines(s, T):
    a = K[s]; t = a["t"].astype(np.int64)
    i = int(np.searchsorted(t, T - 900))
    if i >= len(t) or t[i] != T - 900:
        return None, None
    k15 = [[int(t[j]) * 1000, 0, 0, 0, float(a["c"][j]), 0, 0, float(a["qv"][j]), 0, 0, float(a["tb"][j]), 0] for j in range(max(0, i - 699), i + 1)]
    k1h = []
    for j in range(max(0, i - 750 * 4), i + 1):
        if (int(t[j]) + 900) % H == 0:
            k1h.append([(int(t[j]) + 900 - H) * 1000, 0, 0, 0, float(a["c"][j]), 0, 0, float(a["qv"][max(0, j - 3):j + 1].sum()), 0, 0, 0, 0])
    return k15, k1h[-750:]


_rc = {}


def rates_api(s, T):
    """Как отвечает bapi history-interest-rate на startTime = T − 31 сут, endTime = T: записи с начала суток startTime
    (ежесуточная запись 00:00 UTC и смены ставки), без записи до окна."""
    c = scanner.re.sub(r"^(1000000|1000|1M)", "", s) if not scanner.re.match(r"^(1000000|1000|1M)\d", s) else s
    if c not in _rc:
        p = f"s11/rates/{c}.csv"
        a = np.loadtxt(p, delimiter=",", ndmin=2) if os.path.exists(p) and os.path.getsize(p) else np.zeros((0, 2))
        _rc[c] = a
    a = _rc[c]
    if not len(a):
        return []
    lo = (T - 31 * DAY) // DAY * DAY
    m = (a[:, 0] >= lo) & (a[:, 0] <= T)
    return [(int(x), float(y)) for x, y in a[m]]


FE = sorted({f for r in scanner.C4_RULES for f, _, _ in r})
NOMET = [f for f in FE if f not in ("doi4", "doi24", "lsr_top", "lsr_acc", "dlsr24", "oiq", "zoi4", "zoi24", "zlsr", "zlsrt", "tkr", "bmc")]
res = []; bad = {}
for i in range(len(FR)):
    r = FR.iloc[i]; s, T = r.s, int(r["T"])
    coin = inv.get(s)
    if coin is None:
        res.append({"none": True}); continue
    k15, k1h = klines(s, T)
    fr = common.funding(s)
    fund = [(int(x), float(y)) for x, y in fr if T - 31 * DAY <= x <= T]
    ib = int(np.searchsorted(bt, T, "right")) - 1; jb = int(np.searchsorted(bt, T - DAY, "right")) - 1
    wave = scanner._c4_wave(st, T, fut_of)
    Fb = scanner.c4_features(T, coin, s, st, k15, k1h, fund, None, None, rates_api(s, T), None, (bc[ib], bc[jb]), wave)
    if Fb is None:
        res.append({"none": True}); continue
    row = {}
    for f in NOMET:
        a, b = Fb.get(f), r[f]
        a = np.nan if a is None else float(a)
        ok = (np.isnan(a) and np.isnan(b)) or (np.isfinite(a) and np.isfinite(b) and abs(a - b) <= 1e-6 * max(1.0, abs(b)))
        row[f] = ok
        if not ok and len(bad.setdefault(f, [])) < 4:
            bad[f].append((s, T, a, float(b)))
    res.append(row)
RR = pd.DataFrame(res)
nn = int(RR["none"].fillna(False).sum()) if "none" in RR else 0
print(f"\nнаблюдений {len(RR)}, без строки панели в боте {nn}")
ok = RR.drop(columns=[c for c in ("none",) if c in RR]).dropna(how="all")
for f in NOMET:
    print(f"  {f:8s} совпало {ok[f].mean():7.2%}  (заполнено в исследовании {np.isfinite(FR[f].to_numpy(float)).mean():5.1%})" + (f"   примеры расхождений (фьючерс, T, бот, исследование): {bad[f][:3]}" if f in bad else ""))
print(f"всего {time.time() - t00:.0f} с")
