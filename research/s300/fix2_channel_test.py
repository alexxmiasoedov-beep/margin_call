"""s300 — тест исправлений по перепроверке s299, пакет 2, семья канала (подмена Binance, t.me, CoinMarketCap и DefiLlama,
сеть не нужна): события не теряются при разовом сбое Binance (📢, 🆕, ↩️, 💸), 🏦 не догружает канал по кругу, 🔑 не снимает разлок с расписания из-за сбоя цены, плохие данные одной монеты
не срывают проход, предохранитель зависшего источника расписаний, CHNG «nan».
Запуск из корня репозитория: python3 research/s300/fix2_channel_test.py
(BOT_DIR=<папка со scanner.py и trader.py> — прогнать на другой версии бота: на коде до исправлений тест не проходит.)"""
import json
import os
import random
import re
import sys
import tempfile

TMP = tempfile.mkdtemp()
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json")
os.environ["POSITION_USDT"] = "1"
sys.path.insert(0, os.environ.get("BOT_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "bot"))
import scanner, trader  # noqa: E402

D, H = 86400, 3600
T0 = 1795003200.0                                   # «сейчас» в начале теста: 00:00 UTC, отметка сеток 15 мин, 1 ч и 4 ч
CLOCK = [T0 + 120]
scanner.time.time = lambda: CLOCK[0]
SLEPT = []
scanner.time.sleep = lambda s: SLEPT.append(s)
LOG = []
scanner.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
trader.log = lambda *a: LOG.append(" ".join(str(x) for x in a))
fails = []


def check(cond, what):
    print(("OK   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


def said(*words):
    """Строки журнала, в которых есть все слова."""
    return [x for x in LOG if all(w in x for w in words)]


def trades(state, key):
    return [t["sym"] for t in state.get(key, {}).get("trades", [])]


# ---------------------------------------------------------------- подмена Binance (trader._request)
PERPS = {}                                          # фьючерс → время запуска
BIN = {"list": True}                                # отдаёт ли Binance список контрактов
NOPRICE, NOFUND = set(), set()                      # по этим фьючерсам Binance не отдаёт цену / историю фандинга
MARK = {}                                           # марк-цена (нет в словаре — 1.0)
NFT = {}                                            # время следующего начисления (нет — через 4 ч)
FUND = {}                                           # начисления монеты: [(время, ставка)]
ALLF = []                                           # начисления всех монет: (метка времени мс, фьючерс, ставка)
ALLF_TAIL = [True]                                  # отвечает ли Binance на запрос конца списка (без startTime)
REQ = []                                            # (путь, параметры) всех запросов


def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    REQ.append((path, dict(params)))
    if path == "/fapi/v1/exchangeInfo":
        if not BIN["list"]:
            return {"code": -1, "msg": "TimeoutError()"}
        return {"symbols": [{"symbol": f"{s}USDT", "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT",
                             "onboardDate": int(t * 1000), "filters": []} for s, t in PERPS.items()]}
    if path == "/fapi/v1/premiumIndex":
        s = params["symbol"][:-4]
        if s in NOPRICE:
            return {"code": -1, "msg": "TimeoutError()"}
        return {"markPrice": str(MARK.get(s, 1.0)), "lastFundingRate": "0.0001",
                "nextFundingTime": int(NFT.get(s, CLOCK[0] + 4 * H) * 1000)}
    if path == "/fapi/v1/fundingInfo":
        return []
    if path == "/fapi/v1/fundingRate" and "symbol" in params:
        s = params["symbol"][:-4]
        if s in NOFUND:
            return {"code": -1, "msg": "TimeoutError()"}
        return [{"fundingTime": int(t * 1000), "fundingRate": str(r)} for t, r in FUND.get(s, [])
                if params.get("startTime", 0) / 1000 <= t <= CLOCK[0]]
    if path == "/fapi/v1/fundingRate":
        # как настоящий Binance (проверено 01.12.2026): записи идут по (метка времени, монета); со startTime — первые limit
        # записей окна, без startTime — ПОСЛЕДНИЕ limit записей до endTime
        rows = sorted(ALLF); end = params.get("endTime", 10 ** 18); lim = int(params.get("limit", 100))
        if "startTime" in params:
            sel = [r for r in rows if params["startTime"] <= r[0] <= end][:lim]
        elif not ALLF_TAIL[0]:
            return {"code": -1, "msg": "TimeoutError()"}
        else:
            sel = [r for r in rows if r[0] <= end][-lim:]
        return [{"symbol": s, "fundingTime": t, "fundingRate": str(r)} for t, s, r in sel]
    if path in ("/fapi/v1/markPriceKlines", "/fapi/v1/klines"):
        return []
    raise AssertionError(path)


trader._request = fake_request


def reset_binance(*perps, age_d=400):
    """Чистый Binance для раздела теста: список контрактов из perps (и BTC), все запросы отвечают."""
    PERPS.clear(); PERPS.update({s: CLOCK[0] - age_d * D for s in ("BTC",) + perps})
    BIN["list"] = True; NOPRICE.clear(); NOFUND.clear(); MARK.clear(); MARK["BTC"] = 90000.0; NFT.clear(); FUND.clear()
    trader._contracts.clear(); REQ.clear(); LOG.clear(); SLEPT.clear()


def paths(*only):
    """Пути запросов к Binance по порядку (без fundingInfo: он кэшируется на час и от правил не зависит)."""
    return [p for p, _ in REQ if (p in only if only else p != "/fapi/v1/fundingInfo")]


def no_http(url, timeout=30):
    raise AssertionError(url)


scanner.http_json = no_http
scanner.http = no_http

# ================================================================ 1. 📢 announce_rule: сбой Binance не съедает объявление
ARTS = []                                           # объявления на первой странице разделов
BODY = {}                                           # код объявления → текст (None — Binance не отдал)
DETAIL = []                                         # запросы текста объявления


def fake_ann_get(url):
    if "list/query" in url:                         # в каждом разделе есть старое объявление: пустая страница — это сбой
        old = {"code": "old", "title": "Binance Will List OLD (OLD)", "releaseDate": int((CLOCK[0] - 50 * D) * 1000)}
        return {"catalogs": [{"articles": [old] + [a for a in ARTS if f"catalogId={a['cat']}" in url]}]}
    code = url.split("articleCode=")[1]
    DETAIL.append(code)
    return {"body": BODY[code]} if BODY.get(code) else None


scanner._ann_get = fake_ann_get


def art(code, title, age_s=120, cat=161):
    a = {"code": code, "title": title, "releaseDate": int((CLOCK[0] - age_s) * 1000), "cat": cat}
    ARTS.append(a)
    return a


def ann_pass(state, step=60):
    """Один проход бота: опрос объявлений и правило 📢; потом часы идут на step секунд."""
    LOG.clear()
    new = scanner.ann_poll(state)
    msgs = scanner.announce_rule(state, new)
    CLOCK[0] += step
    return msgs


# 1а. список контрактов не загрузился (пауза fapi после 418/429 — CMS при этом отвечает)
reset_binance("AAA", "BBB")
st = {"ann_init": [48, 49, 161]}                    # разделы уже просмотрены раньше — обычная работа бота
art("c1", "Binance Will Delist AAA, BBB on 2027-01-10")
BIN["list"] = False
m = ann_pass(st)
check(m == [] and not trades(st, "virtual_AN") and [x.get("coin") for x in st.get("an_retry", [])] == ["BBB", "AAA"],
      "📢 нет списка контрактов: сделок нет, обе монеты ждут повтора (state an_retry)")
check(not said("нет фьючерса") and len(said("ждут повтора", "список фьючерсов")) == 1,
      "📢 в журнале — «Binance не отдал список фьючерсов», а не «нет фьючерса»")
check(paths("/fapi/v1/exchangeInfo") == ["/fapi/v1/exchangeInfo"], "📢 после первого сбоя остальные монеты Binance не запрашивают")
BIN["list"] = True
m = ann_pass(st)
check(sorted(trades(st, "virtual_AN")) == ["AAA", "BBB"] and len(m) == 1 and m[0].count("виртуально шорт") == 2
      and "an_retry" not in st, "📢 следующий проход (объявлению 3 мин): обе монеты вошли одним сообщением, очередь пуста")
check(len(said("ОБЪЯВЛЕНИЕ", "повтор", "шорт: 2")) == 1, "📢 строка журнала о повторе: шорт: 2")
m = ann_pass(st); m2 = ann_pass(st)
check(m == [] and m2 == [] and len(trades(st, "virtual_AN")) == 2 and not said("ОБЪЯВЛЕНИЕ"),
      "📢 дальше — ни второго входа, ни сообщений, ни строк в журнале")

# 1б. не пришла цена одной монеты: остальные входят, сбойная — когда Binance ответит; дважды никто не входит
reset_binance("CCC", "DDD", "EEE"); ARTS.clear()
st = {"ann_init": [48, 49, 161]}
art("c2", "Binance Futures Will Delist USDⓈ-M CCCUSDT, DDDUSDT and EEEUSDT Perpetual Contracts (2027-01-10)")
NOPRICE.add("CCC")
m = ann_pass(st)
check(m == [] and [x["coin"] for x in st.get("an_retry", [])] == ["DDD", "EEE", "CCC"],
      "📢 нет цены CCC: в этом проходе Binance больше не запрашиваем, CCC — в конец очереди")
check(not said("уже открыта") and len(said("ждут повтора", "цену")) == 1, "📢 в журнале — «не отдал цену», а не «уже открыта»")
m = ann_pass(st)
check(trades(st, "virtual_AN") == ["DDD", "EEE"] and len(m) == 1 and "CCC" not in m[0].replace("CCCUSDT", "")
      and [x["coin"] for x in st.get("an_retry", [])] == ["CCC"], "📢 второй проход: DDD и EEE вошли, CCC ждёт дальше")
quiet = [ann_pass(st) for _ in range(3)]
check(quiet == [[], [], []] and not said("ОБЪЯВЛЕНИЕ"), "📢 пока цены нет — без сообщений и без строк в журнале каждый проход")
NOPRICE.clear()
m = ann_pass(st)
check(trades(st, "virtual_AN") == ["DDD", "EEE", "CCC"] and len(m) == 1 and m[0].count("виртуально шорт") == 1
      and "шорт CCC" in m[0] and "an_retry" not in st, "📢 цена пришла: CCC вошла, DDD и EEE второй раз не вошли и не названы")

# 1в. не пришёл фандинг: раньше монета входила вовсе без фильтра
reset_binance("FFF", "GGG"); ARTS.clear()
st = {"ann_init": [48, 49, 161]}
h8 = int(CLOCK[0] // (8 * H)) * 8 * H
FUND["FFF"] = [(h8 - 8 * H, -0.0020), (h8, -0.0020)]           # последнее начисление −0,2% — под фильтр
art("c3", "Binance Will Extend the Monitoring Tag to Include FFF & GGG on 2027-01-10", cat=49)
NOFUND.add("FFF")
m = ann_pass(st)
check(m == [] and not trades(st, "virtual_AN") and len(said("ждут повтора", "фандинг")) == 1,
      "📢 Binance не отдал фандинг: входа без фильтра нет, монета ждёт")
NOFUND.clear()
m = ann_pass(st)
check(trades(st, "virtual_AN") == ["GGG"] and len(said("пропуск: FFF (фандинг -0.200%/8 ч)")) == 1 and "an_retry" not in st,
      "📢 фандинг пришёл: FFF отсеяна фильтром (−0,2%/8 ч), GGG вошла")

# 1г. «Multiple … Contracts»: список монет — в тексте объявления, а Binance его не отдаёт
reset_binance("HHH", "III"); ARTS.clear(); DETAIL.clear()
st = {"ann_init": [48, 49, 161]}
art("c4", "Binance Futures Will Delist Multiple USDⓈ-M Perpetual Contracts (2027-01-10)")
BODY["c4"] = None
got = [ann_pass(st) for _ in range(5)]
check(all(x == [] for x in got) and len(DETAIL) == 5 and not SLEPT and len(st.get("an_retry", [])) == 1,
      f"📢 текст объявления не получен: по одному запросу за проход, без пауз внутри прохода (запросов {len(DETAIL)}, пауз {len(SLEPT)})")
BODY["c4"] = "<p>Binance Futures will close all positions on HHHUSDT and <b>IIIUSDT</b> contracts</p>"
m = ann_pass(st)
check(sorted(trades(st, "virtual_AN")) == ["HHH", "III"] and len(m) == 1 and "an_retry" not in st,
      "📢 текст пришёл на 6-м проходе (объявлению 7 мин): обе монеты вошли")
m = ann_pass(st)
check(m == [] and len(DETAIL) == 6, "📢 текст объявления больше не запрашивается")

# 1д. Binance так и не ответил за 60 мин: монета снимается, в журнале — что было на самом деле
reset_binance("JJJ"); ARTS.clear()
st = {"ann_init": [48, 49, 161]}
art("c5", "Binance Will Delist JJJ on 2027-01-10")
NOPRICE.add("JJJ")
lines = []
for _ in range(62):
    ann_pass(st); lines += said("ОБЪЯВЛЕНИЕ")
check(not trades(st, "virtual_AN") and "an_retry" not in st, "📢 час без цены: сделки нет, очередь повтора очищена")
check(len(lines) == 2 and "ждут повтора" in lines[0] and "так и не отдал" in lines[1] and "JJJ — цену" in lines[1],
      f"📢 за час — две строки в журнале: о повторе и итог «Binance так и не отдал цену» (строк {len(lines)})")
n_req = len(paths("/fapi/v1/premiumIndex"))
check(n_req <= 61, f"📢 запросов цены за час — не больше одного за проход ({n_req})")
# монета, по которой Binance не отвечает, не задерживает новое объявление: новые проверяются первыми
reset_binance("JJJ", "QQQ"); ARTS.clear()
st = {"ann_init": [48, 49, 161]}
art("c5a", "Binance Will Delist JJJ on 2027-01-10")
NOPRICE.add("JJJ")
ann_pass(st); ann_pass(st)
art("c5b", "Binance Will Delist QQQ on 2027-01-11", age_s=30)
m = ann_pass(st)
check(trades(st, "virtual_AN") == ["QQQ"] and len(m) == 1 and [x["coin"] for x in st.get("an_retry", [])] == ["JJJ"],
      "📢 новое объявление входит в том же проходе, хотя в очереди повтора висит монета без цены")

# 1е. обычный путь не изменился: вход, нет фьючерса, фильтр фандинга, уже открыта; объявление правилом не меняется
reset_binance("KKK", "LLL"); ARTS.clear()
st = {"ann_init": [48, 49, 161]}
h8 = int(CLOCK[0] // (8 * H)) * 8 * H
FUND["LLL"] = [(h8 - 8 * H, -0.0020), (h8, -0.0020)]
trader.contract("BTC"); REQ.clear()
a = {"code": "c6", "title": "Binance Will Delist KKK, NOF and LLL on 2027-01-10", "ts": CLOCK[0] - 120, "cat": 161}
m = scanner.announce_rule(st, [a])
check(trades(st, "virtual_AN") == ["KKK"] and len(m) == 1 and m[0].startswith("📢 Binance: Binance Will Delist KKK, NOF and LLL")
      and "an_retry" not in st, "📢 без сбоев: вход KKK, очереди повтора нет")
check(LOG[-1] == "ОБЪЯВЛЕНИЕ делистинг спота: «Binance Will Delist KKK, NOF and LLL on 2027-01-10» → шорт: 1; пропуск: "
                 "NOF (нет фьючерса), LLL (фандинг -0.200%/8 ч)", "📢 без сбоев: строка журнала прежняя")
check(paths() == ["/fapi/v1/fundingRate", "/fapi/v1/premiumIndex", "/fapi/v1/premiumIndex", "/fapi/v1/premiumIndex",
                  "/fapi/v1/fundingRate"], f"📢 без сбоев: запросы к Binance те же, что были ({len(paths())})")
check(sorted(a) == ["cat", "code", "title", "ts"], "📢 запись объявления не меняется (её же читает 🅱️)")
LOG.clear()
m = scanner.announce_rule(st, [dict(a, code="c7")])
check(m == [] and len(said("пропуск: KKK (уже открыта)")) == 1 and "an_retry" not in st,
      "📢 сделка и правда открыта — «уже открыта», без повтора")
LOG.clear()
m = scanner.announce_rule(st, [dict(a, code="c8", ts=CLOCK[0] - 61 * 60)])
check(m == [] and len(said("позже 60 мин, сделок нет")) == 1 and "an_retry" not in st, "📢 объявление старше 60 мин — как раньше")
LOG.clear()
m = scanner.announce_rule(st, [dict(a, code="c9", title="Binance Will Delist All ZAR Trading Pairs on 2027-01-10")])
check(m == [] and len(said("шорт: 0; пропуск: монеты в объявлении не найдены")) == 1 and "an_retry" not in st,
      "📢 в заголовке нет монет — «монеты в объявлении не найдены», как раньше, без повтора")

# 1ж. неожиданная ошибка на одной монете из очереди повтора: запись с ошибкой из очереди выпадает, остальные ждут дальше
reset_binance("XERR", "MMM")
wait = lambda coin: {"code": f"w{coin}", "title": f"Binance Will Delist {coin} on 2027-01-10", "ts": CLOCK[0] - 300, "cat": 161,
                     "coin": coin, "why": "цену"}
st = {"an_retry": [wait("XERR"), wait("MMM")]}
real_open = trader.virt_open


def bad_open(state, key, sym, *a, **k):
    if sym == "XERR":
        raise RuntimeError("сбой журнала")
    return real_open(state, key, sym, *a, **k)


trader.virt_open = bad_open
try:
    scanner.announce_rule(st, []); err = None
except RuntimeError as e:
    err = e
check(err is not None and [x["coin"] for x in st.get("an_retry", [])] == ["MMM"],
      "📢 неожиданная ошибка на XERR: запись снята (не повторяется каждый проход), MMM осталась в очереди")
m = scanner.announce_rule(st, [])
check(trades(st, "virtual_AN") == ["MMM"] and len(m) == 1 and "an_retry" not in st, "📢 следующий проход: MMM вошла")
trader.virt_open = real_open

# 1з. случайные сбои Binance (список, фандинг, цена, текст объявления — что угодно и в любом порядке) 3–40 проходов подряд:
#     когда сбои кончаются, каждая годная монета каждого объявления входит ровно один раз и названа в чате один раз
viol = []
for seed in range(120):
    rnd = random.Random(seed)
    coins = [f"Z{seed}X{i}" for i in range(9)]
    perps = [c for c in coins if rnd.random() < 0.8]                 # у остальных фьючерса нет
    reset_binance(*perps); ARTS.clear(); BODY.clear()
    h8 = int(CLOCK[0] // (8 * H)) * 8 * H
    low = {c for c in perps if rnd.random() < 0.15}                  # последнее начисление −0,2% — под фильтр
    FUND.update({c: [(h8 - 8 * H, -0.0020), (h8, -0.0020)] for c in low})
    st = {"ann_init": [48, 49, 161]}
    plan, bodies, pool, named = {}, {}, list(coins), []
    rnd.shuffle(pool)
    for k in range(rnd.randint(1, 3)):
        cs = [pool.pop() for _ in range(rnd.randint(1, 3))]; named += cs
        many = rnd.random() < 0.3                                    # «Multiple … Contracts»: монеты — в тексте объявления
        title = ("Binance Futures Will Delist Multiple USDⓈ-M Perpetual Contracts (2027-01-10)" if many
                 else f"Binance Will Delist {', '.join(cs)} on 2027-01-10")
        plan.setdefault(rnd.randint(0, 15), []).append((f"z{seed}n{k}", title, " ".join(f"{c}USDT" for c in cs) if many else None))
    stop, msgs = rnd.randint(3, 40), []
    for p in range(100):
        for code, title, body in plan.get(p, []):
            art(code, title, age_s=rnd.randint(5, 50)); bodies[code] = body
        bad = p < stop
        BIN["list"] = not (bad and rnd.random() < 0.25)
        if not BIN["list"] and rnd.random() < 0.5:
            trader._contracts.clear()
        NOPRICE.clear(); NOFUND.clear()
        if bad:
            NOPRICE.update(c for c in coins if rnd.random() < 0.3); NOFUND.update(c for c in coins if rnd.random() < 0.3)
        BODY.update({code: None if bad and rnd.random() < 0.3 else body for code, body in bodies.items()})
        msgs += ann_pass(st)
    want = sorted(c for c in named if c in perps and c not in low)
    told = sorted(w.split()[0] for m in msgs for w in m.split("виртуально шорт ")[1:])
    if not (sorted(trades(st, "virtual_AN")) == want and told == want and "an_retry" not in st):
        viol.append(seed)
check(not viol, f"📢 120 случайных сценариев сбоев: каждая годная монета вошла и названа ровно один раз, очередь пуста (нарушений {len(viol)})")

# ================================================================ 2. 🆕 newtoken_rule: монета отмечается, только когда решение окончательное
scanner._known = {"OLD"}


def nt_state(coin, first_h=25.0, list_d=2.0):
    """Монета впервые в канале first_h часов назад, спотовый листинг объявлен list_d суток назад."""
    scanner._bf_log = {1: [int(CLOCK[0] - first_h * H), f"{coin} OLD"]}
    return {"ann_list": {coin: CLOCK[0] - list_d * D}}


def nt_pass(state, step=60):
    LOG.clear()
    msgs = scanner.newtoken_rule(state)
    CLOCK[0] += step
    return msgs


# 2а. нет списка контрактов
reset_binance("NTA")
st = nt_state("NTA"); BIN["list"] = False
m = nt_pass(st)
check(m == [] and "NTA" not in st["nt_done"] and "NTA" in st.get("nt_wait", {}),
      "🆕 нет списка контрактов: монета не отмечена проверенной, ждёт повтора (state nt_wait)")
check(not said("нет фьючерса") and len(said("NTA", "не отдал список фьючерсов")) == 1,
      "🆕 в журнале — «Binance не отдал список фьючерсов», а не «нет фьючерса Binance»")
BIN["list"] = True
m = nt_pass(st)
check(trades(st, "virtual_NT") == ["NTA"] and len(m) == 1 and "NTA" in st["nt_done"] and "nt_wait" not in st,
      "🆕 следующий проход: вход, монета отмечена, очередь повтора пуста")
# 2б. нет цены
reset_binance("NTB")
st = nt_state("NTB"); NOPRICE.add("NTB")
m = nt_pass(st)
check(m == [] and "NTB" not in st["nt_done"] and not said("уже открыта") and len(said("NTB", "не отдал цену")) == 1,
      "🆕 нет цены: монета не отмечена, в журнале — «не отдал цену», а не «уже открыта»")
NOPRICE.clear()
m = nt_pass(st)
check(trades(st, "virtual_NT") == ["NTB"] and len(m) == 1 and "NTB" in st["nt_done"], "🆕 цена пришла на следующем проходе: вход")
m = nt_pass(st)
check(m == [] and len(trades(st, "virtual_NT")) == 1, "🆕 второго входа нет")
# 2в. нет фандинга: раньше монета входила без фильтра
reset_binance("NTC")
st = nt_state("NTC"); NOFUND.add("NTC")
h8 = int(CLOCK[0] // (8 * H)) * 8 * H
FUND["NTC"] = [(h8 - 8 * H, -0.0020), (h8, -0.0020)]
m = nt_pass(st)
check(m == [] and not trades(st, "virtual_NT") and "NTC" not in st["nt_done"], "🆕 Binance не отдал фандинг: входа без фильтра нет")
NOFUND.clear()
m = nt_pass(st)
check(m == [] and not trades(st, "virtual_NT") and "NTC" in st["nt_done"] and len(said("NTC: пропуск — фандинг -0.200%/8 ч")) == 1,
      "🆕 фандинг пришёл: монета отсеяна фильтром (−0,2%/8 ч) и отмечена")
# 2г. цены нет долго: пауза между попытками растёт, строка в журнале одна; окно 72 ч закрылось — итог с настоящей причиной
reset_binance("NTD")
st = nt_state("NTD"); NOPRICE.add("NTD"); t_first = CLOCK[0] - 25 * H
lines = 0
for _ in range(30):
    nt_pass(st); lines += len(said("НОВЫЙ ТОКЕН", "не отдал"))
n_try = sum(1 for p, q in REQ if p == "/fapi/v1/premiumIndex" and q.get("symbol") == "NTDUSDT")
check(lines == 1 and 5 <= n_try <= 12 and st.get("nt_wait", {}).get("NTD", [0, 0])[1] == n_try,
      f"🆕 полчаса без цены: попыток {n_try} за 30 проходов (пауза растёт до 5 мин), строка в журнале одна")
CLOCK[0] = t_first + 72 * H + 60
m = nt_pass(st)
check(m == [] and "NTD" in st["nt_done"] and "nt_wait" not in st
      and len(said("NTD: пропуск — прошло больше 72 ч после первого поста (Binance так и не отдал цену)")) == 1,
      "🆕 окно 72 ч закрылось: монета отмечена, в журнале — что Binance так и не отдал цену")
# 2д. настоящие причины — сразу и окончательно, как раньше; обычный вход — те же запросы
reset_binance()
st = nt_state("NTE")
m = nt_pass(st)
check(m == [] and "NTE" in st["nt_done"] and len(said("NTE: пропуск — нет фьючерса Binance")) == 1 and "nt_wait" not in st,
      "🆕 список загружен, фьючерса нет — «нет фьючерса Binance», монета отмечена сразу")
reset_binance("NTF")
st = nt_state("NTF"); trader.contract("BTC"); REQ.clear()
m = nt_pass(st)
check(trades(st, "virtual_NT") == ["NTF"] and len(m) == 1 and "фандинг нет данных" in m[0] and "NTF" in st["nt_done"]
      and paths() == ["/fapi/v1/fundingRate", "/fapi/v1/premiumIndex", "/fapi/v1/premiumIndex", "/fapi/v1/premiumIndex"],
      f"🆕 без сбоев: вход с первого прохода, запросы к Binance те же, что были ({len(paths())})")

# ================================================================ 3. ↩️ repay_rule: сбой свечей или списка — повтор до 8 мин
KL_BAD, KL_N = set(), {}                            # фьючерсы без свечей; сколько раз свечи запрошены


def kl_http_json(url, timeout=30):
    """15-мин свечи фьючерса: последняя закрытая — на отметке сетки, цена 0,8 → 1,0 (+25% и за сутки, и за 4 ч)."""
    m = re.search(r"fapi/v1/klines\?symbol=(\w+)USDT&interval=15m&limit=(\d+)$", url)
    if not m:
        raise AssertionError(url)
    s, n = m.group(1), int(m.group(2))
    KL_N[s] = KL_N.get(s, 0) + 1
    if s in KL_BAD:
        return None
    T = int(CLOCK[0] // 900 * 900)
    return [[(T - (n - 1 - i) * 900) * 1000, 0, 0, 0, 1.0 if i >= n - 2 else 0.8, 0, 0, 1e6] for i in range(n)]


scanner.http_json = kl_http_json


def rp_posts(T, coins):
    """Посты за 10,2 ч до закрытия свечи T, раз в 5 мин; в последнем отдача монет выросла с 40 до 100 тыс. $."""
    posts = []; t = T - 60; i = 0
    while t > T - 10.2 * H:
        row = ("2.0M", "100.0K" if i == 0 else "40.0K", "20.0")
        posts.append({"id": 100000 - i, "ts": float(t), "rows": {c: row for c in coins}, "rows_all": {c: row + ("0",) for c in coins}})
        t -= 300; i += 1
    return posts


def next_candle(step=900):
    T = int(CLOCK[0] // step + 1) * step
    CLOCK[0] = T + 20                               # проход через 20 с после закрытия свечи
    return T


def rp_pass(state, T, coins, at):
    LOG.clear(); CLOCK[0] = T + at
    return scanner.repay_rule(state, rp_posts(T, coins))


# 3а. Binance не отдал свечи на первом проходе
reset_binance("RPA"); KL_BAD.clear(); KL_N.clear()
T = next_candle(); st = {}; KL_BAD.add("RPA")
m = rp_pass(st, T, ["RPA"], 20)
check(m == [] and st.get("rp_last_T") != T and scanner.repay_due(st) and not said("нет фьючерса"),
      "↩️ свечи не пришли: свеча не отмечена проверенной, «нет фьючерса» в журнале нет")
KL_BAD.clear()
m = rp_pass(st, T, ["RPA"], 80)
check(len(m) == 1 and "↩️⁷ тот же шорт" in m[0] and trades(st, "virtual_RP") == ["RPA"] and trades(st, "virtual_RP7") == ["RPA"]
      and st.get("rp_last_T") == T, "↩️ через минуту свечи есть: вход ↩️ и ↩️⁷, свеча отмечена")
m = rp_pass(st, T, ["RPA"], 140)
check(m == [] and len(trades(st, "virtual_RP")) == 1, "↩️ дальше по той же свече — ничего")
# 3б. два всплеска, у одного свечи не пришли: первый входит сразу, второй — на повторе; первый повторно не трогается
reset_binance("RPB", "RPC"); KL_N.clear()
T = next_candle(); st = {}; KL_BAD.add("RPC")
m = rp_pass(st, T, ["RPB", "RPC"], 20)
check(len(m) == 1 and "шорт RPB" in m[0] and trades(st, "virtual_RP") == ["RPB"] and st.get("rp_last_T") != T,
      "↩️ два всплеска, свечей RPC нет: RPB вошла, свеча ждёт повтора")
KL_BAD.clear()
m = rp_pass(st, T, ["RPB", "RPC"], 80)
check(len(m) == 1 and "шорт RPC" in m[0] and "RPB" not in m[0] and trades(st, "virtual_RP") == ["RPB", "RPC"]
      and trades(st, "virtual_RP7") == ["RPB", "RPC"] and KL_N.get("RPB") == 1 and not said("RPB") and st.get("rp_last_T") == T,
      "↩️ повтор: вошла RPC; RPB второй раз не вошла, не названа и свечи её не запрашивались")
# 3в. свечей нет все 8 мин: итог в журнале, свеча отмечена
reset_binance("RPD"); KL_N.clear()
T = next_candle(); st = {}; KL_BAD.add("RPD")
got = [rp_pass(st, T, ["RPD"], at) for at in range(20, 480, 60)]
check(all(x == [] for x in got) and st.get("rp_last_T") != T and not said("ОТДАЧА"), "↩️ 8 мин без свечей: повторы молча")
m = rp_pass(st, T, ["RPD"], 500)
check(m == [] and st.get("rp_last_T") == T and len(said("так и не отдал свечи", "RPD")) == 1 and KL_N.get("RPD") == 9
      and not trades(st, "virtual_RP"), f"↩️ на 9-й минуте — итог «Binance так и не отдал свечи», свеча отмечена (запросов {KL_N.get('RPD')})")
KL_BAD.clear()
# 3г. нет списка контрактов: один запрос списка на проход, потом вход
reset_binance("RPE", "RPF"); KL_N.clear()
T = next_candle(); st = {}; BIN["list"] = False
m = rp_pass(st, T, ["RPE", "RPF"], 20)
check(m == [] and st.get("rp_last_T") != T and not said("нет фьючерса") and len(paths("/fapi/v1/exchangeInfo")) == 1,
      "↩️ нет списка контрактов: это не «нет фьючерса», свеча ждёт; список запрошен один раз на оба всплеска")
BIN["list"] = True
m = rp_pass(st, T, ["RPE", "RPF"], 80)
check(len(m) == 2 and sorted(trades(st, "virtual_RP")) == ["RPE", "RPF"] and st.get("rp_last_T") == T,
      "↩️ список пришёл: обе монеты вошли")
# 3д. фьючерса и правда нет — как раньше, сразу
reset_binance("RPG"); KL_N.clear()
T = next_candle(); st = {}
m = rp_pass(st, T, ["NOFUT"], 20)
check(m == [] and st.get("rp_last_T") == T and len(said("NOFUT", "нет фьючерса Binance или свечей за сутки")) == 1 and not KL_N,
      "↩️ список загружен, фьючерса нет — строка «нет фьючерса…», свеча отмечена сразу")

# ================================================================ 4. 💸 repay_wide_rule: нет списка контрактов — повтор, а не «нет фьючерса»


def rw_posts(T, coins):
    """Посты за 5,7 ч до закрытия часа T: отдача монет 4 ч назад 40 тыс. $, сейчас 90 тыс. $."""
    out = []; t = T - 120; i = 0
    while t > T - 5.7 * H:
        out.append({"id": 5000 - i, "ts": float(t), "rows": {},
                    "rows_all": {c: ("2.0M", "90.0K" if t > T - 3.9 * H else "40.0K", "20.0", "0") for c in coins}})
        t -= 300; i += 1
    return out


def rw_pass(state, T, coins, at):
    LOG.clear(); CLOCK[0] = T + at
    return scanner.repay_wide_rule(state, rw_posts(T, coins))


reset_binance("RWA", "RWB"); KL_N.clear()
T = next_candle(3600); st = {}; BIN["list"] = False
m = rw_pass(st, T, ["RWA", "RWB"], 20)
check(m == [] and st.get("rw_last_T") != T and scanner.wide_due(st) and not said("нет фьючерса")
      and len(paths("/fapi/v1/exchangeInfo")) == 1, "💸 нет списка контрактов: час не отмечен, «нет фьючерса» в журнале нет")
BIN["list"] = True
m = rw_pass(st, T, ["RWA", "RWB"], 80)
check(len(m) == 1 and m[0].count("виртуально шорт") == 2 and sorted(trades(st, "virtual_RW")) == ["RWA", "RWB"]
      and st.get("rw_last_T") == T, "💸 список пришёл через минуту: обе монеты вошли, час отмечен")
reset_binance("RWC"); KL_N.clear()
T = next_candle(3600); st = {}; BIN["list"] = False
got = [rw_pass(st, T, ["RWC"], at) for at in range(20, 480, 60)]
m = rw_pass(st, T, ["RWC"], 500)
check(all(x == [] for x in got) and m == [] and st.get("rw_last_T") == T and len(said("так и не отдал список фьючерсов", "RWC")) == 1,
      "💸 списка нет все 8 мин: итог в журнале «Binance так и не отдал список фьючерсов», час отмечен")
reset_binance("RWD"); KL_N.clear()
T = next_candle(3600); st = {}
m = rw_pass(st, T, ["RWD", "NOFUT"], 20)
check(len(m) == 1 and trades(st, "virtual_RW") == ["RWD"] and st.get("rw_last_T") == T
      and len(said("нет фьючерса Binance —", "NOFUT")) == 1, "💸 без сбоев: вход RWD, монета без фьючерса — «нет фьючерса», как раньше")

# ================================================================ 6. 🏦 borrow_factor_rule: пауза в самом канале — одна догрузка
FETCH = []                                          # догрузки канала: (часов назад, страниц)
BF = {"posts": [], "shallow": 0}                    # посты канала; сколько ближайших догрузок оборвётся


def bf_setup(hole=True):
    """Следующие сутки, 01:00:10 UTC. Канал: пост раз в 5 мин за 8 суток; 3 сут назад он молчал 3 ч (hole)."""
    day0 = int(CLOCK[0] // D + 1) * D
    CLOCK[0] = day0 + H + 10
    lo = day0 - 7 * D
    BF["posts"] = [{"id": i, "ts": float(t), "rows": {}, "rows_all": {"BFA": (), "BFB": ()}}
                   for i, t in enumerate(range(lo - D, day0 + H, 300)) if not (hole and day0 - 3 * D <= t < day0 - 3 * D + 3 * H)]
    scanner._bf_log = {p["id"]: [int(p["ts"]), "BFA BFB"] for p in BF["posts"]}
    FETCH.clear(); BF["shallow"] = 0
    reset_binance("BFA", "BFB")
    return day0


def bf_fetch(lookback_h, max_pages=40):
    """Как fetch_posts: посты канала за lookback_h часов, от новых к старым; оборванная загрузка — только за 2 суток."""
    FETCH.append((round(lookback_h), max_pages))
    if BF["shallow"]:
        BF["shallow"] -= 1; lookback_h = 48
    return sorted((p for p in BF["posts"] if p["ts"] >= CLOCK[0] - lookback_h * H), key=lambda p: -p["ts"])


def bf_http_json(url, timeout=30):
    m = re.search(r"fapi/v1/klines\?symbol=(\w+)USDT&interval=15m&endTime=(\d+)&limit=673$", url)
    if not m:
        raise AssertionError(url)
    if m.group(1) in KL_BAD:
        return None
    T = (int(m.group(2)) + 1) // 1000
    return [[(T - (673 - k) * 900) * 1000, 1, 1, 1, 1 + 0.01 * (k % 7), 0, 0, 5e5] for k in range(673)]


scanner.fetch_posts = bf_fetch
scanner.http_json = bf_http_json


def bf_run(state, day0, secs=(10, 70, 130, 310, 370, 620, 680, 930, 990)):
    """Проходы после 01:00 UTC; возвращает секунду первого входа 🏦 (None — входа нет)."""
    LOG.clear()
    for s in secs:
        CLOCK[0] = day0 + H + s
        scanner.borrow_factor_rule(state)
    op = [t["opened"] for t in state.get("virtual_BF", {}).get("trades", [])]
    return round(min(op) - day0 - H) if op else None


day0 = bf_setup()
st = {}
at = bf_run(st, day0)
check(len(FETCH) == 1 and FETCH[0] == (170, 250) and at == 10 and st.get("bf_gap_day") == day0,
      f"🏦 пауза 3 ч в самом канале: одна полная догрузка, вход на {at}-й секунде после 01:00 (догрузок {len(FETCH)})")
check(len(said("молчал сам канал")) == 1 and len(said("самая длинная пауза 3.1 ч")) == 1 and sorted(trades(st, "virtual_BF")) == ["BFA", "BFB"],
      "🏦 в журнале — что пауза в самом канале; отбор сделан по тем постам, что есть")
# догрузка оборвалась (t.me не ответил) — как раньше, повтор через 5 мин; полная догрузка со второй попытки — и вход
day0 = bf_setup(); BF["shallow"] = 1
st = {}
at = bf_run(st, day0)
check(len(FETCH) == 2 and at == 310 and len(said("пауза 3.1 ч — повтор через 5 мин")) == 1,
      f"🏦 первая догрузка оборвалась: повтор через 5 мин, вторая — полная, вход в 01:05 (догрузок {len(FETCH)})")
# пауза принята, но Binance не отдал свечи: на повторе канал заново не качается
day0 = bf_setup(); KL_BAD.add("BFA")
st = {}
at = bf_run(st, day0, (10, 70, 130))
KL_BAD.clear()
at2 = bf_run(st, day0, (310, 370))
check(at is None and at2 == 310 and len(FETCH) == 1, f"🏦 повтор из-за свечей Binance: канал второй раз не догружается (догрузок {len(FETCH)})")
# паузы нет — догрузки нет, вход в 01:00, как раньше
day0 = bf_setup(hole=False)
st = {}
at = bf_run(st, day0)
check(at == 10 and not FETCH and "bf_gap_day" not in st, "🏦 без пауз в постах: догрузки нет, вход с первого прохода")

# ================================================================ 7. 🔑 insider_unlock_rule: сбой цены не снимает разлок с расписания
SUP = 1e9                                           # монет в обращении по расписанию
PROJ = {}                                           # проект DefiLlama → файл (None — не отдаётся)
GZ = {"list": 0, "proj": {}, "hang": False}         # счётчики запросов; hang — файлы проектов «висят» до таймаута
PX = {"ok": True, "n": 0, "hang": False, "none": set()}   # coins.llama.fi: отвечает ли; запросов; висит ли; токены без цены


def proj(coin, events, base):
    """Файл проекта DefiLlama: SUP монет в обращении, разовые разлоки events — [(время, монет, категория)]."""
    sec = [{"label": "Public", "data": [{"timestamp": base - 400 * D + k * D, "unlocked": SUP} for k in range(440)]}]
    ev = [{"description": "A cliff of {tokens[0]} tokens was unlocked from Team on {timestamp}", "timestamp": str(t),
           "noOfTokens": [n], "category": cat, "unlockType": "cliff"} for t, n, cat in events]
    return {"name": coin, "gecko_id": None, "categories": {"noncirculating": []}, "documentedData": {"data": sec},
            "metadata": {"token": f"ethereum:0x{coin.lower()}", "events": ev}}


def fake_gz(url, timeout=30):
    if url == scanner.IU_LIST:
        GZ["list"] += 1
        return sorted(PROJ)
    slug = url.rsplit("/", 1)[1]
    GZ["proj"][slug] = GZ["proj"].get(slug, 0) + 1
    if GZ["hang"]:
        CLOCK[0] += timeout                         # запрос провисел до таймаута
        return None
    return PROJ.get(slug)


def llama_http_json(url, timeout=30):
    assert url.startswith("https://coins.llama.fi/prices/current/"), url
    PX["n"] += 1
    if PX["hang"]:
        CLOCK[0] += timeout
        return None
    if not PX["ok"]:
        return None
    key = url.rsplit("/", 1)[1]
    sym = key.split("0x")[1].upper()
    return {"coins": {} if sym in PX["none"] else {key: {"symbol": sym, "price": 1.0}}}


scanner._http_gz = fake_gz
scanner.http_json = llama_http_json


def iu_run(state, passes):
    LOG.clear(); out = []
    for _ in range(passes):
        out += scanner.insider_unlock_rule(state); CLOCK[0] += 60
    return out


reset_binance("IUA", "IUB", "IUC", "IUD")
base = CLOCK[0]; TU = base + 8 * D + 2 * H          # разлок через 8 сут 2 ч: срок входа — через 1 сут 2 ч
PROJ.clear(); PROJ.update({c.lower(): proj(c, [(TU, 5e7, "insiders")], base) for c in ("IUA", "IUB", "IUC")})
PX["none"].add("IUC")                               # у coins.llama.fi нет цены этого токена — разлок в расписание не попадает
st = {}
iu_run(st, 3)
day = int(TU // D)
check(sorted(st["iu"]["sched"]) == sorted(f"{p}{c}:{day}" for c in ("IUA", "IUB") for p in ("", "+"))
      and GZ["proj"] == {"iua": 1, "iub": 1, "iuc": 1} and len(said("iuc", "не отдал тикер и цену")) == 1,
      "🔑 первые сутки: разлоки IUA и IUB в расписании (🔑 и 🔑⁺); токен без цены — сразу «до следующего обновления», один запрос")
# следующее суточное обновление — за 2 ч до срока входа; coins.llama.fi не отвечает; у IUB разлок за это время перенесли
CLOCK[0] = base + D + 60; GZ["proj"].clear(); PX["ok"] = False
PROJ["iub"] = proj("IUB", [(TU + 1.5 * D, 5e7, "insiders")], base)
chk0 = st["iu"]["sched"][f"IUA:{day}"]["chk"]
iu_run(st, 8)
sched = st["iu"]["sched"]
check(f"IUA:{day}" in sched and f"+IUA:{day}" in sched and sched[f"IUA:{day}"]["chk"] == chk0,
      "🔑 coins.llama.fi не ответил при обновлении: разлок IUA остался в расписании")
check(GZ["proj"].get("iua") == 3 and len(said("iua", "3 раза не отдал тикер и цену", "прежние записи расписания (2) остаются")) == 1,
      f"🔑 проект повторён в том же обновлении не больше 3 раз (запросов файла {GZ['proj'].get('iua')}), итог — в журнале")
check(not any(k.lstrip("+").startswith("IUB:") for k in sched),
      "🔑 а разлок, которого в свежем расписании уже нет (перенесли), снят и при сбое цены")
PX["ok"] = True
CLOCK[0] = TU - 7 * D + 60                          # срок входа
m = iu_run(st, 2)
t_in = TU - 7 * D
op = {k: [round(t["opened"] - t_in) for t in st.get(k, {}).get("trades", []) if t["sym"] == "IUA"] for k in ("virtual_IU", "virtual_IUA")}
check(op == {"virtual_IU": [60], "virtual_IUA": [60]} and any("🔑⁺ тот же шорт" in x for x in m),
      f"🔑 вход по IUA — в срок, через минуту после T − 7 сут (а не через сутки): {op}")
# список контрактов Binance не пришёл при обновлении — прежние записи тоже остаются
st2 = {}
reset_binance("IUD"); PROJ.clear(); base = CLOCK[0]; TU = base + 8 * D + 2 * H; day = int(TU // D)
PROJ["iud"] = proj("IUD", [(TU, 5e7, "insiders")], base); GZ["proj"].clear()
iu_run(st2, 3)
CLOCK[0] = base + D + 60; GZ["proj"].clear(); trader._contracts.clear(); BIN["list"] = False
iu_run(st2, 6)
check(f"IUD:{day}" in st2["iu"]["sched"] and GZ["proj"].get("iud") == 3,
      "🔑 Binance не отдал список контрактов при обновлении: разлок IUD остался в расписании, проект повторён 3 раза")
BIN["list"] = True
# файл проекта пришёл, но не разбирается — прежние записи тоже остаются (устареют сами, если так и не обновятся)
CLOCK[0] = base + 2 * D + 60; GZ["proj"].clear(); st2["iu"]["list_t"] = 0
PROJ["iud"] = dict(PROJ["iud"], metadata={"token": "ethereum:0xiud", "events": 5})
iu_run(st2, 3)
check(f"IUD:{day}" in st2["iu"]["sched"] and len(said("iud", "не разобрать расписание")) == 1 and GZ["proj"].get("iud") == 1,
      "🔑 файл проекта не разобрать: разлок IUD остался в расписании, строка в журнале")

# ================================================================ 8. предохранитель зависшего источника расписаний (🔓 и 🔑)
# 8а. 🔑: файлы DefiLlama висят до таймаута
reset_binance("IUA")
PROJ.clear(); PROJ.update({f"p{i:02d}": proj("IUA", [], CLOCK[0]) for i in range(40)})
st = {}
iu_run(st, 1)                                       # список проектов
GZ["proj"].clear(); GZ["hang"] = True
iu_run(st, 30)                                      # полчаса проходов при зависшей DefiLlama
n_hang = sum(GZ["proj"].values())
check(n_hang <= 6 and len(said("DefiLlama завис")) == 1 and st["iu"].get("hold", 0) > CLOCK[0] - 600 and len(st["iu"].get("queue", [])) == 40,
      f"🔑 DefiLlama висит: после 3 таймаутов подряд — пауза 10 мин и по одной пробе (запросов за 30 проходов {n_hang}); очередь цела")
GZ["hang"] = False
CLOCK[0] = st["iu"].get("hold", CLOCK[0]) + 1
iu_run(st, 6)
check(len(said("DefiLlama снова отвечает")) == 1 and "queue" not in st["iu"] and "cb" not in st["iu"]
      and len(said("расписание обновлено: проектов 40")) == 1, "🔑 источник ожил: строка в журнале, очередь пройдена до конца")
# быстрый отказ (например, 404) — не зависание: предохранитель не срабатывает, проект выбывает после трёх попыток, как раньше
reset_binance("IUA")
PROJ.clear(); PROJ.update({f"p{i:02d}": proj("IUA", [], CLOCK[0]) for i in range(12)}); PROJ["p03"] = PROJ["p07"] = PROJ["p11"] = None
st = {"iu": {}}
iu_run(st, 8)
check("queue" not in st["iu"] and "hold" not in st["iu"] and not said("завис") and len(said("3 раза не отдала расписание")) == 3,
      "🔑 три проекта без файла (быстрый отказ): предохранитель не трогается, круг пройден, как раньше")
# 8б. 🔑: висит coins.llama.fi (файлы проектов отвечают)
reset_binance("IUA")
base = CLOCK[0]
PROJ.clear(); PROJ.update({f"q{i:02d}": proj("IUA", [(base + 8 * D, 5e7, "insiders")], base) for i in range(20)})
st = {}
iu_run(st, 1)
PX["n"] = 0; PX["hang"] = True
iu_run(st, 30)
check(PX["n"] <= 6 and len(said("coins.llama.fi завис")) == 1,
      f"🔑 coins.llama.fi висит: то же — пауза и пробы (запросов цены за 30 проходов {PX['n']})")
PX["hang"] = False

# 8в. 🔓: CoinMarketCap висит
CMC = {"list": 0, "ev": 0, "hang": False, "n": 40}


def cmc_http_json(url, timeout=30):
    if "/token-unlock/listing" in url:
        CMC["list"] += 1
        page = int(url.split("start=")[1].split("&")[0])
        rows = [{"cryptoId": 100 + i, "symbol": f"UL{i:02d}", "circulatingSupply": 1e9, "quotes": [{"price": 1.0}]} for i in range(CMC["n"])]
        return {"data": {"tokenUnlockList": rows[(page - 1) * 100: page * 100], "totalCount": str(len(rows))}}
    if "/token-unlock/event" in url:
        CMC["ev"] += 1
        if CMC["hang"]:
            CLOCK[0] += timeout                     # запрос провисел до таймаута
            return None
        return {"data": {"tokenEvent": []}}
    raise AssertionError(url)


scanner.http_json = cmc_http_json


def ul_run(state, passes):
    LOG.clear()
    for _ in range(passes):
        scanner.unlock_rule(state); CLOCK[0] += 60


reset_binance(*[f"UL{i:02d}" for i in range(40)])
st = {}
ul_run(st, 1)                                       # список монет
CMC["ev"] = 0; CMC["hang"] = True
ul_run(st, 30)
check(CMC["ev"] <= 6 and len(said("CoinMarketCap завис")) == 1 and len(st["ul"].get("queue", [])) == 40,
      f"🔓 CoinMarketCap висит: после 3 таймаутов подряд — пауза 10 мин и по одной пробе (запросов за 30 проходов {CMC['ev']})")
CMC["hang"] = False
CLOCK[0] = st["ul"].get("hold", CLOCK[0]) + 1
ul_run(st, 5)
check(len(said("CoinMarketCap снова отвечает")) == 1 and "queue" not in st["ul"] and len(said("расписание обновлено: монет 40 из 40")) == 1,
      "🔓 источник ожил: очередь пройдена до конца")
# очередь старше 6 ч (источник висел, бот стоял): цены списка устарели — заново со свежим списком
st = {}
ul_run(st, 1)
st["ul"]["list_t"] = CLOCK[0] - 7 * H; n0 = CMC["list"]; q0 = len(st["ul"]["queue"])
ul_run(st, 1)
check(CMC["list"] == n0 + 1 and st["ul"]["list_t"] > CLOCK[0] - 120 and q0 == 40 and len(st["ul"]["queue"]) == 40,
      "🔓 очередь расписаний старше 6 ч: список монет запрошен заново, очередь — с начала")
st = {}
ul_run(st, 1); n0 = CMC["list"]
ul_run(st, 2)
check(CMC["list"] == n0 and len(st["ul"].get("queue", [])) == 10, "🔓 обычный круг: список не перезапрашивается, по 15 монет за проход")

# ================================================================ 9. плохие данные одной монеты не срывают проход (scan, followups)
reset_binance("GGG", "SSS")
now = CLOCK[0]
POSTS = [{"id": 9000 - i, "ts": now - 60 - i * 300, "rows": {c: ("1.0M", "100.0K", "10.0") for c in ("ZZZ", "GGG", "SSS")},
          "rows_all": {c: ("1.0M", "100.0K", "10.0", "0") for c in ("ZZZ", "GGG", "SSS")}, "ranked": []} for i in range(66)]
scanner.fetch_posts = lambda lookback_h, max_pages=40: list(POSTS)
scanner.bf_record = lambda p: None
scanner.c4_record = lambda p: None


def candles(n, last=1.0, zero_low=False):
    """n 15-мин свечей по 1,0; последние 16 — по last; zero_low — у одной свечи минимум 0 (так отдаёт запасная биржа)."""
    return [[i, "1", str(max(1.0, last) * 1.01), "0" if zero_low and i == 40 else "0.99", str(last if i >= n - 16 else 1.0), "0", 0, "0"]
            for i in range(n)]


def scan_http_json(url, timeout=30):
    m = re.search(r"fapi\.binance\.com/fapi/v1/klines\?symbol=(\w+)USDT&interval=15m&limit=(\d+)", url)
    if m and m.group(1) in ("GGG", "SSS"):
        return candles(int(m.group(2)), 1.10 if m.group(1) == "SSS" else 1.0)      # SSS: +10% за 4 ч — сигнал канала
    if "api.mexc.com" in url and "ZZZ" in url:
        return candles(97, zero_low=True)           # у ZZZ фьючерса Binance нет; запасной источник отдал свечу с low = 0
    if "premiumIndex" in url:
        return {"lastFundingRate": "0.0001"}
    return [] if "fundingInfo" in url else None


scanner.http_json = scan_http_json
RULES = ("new_rules", "repay_rule", "repay_wide_rule", "korea_rule", "turkey_rule", "borrow_factor_rule", "ann_poll", "announce_rule",
         "spot_listing_rule", "funding_ebb_rule", "newtoken_rule", "kr_listing_rule", "kr_top_rule", "retail_top_rule", "open9_rule",
         "unlock_rule", "insider_unlock_rule", "whale_deposit_rule", "c4_rule")
RAN = []
for name in RULES:
    setattr(scanner, name, lambda *a, _n=name, **k: RAN.append(_n) or [])
real_signal_text = scanner.signal_text


def bad_signal_text(c):
    raise ValueError("нечем заполнить сообщение")


def run_scan(state):
    LOG.clear(); RAN.clear()
    try:
        return scanner.scan(state, True), None
    except Exception as e:
        return None, e


st = {"alerts": [], "subscribers": []}
trader.taker_lsr = lambda sym: None
scanner.risk_marks = lambda c: ("", {})
scanner.signal_text = bad_signal_text               # и сам шаг по монете SSS падает
cands, err = run_scan(st)
check(err is None and RAN == list(RULES),
      f"проход: свеча с low = 0 у ZZZ и сбой шага по SSS не срывают правила (выполнено {len(RAN)} из {len(RULES)})")
check(cands is not None and sorted(c["sym"] for c in cands) == ["GGG", "SSS"], "проход: остальные монеты канала обработаны")
check(len(said("ZZZ")) == 1 and "ZeroDivisionError" in "".join(said("ZZZ")) and len(said("SSS", "нечем заполнить")) == 1,
      "проход: о каждой сбойной монете — одна строка в журнале с причиной")
scanner.signal_text = real_signal_text
for p in POSTS:                                     # без сбойной монеты и без сбоя шага — всё как раньше
    p["rows"].pop("ZZZ"); p["rows_all"].pop("ZZZ")
cands, err = run_scan(st)
check(err is None and [a["sym"] for a in st["alerts"]] == ["SSS"] and len(said("СИГНАЛ pump SSS")) == 1 and RAN == list(RULES)
      and not said("нет цены"), "проход без сбоев: сигнал канала по SSS проходит, как раньше")
# followups: отчёты через 4 и 24 ч — каждый сигнал отдельно
st = {"subscribers": [], "alerts": [{"sym": "ZZZ", "ts": now - 5 * H, "price": 1.0}, {"sym": "GGG", "ts": now - 5 * H, "price": 1.25},
                                   {"sym": "OLDS", "ts": now - 73 * H, "price": 1.0, "fu4": 1.0, "fu24": 1.0}]}
LOG.clear(); err = None
try:
    for _ in range(3):
        scanner.followups(st, True)
except Exception as e:
    err = e
al = {a["sym"]: a for a in st["alerts"]}
check(err is None and abs(al.get("GGG", {}).get("fu4", 0) + 20.0) < 1e-6 and "fu4" not in al.get("ZZZ", {}),
      "отчёты через 4 ч: сбой на данных ZZZ не мешает отчёту по GGG")
check("OLDS" not in al and len(said("ZZZ", "ZeroDivisionError")) == 1,
      "отчёты: сигналы старше 72 ч убраны; о сбойной монете — одна строка за три прохода")

# ================================================================ 10. 📘ᶜ chng_recent: «nan» и «inf» — не CHNG
trader._contracts.clear(); trader._contracts.update({"NNNUSDT": {"onboard": 0}, "BTCUSDT": {"onboard": 0}})
now = CLOCK[0]
mk = lambda ago_h, ch: {"id": int(now - ago_h * H), "ts": now - ago_h * H, "rows": {}, "rows_all": {"NNN": ("1M", "200K", "5.0", ch)}}
hit = scanner.chng_recent("NNN", [mk(0.2, "nan"), mk(1, "3.2"), mk(2, "inf"), mk(7, "0.1")], now)
check(hit == (3.2, now - H), f"CHNG «nan» в свежем посте не закрывает настоящий CHNG 3.2 часовой давности ({hit})")
check(scanner.chng_recent("NNN", [mk(0.2, "nan"), mk(2, "inf"), mk(3, "-inf")], now) is None, "одни «nan» и «inf» — подтверждения нет")
st = {}
m = scanner.chng_confirm(st, "NNN", 1.0, "pump", [mk(0.2, "nan"), mk(2, "inf"), mk(7, "0.1")], now)
check(m is None and not trades(st, "virtual_1525C"), "📘ᶜ по «nan» и «inf» не открывается")
st = {}
m = scanner.chng_confirm(st, "NNN", 1.0, "pump", [mk(0.2, "0.30"), mk(1, "+1.00"), mk(7, "0.1")], now)
check(m is not None and "CHNG 1 " in m and trades(st, "virtual_1525C") == ["NNN"], "📘ᶜ по настоящему CHNG ≥ 1 открывается, как раньше")

# ================================================================ 11. новые ключи состояния переживают запись и чтение state.json
st = {"an_retry": [{"code": "c", "title": "Binance Will Delist AAA on 2027-01-10", "ts": CLOCK[0] - 60, "cat": 161, "coin": "AAA",
                    "why": "цену"}], "nt_wait": {"NTX": [CLOCK[0], 2, "цену"]}, "bf_gap_day": 1795046400,
      "ul": {"cb": {"cmc": 3}, "hold": CLOCK[0] + 600}, "iu": {"cb": {"llama": 4, "coins": 1}, "hold": CLOCK[0] + 600}}
check(json.loads(json.dumps(st)) == st, "ключи an_retry, nt_wait, bf_gap_day, cb, hold — обычный JSON")

print("Все проверки пройдены" if not fails else f"НЕ ПРОЙДЕНО: {len(fails)}")
sys.exit(1 if fails else 0)
