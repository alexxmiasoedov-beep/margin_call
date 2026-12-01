"""Аудит 👀: простой 8 суток, список пар к лире (монеты не из корейской пятёрки) — та же пятёрка до и после простоя."""
import os, sys, tempfile, time
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader  # noqa: E402
H0 = 1_790_000_000 // 3600
CLOCK = [H0 * 3600 + 120]
time.time = lambda: CLOCK[0]
trader.mark_price = lambda sym: 1.0
trader.funding_hourly = lambda sym: None
scanner.log = lambda *a, **k: None
COINS = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH", "III", "JJJ", "KKK", "LLL"]
trader._contracts = {f"{c}USDT": {} for c in COINS}
trader.contract = lambda sym: {"symbol": sym, "onboard": 1_700_000_000}
KR = dict(AAA=60e6, BBB=50e6, CCC=40e6, DDD=30e6, EEE=20e6)
TRY = dict(GGG=9e6, HHH=8e6, III=7e6, JJJ=6e6, KKK=5e6, LLL=1e5)
scanner._kt_volumes = lambda: (dict(KR), "")
scanner._kt_fetch = lambda: ({"upbit": dict(KR), "bithumb": dict(KR)}, "")
scanner._rt_try_volumes = lambda: (dict(TRY), "")
def hour(st, h):
    CLOCK[0] = (H0 + h) * 3600 + 120
    return scanner.kr_top_rule(st) + scanner.retail_top_rule(st)
syms = lambda st, k: [t["sym"] for t in st.get(k, {}).get("trades", [])]
st = {}
for h in range(24 * 9):
    hour(st, h)
print("9 суток работы, пятёрки не менялись: 🔝", syms(st, "virtual_KT"), "👀", syms(st, "virtual_RT"))
m = hour(st, 24 * 9 + 24 * 8)
print("первый час после простоя 8 суток: 🔝", syms(st, "virtual_KT"), "👀", syms(st, "virtual_RT"), "| сообщений", len(m))
