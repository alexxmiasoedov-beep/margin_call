"""s300 — тест правки самописца корейских сделок (scanner.kr_ticks_watch), пакет 3. Сеть не нужна: Upbit и Bithumb подменены
моделью /v1/trades/ticks с той семантикой, которую показали пробы живых бирж 01.12.2026:
- сделки — новые первыми, до 500 на запрос; to свою секунду НЕ включает; без to и с daysAgo — конец тех суток;
- Upbit: номер сделки sequential_id = время мс × 10⁴ + порядок в миллисекунде, не повторяется; cursor — строго меньше номера;
  страница не выходит за начало суток (UTC);
- Bithumb: sequential_id = время мс × 10⁴, у сделок одной миллисекунды повторяется; cursor работает с точностью до секунды
  (приходят сделки секунд раньше секунды курсора); страница на начале суток (по Сеулу) не кончается — уходит в прошлые сутки,
  так что запрос «конец прошлых суток» отдаёт уже полученные сделки ещё раз.
Проверяется: одинаковые с виду сделки Upbit не склеиваются; граница страницы внутри секунды Bithumb ничего не теряет;
последняя секунда суток биржи и секунда конца окна записаны; рынок Bithumb, открывшийся перед границей суток, — без
повторов; остановка бота посреди прохода не даёт ни повторов, ни потерь;
задание прежней версии качается заново; вход не отмечается просмотренным, пока список рынков неизвестен; рынок, появившийся
позже входа; секунда с 700 сделками; сбой записи итогового файла; лимит запросов за проход; формат файла.
Запуск из корня репозитория: python3 research/s300/fix3_ticks_test.py"""
import collections
import copy
import glob
import gzip
import json
import os
import sys
import tempfile
import urllib.error
import urllib.parse

TMP = tempfile.mkdtemp()
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "bot"))
import scanner  # noqa: E402

D, H = 86400, 3600
DAY0 = 1_796_083_200                               # 01.12.2026 00:00 UTC — граница суток Upbit; у Bithumb сутки с 15:00 UTC
CLOCK = [float(DAY0)]
scanner.time.time = lambda: CLOCK[0]
scanner.time.sleep = lambda s: None
LOG = []
scanner.log = lambda *a, **k: LOG.append(" ".join(str(x) for x in a))
scanner.TK_BEFORE = scanner.TK_AFTER = 600         # окно 20 мин вместо 8 ч — тест быстрее, страниц всё равно несколько
fails = []
REQ = {"n": 0, "max": 0, "down": False}
DATA = {}                                          # (биржа, монета) → сделки, новые первыми
KR = {"upbit": set(), "bithumb": set()}
scanner._kr_list = lambda: KR


