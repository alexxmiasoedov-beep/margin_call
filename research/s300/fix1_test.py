"""s300 — тест исправлений по перепроверке s299, пакет 1 (подмена Binance и CoinMarketCap, сеть не нужна):
🔓 без цены CMC, 🏦ᵐ (множитель и тёзки), 📢 (разбор заголовков, фильтр фандинга), trader.funding_rates и funding_last8,
🗳 (история позиций, tkr), файл состояния (копия, восстановление), сроки и кулдаун (⏰, 🏦, 🇹🇷), порядок прохода.
Запуск из корня репозитория: python3 research/s300/fix1_test.py"""
import glob
import json
import os
import sys
import tempfile

TMP = tempfile.mkdtemp()
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "bot"))
import scanner, trader  # noqa: E402

D, H = 86400, 3600
T0 = 1795003200.0                                   # «сейчас» в начале теста: отметка 4 ч сетки (00:00 UTC)
CLOCK = [T0 + 120]
scanner.time.time = lambda: CLOCK[0]
trader.time.time = lambda: CLOCK[0]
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
    from datetime import datetime, timezone
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


PERPS = ["BTC", "AAA", "NOPX", "ARC", "1000PEPE", "GPS", "WAN", "BIO", "ZK", "A", "TTT", "NTK", "KKK"]
MARK = {s: 1.0 for s in PERPS}
MARK.update(BTC=90000.0, ARC=0.04)
MARK["1000PEPE"] = 0.0102
PRED = {}                                           # прогнозная ставка следующего начисления (premiumIndex.lastFundingRate)
IV = {}                                             # нынешний интервал фандинга, ч (fundingInfo)
FUND = {}                                           # начисления: монета → [(время, ставка)]
REQ = []


def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    REQ.append((path, dict(params)))
    if path == "/fapi/v1/exchangeInfo":
        return {"symbols": [{"symbol": f"{s}USDT", "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT",
                             "onboardDate": int((T0 - 400 * D) * 1000), "filters": []} for s in PERPS]}
    if path == "/fapi/v1/premiumIndex":
        s = params["symbol"][:-4]
        if MARK.get(s) is None:
            return None
        return {"markPrice": str(MARK[s]), "lastFundingRate": str(PRED.get(s, 0.0)), "nextFundingTime": int((CLOCK[0] + H) * 1000)}
    if path == "/fapi/v1/fundingInfo":
        return [{"symbol": f"{s}USDT", "fundingIntervalHours": h} for s, h in IV.items()]
    if path == "/fapi/v1/fundingRate":
        s = params["symbol"][:-4]; st = params.get("startTime", 0) / 1000
        return [{"fundingTime": int(t * 1000), "fundingRate": str(r)} for t, r in FUND.get(s, []) if st <= t <= CLOCK[0]]
    if path in ("/fapi/v1/markPriceKlines", "/fapi/v1/klines"):
        return []
    raise AssertionError(path)


trader._request = fake_request

# ---------------------------------------------------------------- 1. 🔓: без цены CoinMarketCap сделки нет
TU = T0 + 8 * D + H                                  # разлок через 8 сут
LISTING = ([{"cryptoId": 1, "symbol": "AAA", "circulatingSupply": 1e9, "quotes": [{"price": 1.0}]},
            {"cryptoId": 2, "symbol": "NOPX", "circulatingSupply": 1e9, "quotes": [{"price": 0}]},      # у CMC нет цены
            {"cryptoId": 3, "symbol": "ARC", "circulatingSupply": 3.5e7, "quotes": [{}]},              # тёзка без цены
            {"cryptoId": 4, "symbol": "ARC", "circulatingSupply": 1e9, "quotes": [{"price": 0.04}]}]   # настоящая монета
           + [{"cryptoId": 1000 + i, "symbol": f"ZZ{i}", "circulatingSupply": 1e9, "quotes": [{"price": 1.0}]} for i in range(146)])
EV = {1: [(TU, 1e8, "cliff")], 2: [(TU, 1e8, "cliff")], 3: [(TU, 1.2e7, "linear")], 4: []}
CALLS = {"listing": 0}
NO_TOTAL = [True]


