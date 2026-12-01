"""Канал 31.10–02.11.2026: посты «почти без строк монет» (research/s224/ВЫВОДЫ.md). Сколько подряд постов без таблицы займов
(scanner._c4_ranked → []) — от этого зависит, проходит ли догрузка истории панели 🗳 этот участок за один проход."""
import os, sys, tempfile, time, json, datetime
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="audit_ep_"), "state.json"); os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
scanner.UA = "research-script/1.0"; scanner.log = lambda *a: None
UTC = datetime.timezone.utc
f = lambda t: datetime.datetime.fromtimestamp(t, UTC).strftime("%m-%d %H:%M")
N = [0]
def page(before):
    N[0] += 1; time.sleep(0.45)
    return scanner._c4_page(before)
top = page(10**9); hi = max(x[0] for x in top)
target = datetime.datetime(2026, 11, 2, 12, tzinfo=UTC).timestamp()
lo_id, hi_id = hi - 12000, hi
for _ in range(12):                                   # поиск номера поста около 02.11 12:00 UTC
    mid = (lo_id + hi_id) // 2
    p = page(mid)
    if not p:
        break
    t = max(x[1] for x in p)
    if t > target: hi_id = mid
    else: lo_id = mid
    if hi_id - lo_id < 40: break
print("пост около 02.11 12:00 UTC: №", hi_id, "| запросов", N[0])
# от него вниз: посты с таблицей и без, до 30.10 00:00
stop = datetime.datetime(2026, 10, 30, 12, tzinfo=UTC).timestamp()
cur = hi_id; seq = []
while N[0] < 75:
    p = page(cur)
    if not p:
        print("страница не получена до", cur); break
    for pid, ts, rk in sorted(p, reverse=True):
        seq.append((pid, ts, len(rk)))
    cur = min(x[0] for x in p)
    if min(x[1] for x in p) < stop:
        break
json.dump(seq, open("empty_posts_seq.json", "w"))
print("просмотрено постов", len(seq), ":", f(seq[-1][1]), "…", f(seq[0][1]), "| запросов", N[0])
runs = []; cur_run = []
for pid, ts, n in seq:                               # seq — от новых к старым
    if n == 0:
        cur_run.append((pid, ts))
    else:
        if cur_run: runs.append(cur_run)
        cur_run = []
if cur_run: runs.append(cur_run)
runs.sort(key=len, reverse=True)
print("постов без строк монет:", sum(1 for x in seq if x[2] == 0), "из", len(seq), "| серий:", len(runs))
for r in runs[:5]:
    print(f"   серия из {len(r)} постов подряд без таблицы: №{r[-1][0]}…{r[0][0]}, {f(r[-1][1])} … {f(r[0][1])} UTC")
by_day = {}
for pid, ts, n in seq:
    d = f(ts)[:5]; by_day.setdefault(d, [0, 0]); by_day[d][0] += 1; by_day[d][1] += (n == 0)
print("по суткам (постов / без строк):", by_day)