def check(cond, what):
    print(("OK   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


def market(ex, coin, trades):
    """trades — (время мс, цена, объём, сторона) в порядке исполнения. Номера сделок — как у биржи."""
    by_ms, rows = collections.Counter(), []
    for ts, px, v, side in sorted(trades, key=lambda r: r[0]):
        by_ms[ts] += 1
        rows.append({"market": f"KRW-{coin}", "timestamp": ts, "trade_price": px, "trade_volume": v, "ask_bid": side,
                     "sequential_id": ts * 10000 + (by_ms[ts] if ex == "upbit" else 0)})
    DATA[(ex, coin)] = rows[::-1]
    KR[ex].add(coin)


def ticks_api(ex, q):
    sh = scanner.TK_TZ[ex]
    day = int((CLOCK[0] + sh) // D) - int(q.get("daysAgo", 0))
    lo = hi = day * D - sh
    hi += D
    if "to" in q:                                  # to свою секунду не включает
        hh, mm, ss = map(int, q["to"].split(":"))
        hi = lo + hh * H + mm * 60 + ss
    if ex == "bithumb":
        lo -= 7 * D                                # Bithumb: страница уходит в прошлые сутки (история — 7 суток)
    rows = [x for x in DATA.get((ex, q["market"][4:]), []) if lo * 1000 <= x["timestamp"] < hi * 1000
            and x["timestamp"] <= CLOCK[0] * 1000]
    if q.get("cursor"):
        c = int(q["cursor"])
        rows = [x for x in rows if (x["sequential_id"] < c if ex == "upbit" else x["timestamp"] // 1000 < c // 10 ** 7)]
    return rows[:int(q["count"])]


def http(url, data=None, timeout=30, ctype=None):
    u = urllib.parse.urlsplit(url)
    assert "/v1/trades/ticks" in u.path, url
    REQ["n"] += 1
    if REQ["down"]:
        raise urllib.error.URLError("нет сети")
    return json.dumps(ticks_api("upbit" if "upbit" in u.netloc else "bithumb", dict(urllib.parse.parse_qsl(u.query))))


scanner.http = http


def one_pass(state):
    n0 = REQ["n"]
    scanner.kr_ticks_watch(state)
    REQ["max"] = max(REQ["max"], REQ["n"] - n0)
    return REQ["n"] - n0


def finish(state, limit=60):
    """Проходы раз в минуту, пока есть задания; число проходов."""
    for k in range(limit):
        one_pass(state)
        if not state["tk"]["jobs"]:
            return k + 1
        CLOCK[0] += 60
    return limit


def read(ex, coin, a):
    fn = glob.glob(os.path.join(scanner.TK_DIR, "*", f"{ex}_{coin}_{a}.csv.gz"))
    if not fn:
        return None, []
    with gzip.open(fn[0], "rt") as f:
        L = f.read().splitlines()
    return L[0], [r.split(",") for r in L[1:]]


def want(ex, coin, a, b):
    """Все сделки рынка в окне [a, b] — строками файла, по возрастанию времени."""
    return [[str(x["timestamp"]), f"{x['trade_price']:.10g}", f"{x['trade_volume']:.10g}", "B" if x["ask_bid"] == "BID" else "A",
             str(x["sequential_id"])] for x in DATA[(ex, coin)][::-1] if a * 1000 <= x["timestamp"] <= b * 1000]


def same4(rows, exp):
    """Те же сделки и столько же раз — по первым четырём колонкам (время, цена, объём, сторона)."""
    return collections.Counter(tuple(r[:4]) for r in rows) == collections.Counter(tuple(r[:4]) for r in exp)


def lost(rows, exp):
    a, b = collections.Counter(tuple(r[:4]) for r in exp), collections.Counter(tuple(r[:4]) for r in rows)
    return sum((a - b).values()), sum((b - a).values())


def entry(state, key, sym, op):
    state.setdefault(key, {"trades": []})["trades"].append({"sym": sym, "opened": float(op)})


def steady(t0, t1, per_s=1, px=100.0):
    """Ровный поток: per_s сделок в секунду с разными объёмами (ни одна строка не повторяется)."""
    out = []
    for t in range(t0, t1):
        for k in range(per_s):
            out.append((t * 1000 + 100 + 250 * k, px, 1.0 + (t % 997) / 1000 + k / 10, "BID" if (t + k) % 3 else "ASK"))
    return out


# ---------------------------------------------------------------- 1. Upbit: одинаковые с виду сделки и секунда конца окна
OP = DAY0 + 5 * H                                    # вход в 05:00 UTC: окно 04:50–05:10, без границ суток
A, B = OP - 600, OP + 600
tr = steady(A - 30, B + 30)
twins = [(OP - 400) * 1000 + 7, (OP - 100) * 1000 + 7, (OP + 55) * 1000 + 7, (OP + 300) * 1000 + 7, (OP + 580) * 1000 + 7]
for ts in twins:
    tr += [(ts, 101.0, 10.0, "BID")] * 3           # три сделки одной миллисекунды: та же цена, объём и сторона
tr += [(B * 1000, 99.0, 5.5, "ASK"), (B * 1000 + 1, 99.0, 6.5, "ASK")]   # ровно в конце окна (входит) и на 1 мс позже (нет)
market("upbit", "UAA", tr)
st = {}
entry(st, "virtual_KT", "UAA", OP)
CLOCK[0] = B + 400
n = finish(st)
head, rows = read("upbit", "UAA", A)
exp = want("upbit", "UAA", A, B)
check(head is not None and same4(rows, exp), f"Upbit: все сделки окна, одинаковые с виду не склеены ({len(rows)} строк из "
      f"{len(exp)}; не хватает {lost(rows, exp)[0]}, лишних {lost(rows, exp)[1]})")
check(sum(1 for r in rows if r[0] in {str(t) for t in twins}) == 15, "Upbit: по три одинаковые сделки в пяти миллисекундах — "
      "все 15 в файле")
check(any(r[0] == str(B * 1000) for r in rows) and not any(r[0] == str(B * 1000 + 1) for r in rows),
      "сделка ровно в секунду конца окна записана, сделка на 1 мс позже — нет")
check(head == "ts_ms,price,volume,side,sequential_id" and all(len(r) == 5 for r in rows) and rows == exp,
      "файл: заголовок с пятой колонкой sequential_id, строки по возрастанию времени и номера сделки")

# ---------------------------------------------------------------- 2. Bithumb: граница страницы внутри секунды
OP2 = DAY0 + 7 * H
A2, B2 = OP2 - 600, OP2 + 600
tr = steady(A2 - 30, B2 + 30, per_s=3)               # три сделки в секунду: 500-я строка страницы — посреди секунды
tr += [((OP2 + 77) * 1000 + 100, 100.0, 77.0, "ASK"), ((OP2 + 77) * 1000 + 100, 100.0, 78.0, "ASK")]   # та же мс — тот же номер
market("bithumb", "BAA", tr)
st = {}
entry(st, "virtual_RT", "BAA", OP2)
CLOCK[0] = B2 + 400
finish(st)
head, rows = read("bithumb", "BAA", A2)
exp = want("bithumb", "BAA", A2, B2)
check(head is not None and same4(rows, exp), f"Bithumb: граница страницы внутри секунды — ничего не потеряно и не повторено "
      f"({len(rows)} из {len(exp)}; не хватает {lost(rows, exp)[0]}, лишних {lost(rows, exp)[1]})")

# ---------------------------------------------------------------- 3. последняя секунда суток биржи
OP3 = DAY0 + D                                       # Upbit: окно через 00:00 UTC следующих суток
tr = steady(OP3 - 660, OP3 + 660) + [((OP3 - 1) * 1000 + 600, 100.0, 59.0, "BID"), ((OP3 - 1) * 1000 + 900, 100.0, 59.5, "ASK")]
market("upbit", "UDD", tr)
OP4 = DAY0 + D + 15 * H                              # Bithumb: окно через 00:00 по Сеулу (15:00 UTC)
tr = steady(OP4 - 660, OP4 + 660) + [((OP4 - 1) * 1000 + 600, 100.0, 59.0, "BID"), ((OP4 - 1) * 1000 + 900, 100.0, 59.5, "ASK")]
market("bithumb", "BDD", tr)
st = {}
entry(st, "virtual_O9", "UDD", OP3)
entry(st, "virtual_KR", "BDD", OP4)
CLOCK[0] = OP4 + 600 + 400
finish(st)
for ex, coin, op in (("upbit", "UDD", OP3), ("bithumb", "BDD", OP4)):
    head, rows = read(ex, coin, op - 600)
    exp = want(ex, coin, op - 600, op + 600)
    last_s = [r for r in rows if int(r[0]) // 1000 == op - 1]
    check(head is not None and same4(rows, exp) and len(last_s) == 3,
          f"{ex}: окно через границу суток биржи — последняя секунда суток записана ({len(last_s)} сделок из 3; всего "
          f"{len(rows)} из {len(exp)})")

# новый рынок Bithumb открылся за 5 мин до полуночи по Сеулу: страницы доходят до первой сделки рынка (короткая страница),
# после неё запрос «конец прошлых суток» отдаёт сделки до полуночи ещё раз — в файл они должны попасть один раз
OPT = DAY0 + D + 15 * H
for coin, step in (("BNEW", 1), ("BTHIN", 7)):       # частые сделки (несколько страниц) и редкие (всё в одной странице)
    market("bithumb", coin, steady(OPT - 300, OPT + 660)[::step])
    st = {}
    entry(st, "virtual_KL", coin, OPT)
    CLOCK[0] = OPT + 600 + 400
    finish(st)
    head, rows = read("bithumb", coin, OPT - 600)
    exp = want("bithumb", coin, OPT - 600, OPT + 600)
    check(head is not None and rows == exp, f"Bithumb, рынок {coin} открылся перед границей суток: каждая сделка записана "
          f"один раз ({len(rows)} строк из {len(exp)}; лишних {lost(rows, exp)[1]})")

# ---------------------------------------------------------------- 4. остановка бота посреди прохода
OP5 = DAY0 + 2 * D + 5 * H
A5, B5 = OP5 - 600, OP5 + 600
ok = True
for ex in ("upbit", "bithumb"):
    market(ex, "URR", steady(A5 - 30, B5 + 30, per_s=2))
    KR["bithumb" if ex == "upbit" else "upbit"].discard("URR")   # по одной бирже за раз: одно задание — один временный файл
    st = {}
    entry(st, "virtual_KT", "URR", OP5)
    CLOCK[0] = B5 + 400
    scanner.TK_BUDGET = 2
    one_pass(st)                                     # проход 1: две страницы...
    saved = copy.deepcopy(st)                        # ...и запись state.json
    tmp = os.path.join(scanner.TK_DIR, "tmp", f"{ex}_URR_{A5}.csv")
    size1 = os.path.getsize(tmp)
    CLOCK[0] += 60
    one_pass(st)                                     # проход 2 дописал временный файл, но бот остановлен до записи состояния
    grew = os.path.getsize(tmp) > size1 and [j.get("sz") for j in saved["tk"]["jobs"]] == [size1]
    st = saved                                       # после перезапуска — состояние прохода 1
    scanner.TK_BUDGET = 25
    CLOCK[0] += 60
    finish(st)
    head, rows = read(ex, "URR", A5)
    ok = ok and grew and head is not None and rows == want(ex, "URR", A5, B5)
check(ok, "остановка посреди прохода: после перезапуска в файлах ни повторов, ни пропусков — временный файл обрезан до "
          "размера sz, записанного в задании вместе с курсором")

# ---------------------------------------------------------------- 5. задание, начатое прежней версией бота
OP6 = DAY0 + 2 * D + 9 * H
A6, B6 = OP6 - 600, OP6 + 600
market("upbit", "UOLD", steady(A6 - 30, B6 + 30))
allrows = want("upbit", "UOLD", A6, B6)[::-1]         # новые первыми, как писала прежняя версия
tmp = os.path.join(scanner.TK_DIR, "tmp", f"upbit_UOLD_{A6}.csv")
os.makedirs(os.path.dirname(tmp), exist_ok=True)
with open(tmp, "w") as f:                            # временный файл прежнего формата: четыре колонки, часть сделок потеряна
    f.write("".join(",".join(r[:4]) + "\n" for i, r in enumerate(allrows[:500]) if i % 50))
st = {"tk": {"jobs": [{"coin": "UOLD", "ex": "upbit", "a": A6, "b": B6, "pos": B6, "cur": int(allrows[499][4]), "n": 490,
                       "fail": 0}], "seen": {}}}
CLOCK[0] = B6 + 400
LOG.clear()
finish(st)
head, rows = read("upbit", "UOLD", A6)
check(head is not None and rows == want("upbit", "UOLD", A6, B6) and any("заново" in x for x in LOG),
      f"задание прежней версии (без sz) скачано заново: файл полный, все строки нового формата ({len(rows)} из {len(allrows)})")

# ---------------------------------------------------------------- 6. список рынков неизвестен; рынок появился позже входа
OP7 = DAY0 + 3 * D + 5 * H
A7, B7 = OP7 - 600, OP7 + 600
market("upbit", "ULST", steady(A7 - 30, B7 + 30))
market("bithumb", "ULST", steady(A7 - 30, B7 + 30))
market("upbit", "UNEW", steady(OP7 - 60, B7 + 30))   # новый листинг: рынок открылся за минуту до входа 🇰🇷🆕
known = {ex: set(v) for ex, v in KR.items()}
KR["upbit"], KR["bithumb"] = set(), set()            # бот перезапущен, биржи не отдали списки рынков
st = {}
entry(st, "virtual_KT", "ULST", OP7)
entry(st, "virtual_KL", "UNEW", OP7)
CLOCK[0] = OP7 + 30
one_pass(st)
check(not st["tk"]["jobs"] and not st["tk"]["seen"], "список рынков неизвестен — вход не отмечен просмотренным, заданий пока нет")
KR["upbit"], KR["bithumb"] = known["upbit"] - {"UNEW"}, set()   # Upbit ответил (список старше нового рынка), Bithumb — ещё нет
CLOCK[0] += 120
one_pass(st)
J = {(j["ex"], j["coin"]) for j in st["tk"]["jobs"]}
check(J == {("upbit", "ULST")}, f"список Upbit получен — задание по Upbit есть, Bithumb ждёт своего списка ({sorted(J)})")
KR["bithumb"] = known["bithumb"]
KR["upbit"] = known["upbit"]                          # список Upbit обновился — в нём уже есть новый рынок
CLOCK[0] += 120
one_pass(st)
J = {(j["ex"], j["coin"]) for j in st["tk"]["jobs"]}
check(J == {("upbit", "ULST"), ("bithumb", "ULST"), ("upbit", "UNEW")},
      f"списки получены позже — задания по обеим биржам и по рынку, которого не было в старом списке ({sorted(J)})")
CLOCK[0] = B7 + 400
finish(st)
ok = True
for ex, coin in (("upbit", "ULST"), ("bithumb", "ULST"), ("upbit", "UNEW")):
    head, rows = read(ex, coin, A7)
    ok = ok and head is not None and rows == want(ex, coin, A7, B7)
check(ok, "все три окна записаны полностью")
check(set(st["tk"]["seen"]) == {f"virtual_KT|ULST|{OP7}", f"virtual_KL|UNEW|{OP7}"},
      f"после конца окна вход отмечен одной записью, как раньше (на Bithumb рынка UNEW нет): {sorted(st['tk']['seen'])}")

# ---------------------------------------------------------------- 7. секунда с 700 сделками
OP8 = DAY0 + 3 * D + 9 * H
A8, B8 = OP8 - 600, OP8 + 600
burst = [((OP8 + 5) * 1000 + i % 900, 100.0, 1000.0 + i, "BID") for i in range(700)]
market("upbit", "UBIG", steady(A8 - 30, B8 + 30) + burst)
market("bithumb", "BBIG", steady(A8 - 30, B8 + 30) + burst)
st = {}
entry(st, "virtual_KT", "UBIG", OP8)
entry(st, "virtual_KT", "BBIG", OP8)
CLOCK[0] = B8 + 400
LOG.clear()
n = finish(st)
head, rows = read("upbit", "UBIG", A8)
check(head is not None and rows == want("upbit", "UBIG", A8, B8),
      f"Upbit: секунда с 700 сделками записана целиком ({len(rows)} строк)")
head, rows = read("bithumb", "BBIG", A8)
exp = want("bithumb", "BBIG", A8, B8)
miss, extra = lost(rows, exp)
in_s = sum(1 for r in rows if int(r[0]) // 1000 == OP8 + 5)
check(head is not None and extra == 0 and in_s >= 500 and miss == 701 - in_s and n < 60 and any("500 сделок" in x for x in LOG),
      f"Bithumb: секунда с 701 сделкой — записано {in_s} (курсор биржи точнее секунды не умеет), остальные секунды целы, "
      "строка в журнале, без зацикливания")

# ---------------------------------------------------------------- 8. сбой записи итогового файла
OP9 = DAY0 + 4 * D + 5 * H
A9, B9 = OP9 - 600, OP9 + 600
market("upbit", "UWR", steady(A9 - 30, B9 + 30))
st = {}
entry(st, "virtual_KT", "UWR", OP9)
CLOCK[0] = B9 + 400
real_open, broke = scanner.gzip.open, []


def bad_open(*a, **k):
    broke.append(1)
    raise OSError("нет места на диске")


scanner.gzip.open = bad_open
try:
    for _ in range(5):
        one_pass(st)
        CLOCK[0] += 60
except OSError:
    pass
scanner.gzip.open = real_open
kept = len(st["tk"]["jobs"]) == 1 and bool(broke)
CLOCK[0] += 60
r = one_pass(st)
head, rows = read("upbit", "UWR", A9)
check(kept and r == 0 and head is not None and rows == want("upbit", "UWR", A9, B9) and not st["tk"]["jobs"],
      "итоговый файл не записался (диск) — задание осталось, на следующем проходе файл записан без новых запросов к бирже")

# ---------------------------------------------------------------- 9. лимиты и порядок
check(0 < REQ["max"] <= 25, f"за проход не больше 25 запросов к биржам (наибольшее {REQ['max']})")
check(not glob.glob(os.path.join(scanner.TK_DIR, "tmp", "*")), "временные файлы удалены")

print("\nВсе проверки пройдены" if not fails else f"\nНЕ ПРОЙДЕНО: {len(fails)}")
sys.exit(1 if fails else 0)