def cmc_http_json(url, timeout=30):
    if "/token-unlock/listing" in url:
        CALLS["listing"] += 1
        page = int(url.split("start=")[1].split("&")[0])
        d = {"tokenUnlockList": LISTING[(page - 1) * 100: page * 100]}
        if not NO_TOTAL[0]:
            d["totalCount"] = str(len(LISTING))
        return {"data": d}
    if "/token-unlock/event" in url:
        cid = int(url.split("cryptoId=")[1].split("&")[0])
        return {"data": {"cryptoId": cid, "tokenEvent": [
            {"amount": a, "time": iso(t), "percentage": 1.0, "allocations": [{"allocationName": "Team", "amount": a, "vestingType": v}]}
            for t, a, v in EV.get(cid, []) if t > CLOCK[0]]}}
    raise AssertionError(url)


scanner.http_json = cmc_http_json
state = {"ul": {"sched": {"TTT:%d" % int(TU): {"T": TU, "size": 30.0, "cliff": False, "by": "circ", "names": ["Team"], "cid": "99",
                                             "coin": "TTT", "fs": "TTT", "px": 0, "chk": CLOCK[0], "ratio": None}}}}
for _ in range(4):                                   # 1-й проход — список, дальше — расписания монет
    scanner.unlock_rule(state)
    CLOCK[0] += 60
u = state["ul"]
check(CALLS["listing"] == 2, f"список CMC без totalCount читается, пока страницы полные (страниц запрошено: {CALLS['listing']})")
check(any(k.startswith("AAA:") for k in u["sched"]) and not any(k.startswith("NOPX:") for k in u["sched"]),
      "в расписании — AAA; монета без цены CMC (NOPX) в расписание не попала")
check(not any(k.startswith("ARC:") for k in u["sched"]) and any(k.startswith("ARC:") for k in u["done"]),
      "тёзка ARC без цены CMC (34% обращения, как Arcade 15.12.2026) в расписание не попала")
check(sum("нет цены этой монеты" in x for x in LOG) == 2, "о монетах без цены — по одной строке в журнале")
CLOCK[0] = TU - 7 * D + 60                           # срок входа
for c in u["sched"].values():
    c["chk"] = CLOCK[0]
msgs = scanner.unlock_rule(state)
syms = [t["sym"] for t in state.get("virtual_UL", {}).get("trades", [])]
check(syms == ["AAA"] and len(msgs) == 1, f"вход 🔓 только по AAA (сделки: {syms})")
check(not any(k.startswith("TTT:") for k in u["sched"]) and any(k.startswith("TTT:") for k in u["done"]),
      "запись расписания без цены, сделанная до исправления (TTT), снята без сделки")
circ = state["ul"]["circ"]
check(isinstance(circ.get("ARC"), list) and circ["ARC"] == [[1e9, 0.04, 1.0]] and "NOPX" not in circ,
      "таблица монет в обращении для 🏦ᵐ: кандидаты [монет, цена CMC, множитель], без монет без цены")

# ---------------------------------------------------------------- 2. 🏦ᵐ: капитализация по цене монеты и по нужной монете CMC
st2 = {"ul": {"circ": {"1000PEPE": [[4.2e14, 1.0e-5, 1000.0]], "ARC": [[3.5e7, 0.5, 1.0], [1e9, 0.04, 1.0]],
                       "KKK": [[2e7, 1.0, 1.0]], "OLD": 1e9, "1000OLD": 1e9}}}
cap = scanner._bfm_cap(st2, "1000PEPE", 0.0102)
check(cap is not None and abs(cap - 4.2e14 * 1.02e-5) < 1, f"1000PEPE: капитализация по цене монеты, а не фьючерса ({cap / 1e9:.2f} млрд $)")
check(abs(scanner._bfm_cap(st2, "ARC", 0.041) - 1e9 * 0.041) < 1, "ARC: из двух монет CMC с тикером берётся та, чья цена сходится")
check(scanner._bfm_cap(st2, "ARC", 5.0) is None, "цена фьючерса не сходится ни с одной монетой CMC — данных нет")
check(scanner._bfm_cap(st2, "OLD", 0.05) == 5e7 and scanner._bfm_cap(st2, "1000OLD", 0.05) == 5e4,
      "таблица старого вида (число): работает, множитель учтён")
