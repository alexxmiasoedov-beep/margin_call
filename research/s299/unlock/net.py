"""Сеть для перепроверки разлоков: GET с повторами, сжатием gzip, User-Agent research-script/1.0, пауза между запросами.
Только бесключевые источники: defillama-datasets.llama.fi, coins.llama.fi, api.coinmarketcap.com/data-api."""
import gzip
import json
import time
import urllib.error
import urllib.request

UA = "research-script/1.0"


def get(url, pause=0.4, tries=5, timeout=60, want_headers=False):
    """→ (bytes | None, headers dict | None). 404 — (None, {'status': 404}); прочие сбои — повтор с растущей паузой."""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                h = {k.lower(): v for k, v in r.headers.items()}
                h["status"] = r.status
            time.sleep(pause)
            return (raw, h) if want_headers else raw
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 404:
                time.sleep(pause)
                return (None, {"status": 404}) if want_headers else None
            time.sleep(60 if e.code == 429 else 5 + 5 * i)
        except Exception as e:                               # noqa: BLE001
            last = e
            time.sleep(5 + 5 * i)
    print("СБОЙ", url, repr(last), flush=True)
    return (None, None) if want_headers else None


def get_json(url, **kw):
    raw = get(url, **kw)
    if raw is None:
        return None
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except Exception:                                        # noqa: BLE001
        return None
