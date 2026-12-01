"""Панель 🗳 на настоящем t.me (лёгкая проба, ~10 страниц): свежие посты, догрузка истории, дыра по номерам."""
import os, sys, tempfile, time, json
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
TMP = tempfile.mkdtemp(prefix="audit_panel_")
os.environ["STATE_FILE"] = os.path.join(TMP, "state.json"); os.environ.pop("TG_BOT_TOKEN", None)
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
scanner.UA = "research-script/1.0"
LOG = []; scanner.log = lambda *a: LOG.append(" ".join(map(str, a)))
N = [0]; _http = scanner.http
def http(url, data=None, timeout=30, ctype=None):
    N[0] += 1; return _http(url, data=data, timeout=timeout, ctype=ctype)
scanner.http = http
posts = scanner.fetch_posts(0.4)                     # ~25 мин постов: 1–2 страницы
print("fetch_posts: постов", len(posts), "| с таблицей займов", sum(bool(p["ranked"]) for p in posts), "| номера", min(p["id"] for p in posts), "…", max(p["id"] for p in posts), "| запросов", N[0])
scanner.C4_BACK_PAGES = 3
scanner.c4_record(posts)
st = scanner._c4
print("после 1-го прохода: lo", st["lo"], "hi", st["hi"], "| отметок часа", len(st["rows"]), "| монет", len(st["hours"]), "| back", st["back"], "| gaps", st["gaps"], "| запросов всего", N[0])
ids_cover = st["hi"] - st["lo"] + 1
# страница before=N отдаёт посты с номерами < N?
pg = scanner._c4_page(st["lo"])
print("_c4_page(lo): номера", min(x[0] for x in pg), "…", max(x[0] for x in pg), "| все меньше lo:", all(x[0] < st["lo"] for x in pg), "| подряд без пропусков:", sorted(x[0] for x in pg) == list(range(min(x[0] for x in pg), max(x[0] for x in pg) + 1)))
# дыра: «бот стоял» — hi откатываем на 45 постов назад и удаляем их строки, затем приходит только самый свежий пост
hi0 = st["hi"]
cut = hi0 - 45
for h in list(st["rows"]):
    st["rows"][h] = {c: v for c, v in st["rows"][h].items() if v[4] <= cut}
st["hi"] = cut
newest = [p for p in posts if p["id"] == hi0]
scanner.C4_BACK_PAGES = 4
scanner.c4_record(newest)
print("после дыры в 45 постов и одного прохода: gaps", st["gaps"], "| hi", st["hi"], "| запросов всего", N[0])
have = sorted({v[4] for r in st["rows"].values() for v in r.values()})
T = int(time.time() // 3600 * 3600)
row = st["rows"].get(str(T)) or {}
print("строка последней отметки часа", time.strftime("%H:%M", time.gmtime(T)), "UTC: монет", len(row), "| посты строк (с T):", sorted({int(v[0] - T) for v in row.values()}))
print("журнал:", [l[:120] for l in LOG][:4])
print("файл панели:", os.path.getsize(scanner.C4_FILE), "байт; ключи", sorted(json.load(open(scanner.C4_FILE)).keys()))