m = scanner._bf_open(st2, "KKK", "заметка", 1.0, hold_h=167.7)
keys = lambda s, k: [t["sym"] for t in s.get(k, {}).get("trades", [])]
check(keys(st2, "virtual_BF") == ["KKK"] and keys(st2, "virtual_BFM") == [] and "🏦ᵐ без входа" in m[0],
      "монета 20 млн $ < 30 млн $: 🏦 и 🏦³ вошли, 🏦ᵐ — нет")
check(st2["virtual_BF"]["trades"][0]["hold_h"] == 167.7, "срок сделки 🏦 задаёт правило (hold_h)")

# ---------------------------------------------------------------- 3. 📢: разбор заголовков
K, C = scanner._ann_kind, lambda t: scanner._delist_coins({"title": t, "code": "x"})
t1 = ("Binance Will Extend the Monitoring Tag to Include WAN, Remove the Monitoring Tag for GPS & MBL, and Remove the "
      "Seed Tag for BERA, BIO, ZK & ZRO on 2025-10-09")
check(K(t1) == "MT" and C(t1) == ["WAN"], f"Monitoring Tag: монеты после Remove не берутся ({C(t1)})")
t2 = "Binance Will Extend the Monitoring Tag to Include BLZ, CLV, KEY, PROS & VITE and Remove the Seed Tag for PENDLE & SEI on 2024-10-03"
check(C(t2) == ["BLZ", "CLV", "KEY", "PROS", "VITE"], "Monitoring Tag: «… and Remove the Seed Tag for …» отрезано")
t3 = "Binance Will Extend the Monitoring Tag to GPS on 2025-03-07"
check(K(t3) == "MT" and C(t3) == ["GPS"], "Monitoring Tag без слова Include разбирается")
t4 = "Binance Will Extend the Monitoring Tag to Include ACT, BLUR, PIVX & QKC on 2026-06-18"
check(C(t4) == ["ACT", "BLUR", "PIVX", "QKC"], "обычный заголовок Monitoring Tag — как раньше")
check(K("Binance Will Remove the Monitoring Tag for ZEC and the Seed Tag for ENA, PYTH, TAO & W on 2025-07-09") is None,
      "снятие меток — не событие 📢")
t5 = "Binance Announced the First Batch of Vote to Delist Results and Will Delist BADGER, BAL & BETA on 2025-04-16"
check(K(t5) == "DL" and C(t5) == ["BADGER", "BAL", "BETA"], "итоги Vote to Delist — делистинг спота")
check(C("Binance Will Delist ANT, MULTI, VAI and XMR on 2024-02-20") == ["ANT", "MULTI", "VAI", "XMR"], "делистинг спота — как раньше")
check(C("Binance Will Delist UTK and Support Rebranding and Airdrop Plan on Binance Alpha") == []
      and C("Binance Will Delist All ZAR Trading Pairs on 2021-04-02") == [], "не список монет — пусто")
check(C("Binance Futures Will Delist USDⓈ-M AUSDT and RVVUSDT Perpetual Contracts (2026-02-10)") == ["A", "RVV"],
      "делистинг фьючерса: тикер из одной буквы разбирается")
check(K("Binance Margin Will Delist XXX on 2025-01-01") is None, "делистинг маржи — не событие 📢")

