"""Видны ли в веб-версии канала посты до отметки T через 60 и 120 с после неё (2 запроса к t.me/s)."""
import re, time, urllib.request, datetime
UA = {"User-Agent": "research-script/1.0"}
H = 3600
T = (int(time.time()) // (4 * H) + 1) * 4 * H
out = open("probe_tme_lag.out", "w")
for off in (62, 125, 300):
    w = T + off - time.time()
    if w > 0:
        time.sleep(w)
    try:
        with urllib.request.urlopen(urllib.request.Request("https://t.me/s/cryptocode_margin_data", headers=UA), timeout=20) as r:
            page = r.read().decode("utf-8", "replace")
        ts = [datetime.datetime.fromisoformat(x).timestamp() for x in re.findall(r'<time datetime="([^"]+)"', page)]
        ids = [int(x) for x in re.findall(r'data-post="cryptocode_margin_data/(\d+)"', page)]
        print(f"T+{time.time() - T:5.0f} с: последний пост №{max(ids)} в T{max(ts) - T:+.0f} с; посты около T:", [round(x - T) for x in sorted(ts)[-4:]], file=out, flush=True)
    except Exception as e:
        print(f"T+{time.time() - T:5.0f} с: сбой {e!r}", file=out, flush=True)
