"""Оценка расхождения 🏦: перезаход на 7-й день (бэктест journal_sim2.py) против «на 8-й» (бот: правило идёт раньше virt_manage).
Отбор — настоящая scanner.bf_pick на архиве (как research/s10/bf_parity.py), каждый день 10.03.2025–03.10.2026."""
import os, sys, pickle, datetime, tempfile, time as _t
import numpy as np
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "repo", "bot"))
import scanner
D = "/home/user/mc_data"
t0 = _t.time()
K = pickle.load(open(f"{D}/s2/k2y.pkl", "rb")); FU = pickle.load(open(f"{D}/s2/fund2y.pkl", "rb"))
m = pickle.load(open(f"{D}/s7/margin.pkl", "rb")); G = m["G"]
print("loaded in", round(_t.time() - t0), "s; symbols", len(K), flush=True)
chan = {c: np.unique(a[:, 0]) for c, a in G.items()}
UTC = datetime.timezone.utc
days = np.arange(datetime.datetime(2025, 3, 10, 1, tzinfo=UTC).timestamp(), datetime.datetime(2026, 10, 4, 1, tzinfo=UTC).timestamp(), 86400).astype(np.int64)
def fut(c):
    for p in ("", "1000", "10000", "100000", "1000000"):
        if p + c in K: return (p + c, int(K[p + c]["t"][0]))
    return None
picks = {}
for T in days:
    T = int(T); day0 = T - 3600; lo = day0 - 7 * 86400
    cnt = {c: int(np.searchsorted(tt, day0) - np.searchsorted(tt, lo)) for c, tt in chan.items()}
    cnt = {c: n for c, n in cnt.items() if n > 0}
    def kl(fs):
        a = K[fs]; j = int(np.searchsorted(a["t"], T)); lo_ = max(0, j - 673)
        if j == 0 or int(a["t"][j - 1]) != T - 900: return []          # нет свечи перед T — как «фьючерс не торгуется»
        return [[int(a["t"][i]) * 1000, 0, 0, 0, float(a["c"][i]), 0, 0, float(a["qv"][i])] for i in range(lo_, j)]
    def fund(fs):
        f = FU.get(fs)
        if f is None or len(f) == 0: return None
        k = np.searchsorted(f[:, 0], T - 3600, "right") - 1
        return float(f[k, 2] / f[k, 1]) if k >= 0 else None
    tp, keep, miss = scanner.bf_pick(cnt, T, fut, kl, fund)
    picks[T] = [x[1] for x in keep]
pickle.dump(picks, open("bf_picks.pkl", "wb"))
def journal(block_days):
    """block_days=7: монета свободна ровно через 7 сут (бэктест); 8: на 7-й день ещё занята (бот)."""
    until = {}; n = 0; re7 = 0; last_open = {}
    for T in days:
        T = int(T)
        for s in picks[T]:
            if until.get(s, 0) > T: continue
            if last_open.get(s) == T - 7 * 86400: re7 += 1
            until[s] = T + 7 * 86400 + (1 if block_days == 8 else 0)     # бот: сделка недельной давности ещё открыта в момент набора
            last_open[s] = T; n += 1
    return n, re7
nb, re7 = journal(7); nbot, _ = journal(8)
print(f"days {len(days)}; picks/day {np.mean([len(v) for v in picks.values()]):.2f}")
print(f"backtest journal (free after exactly 7d): trades {nb}, of them re-entries exactly 7 days after the previous entry: {re7} ({re7 / nb:.0%})")
print(f"bot journal (still open at the day-7 selection): trades {nbot} ({nbot / nb - 1:+.1%})")
