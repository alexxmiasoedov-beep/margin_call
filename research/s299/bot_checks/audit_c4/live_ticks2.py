"""Настоящий scanner.kr_ticks_watch на живых Upbit и Bithumb: окно 20 мин через границу суток биржи
(Upbit — 00:00 UTC, Bithumb — 00:00 по Сеулу = 15:00 UTC). Проверка перехода курсора через сутки и состава файла."""
import gzip, os, sys, tempfile, time, datetime, collections
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp(prefix="audit_lt_")
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json"); os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
scanner.UA = "research-script/1.0"
LOG = []; scanner.log = lambda *a: LOG.append(" ".join(map(str, a)))
scanner.TK_DIR = os.path.join(TMP, "kr_ticks")
scanner.TK_BEFORE = scanner.TK_AFTER = 600
N = collections.Counter(); _http = scanner.http
def http(url, data=None, timeout=30, ctype=None):
    N["upbit" if "upbit" in url else "bithumb" if "bithumb" in url else "other"] += 1
    time.sleep(0.15)
    return _http(url, data=data, timeout=timeout, ctype=ctype)
scanner.http = http
RAW = collections.defaultdict(dict)
_page = scanner._tk_page
def page(ex, coin, pos, cursor):
    r = _page(ex, coin, pos, cursor)
    for i, x in enumerate(r or []):
        RAW[ex][(x.get("sequential_id"), x.get("timestamp"), x.get("trade_price"), x.get("trade_volume"), x.get("ask_bid"), i if ex == "bithumb" else 0, cursor if ex == "bithumb" else 0)] = x
    return r
scanner._tk_page = page
COIN = sys.argv[1] if len(sys.argv) > 1 else "XRP"
now = time.time(); D = 86400
mid_utc = int(now // D * D)                                   # сегодня 00:00 UTC (граница суток Upbit)
mid_kst = int((now + 9 * 3600) // D * D) - 9 * 3600           # сегодня 00:00 по Сеулу = вчера 15:00 UTC (граница суток Bithumb)
f = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%m-%d %H:%M:%S")
for ex, op in (("upbit", mid_utc), ("bithumb", mid_kst)):
    scanner._kr_list = lambda ex=ex: {ex: {COIN}}
    state = {"virtual_KT": {"trades": [{"sym": COIN, "opened": float(op)}]}}
    n0 = N[ex]
    for _ in range(8):
        scanner.kr_ticks_watch(state)
        if not state["tk"]["jobs"]:
            break
    files = [os.path.join(dp, x) for dp, _, fs in os.walk(scanner.TK_DIR) for x in fs if x.startswith(ex) and x.endswith(".gz")]
    rows = gzip.open(files[0], "rt").read().split()[1:] if files else []
    ts = [int(r.split(",")[0]) / 1000 for r in rows]
    if not ts:
        print(ex, "файл пуст", LOG[-3:]); continue
    raw = [x for x in RAW[ex].values() if (op - 600) * 1000 <= x["timestamp"] <= (op + 600) * 1000]
    print(f"   {ex}: сделок в ответах биржи в окне {len(raw)} (объём {sum(x['trade_volume'] for x in raw):.6g}) → строк в файле {len(rows)} (объём {sum(float(r.split(',')[2]) for r in rows):.6g}); потеряно строк {len(raw) - len(rows)} ({(len(raw) - len(rows)) / max(len(raw), 1):.1%})")
    before = sum(t < op for t in ts); after = len(ts) - before
    gaps = sorted((b - a, a) for a, b in zip(ts, ts[1:]))[-1]
    near = [b - a for a, b in zip(ts, ts[1:]) if a < op <= b]
    print(f"{ex} KRW-{COIN}: окно {f(op - 600)} … {f(op + 600)} UTC; запросов {N[ex] - n0}; строк {len(rows)}: до границы суток {before}, после {after}; "
          f"первая {f(ts[0])}, последняя {f(ts[-1])}; наибольший разрыв {gaps[0]:.1f} с (в {f(gaps[1])}); разрыв через границу суток {near[0] if near else None:.1f} с; "
          f"по возрастанию: {ts == sorted(ts)}; сторон B/A: {sum(r.endswith(',B') for r in rows)}/{sum(r.endswith(',A') for r in rows)}")
print([l[:140] for l in LOG if "ТИКИ" in l])
