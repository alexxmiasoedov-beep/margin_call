"""s301 — панель канала и список наблюдений так, как их строит бот: код бота (копия bot/ на коммите 78d98e9, cfg.BOT)
импортируется без правок, сеть у него отключена. Посты — s7/margin.pkl (по 21.10.2026 05:51) и s301/posts/posts.jsonl
(позже), разбор — scanner._c4_ranked, панель — scanner._c4_add. Контракты «на момент T» — по свечам и exchangeInfo."""
import json
import os
import pickle
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402

os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(prefix="s301_"), "state.json")
os.environ.pop("TG_BOT_TOKEN", None)
sys.dont_write_bytecode = True
sys.path.insert(0, cfg.BOT)
import scanner  # noqa: E402
import trader  # noqa: E402


def _no_net(*a, **k):
    raise RuntimeError("сеть у копии бота отключена")


scanner.http = _no_net
scanner.http_json = lambda *a, **k: None
trader._request = lambda *a, **k: None
scanner.log = lambda *a: None
trader.log = lambda *a: None
scanner._c4_save = lambda: None

H, DAY = cfg.H, cfg.DAY
PFX = ("", "1000", "10000", "100000", "1000000")           # как scanner._fut_sym


def load_posts(with_new=True):
    """[(время поста, [(монета, займ, отдача, место), …])] по времени. Архив s7 — уже разобранные строки; новые посты
    (после последнего поста архива) разбирает scanner._c4_ranked. → (посты, время последнего поста архива)."""
    M = pickle.load(open(f"{cfg.D}/s7/margin.pkl", "rb"))
    posts = {}
    for coin, g in M["G"].items():
        for t, b, r, br, rank in g:
            posts.setdefault(float(t), []).append((coin, float(b), float(r), int(rank)))
    t_arch = float(M["PT"][-1])
    out = [(t, sorted(v, key=lambda x: x[3])) for t, v in posts.items()]
    p = f"{cfg.OUT}/posts/posts.jsonl"
    if with_new and os.path.exists(p):
        import datetime
        for ln in open(p):
            pid, iso, text = json.loads(ln)
            t = datetime.datetime.fromisoformat(iso).timestamp()
            if t > t_arch:
                rk = scanner._c4_ranked(text)
                if rk:
                    out.append((t, rk))
    out.sort(key=lambda x: x[0])
    return out, t_arch


def build_st(posts):
    st = {"rows": {}, "hours": {}, "lo": None, "hi": None, "back": True, "gaps": [], "bcur": None, "dirty": False}
    for pid, (t, rk) in enumerate(posts):
        scanner._c4_add(st, pid, t, rk)
    return st


class Contracts:
    """Перпы USDT-M «на момент T»: запущен (onboardDate из exchangeInfo, иначе первая свеча с оборотом) и ещё торгуется
    (последняя свеча с оборотом не раньше T − 15 мин). Перпы на акции и сырьё (TRADIFI_PERPETUAL) бот не видит."""

    def __init__(self):
        ex = json.load(open(f"{cfg.OUT}/meta/exchangeInfo.json"))
        self.kind, self.onb_ex, self.deliv = {}, {}, {}
        for x in ex["symbols"]:
            if x.get("quoteAsset") == "USDT" and x["symbol"].endswith("USDT") and "PERPETUAL" in x.get("contractType", ""):
                s = x["symbol"][:-4]
                self.kind[s] = x["contractType"]; self.onb_ex[s] = int(x.get("onboardDate") or 0) // 1000
                self.deliv[s] = int(x.get("deliveryDate") or 0) // 1000
        self.lv = {}
        for s in cfg.syms_all():
            a = cfg.live(s)
            if a is not None:
                self.lv[s] = a
            cfg.drop(s)
        self.onb = {s: (self.onb_ex[s] if self.onb_ex.get(s) and abs(self.onb_ex[s] - lo) <= DAY else lo)
                    for s, (lo, hi) in self.lv.items()}
        self.perp = {s for s in self.lv if self.kind.get(s, "PERPETUAL") == "PERPETUAL"}    # trader._contracts: только PERPETUAL

    def trading(self, s, T):
        lv = self.lv.get(s)
        return lv is not None and s in self.perp and self.onb[s] <= T and lv[1] + 900 >= T

    def fut(self, coin, T):
        return next((p + coin for p in PFX if self.trading(p + coin, T)), None)

    def install(self):
        """trader.contract → запуск перпа (для scanner._c4_live)."""
        onb = self.onb
        trader.contract = lambda fs: {"onboard": onb[fs]} if fs in onb else None


def observations(st, CT, t0, t1):
    """Монеты окна как в scanner.c4_rule: строка панели в отметке T, не стейблкоин и не BL_SKIP, фьючерс торгуется и запущен
    не меньше чем за сутки. → [(T, монета, фьючерс)]."""
    out = []
    for T in range(t0, t1, cfg.G4):
        row = st["rows"].get(str(T)) or {}
        for coin in sorted(row):
            if coin in scanner.C4_STABLE or coin in scanner.BL_SKIP:
                continue
            fs = CT.fut(coin, T)
            if fs and fs not in scanner.BL_SKIP and scanner._c4_live(fs, T):
                out.append((T, coin, fs))
    return out


STABLE6 = ("DAI", "USDC", "FDUSD", "TUSD", "USDP", "BUSD")


def observations_research(st, CT, t0, t1, names=None):
    """Наблюдения как в прежнем бэктесте (research/s21/borrow_study.py, сетка 4 ч): все монеты канала, кроме шести
    стейблкоинов; фьючерс — первый из «», 1000, 1000000 + монета среди всех перпов архива (в любое время); запущен не
    меньше чем за сутки и ещё торгуется (T ≤ открытия последней свечи с оборотом). → [(T, монета, фьючерс)]."""
    names = set(CT.lv) if names is None else names
    out = []
    for T in range(t0, t1, cfg.G4):
        row = st["rows"].get(str(T)) or {}
        for coin in sorted(row):
            if coin in STABLE6:
                continue
            fs = next((p + coin for p in ("", "1000", "1000000") if p + coin in names), None)
            if fs is None:
                continue
            lo, hi = CT.lv[fs]
            if T - 900 >= lo + DAY and T <= hi:
                out.append((T, coin, fs))
    return out
