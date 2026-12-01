"""s300 — тест исправлений по перепроверке s299, пакет «Корея» (подмена Binance, Upbit и Bithumb, сеть не нужна):
🔝 и 👀 — первый час после перерыва в проверках только пишет историю пятёрки (F1), вход без цены Binance не теряется (F2);
korea_rule (🇰🇷 🇰🇷ᶠ 🇰🇷⭐ 🛒 🛒⁸ 🟩) и turkey_rule (🇹🇷) — сбой данных монеты повторяется в той же свече (F4);
списки рынков к воне обновляет опрос 🇰🇷🆕 (F5); сверка цены монеты в Корее с ценой фьючерса (F7).
Запуск из корня репозитория: python3 research/s300/fix2_korea_test.py"""
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

TMP = tempfile.mkdtemp()
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "bot"))
import scanner, trader  # noqa: E402

D, H = 86400, 3600
DAY0 = 1_795_000_000 // D * D                       # полночь UTC; время в тесте только растёт
CLOCK = [DAY0 + 120.0]
scanner.time.time = lambda: CLOCK[0]
scanner.time.sleep = lambda s: None
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
trader.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
fails = []


def check(cond, what):
    print(("OK   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def seq(d, key, default):
    """Значение из словаря; список — ответы по очереди (последний повторяется)."""
    v = d.get(key, default)
    if isinstance(v, list):
        v = v.pop(0) if len(v) > 1 else v[0]
    return v


# ---------------------------------------------------------------- подмена бирж
PERPS = {}                                           # фьючерс → время запуска (нет — давно)
MARK = {}                                            # фьючерс → марк-цена; None — Binance цену не отдал; список — по очереди
FUT = {}                                             # фьючерс → вид свечей: "pump" (памп +15% на последней), "rise" (+12%), иначе ровно
TICK = {}                                            # фьючерс → максимум за сутки при минимуме 1.0 (ticker/24hr)
KL_FAIL = set()                                      # фьючерсы, чьи 15-мин свечи Binance не отдаёт
FAIL = {"exinfo": False, "tick": False, "spot_px": 0, "mini": False, "upbit": False, "bithumb": False, "h1": False}
FX = {"upbit": 1400.0, "bithumb": 1350.0}
TRY_FX = 40.0
VOL, TRYV = {}, {}                                   # 🔝 👀: монета → ($ Upbit, $ Bithumb) за 24 ч; монета → $ пары к лире
KRL = {"upbit": set(), "bithumb": set()}             # рынки к воне (для korea_rule и ⏰)
KRV, KRP = {}, {}                                    # (биржа, монета) → оборот часа в $ (None — сбой) и цена в USDT
MARKETS = {"upbit": [], "bithumb": []}               # /v1/market/all
SPOT, SPOT_H = {}, {}                                # пара спота → $ за 15-мин свечу (None — сбой); $ за час в недельных свечах
REQ = []                                             # все запросы подмены


def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    REQ.append("fapi:" + path + ":" + str(params.get("symbol", "")))
    if path == "/fapi/v1/exchangeInfo":
        if FAIL["exinfo"]:
            return {"code": -1, "msg": "нет связи"}
        return {"symbols": [{"symbol": f"{s}USDT", "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT",
                             "onboardDate": int(on * 1000), "filters": []} for s, on in PERPS.items()]}
    if path == "/fapi/v1/premiumIndex":
        v = seq(MARK, params["symbol"][:-4], 1.0)
        if v is None:
            return {"code": -1, "msg": "нет связи"}
        return {"markPrice": str(v), "lastFundingRate": "0.0001", "nextFundingTime": int((CLOCK[0] + H) * 1000)}
    if path in ("/fapi/v1/fundingInfo", "/fapi/v1/fundingRate", "/fapi/v1/markPriceKlines", "/fapi/v1/klines"):
        return []
    raise AssertionError(path)


def fut_rows(sym, n):
    """n закрытых 15-мин свечей фьючерса до текущей отметки: цена 1, оборот 100 тыс. $ на свечу."""
    T = int(CLOCK[0] // 900 * 900); kind = FUT.get(sym)
    rows = []
    for i in range(n, 0, -1):
        ot = T - i * 900
        c = {"pump": 1.15, "rise": 1.12}.get(kind, 1.0) if i == 1 else 1.0
        rows.append([ot * 1000, "1", str(c), "1", str(c), "1", ot * 1000 + 899999, "100000", 10, "1", "50000", "0"])
    return rows


def hour_rows(q, usd):
    end = int(q["endTime"]) // 1000 + 1
    last = (end - 1) // H * H
    return [[(last - H * i) * 1000, "1", "1", "1", "1", "1", 0, str(usd)] for i in range(int(q["limit"]) - 1, -1, -1)]


def http_json(url, timeout=30):
    REQ.append(url)
    q = dict(x.split("=", 1) for x in url.split("?", 1)[1].split("&")) if "?" in url else {}
    if "fapi.binance.com/fapi/v1/ticker/24hr" in url:
        return None if FAIL["tick"] else [{"symbol": f"{s}USDT", "highPrice": str(hi), "lowPrice": "1.0"} for s, hi in TICK.items()]
    if "fapi.binance.com/fapi/v1/klines" in url:
        sym = q["symbol"][:-4]
        if q["interval"] == "1h":
            return None if FAIL["h1"] else hour_rows(q, 400e3)
        return None if sym in KL_FAIL else fut_rows(sym, int(q["limit"]))
    ex = "upbit" if "upbit" in url else "bithumb"
    if "/v1/market/all" in url:
        return None if FAIL[ex] else [{"market": m} for m in MARKETS[ex]]
    if "/v1/ticker" in url:
        if FAIL[ex]:
            return None
        out = []
        for m in q["markets"].split(","):
            c = m[4:]
            if c == "USDT":
                out.append({"market": m, "trade_price": FX[ex], "acc_trade_price_24h": 1e12})
            elif c in VOL:
                out.append({"market": m, "trade_price": 1.0, "acc_trade_price_24h": VOL[c][0 if ex == "upbit" else 1] * FX[ex]})
        return out
    if "/v1/candles/minutes/15" in url:
        coin = q["market"][4:]
        if coin == "USDT":
            return [{"trade_price": FX[ex]}]
        v = seq(KRV, (ex, coin), 0.0)
        if v is None:
            return None
        T = int(CLOCK[0] // 900 * 900)
        return [{"candle_date_time_utc": iso(T - 900 * (i + 1)), "candle_acc_trade_price": v / 4 * FX[ex],
                 "trade_price": KRP.get((ex, coin), 1.0) * FX[ex]} for i in range(4)]
    raise AssertionError(url)


def spot_json(path, timeout=15):
    REQ.append("spot:" + path)
    if path.startswith("/api/v3/ticker/price"):
        if FAIL["spot_px"] > 0:
            FAIL["spot_px"] -= 1
            return None
        return [{"symbol": p, "price": "1"} for p in SPOT] + [{"symbol": "USDTTRY", "price": str(TRY_FX)}]
    if path.startswith("/api/v3/ticker/24hr"):
        if FAIL["mini"]:
            return None
        return ([{"symbol": "USDTTRY", "lastPrice": str(TRY_FX), "quoteVolume": "1e12"}]
                + [{"symbol": f"{c}TRY", "lastPrice": "1", "quoteVolume": str(v * TRY_FX)} for c, v in TRYV.items()])
    q = dict(x.split("=", 1) for x in path.split("?", 1)[1].split("&"))
    pair = q["symbol"]; k = TRY_FX if pair.endswith("TRY") else 1.0
    if q["interval"] == "1h":
        return None if FAIL["h1"] else hour_rows(q, SPOT_H.get(pair, 0.0) * k)
    v = seq(SPOT, pair, 0.0)
    if v is None:
        return None
    end = int(q["endTime"]) // 1000 + 1
    return [[(end - 900 * i) * 1000, "1", "1", "1", "1", "1", 0, str(v * k)] for i in range(int(q["limit"]), 0, -1)]


trader._request = fake_request
scanner.http_json = http_json
scanner.spot_json = spot_json
scanner.http = lambda url, data=None, timeout=30, ctype=None: "[]"     # минутные свечи нового рынка: торгов ещё нет
REAL_KR_LIST = scanner._kr_list


def fresh(perps):
    """Новый раздел теста: свои фьючерсы, пустые кэши модулей."""
    PERPS.clear(); PERPS.update({s: DAY0 - 400 * D for s in perps})
    trader._contracts.clear()
    for d in (MARK, FUT, TICK, KRV, KRP, SPOT, SPOT_H, VOL, TRYV):
        d.clear()
    KL_FAIL.clear(); LOG.clear(); REQ.clear()
    FAIL.update(exinfo=False, tick=False, spot_px=0, mini=False, upbit=False, bithumb=False, h1=False)
    scanner._kt_cache.update(ts=0.0, per=None); scanner._t24.update(t=0, data=None)
    for name in ("_kr_pass", "_tr_pass", "_kr_px"):
        getattr(scanner, name, {}).clear()


def sy(state, key):
    return [t["sym"] for t in state.get(key, {}).get("trades", [])]


def waits(state, sk):
    return sorted((state.get(sk) or {}).get("wait") or {})


def count(part):
    return sum(part in r for r in REQ)


MAJ = sorted(scanner.KT_MAJORS | set().union(*scanner.RT_MAJORS.values()))
MAJ_PERPS = [("1000" + c if c in ("SHIB", "PEPE", "BONK") else c) for c in MAJ]

# ================================================================ 1. 🔝: перерыв в проверках (F1)
HR = [DAY0 // H]                                     # номер часа «сейчас»


def hour(state, add=1, sec=120, rt=False):
    """Проход 🔝 (и 👀 — как в scan(): после 🔝) через add часов после прошлого, на sec-й секунде часа."""
    HR[0] += add
    CLOCK[0] = HR[0] * H + sec
    m = scanner.kr_top_rule(state)
    return m + scanner.retail_top_rule(state) if rt else m


def again(state, sec, rt=False):
    """Ещё один проход в том же часе."""
    return hour(state, add=0, sec=sec, rt=rt)


def top_vol(**kw):
    VOL.clear()
    for c in scanner.KT_MAJORS:
        VOL[c] = (900e6, 900e6)                      # постоянные лидеры — всегда больше всех
    VOL.update({c: (v / 2, v / 2) for c, v in dict(AAA=60e6, BBB=50e6, CCC=40e6, DDD=30e6, EEE=20e6, FFF=1e6).items()})
    VOL.update({c: (v / 2, v / 2) for c, v in kw.items()})


fresh(MAJ_PERPS + ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "NEW1", "NEW2", "NEW3", "NEW4"])
scanner._kr_list = lambda: {"upbit": set(VOL) | {"USDT"}, "bithumb": set(VOL) | {"USDT"}}
st = {}
top_vol()
for _ in range(9 * 24):                              # 9 суток работы: первые 7 — только история, пятёрка не меняется
    hour(st)
check(sy(st, "virtual_KT") == [] and set(st["kt"]["hist"]) == {"AAA", "BBB", "CCC", "DDD", "EEE"},
      "🔝: 9 суток с одной и той же пятёркой — сделок нет")
LOG.clear()
m = hour(st, add=8 * 24)                             # бот стоял 8 суток; пятёрка в Корее та же
T = HR[0] * H
check(sy(st, "virtual_KT") == [] and m == [],
      f"🔝: первый час после простоя 8 суток — сделок нет (раньше — пять шортов разом; сейчас {sy(st, 'virtual_KT')})")
check(all(st["kt"]["hist"].get(c) == T for c in ("AAA", "BBB", "CCC", "DDD", "EEE")) and st.get("kt_last_T") == T,
      "🔝: история пятёрки этого часа записана, час отмечен")
check(sum("КОРЕЯ ТОП" in x and "перерыв в проверках" in x for x in LOG) == 1, "🔝: о перерыве — одна строка в журнале")
top_vol(NEW1=45e6)
m = hour(st)
check(sy(st, "virtual_KT").count("NEW1") == 1 and len(m) == 1,
      "🔝: со следующего часа правило работает как обычно — новая монета → шорт")
top_vol(NEW1=45e6, NEW2=46e6)
hour(st, add=2)                                      # пропущен один час — это ещё не перерыв
check(sy(st, "virtual_KT").count("NEW2") == 1, "🔝: пропуск одного часа (2 ч между проверками) входу не мешает")
top_vol(NEW1=45e6, NEW2=46e6, NEW3=47e6)
hour(st, add=3)                                      # перерыв 3 ч: NEW3 вошла в пятёрку, пока бот стоял
T = HR[0] * H
check("NEW3" not in sy(st, "virtual_KT") and st["kt"]["hist"].get("NEW3") == T,
      "🔝: монета, вошедшая в пятёрку за перерыв 3 ч, — без запоздалого шорта, в истории записана")
hour(st)
check("NEW3" not in sy(st, "virtual_KT"), "🔝: и в следующем часе она уже не «впервые за 7 суток»")

# ================================================================ 2. 🔝: вход без цены Binance (F2)
top_vol(NEW1=45e6, NEW2=46e6, NEW3=47e6, NEW4=48e6)  # NEW4 — новая в пятёрке, а Binance не отдаёт её марк-цену
MARK["NEW4"] = None
LOG.clear(); REQ.clear()
m = hour(st)
T = HR[0] * H
check(m == [] and "NEW4" not in sy(st, "virtual_KT") and st.get("kt_last_T") == T,
      "🔝: цены нет — сделки нет, час отмечен проверенным")
check("NEW4" not in st["kt"]["hist"] and waits(st, "kt") == ["NEW4"],
      "🔝: история пятёрки по этой монете возвращена, вход ждёт цену (раньше монета пропадала на 7 суток)")
n_kr = count("/v1/ticker")
m = again(st, 190)
check(m == [] and waits(st, "kt") == ["NEW4"], "🔝: второй проход часа — цены всё ещё нет, вход ждёт")
st = json.loads(json.dumps(st))                      # бот перезапущен: состояние прочитано из state.json
st["kt"].setdefault("wait", {}).update(BAD="мусор", BAD2={"T": T})   # и записи, которые не разобрать
MARK["NEW4"] = 2.5
m = again(st, 420)                                   # кэш оборотов (5 мин) уже истёк — пятёрка всё равно не пересчитывается
check(sy(st, "virtual_KT").count("NEW4") == 1 and len(m) == 1 and "🔝" in m[0] and st["kt"]["hist"].get("NEW4") == T
      and waits(st, "kt") == [],
      "🔝: цена пришла на третьем проходе (после перезапуска бота) — шорт открыт, история записана часом события")
check(count("/v1/ticker") == n_kr, "🔝: повторные проходы не опрашивают Upbit и Bithumb заново — только марк-цена")
check(sy(st, "virtual_KT").count("NEW1") == 1 and sy(st, "virtual_KT").count("NEW2") == 1,
      "🔝: входы других монет повтором не задвоены")
m = again(st, 480)
check(m == [] and sy(st, "virtual_KT").count("NEW4") == 1, "🔝: следующий проход того же часа — ничего нового")

fresh(MAJ_PERPS + ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "LATE", "COOL", "SLOW"])
st = {"kt": {"since": HR[0] * H - 30 * D, "hist": {c: HR[0] * H for c in ("AAA", "BBB", "CCC", "DDD", "EEE")}},
      "kt_last_T": HR[0] * H}                        # состояние, записанное до исправления: ключа «wait» в нём нет
top_vol(LATE=45e6)
MARK["LATE"] = None
hour(st); again(st, 300)
check(waits(st, "kt") == ["LATE"], "🔝: состояние старого вида (без «wait») — правило работает, вход ждёт цену")
again(st, 500)                                       # 8 мин после закрытия часа прошли
T = HR[0] * H
check(waits(st, "kt") == [] and "LATE" not in st["kt"]["hist"] and "LATE" not in sy(st, "virtual_KT") and st.get("kt_last_T") == T,
      "🔝: цены не было 8 мин — ожидание снято, монета осталась «впервые за 7 суток»")
MARK["LATE"] = 1.0
m = hour(st)
check(sy(st, "virtual_KT").count("LATE") == 1 and len(m) == 1, "🔝: в следующем часе цена есть — шорт (раньше событие терялось)")
# кулдаун — не сбой: история остаётся записанной, повтора нет
trader._virt(st, "virtual_KT")["trades"].append({"sym": "COOL", "opened": HR[0] * H - 3 * D, "closed": HR[0] * H - 2 * D, "reason": "тейк"})
top_vol(LATE=45e6, COOL=46e6)
hour(st)
check(sy(st, "virtual_KT").count("COOL") == 1 and st["kt"]["hist"].get("COOL") == HR[0] * H and waits(st, "kt") == [],
      "🔝: отказ по кулдауну 7 суток — не сбой цены: история записана, повтора нет")
# первый проход часа позже 8 мин: одна попытка, без ожидания
top_vol(LATE=45e6, COOL=46e6, SLOW=47e6)
MARK["SLOW"] = None
hour(st, sec=540)
check(waits(st, "kt") == [] and "SLOW" not in st["kt"]["hist"],
      "🔝: проход на 9-й минуте без цены — ожидания нет, история возвращена")
# сверки kt_fidelity.py и rt_fidelity.py подменяют trader.virt_open своей функцией: None у неё — собственный кулдаун, журнала
# в состоянии нет. Для них ничего не меняется: история записана, ожидания цены нет
real_open = trader.virt_open
trader.virt_open = lambda state, key, sym, rule, note, price=None, hold_h=None: None
stf = {"kt": {"since": HR[0] * H - 30 * D, "hist": {}}, "kt_last_T": HR[0] * H}
top_vol()
hour(stf)
trader.virt_open = real_open
check(set(stf["kt"]["hist"]) == {"AAA", "BBB", "CCC", "DDD", "EEE"} and waits(stf, "kt") == [],
      "🔝: подмена virt_open из сверок с бэктестом (журнала в состоянии нет) — как раньше: история записана, ожидания нет")

# ================================================================ 3. 👀: перерыв и вход без цены (F1, F2)
RT_PERPS = [f"{p}{i}" for p in ("UA", "BA", "TA") for i in range(1, 6)] + ["UNEW", "U2", "TNEW", "T3", "UX", "BX", "BY"]
fresh(MAJ_PERPS + RT_PERPS)


def rt_vol():
    VOL.clear(); TRYV.clear()
    up, bt = scanner.RT_MAJORS["upbit"], scanner.RT_MAJORS["bithumb"]
    for c in MAJ:                                    # лидеры — больше всех в своём списке
        if c in up or c in bt:
            VOL[c] = (900e6 if c in up else 0.0, 900e6 if c in bt else 0.0)
        if c in scanner.RT_MAJORS["try"]:
            TRYV[c] = 900e6
    for i, v in enumerate((50, 40, 30, 20, 10), 1):
        VOL[f"UA{i}"] = (v * 1e6, 1e6)               # пятёрка Upbit
        VOL[f"BA{i}"] = (1e6, (110 - 10 * i) * 1e6)  # пятёрка Bithumb — она же общая пятёрка 🔝
        TRYV[f"TA{i}"] = v * 1e6                     # пятёрка пар к лире


st = {}
rt_vol()
for _ in range(9 * 24):
    hour(st, rt=True)
check(sy(st, "virtual_RT") == [] and sy(st, "virtual_KT") == [], "👀: 9 суток с одними и теми же пятёрками — сделок нет")
LOG.clear()
m = hour(st, add=8 * 24, rt=True)
T = HR[0] * H
check(sy(st, "virtual_RT") == [] and sy(st, "virtual_KT") == [] and m == [],
      f"👀: первый час после простоя 8 суток — сделок нет (раньше — шорты по всем пятёркам; сейчас {sy(st, 'virtual_RT')})")
check(all(st["rt"][lst].get(f"{p}1") == T for lst, p in (("upbit", "UA"), ("bithumb", "BA"), ("try", "TA"))) and st.get("rt_last_T") == T,
      "👀: история трёх пятёрок записана, час отмечен")
check(sum("ВНИМАНИЕ РОЗНИЦЫ" in x and "перерыв в проверках" in x for x in LOG) == 1, "👀: о перерыве — одна строка в журнале")
VOL["UNEW"] = (45e6, 0.0)
hour(st, rt=True)
check(sy(st, "virtual_RT").count("UNEW") == 1, "👀: со следующего часа — как обычно: новая монета в пятёрке Upbit → шорт")
# спот Binance не отвечает 3 часа: 🔝 идёт, 👀 стоит; за это время в пятёрки вошли TNEW (лира) и U2 (Upbit)
FAIL["mini"] = True
for _ in range(3):
    hour(st, rt=True)
TRYV["TNEW"] = 60e6; VOL["U2"] = (46e6, 0.0)
FAIL["mini"] = False
LOG.clear()
hour(st, rt=True)
T = HR[0] * H
check("TNEW" not in sy(st, "virtual_RT") and "U2" not in sy(st, "virtual_RT") and st["rt"]["try"].get("TNEW") == T
      and st["rt"]["upbit"].get("U2") == T,
      "👀: правило не могло идти 4 ч (🔝 шёл) — первый час только пишет историю, запоздалых шортов нет")
check(sum("ВНИМАНИЕ РОЗНИЦЫ" in x and "перерыв в проверках" in x for x in LOG) == 1
      and not any("КОРЕЯ ТОП" in x and "перерыв" in x for x in LOG),
      "👀: перерыв считается по своим проверкам (rt_last_T), у 🔝 перерыва не было")
TRYV["T3"] = 61e6
hour(st, rt=True)
check(sy(st, "virtual_RT").count("T3") == 1, "👀: дальше — как обычно: новая монета в пятёрке пар к лире → шорт")

# цена: UX — новая в пятёрке Upbit (не в общей), Binance не отдаёт марк-цену
VOL["UX"] = (47e6, 0.0)
MARK["UX"] = None
REQ.clear()
m = hour(st, rt=True)
T = HR[0] * H
check(m == [] and "UX" not in sy(st, "virtual_RT") and st.get("rt_last_T") == T and "UX" not in st["rt"]["upbit"]
      and waits(st, "rt") == ["upbit:UX"], "👀: цены нет — час отмечен, история по монете возвращена, вход ждёт цену")
n_kr, n_mini = count("/v1/ticker"), count("ticker/24hr?type=MINI")
MARK["UX"] = 1.0
m = again(st, 400, rt=True)
check(sy(st, "virtual_RT").count("UX") == 1 and len(m) == 1 and "👀" in m[0] and st["rt"]["upbit"].get("UX") == T and waits(st, "rt") == [],
      "👀: цена пришла в следующем проходе — шорт открыт (раньше монета пропадала на 7 суток)")
check(count("/v1/ticker") == n_kr and count("ticker/24hr?type=MINI") == n_mini,
      "👀: повторный проход не запрашивает заново ни корейские биржи, ни обороты спота Binance (вес 80)")
check(sy(st, "virtual_RT").count("T3") == 1 and sy(st, "virtual_RT").count("UNEW") == 1,
      "👀: входы других монет повтором не задвоены")

# BX входит и в общую пятёрку (🔝), и в пятёрку Bithumb (👀). Цена: 🔝 не получил, 👀 секундой позже получил бы
VOL["BX"] = (0.0, 95e6)
MARK["BX"] = [None, 1.0]
m = hour(st, rt=True)
T = HR[0] * H
check("BX" not in sy(st, "virtual_KT") and "BX" not in sy(st, "virtual_RT") and waits(st, "kt") == ["BX"]
      and waits(st, "rt") == ["bithumb:BX"],
      "👀: пока 🔝 ждёт цену по монете, 👀 по ней не входит (он — только вне 🔝) и тоже ждёт")
m = again(st, 200, rt=True)
check(sy(st, "virtual_KT").count("BX") == 1 and "BX" not in sy(st, "virtual_RT") and waits(st, "kt") == [] and waits(st, "rt") == []
      and st["rt"]["bithumb"].get("BX") == T, "👀: цена пришла — монету взял 🔝, 👀 её пропустил, как при обычном проходе")
# то же, но цены нет все 8 мин: в следующем часе монета «впервые» у обоих, берёт её 🔝
VOL["BY"] = (0.0, 96e6)
MARK["BY"] = None
hour(st, rt=True); again(st, 300, rt=True); again(st, 520, rt=True)
check(waits(st, "kt") == [] and waits(st, "rt") == [] and "BY" not in st["kt"]["hist"] and "BY" not in st["rt"]["bithumb"],
      "🔝 и 👀: цены не было 8 мин — ожидание снято у обоих, история возвращена")
MARK["BY"] = 1.0
hour(st, rt=True)
check(sy(st, "virtual_KT").count("BY") == 1 and "BY" not in sy(st, "virtual_RT"),
      "🔝 и 👀: в следующем часе монету берёт 🔝, 👀 пропускает")

# ================================================================ 4. korea_rule: сбой данных монеты (F4)
CT = [HR[0] * H + 2 * H + 900]                       # закрытие 15-мин свечи пампа (:15 — последний полный час кончился в :00)


def candle(state, rule, sec=20, new=True):
    """Проход 15-мин правила: new — на следующей свече, иначе ещё один проход той же свечи, на sec-й секунде."""
    if new:
        CT[0] += 900
    CLOCK[0] = CT[0] + sec
    return rule(state)


def kr_world(**tick):
    """Новая свеча: кандидаты korea_rule (все с размахом ≥ 15% за сутки)."""
    TICK.clear(); TICK.update({s: 1.2 for s in tick})
    for s, kind in tick.items():
        FUT[s] = kind


fresh(["BTC", "KA", "SB", "NC", "KB", "KC", "KD", "KE", "SC", "KF", "SD", "LG", "KG", "SE", "KH", "KI", "TQ1", "TQ2", "TQ3", "NM", "PR"])
scanner._kr_list = lambda: KRL
KRL["upbit"] = {"KA", "KB", "KC", "KD", "KE", "KF", "KG", "KH", "KI", "NM", "PR"}; KRL["bithumb"] = {"KC", "KE", "ZZZ"}
st = {}

# 4а. Binance не отдал свечи KA в первом проходе; SB (памп со спотом) и NC (без пампа) проверены сразу
kr_world(KA="pump", SB="pump", NC="flat")
KRV[("upbit", "KA")] = 300e3                         # доля Кореи 300 / (300 + 400) = 43%
SPOT["SBUSDT"] = 50e3                                # спот 200 тыс. $ за час против 400 тыс. $ фьючерса — 33%
KL_FAIL.add("KA")
m1 = candle(st, scanner.korea_rule)
T = CT[0]
check(sy(st, "virtual_SP") == ["SB"] and sy(st, "virtual_SP8") == ["SB"] and sum("🛒" in x for x in m1) == 1 and sy(st, "virtual_KR") == [],
      "korea_rule: свечей KA нет — памп SB обработан сразу (🛒 и 🛒⁸), у KA сделки пока нет")
check(st.get("kr_last_T") != T, "korea_rule: свеча не отмечена проверенной — повтор в следующем проходе (раньше отмечалась сразу)")
KL_FAIL.clear(); REQ.clear()
m2 = candle(st, scanner.korea_rule, sec=80, new=False)
check(sy(st, "virtual_KR") == ["KA"] and sy(st, "virtual_KRF") == ["KA"] and any("🇰🇷" in x for x in m2),
      f"korea_rule: во втором проходе свечи KA пришли — корейский шорт открыт (раньше памп терялся; сделки: {sy(st, 'virtual_KR')})")
check(count("symbol=SBUSDT") == 0 and count("symbol=NCUSDT") == 0 and count("ticker/24hr") == 0
      and count("symbol=KAUSDT&interval=15m&limit=481") == 1,
      "korea_rule: повтор скачивает свечи только KA — ни свечей проверенных монет (фьючерс, спот), ни ticker/24hr")
check(not any("🛒" in x for x in m2) and sy(st, "virtual_SP").count("SB") == 1,
      "korea_rule: сообщение и сделка 🛒 по SB не повторились")
check(sorted(p[0] for p in st["pump_log"] if p[1] == T) == ["KA", "SB"],
      f"korea_rule: журнал пампов без дублей ({st.get('pump_log')})")
check(st.get("kr_last_T") == T, "korea_rule: после повтора свеча отмечена")
REQ.clear()
check(candle(st, scanner.korea_rule, sec=140, new=False) == [] and not REQ,
      "korea_rule: третий проход той же свечи — ни запросов, ни сделок")

# 4б. список контрактов пуст (exchangeInfo не ответил) — раньше свеча молча отмечалась с нулём кандидатов
kr_world(KB="pump")
KRV[("upbit", "KB")] = 300e3
trader._contracts.clear(); FAIL["exinfo"] = True
m = candle(st, scanner.korea_rule)
T = CT[0]
check(m == [] and st.get("kr_last_T") != T, "korea_rule: нет списка контрактов — свеча не отмечена, повтор")
FAIL["exinfo"] = False
candle(st, scanner.korea_rule, sec=80, new=False)
check(sy(st, "virtual_KR").count("KB") == 1 and st.get("kr_last_T") == T,
      "korea_rule: список контрактов загрузился — памп той же свечи обработан")

# 4в. оборот Upbit не пришёл, а Bithumb один до порога не дотягивает: 50 / (50 + 400) = 11%
kr_world(KC="pump")
KRV[("upbit", "KC")] = [None, 300e3]; KRV[("bithumb", "KC")] = 50e3
REQ.clear()
candle(st, scanner.korea_rule)
T = CT[0]
check("KC" not in sy(st, "virtual_KR") and st.get("kr_last_T") != T,
      "korea_rule: Upbit не отдал оборот — он не считается нулём: сделки пока нет, свеча ждёт повтора")
m = candle(st, scanner.korea_rule, sec=80, new=False)
check(sy(st, "virtual_KR").count("KC") == 1 and st.get("kr_last_T") == T and any("47%" in x for x in m),
      "korea_rule: во втором проходе оборот Upbit пришёл — доля 47%, корейский шорт открыт (раньше терялся)")
check(count("api.bithumb.com/v1/candles/minutes/15?market=KRW-KC") == 1 and count("symbol=KCUSDT&interval=15m&limit=481") == 1,
      "korea_rule: уже полученные оборот Bithumb и свечи фьючерса при повторе не запрашиваются")

# 4г. оборота нет всё окно повтора — дальше как раньше: строка в журнале, без входа
kr_world(KD="pump")
KRV[("upbit", "KD")] = None
LOG.clear()
candle(st, scanner.korea_rule); a = st.get("kr_last_T")
candle(st, scanner.korea_rule, sec=200, new=False); b = st.get("kr_last_T")
candle(st, scanner.korea_rule, sec=500, new=False)
T = CT[0]
check(a != T and b != T and st.get("kr_last_T") == T and "KD" not in sy(st, "virtual_KR"),
      "korea_rule: оборота Upbit нет 8 мин — свеча отмечена на проходе после окна, сделки нет")
check(any("КОРЕЯ KD" in x and "Upbit: нет данных" in x for x in LOG) and any("доля Кореи неизвестна" in x for x in LOG),
      "korea_rule: после окна — прежние строки журнала («нет данных», у 🟩 — «доля Кореи неизвестна»)")
check(sum("КОРЕЯ свеча повторится" in x for x in LOG) == 1,
      "korea_rule: о повторе — одна строка в журнале на причину, а не в каждом проходе")

# 4д. одна биржа уже даёт ≥ 20% — вход сразу, как раньше, ждать вторую незачем
kr_world(KE="pump")
KRV[("upbit", "KE")] = 300e3; KRV[("bithumb", "KE")] = None
candle(st, scanner.korea_rule)
check(sy(st, "virtual_KR").count("KE") == 1 and st.get("kr_last_T") == CT[0],
      "korea_rule: доля уже ≥ 20% по одной бирже — шорт в первом же проходе, свеча отмечена")

# 4е. Binance не отдал цены спота: 🛒 ждёт повтора; сообщение 🇰🇷 о паузе после стопа при повторе не дублируется
kr_world(SC="pump", KF="pump")
SPOT["SCUSDT"] = 50e3
KRV[("upbit", "KF")] = 300e3
for key in ("virtual_KR", "virtual_KRF"):            # у KF вчерашний стоп: вход 🇰🇷 даёт сообщение «пропуск — виртуальный стоп»
    trader._virt(st, key)["trades"].append({"sym": "KF", "opened": CT[0] - 30 * H, "closed": CT[0] - 20 * H, "reason": "стоп"})
FAIL["spot_px"] = 2                                  # два пампа — две попытки получить цены спота в первом проходе
m1 = candle(st, scanner.korea_rule)
T = CT[0]
check("SC" not in sy(st, "virtual_SP") and st.get("kr_last_T") != T and sum("виртуальный стоп" in x for x in m1) == 2,
      "korea_rule: цен спота нет — 🛒 по SC ждёт повтора; 🇰🇷 и 🇰🇷ᶠ сообщили о паузе после стопа")
m2 = candle(st, scanner.korea_rule, sec=80, new=False)
check(sy(st, "virtual_SP").count("SC") == 1 and sy(st, "virtual_SP8").count("SC") == 1 and st.get("kr_last_T") == T,
      "korea_rule: во втором проходе цены спота пришли — шорт 🛒 и 🛒⁸ открыт (раньше терялся)")
check(not any("виртуальный стоп" in x for x in m2) and sum("🛒" in x for x in m2) == 1,
      "korea_rule: решённый этап (доля Кореи) при повторе не выполняется снова — сообщение о паузе не продублировано")

# 4ж. Binance не отдал свечи спота: 🛒 (SD) и 🟩 (LG) ждут повтора
kr_world(SD="pump", LG="pump")
SPOT["SDUSDT"] = [None, 50e3]                        # 🛒: свечи спота за час — со второго раза
SPOT["LGUSDT"] = [10e3, None, 10e3, 10e3]            # 🛒 проверен (9% — мало), потом 🟩: свечи спота за 10 суток — со второго раза
candle(st, scanner.korea_rule)
T = CT[0]
check("SD" not in sy(st, "virtual_SP") and sy(st, "virtual_L") == [] and st.get("kr_last_T") != T,
      "korea_rule: свечей спота нет — 🛒 и 🟩 ждут повтора, свеча не отмечена")
REQ.clear()
candle(st, scanner.korea_rule, sec=80, new=False)
check(sy(st, "virtual_SP").count("SD") == 1 and sy(st, "virtual_L").count("LG") == 1 and st.get("kr_last_T") == T,
      "korea_rule: во втором проходе свечи спота пришли — шорт 🛒 по SD и лонг 🟩 по LG открыты (раньше терялись)")
check(count("symbol=LGUSDT&interval=15m&endTime") == 1 and count("limit=481") == 0,
      "korea_rule: у LG повторён только нерешённый этап 🟩 — проверка 🛒 и свечи фьючерса заново не запрашивались")

# 4з. бот перезапущен посреди свечи (память о проходе потеряна): свеча разбирается заново, но без дублей
kr_world(KG="pump", SE="pump")
KRV[("upbit", "KG")] = [None, 300e3]
SPOT["SEUSDT"] = 50e3
m1 = candle(st, scanner.korea_rule)
T = CT[0]
getattr(scanner, "_kr_pass", {}).clear()
st = json.loads(json.dumps(st))
m2 = candle(st, scanner.korea_rule, sec=80, new=False)
check(sy(st, "virtual_KR").count("KG") == 1 and sy(st, "virtual_SP").count("SE") == 1 and sum("🛒" in x for x in m1 + m2) == 1,
      "korea_rule: перезапуск бота посреди свечи — памп KG дождался данных, сделка и сообщение 🛒 по SE не задвоены")
check(sorted(p[0] for p in st["pump_log"] if p[1] == T) == ["KG", "SE"] and st.get("kr_last_T") == T,
      "korea_rule: после перезапуска журнал пампов без дублей, свеча отмечена")

# 4и. данных нет, а следующих проходов в окне не было: причина — в строке «свеча не проверена», память о свече не копится
kr_world(KH="pump")
KRV[("upbit", "KH")] = None
candle(st, scanner.korea_rule)
T = CT[0]
LOG.clear()
m = candle(st, scanner.korea_rule, sec=700, new=False)          # следующий проход — через 11 мин после закрытия свечи
check(m == [] and st.get("kr_last_T") != T and any("КОРЕЯ свеча" in x and "не проверена" in x and "KH" in x for x in LOG),
      "korea_rule: окно свечи прошло без проходов — в журнале «свеча не проверена» с причиной (каких данных не хватило)")
kr_world(KI="pump")
KRV[("upbit", "KI")] = 300e3
candle(st, scanner.korea_rule)
check(sy(st, "virtual_KR").count("KI") == 1 and "KH" not in sy(st, "virtual_KR") and st.get("kr_last_T") == CT[0]
      and not getattr(scanner, "_kr_pass", {}),
      "korea_rule: следующая свеча разбирается с чистого листа — память о прошлой свече не копится")

# ================================================================ 5. turkey_rule: сбой данных монеты (F4)
def tr_world(sym):
    TICK.clear(); TICK[sym] = 1.2
    FUT[sym] = "rise"                                # фьючерс за 4 ч +12%
    SPOT[f"{sym}TRY"] = 25e3                         # пара к лире: 100 тыс. $ за час против 400 тыс. $ фьючерса — 20%
    SPOT_H[f"{sym}TRY"] = 20e3                       # обычно 20 / (20 + 400) = 4,8% — сейчас в 4 раза больше


tr_world("TQ1")
KL_FAIL.add("TQ1")
m = candle(st, scanner.turkey_rule)
T = CT[0]
check(m == [] and st.get("tr_last_T") != T,
      "turkey_rule: Binance не отдал свечи фьючерса — свеча не отмечена, повтор (раньше отмечалась)")
KL_FAIL.clear(); REQ.clear()
m = candle(st, scanner.turkey_rule, sec=80, new=False)
check(sy(st, "virtual_TR").count("TQ1") == 1 and len(m) == 1 and st.get("tr_last_T") == T,
      "turkey_rule: во втором проходе свечи пришли — шорт 🇹🇷 открыт")
check(count("spot:/api/v3/ticker/price") == 0 and count("ticker/24hr") == 0,
      "turkey_rule: повтор не запрашивает заново цены спота и ticker/24hr")

tr_world("TQ2")
SPOT["TQ2TRY"] = [None, 25e3]                        # свечи пары к лире — со второго раза
FAIL["h1"] = True                                    # часовые свечи за неделю — с третьего
REQ.clear()
candle(st, scanner.turkey_rule)
T = CT[0]
candle(st, scanner.turkey_rule, sec=80, new=False)
check("TQ2" not in sy(st, "virtual_TR") and st.get("tr_last_T") != T,
      "turkey_rule: нет свечей пары к лире, потом часовых за неделю — свеча ждёт")
FAIL["h1"] = False
m = candle(st, scanner.turkey_rule, sec=140, new=False)
check(sy(st, "virtual_TR").count("TQ2") == 1 and len(m) == 1 and st.get("tr_last_T") == T,
      "turkey_rule: данные пришли на третьем проходе — шорт 🇹🇷")
check(count("symbol=TQ2USDT&interval=15m") == 1, "turkey_rule: свечи фьючерса монеты за три прохода запрошены один раз")
check(candle(st, scanner.turkey_rule, sec=200, new=False) == [] and sy(st, "virtual_TR").count("TQ2") == 1,
      "turkey_rule: четвёртый проход — без повторной сделки")

tr_world("TQ3")
trader._contracts.clear(); FAIL["exinfo"] = True
m = candle(st, scanner.turkey_rule)
T = CT[0]
check(m == [] and st.get("tr_last_T") != T, "turkey_rule: нет списка контрактов — свеча не отмечена (раньше молча отмечалась)")
FAIL["exinfo"] = False
candle(st, scanner.turkey_rule, sec=80, new=False)
check(sy(st, "virtual_TR").count("TQ3") == 1 and st.get("tr_last_T") == T,
      "turkey_rule: список контрактов загрузился — шорт 🇹🇷 в той же свече")

# ================================================================ 6. сверка цены в Корее с ценой фьючерса (F7)
kr_world(NM="pump", PR="pump")
KRV[("upbit", "NM")] = 300e3; KRP[("upbit", "NM")] = 115.0     # KRW-NM стоит в 100 раз больше фьючерса NM — другая монета
KRV[("upbit", "PR")] = 300e3; KRP[("upbit", "PR")] = 1.15 * 1.5   # кимчи-премия +50% — та же монета
LOG.clear()
candle(st, scanner.korea_rule)
check("NM" not in sy(st, "virtual_KR") and "NM" not in sy(st, "virtual_KRS") and any("КОРЕЯ NM" in x and "другая монета" in x for x in LOG),
      "korea_rule: цена на Upbit в 100 раз выше цены фьючерса — тёзка: корейского шорта нет, строка в журнале")
check(sy(st, "virtual_KR").count("PR") == 1, "korea_rule: премия +50% к фьючерсу — обычный корейский шорт")
# ⏰: то же в 01:00 UTC
day = (CT[0] // D + 1) * D
fresh(["O1", "O2", "1000O3"])
scanner._kr_list = lambda: KRL
KRL["upbit"] = {"O1", "O2", "O3"}; KRL["bithumb"] = set(KRL["upbit"])
TICK.update({"O1": 1.2, "O2": 1.2, "1000O3": 1.2})
for s in ("O1", "O2", "1000O3"):
    FUT[s] = "rise"                                  # за час 00–01 UTC +12%
KRV.update({("upbit", "O1"): 300e3, ("upbit", "O2"): 300e3, ("upbit", "O3"): 300e3})
KRP.update({("upbit", "O1"): 1.12, ("bithumb", "O1"): 1.12, ("upbit", "O2"): 0.0112, ("upbit", "O3"): 0.00112})
# у Bithumb по O3 за час сделок нет, цена в подмене — давняя (1.0): биржа без оборота сверке не мешает
CLOCK[0] = day + H + 60
st9 = {}
scanner.open9_rule(st9)
check("O2" not in sy(st9, "virtual_O9") and any("9 УТРА O2" in x and "другая монета" in x for x in LOG),
      "⏰: цена на Upbit в 100 раз ниже цены фьючерса — тёзка: сделки нет, строка в журнале")
check("O1" in sy(st9, "virtual_O9") and "1000O3" in sy(st9, "virtual_O9") and sy(st9, "virtual_O924") == sy(st9, "virtual_O9"),
      "⏰: обычные монеты (и фьючерс с множителем 1000: цена за монету — цена / 1000) входят как раньше")

# ================================================================ 7. списки рынков к воне обновляет опрос 🇰🇷🆕 (F5)
fresh(["AAA"])
scanner._kr_list = REAL_KR_LIST
CLOCK[0] += 600
scanner._kr_markets.update(ts=CLOCK[0] - H, upbit={"AAA", "USDT"}, bithumb={"AAA", "USDT"})   # списки загружены час назад
MARKETS["upbit"] = ["KRW-AAA", "KRW-USDT", "KRW-NEWC", "BTC-AAA"]                                # NEWC только что появилась на Upbit
MARKETS["bithumb"] = ["KRW-AAA", "KRW-USDT"]
st5 = {"kl_known": {"upbit": ["AAA", "USDT"], "bithumb": ["AAA", "USDT"]}}
scanner.kr_listing_rule(st5)
REQ.clear()
kr = scanner._kr_list()
check("NEWC" in kr["upbit"] and "NEWC" not in kr["bithumb"] and not REQ,
      "новый рынок к воне виден 🇰🇷 ⏰ 🔝 👀 сразу после опроса 🇰🇷🆕, без своих запросов (раньше — до 6 ч спустя)")
check("upbit:NEWC" in st5.get("kl_wait", {}), "🇰🇷🆕 работает как раньше: новый рынок ждёт первой сделки")
CLOCK[0] += 400
MARKETS["upbit"] = ["KRW-AAA", "KRW-USDT", "KRW-NEWC", "KRW-NEWD"]
FAIL["bithumb"] = True
ts0 = scanner._kr_markets["ts"]
scanner.kr_listing_rule(st5)
check("NEWD" in scanner._kr_markets["upbit"] and scanner._kr_markets["bithumb"] == {"AAA", "USDT"} and scanner._kr_markets["ts"] == ts0,
      "Bithumb не ответил — его список прежний, список Upbit обновлён; срок своего запроса _kr_list не сдвинут")

print("Все проверки пройдены" if not fails else f"НЕ ПРОЙДЕНО: {len(fails)}")
sys.exit(1 if fails else 0)
