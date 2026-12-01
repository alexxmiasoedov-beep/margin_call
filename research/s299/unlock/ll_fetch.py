"""Файлы проектов DefiLlama emissions (все из emissionsProtocolsList) + заголовки ответа (Last-Modified, etag) — для оценки
правок задним числом. Кэш cache/ll/<slug>.json, заголовки cache/ll_hdr.json. Запуск: python3 -I ll_fetch.py"""
import json
import os
import sys
import time

sys.path.insert(0, "/home/user/mc_audit/r_unlock")
import net  # noqa: E402

D = "/home/user/mc_audit/r_unlock/cache"


def main():
    raw, h = net.get("https://defillama-datasets.llama.fi/emissionsProtocolsList", want_headers=True)
    open(f"{D}/ll_list.json", "wb").write(raw)
    slugs = sorted(set(json.loads(raw)))
    hp = f"{D}/ll_hdr.json"
    H = json.load(open(hp)) if os.path.exists(hp) else {}
    H["__list__"] = {k: h.get(k) for k in ("last-modified", "etag", "date", "age")}
    for n, s in enumerate(slugs):
        p = f"{D}/ll/{s}.json"
        if os.path.exists(p) and s in H:
            continue
        raw, h = net.get(f"https://defillama-datasets.llama.fi/emissions/{s}", pause=0.5, want_headers=True)
        if raw is None:
            H[s] = {"status": (h or {}).get("status")}
        else:
            open(p, "wb").write(raw)
            H[s] = {k: h.get(k) for k in ("last-modified", "etag", "date", "age", "cf-cache-status", "status")}
            H[s]["fetched"] = int(time.time()); H[s]["bytes"] = len(raw)
        if n % 25 == 0:
            json.dump(H, open(hp, "w"))
            print(n, s, H[s], flush=True)
    json.dump(H, open(hp, "w"))
    print("готово", len(slugs), flush=True)


if __name__ == "__main__":
    main()
