"""Грубая оценка: как часто сигнал комитета повторяется у той же монеты в следующем окне 4 ч. Метрик позиций и капитализации
в папке данных нет, поэтому голоса считаются ТОЛЬКО по правилам 🗳 без признаков позиций и bmc (это не сам комитет)."""
import importlib.util, os, sys, tempfile, time
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["MC_F"] = "s2/fund2y.pkl"
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_fid_"), "state.json")
import numpy as np, pandas as pd
R = "/home/user/mc_research/research"
for p in ("s21", "s225", "s187", "s216", "s15"):
    sys.path.insert(0, os.path.join(R, p))
import common, features as F216
spec = importlib.util.spec_from_file_location("f225", os.path.join(R, "s225", "features.py")); F225 = importlib.util.module_from_spec(spec); spec.loader.exec_module(F225)
K = common.K; H, DAY = 3600, 86400
D = pd.read_pickle("s21/panel.pkl")
G = D[D["T"] % (4 * H) == 0]
G = G[G["T"] <= pd.Timestamp("2026-09-29", tz="UTC").timestamp()].sort_values(["T", "s"]).reset_index(drop=True)
if not os.path.exists("out225_all.pkl"):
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
    F.to_pickle("in225_all.pkl")
    os.environ["IN"], os.environ["OUT"] = "in225_all.pkl", "out225_all.pkl"
    F225.main()
FR = pd.read_pickle("out225_all.pkl").sort_values(["T", "s"]).reset_index(drop=True)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
MET = {"doi4", "doi24", "lsr_top", "lsr_acc", "dlsr24", "oiq", "zoi4", "zoi24", "zlsr", "zlsrt", "tkr", "bmc"}
RULES = [r for r in scanner.C4_RULES if not any(f in MET for f, _, _ in r)]
print("правил без метрик позиций и bmc:", len(RULES), "из 100; наблюдений", len(FR))
v = np.zeros(len(FR), int)
for r in RULES:
    m = np.ones(len(FR), bool)
    for f, op, q in r:
        x = FR[f].to_numpy(float)
        with np.errstate(invalid="ignore"):
            m &= np.isfinite(x) & ((x <= q) if op == "le" else (x >= q))
    v += m
T = FR["T"].to_numpy(np.int64); S = FR.s.to_numpy()
print("сигнал у тех же монет в окне T − 4 ч тоже присутствует как наблюдение (монета в канале в обоих окнах):",
      f"{np.mean([(s, t - 4 * H) in set(zip(S, T)) for s, t in zip(S[:5000], T[:5000])]):.0%} (на первых 5000)")
for k in (1, 2, 3):
    sig = v >= k
    key = set(zip(S[sig], T[sig]))
    rep_prev = np.array([(s, t - 4 * H) in key for s, t in zip(S[sig], T[sig])])
    # бэктест: сделка в каждом окне с сигналом (выход T + 4 ч, стоп раньше — тем более свободно); бот: вход невозможен,
    # если в прошлом окне по монете был ВХОД (сделка ещё открыта в момент голосования)
    live = 0; last_in = {}
    for s, t in sorted(zip(S[sig], T[sig]), key=lambda x: x[1]):
        if last_in.get(s) == t - 4 * H:
            continue
        live += 1; last_in[s] = t
    print(f"k = {k}: сигналов (сделок бэктеста, без стопов) {sig.sum()}; из них сразу после сигнала той же монеты в прошлом окне: {rep_prev.mean():.1%}; "
          f"сделок бота при блокировке соседнего окна: {live} ({live / sig.sum():.1%} от бэктеста)")
