"""s301 — посты канала cryptocode_margin_data (MarginData) с t.me/s за 17.10–20.11.2026: архив s7/margin.pkl кончается
21.10.2026 05:51, пересечение 17–21.10 — для сверки разбора. Страницы «before=N» идут назад от поста после 20.11;
не чаще страницы в секунду, каждая страница дописывается в s301/posts/pages.jsonl (повторный запуск продолжает).
Разметка страницы разбирается как в scanner._c4_page / fetch_posts. Запуск: python3 -I fetch_posts.py"""
import datetime
import html
import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402

CH = "cryptocode_margin_data"
T_LO, T_HI = cfg.ts("2026-10-17"), cfg.ts("2026-11-20") + 1800
DIR = f"{cfg.OUT}/posts"
_last = [0.0]


def get(url):
    for i in range(6):
        wait = _last[0] + 1.0 - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research-script/1.0)"}),
                                        timeout=40) as r:
                x = r.read().decode("utf-8", "replace")
            if "tgme_widget_message" in x:
                return x
        except Exception as e:
            print("  сбой:", repr(e)[:120], flush=True)
        time.sleep(5 + 10 * i)
    return ""


def page(before=None):
    p = get(f"https://t.me/s/{CH}" + (f"?before={before}" if before else ""))
    out = []
    for b in re.split(r'(?=<div class="tgme_widget_message_wrap)', p):
        m = re.search(rf'data-post="{CH}/(\d+)"', b)
        t = re.search(r'<time datetime="([^"]+)"', b)
        body = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', b, re.S)
        if m and t:
            text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", body.group(1)))) if body else ""
            out.append([int(m.group(1)), t.group(1), text])
    return out


def tsec(iso):
    return datetime.datetime.fromisoformat(iso).timestamp()


def main():
    os.makedirs(DIR, exist_ok=True)
    seen = {}
    pf = f"{DIR}/pages.jsonl"
    if os.path.exists(pf):
        for ln in open(pf):
            for p in json.loads(ln):
                seen[p[0]] = p
    f = open(pf, "a")
    if seen:
        cur = min(seen)
        print(f"в кэше {len(seen)} постов, продолжаю с №{cur} ({seen[cur][1]})", flush=True)
    else:
        first = page()
        hi = max(p[0] for p in first); t_hi = max(tsec(p[1]) for p in first)
        est = int(hi - (t_hi - T_HI) / 300)                    # посты раз в 5 мин
        for _ in range(8):                                     # уточнение номера поста на T_HI
            pp = page(est)
            if not pp:
                raise SystemExit("страница без постов")
            t_max = max(tsec(p[1]) for p in pp)
            if T_HI <= t_max <= T_HI + 4 * 3600:
                break
            est += int((T_HI + 3600 - t_max) / 300)
        cur = est
        print(f"последний пост канала №{hi}; старт с №{cur}", flush=True)
    n = 0
    while True:
        pp = page(cur)
        if not pp:
            print("страница без постов — стоп, повторите запуск", flush=True)
            break
        f.write(json.dumps(pp, ensure_ascii=False) + "\n"); f.flush()
        for p in pp:
            seen[p[0]] = p
        nxt = min(p[0] for p in pp)
        n += 1
        if n % 50 == 0:
            print(f"  страниц {n}, постов {len(seen)}, дошли до {min(pp)[1]}", flush=True)
        if min(tsec(p[1]) for p in pp) < T_LO or nxt >= cur:
            break
        cur = nxt
    f.close()
    keep = {k: v for k, v in seen.items() if T_LO <= tsec(v[1]) <= T_HI}
    with open(f"{DIR}/posts.jsonl", "w") as g:
        for k in sorted(keep):
            g.write(json.dumps(keep[k], ensure_ascii=False) + "\n")
    ids = sorted(keep)
    miss = sorted(set(range(ids[0], ids[-1] + 1)) - set(ids)) if ids else []
    print(f"постов {len(keep)}: №{ids[0]} ({keep[ids[0]][1]}) … №{ids[-1]} ({keep[ids[-1]][1]}); пропусков номеров {len(miss)}"
          + (f" (первые: {miss[:10]})" if miss else ""), flush=True)


if __name__ == "__main__":
    main()
