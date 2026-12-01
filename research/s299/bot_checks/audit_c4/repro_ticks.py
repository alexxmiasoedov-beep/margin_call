"""Проверка 4: scanner.kr_ticks_watch на НАСТОЯЩИХ сделках (выборка 01.12.2026: по 500 сделок KRW-BTC с Upbit и Bithumb,
три копии со сдвигом по 10 мин — 1500 сделок на биржу, чтобы была граница страницы). API подменён с той же семантикой, что
показали пробы: новые первыми; cursor — строго меньше sequential_id; у Bithumb sequential_id = время·10000 и повторяется."""
import gzip, json, os, sys, tempfile, urllib.parse, collections
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp(prefix="audit_tk_")
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json"); os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
S = json.load(open("ticks_sample.json"))
DATA = {}
for ex in ("upbit", "bithumb"):
    base = S[f"{ex}_KRW-BTC"]; rows = []
    for k in range(3):
        for x in base:
            sh9 = 9 * 3600_000 if ex == "bithumb" else 0      # выборка Bithumb снята на 9 ч раньше — сдвиг в то же окно
            y = dict(x); y["timestamp"] = x["timestamp"] - k * 600_000 + sh9
            y["sequential_id"] = x["sequential_id"] + (sh9 - k * 600_000) * 10000
            rows.append(y)
    rows.sort(key=lambda x: -x["sequential_id"])
    if ex == "bithumb" and os.environ.get("SPLIT"):       # граница страницы (500) — внутри группы сделок с одним sequential_id
        d = next(d for d in range(0, 400) if rows[499 + d]["sequential_id"] == rows[500 + d]["sequential_id"])
        rows = rows[d:]
    DATA[ex] = rows
t_max = max(x["timestamp"] for r in DATA.values() for x in r) // 1000
OP = t_max - 3600                       # вход журнала: окно [вход − 2 ч, вход + 6 ч] покрывает все сделки выборки
NOW = [OP + 6 * 3600 + 400.0]
scanner.time.time = lambda: NOW[0]
scanner.time.sleep = lambda s: None
LOG = []; scanner.log = lambda *a: LOG.append(" ".join(map(str, a)))
scanner.TK_DIR = os.path.join(TMP, "kr_ticks")
scanner._kr_list = lambda: {"upbit": {"BTC"}, "bithumb": {"BTC"}}
REQ = collections.Counter()


def fake_http(url, data=None, timeout=30, ctype=None):
    u = urllib.parse.urlsplit(url); q = dict(urllib.parse.parse_qsl(u.query))
    ex = "upbit" if "upbit" in u.netloc else "bithumb"; REQ[ex] += 1
    sh = scanner.TK_TZ[ex]
    today = int((NOW[0] + sh) // 86400); day = today - int(q.get("daysAgo", 0))
    hh, mm, ss = map(int, q["to"].split(":")); to = day * 86400 - sh + hh * 3600 + mm * 60 + ss
    rows = [x for x in DATA[ex] if day * 86400 - sh <= x["timestamp"] / 1000 <= to]
    if q.get("cursor"):
        rows = [x for x in rows if x["sequential_id"] < int(q["cursor"])]
    return json.dumps(rows[:int(q["count"])])


scanner.http = fake_http
state = {"virtual_KT": {"trades": [{"sym": "BTC", "opened": float(OP)}]}}
for _ in range(6):
    scanner.kr_ticks_watch(state)
for ex in ("upbit", "bithumb"):
    src = DATA[ex]
    files = [os.path.join(dp, f) for dp, _, fs in os.walk(scanner.TK_DIR) for f in fs if f.startswith(ex) and f.endswith(".gz")]
    out = gzip.open(files[0], "rt").read().split()[1:] if files else []
    vol_in = sum(x["trade_volume"] for x in src); vol_out = sum(float(r.split(",")[2]) for r in out)
    print(f"{ex}: сделок у биржи в окне {len(src)} → строк в файле бота {len(out)} (потеряно {len(src) - len(out)}, {(len(src) - len(out)) / len(src):.1%}); "
          f"объём {vol_in:.6g} → {vol_out:.6g} ({vol_out / vol_in - 1:+.2%}); запросов {REQ[ex]}")
print("\n".join(l for l in LOG if "ТИКИ" in l))