# ---------------------------------------------------------------- 4. funding_rates и funding_last8
now = CLOCK[0]
h8 = int(now // (8 * H)) * 8 * H
# TTT: начисления раз в 8 ч по −0,07%, потом монету перевели на 1 ч (нынешний интервал — 1 ч), там по −0,01%
FUND["TTT"] = [(h8 - 32 * H, -0.0007), (h8 - 24 * H, -0.0007), (h8 - 16 * H, -0.0007), (h8 - 8 * H, -0.0007),
               (h8 - 7 * H, -0.0001), (h8 - 6 * H, -0.0001)]
IV["TTT"] = 1; trader._fund_iv["ts"] = 0
fr = trader.funding_rates("TTT", h8 - 24 * H)
check(fr is not None and [round(x[1], 6) for x in fr] == [-0.0007, -0.0007, -0.0007, -0.0008, -0.0008],
      f"ставки на 8 ч — по шагу между начислениями, а не по нынешнему интервалу ({[round(x[1], 6) for x in fr or []]})")
check(fr[0][0] == h8 - 24 * H, "начисления раньше since отброшены (запрос — с запасом 9 ч)")
check(abs(trader.funding_last8("TTT", h8 - 8 * H) + 0.0007) < 1e-9 and abs(trader.funding_last8("TTT") + 0.0008) < 1e-9,
      "funding_last8: последнее начисление не позже заданного момента")
FUND["NTK"] = [(h8 - 2 * H, 0.0003)]; IV["NTK"] = 4; trader._fund_iv["ts"] = 0
check(abs(trader.funding_rates("NTK", h8 - 3 * H)[0][1] - 0.0006) < 1e-9, "единственное начисление — по нынешнему интервалу (4 ч)")
check(trader.funding_rates("NOFUND", now - D) == [] and trader.funding_last8("NOFUND") is None, "нет начислений — пусто и None")
# 🆕: досрочный выход «фандинг ≤ −0,5%/8 ч два раза подряд» не срабатывает от смены интервала
st4 = {}
trader._virt(st4, "virtual_NT")["trades"].append(
    {"sym": "TTT", "opened": h8 - 30 * H, "entry": 1.0, "rule": "NT", "margin": 1.0, "lev": 1, "bal": True, "sl": 1.6, "tp": None,
     "tp_pct": None, "sl_pct": 60.0, "fh_entry": None, "note": "", "hold_h": 504.0})
trader._virt_scan = lambda t: None
trader.virt_manage(st4)
check(not st4["virtual_NT"]["trades"][0].get("closed"),
      "🆕: два начисления −0,14%/8 ч до перевода на 1 ч не закрывают сделку (раньше считались как −1,1%/8 ч)")

# ---------------------------------------------------------------- 5. 📢 и 🆕: фильтр по последнему начислению
FUND["WAN"] = [(h8 - 8 * H, -0.0020), (h8, -0.0020)]; PRED["WAN"] = 0.0001       # начислено −0,2%, прогноз +0,01%
FUND["GPS"] = [(h8 - 8 * H, 0.0001), (h8, 0.0001)]; PRED["GPS"] = -0.0050        # начислено +0,01%, прогноз −0,5%
CLOCK[0] = h8 + 600
st5 = {}
art = lambda title: {"title": title, "ts": CLOCK[0] - 120, "code": "c"}
scanner.announce_rule(st5, [art("Binance Will Extend the Monitoring Tag to Include WAN & GPS on 2026-12-05")])
check(keys(st5, "virtual_AN") == ["GPS"], f"📢: вход по последнему начислению, а не по прогнозу ({keys(st5, 'virtual_AN')})")

# ---------------------------------------------------------------- 6. 🗳: история позиций и tkr
T = int(CLOCK[0] // (4 * H) * 4 * H); T1 = T - H
URLS = []


def binance_data(url, timeout=30):
    """Как настоящий Binance: при limit отдаются ПОСЛЕДНИЕ строки окна; начало позже конца — ошибка 400 (None)."""
    URLS.append(url)
    path, _, q = url.partition("?")
    p = dict(x.split("=", 1) for x in q.split("&"))
    a, b = int(p["startTime"]) // 1000, int(p["endTime"]) // 1000
    if a > b:
        return None
    name = path.rsplit("/", 1)[1]
    step = 300 if p["period"] == "5m" else H
    if name == "takerlongshortRatio":                   # окно 5 мин с отметкой t отбирается по своему концу t + 300
        a, b = a - step, b - step
    first = max(a // step * step + (step if a % step else 0), YOUNG.get(p["symbol"], 0))
    ts = list(range(first, b + 1, step))[-int(p["limit"]):]
    if name == "openInterestHist":
        return [{"timestamp": t * 1000, "sumOpenInterest": "1000", "sumOpenInterestValue": "2000"} for t in ts]
    if name == "takerlongshortRatio":
        return [{"timestamp": t * 1000, "buySellRatio": "1.25"} for t in ts]
    return [{"timestamp": t * 1000, "longShortRatio": "1.5"} for t in ts]


YOUNG = {}
scanner.http_json = binance_data
met, tkr = scanner._c4_metrics("AAA", T, CLOCK[0])
check(met is not None and len(met) >= 715 and T1 in met and min(met) <= T1 - 29 * D,
      f"история позиций за 30 сут получена ({len(met or {})} часов), последняя строка — T − 1 ч")
check(met is not None and all(v[0] == 1000.0 and v[2] == 1.5 and v[3] == 1.5 for v in met.values()), "OI и оба лонг/шорт — во всех строках")
check(tkr == 1.25, f"tkr — строка 5-мин окна перед T − 1 ч ({tkr})")
check(len(URLS) == 7, f"запросов на монету — 7 ({len(URLS)})")
YOUNG["YNGUSDT"] = T1 - 10 * D; URLS.clear()
met, tkr = scanner._c4_metrics("YNG", T, CLOCK[0])
check(met is not None and len(met) == 10 * 24 + 1 and len(URLS) == 4, "молодой фьючерс (10 сут) — по одному запросу на показатель")

# ---------------------------------------------------------------- 7. файл состояния
SF = scanner.STATE_FILE
for f in glob.glob(SF + "*"):
    os.remove(f)
check(scanner.load_state() == {"subscribers": [], "alerts": [], "update_offset": 0}, "файла нет — пустое состояние (первый запуск)")
scanner._saved[0] = None; scanner._bak_t[0] = 0.0
scanner.save_state({"subscribers": [1], "virtual_X": {"balance": 21.5}, "alerts": [], "update_offset": 5})
check(json.load(open(SF))["virtual_X"]["balance"] == 21.5 and json.load(open(scanner.STATE_BAK))["virtual_X"]["balance"] == 21.5,
      "save_state: файл и часовая копия state.json.bak записаны")
scanner.save_state({"subscribers": [1], "virtual_X": {"balance": 22.0}, "alerts": [], "update_offset": 6})
check(json.load(open(SF))["virtual_X"]["balance"] == 22.0 and json.load(open(scanner.STATE_BAK))["virtual_X"]["balance"] == 21.5,
      "копия пишется не чаще раза в час")
open(SF, "w").write('{"subscribers":[1],"virtual_X":{"bal')          # файл обрезан
s = scanner.load_state()
check(s.get("virtual_X", {}).get("balance") == 21.5 and s["subscribers"] == [1], "испорченный файл — состояние взято из копии")
check(len(glob.glob(SF + ".bad-*")) == 1 and len(scanner._state_note) == 1 and "восстановлено из копии" in scanner._state_note[0],
      "испорченный файл отложен рядом, готово сообщение в чат")
scanner._state_note.clear()
open(SF, "w").write("")
os.remove(scanner.STATE_BAK)
s = scanner.load_state()
check(s == {"subscribers": [], "alerts": [], "update_offset": 0} and len(glob.glob(SF + ".bad-*")) >= 1,
      "нет и копии — пустое состояние, испорченный файл сохранён для ручного восстановления")

# ---------------------------------------------------------------- 8. сроки и кулдаун
V = trader.VIRTUALS
check(V["virtual_O9"]["cooldown_h"] == 20 and V["virtual_O9"]["hold_h"] == 47.75, "⏰: кулдаун 20 ч, срок 47 ч 45 мин")
check(all(V[k]["hold_h"] == 167.75 for k in ("virtual_BF", "virtual_BF3", "virtual_BFM")), "🏦, 🏦³, 🏦ᵐ: срок 167 ч 45 мин")
check(V["virtual_TR"].get("pause_h") == 0.0, "🇹🇷: без паузы после стопа (как в бэктесте)")
st8 = {}
CLOCK[0] = T0 + 35
check(trader.virt_open(st8, "virtual_SP", "AAA", "SP", "памп", price=1.0) is not None, "🛒: вход")
tr = st8["virtual_SP"]["trades"][0]; tr.update(closed=CLOCK[0] + 3 * H, reason="тейк", pnl_usdt=0.1)
CLOCK[0] = T0 + 47 * H
check(trader.virt_open(st8, "virtual_SP", "AAA", "SP", "памп", price=1.0) is None, "через 47 ч — кулдаун 48 ч держит")
CLOCK[0] = T0 + 48 * H + 20                          # следующий сигнал — ровно через 48 ч по сетке, проход на 15 с быстрее
check(trader.virt_open(st8, "virtual_SP", "AAA", "SP", "памп", price=1.0) is not None,
      "ровно через 48 ч по сетке (проход на 15 с быстрее прошлого) — вход проходит, как в бэктесте")
# 🏦: повторный вход на 7-й день — сделка закрыта до отбора
st9 = {}; TB = T0 + H                                # отметка 01:00 UTC
CLOCK[0] = TB + 40
scanner._bf_open(st9, "AAA", "заметка", 1.0, hold_h=round(V["virtual_BF"]["hold_h"] + (TB - CLOCK[0]) / 3600, 2))
tb = st9["virtual_BF"]["trades"][0]
check(abs(tb["opened"] + tb["hold_h"] * 3600 - (TB + 7 * D - 900)) < 60, "🏦: срок — до 00:45 UTC седьмых суток")
CLOCK[0] = TB + 7 * D + 25                           # проход 7-го дня на 15 с быстрее, чем в день входа
for k in ("virtual_BF", "virtual_BF3", "virtual_BFM"):
    for t in st9[k]["trades"]:
        t["v_chk"] = 0
trader.virt_manage(st9)                              # в проходе закрытия идут раньше правил
check(all(t.get("closed") for t in st9["virtual_BF"]["trades"]), "к отбору 7-го дня сделка 🏦 закрыта по времени")
scanner._bf_open(st9, "AAA", "заметка", 1.0, hold_h=167.74)
check(len([t for t in st9["virtual_BF"]["trades"] if not t.get("closed")]) == 1, "монета входит снова на 7-й день, как в бэктесте")

# ---------------------------------------------------------------- 9. порядок прохода: закрытия раньше правил, сбой scan не срывает проход
order = []
st10 = {"subscribers": [], "alerts": [], "update_offset": 0}
CLOCK[0] = T0 + 5 * H
trader.virt_open(st10, "virtual_C4", "AAA", "🗳", "комитет", price=1.0, hold_h=0.5)
CLOCK[0] += 3600
st10["virtual_C4"]["trades"][0]["v_chk"] = 0


def fake_scan(state, dry):
    order.append("scan: сделка " + ("закрыта" if state["virtual_C4"]["trades"][0].get("closed") else "открыта"))
    raise RuntimeError("сбой в начале scan")


scanner.scan = fake_scan
scanner.followups = lambda state, dry: order.append("followups")
for name in ("exec_recheck", "upbit_flags_watch", "margin_rates_watch", "margin_pool_watch", "usdt_premium_watch", "kr_ticks_watch"):
    setattr(scanner, name, lambda *a, _n=name, **k: order.append(_n))
scanner.funding_switch_watch = lambda state: []
scanner.broadcast = lambda state, msg, dry: order.append("чат")
trader.manage = lambda state: []
scanner._saved[0] = None
scanner.cycle(True, st10)
check(order and order[0] == "exec_recheck" and "scan: сделка закрыта" in order, f"закрытие виртуальной сделки — до правил ({order[:4]})")
check("followups" in order and "kr_ticks_watch" in order and any("ошибка прохода (scan)" in x for x in LOG),
      "сбой в scan записан в журнал, остальной проход (followups, самописцы) выполнен")
check(os.path.exists(SF) and json.load(open(SF)).get("virtual_C4"), "состояние после прохода сохранено")

print("Все проверки пройдены" if not fails else f"НЕ ПРОЙДЕНО: {len(fails)}")
sys.exit(1 if fails else 0)
