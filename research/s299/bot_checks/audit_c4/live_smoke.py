"""Дымовой прогон настоящего кода бота на настоящих ответах (хост fapi → www.binance.com): свечи, фандинг, ставки, признаки.
Панель канала — искусственная (монета в канале каждый час 32 сут). Метрики позиций — два варианта: как в боте (None) и
исправленная постраничная загрузка (для проверки остальной цепочки)."""
import os, sys, tempfile, time, json
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_live_"), "state.json")
os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner, trader
scanner.UA = "research-script/1.0"
_http = scanner.http
def http(url, data=None, timeout=30, ctype=None):
    time.sleep(0.4)
    return _http(url.replace("https://fapi.binance.com", "https://www.binance.com"), data=data, timeout=timeout, ctype=ctype)
scanner.http = http
scanner.C4_FILE = os.path.join(os.path.dirname(os.environ["STATE_FILE"]), "c4_panel.json")
H, D = 3600, 86400
now = time.time(); T = int(now // scanner.C4_GRID * scanner.C4_GRID)
fs = coin = "DOGE"
st = scanner._c4_load(); st.update(back=True)
for h in range(T - 32 * D, T + 1, H):
    st["rows"].setdefault(str(h), {})[coin] = [h - 60, 2e6, 5e5, 3, 1]
    st["hours"].setdefault(coin, set()).add((h - 60) // H)
trader.contract = lambda s: {"onboard": T - 400 * D}
kl15 = scanner._c4_klines(fs, "15m", 700, T); kl1h = scanner._c4_klines(fs, "1h", 750, T)
print("15-мин свечей", len(kl15), "| последняя закрывается в T:", int(kl15[-1][0]) // 1000 + 900 == T, "| часовых", len(kl1h), "| последняя часовая закрывается в T:", int(kl1h[-1][0]) // 1000 + H == T)
fund = scanner._c4_funding(fs, T)
print("фандинг: записей", len(fund), "| последняя", time.strftime("%m-%d %H:%M:%S", time.gmtime(fund[-1][0])), fund[-1][1], "| шаг, ч:", sorted({(b[0] - a[0]) // H for a, b in zip(fund, fund[1:])}))
rates = scanner._c4_rates("DOGE", T)
print("ставки: записей", len(rates), "| первая", time.strftime("%m-%d %H:%M", time.gmtime(rates[0][0])), "| последняя", time.strftime("%m-%d %H:%M", time.gmtime(rates[-1][0])), "| после T:", sum(1 for t, _ in rates if t > T))
btc15 = scanner._c4_klines("BTC", "15m", 100, T)
bt = [int(k[0]) // 1000 + 900 for k in btc15]; jj = max(n for n in range(len(bt)) if bt[n] <= T - D)
btc = (float(btc15[-1][4]), float(btc15[jj][4]))
# исправленная загрузка метрик: страницы назад по endTime
def metrics_fixed(fs, T, now):
    T1 = T - H; a0 = max(T1 - 31 * D, int(now) - 30 * D + 300); base = "https://fapi.binance.com/futures/data"; out = {}
    for path, key in (("openInterestHist", "oi"), ("topLongShortPositionRatio", "top"), ("globalLongShortAccountRatio", "acc")):
        end = T1
        for _ in range(3):
            j = scanner.http_json(f"{base}/{path}?symbol={fs}USDT&period=1h&startTime={a0 * 1000}&endTime={end * 1000}&limit=500", 20)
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
    j = scanner.http_json(f"{base}/takerlongshortRatio?symbol={fs}USDT&period=5m&startTime={(T1 - 300) * 1000}&endTime={T1 * 1000}&limit=1", 20)
    tkr = float(j[0]["buySellRatio"]) if isinstance(j, list) and j and int(j[0]["timestamp"]) // 1000 == T1 - 300 else None
    return {t: tuple(v) for t, v in out.items() if v[0] is not None}, tkr
met, tkr = metrics_fixed(fs, T, now)
ts = sorted(met)
print("метрики (исправленная загрузка): строк", len(met), "| от T−1ч:", (ts[0] - (T - H)) / H, "…", (ts[-1] - (T - H)) / H, "ч | пропусков часов:", sum(1 for a, b in zip(ts, ts[1:]) if b - a != H), "| tkr", tkr,
      "| строк без лонг/шорт:", sum(1 for v in met.values() if v[2] is None or v[3] is None))
scanner._c4_cmc_refresh = lambda now: None
px = float(kl15[-1][4])
F = scanner.c4_features(T, coin, fs, st, kl15, kl1h, fund, met, tkr, rates, 2.5e10, btc, 3)
print("признаков получено:", sum(1 for v in F.values() if v is not None), "из 47; нет:", sorted(k for k in {f for r in scanner.C4_RULES for f, _, _ in r} if F.get(k) is None))
for k in ("r4", "r24", "vol24", "qv24", "qvx", "tb4", "f8", "f24", "zf", "rate", "ux", "dr24", "lim", "zrate", "doi4", "doi24", "lsr_top", "lsr_acc", "dlsr24", "oiq", "zoi4", "zoi24", "zlsr", "zlsrt", "tkr", "zr4", "zr24", "zqv", "btc24"):
    v = F.get(k); print(f"  {k:8s} {v if v is None else round(v, 6)}")
print("голосов:", scanner.c4_votes(F))
