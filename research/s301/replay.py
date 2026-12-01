"""s301 — прогон признаков и голосов комитета 🗳 кодом бота (scanner.c4_features, c4_votes — копия bot/ на 78d98e9)
на исторических данных в виде ответов API (метод — ВЫВОДЫ.md, запись до расчёта).

Режимы:
  live   — как живой бот после исправлений 01.12: позиции — часовые строки API за [T − 30 сут + 1 ч, T − 1 ч] (до 16.11.2026
           строка API на час h лежит в архиве под меткой h − 5 мин; отношения — с округлением API), свечи только с начала
           торгов, капитализация по правилу бота (_c4_mcap);
  live00 — то же, но строки архива с меткой HH:00:00 и без округления (как записано до поправки) — для устойчивости;
  oldfull — прежний бэктест во всём, кроме окон: строки HH:00:00 всех суток (меняется только полнота окон);
  old    — как прежний бэктест s216/s225: позиции — строки HH:00:00 только тех суток, что были в кэше s22/metrics_full
           (old_cache.py), отбор монет как в s21 (все монеты канала, кроме шести стейблкоинов), капитализация по правилу
           s216.mcap_table.
Итог — s301/obs_<режим>.pkl: наблюдение (T, монета, фьючерс), голоса, выполненные правила, признаки.
Запуск: python3 -I replay.py live|old [начало] [конец]"""
import glob
import json
import os
import pickle
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfg  # noqa: E402
import panel  # noqa: E402
from panel import scanner  # noqa: E402

H, DAY = cfg.H, cfg.DAY
FEATS = sorted({f for r in scanner.C4_RULES for f, _, _ in r})
MET_F = ("doi4", "doi24", "lsr_top", "lsr_acc", "dlsr24", "oiq", "zoi4", "zoi24", "zlsr", "zlsrt", "tkr")


# ---------------------------------------------------------------- позиции
S_STAMP = cfg.ts("2026-11-16")       # с файла 16.11.2026 метка архива совпадает с меткой API; раньше — на 5 мин меньше


def met_load(fs, days=None):
    """Строки метрик перпа с метками HH:00 и HH:55: [время, OI, OI $, топ по счетам, топ по позициям, все счета,
    тейкеры] → {метка: строка}. days — множество суток («ГГГГ-ММ-ДД»), если нужен только прежний кэш."""
    fl = sorted(glob.glob(f"{cfg.OUT}/met2/{fs}/*.npy"))
    if days is not None:
        fl = [f for f in fl if os.path.basename(f)[:10] in days]
    out = {}
    for f in fl:
        for r in np.load(f):
            out[int(r[0])] = r
    return out


def api_top(x):
    """Отношение топ-трейдеров по позициям, как его отдаёт API: 4 знака."""
    return round(x, 4)


def api_acc(x):
    """Отношение всех счетов, как его отдаёт API: доли лонга и шорта округлены до 4 знаков и поделены."""
    lo, sh = round(x / (1 + x), 4), round(1 / (1 + x), 4)
    return round(lo / sh, 4) if sh > 0 else x


def api_stamp(h):
    """Метка строки архива, в которой лежит строка API с меткой h."""
    return h - 300 if h - 300 < S_STAMP else h


def met_api(A, lo, hi):
    """Часовые строки, как их отдаёт API (ответ scanner._c4_metrics): {час: (OI, OI $, топ-позиции, все счета)}."""
    out = {}
    for h in range(lo, hi + 1, H):
        r = A.get(api_stamp(h))
        if r is not None and r[1] == r[1]:
            out[h] = (float(r[1]), None if r[2] != r[2] else float(r[2]), None if r[4] != r[4] else api_top(float(r[4])),
                      None if r[5] != r[5] else api_acc(float(r[5])))
    return out


def tkr_api(A, T1):
    """tkr бота — строка API с меткой T1 − 5 мин (оборот [T1 − 5 мин, T1)); у API 4 знака."""
    r = A.get(T1 - 300 if T1 - 300 < S_STAMP else T1)
    return round(float(r[6]), 4) if r is not None and r[6] == r[6] else None


def met_00(A, lo, hi):
    """Часовые строки архива с меткой HH:00:00 — как брал прежний бэктест (s22/h12_fetch.full_day)."""
    out = {}
    for h in range(lo, hi + 1, H):
        r = A.get(h)
        if r is not None and r[1] == r[1]:
            out[h] = tuple(None if x != x else float(x) for x in (r[1], r[2], r[4], r[5]))
    return out


# ---------------------------------------------------------------- свечи
def kl_rows(a):
    """15-мин и часовые свечи в виде строк /fapi/v1/klines (заполнены только поля, которые читает бот)."""
    t, c, qv, tb = a["t"], a["c"], a["qv"], a["tb"]
    k15 = [[int(t[j]) * 1000, 0, 0, 0, float(c[j]), 0, 0, float(qv[j]), 0, 0, float(tb[j]), 0] for j in range(len(t))]
    cs = np.r_[0.0, np.cumsum(qv)]
    k1h, pos = [], np.full(len(t), -1, np.int64)
    for j in range(len(t)):
        if (int(t[j]) + 900) % H == 0:
            j0 = max(0, j - 3)
            k1h.append([(int(t[j]) + 900 - H) * 1000, 0, 0, 0, float(c[j]), 0, 0, float(cs[j + 1] - cs[j0]), 0, 0, 0, 0])
            pos[j] = len(k1h) - 1
    return k15, k1h, pos


# ---------------------------------------------------------------- ставки, капитализация
_rates = {}


def rates_all(asset):
    if asset not in _rates:
        rows = []
        for p in (f"{cfg.D}/s11/rates/{asset}.csv", f"{cfg.OUT}/rates/{asset}.csv"):
            if os.path.exists(p) and os.path.getsize(p):
                rows += [(int(float(a)), float(b)) for a, b in (ln.split(",") for ln in open(p).read().split())]
        _rates[asset] = sorted(set(rows))
    return _rates[asset]


def rates_api(asset, T):
    """Как отвечает bapi на startTime = T − 31 сут, endTime = T: записи с начала суток startTime, без записи до окна."""
    lo = (T - 31 * DAY) // DAY * DAY
    return [x for x in rates_all(asset) if lo <= x[0] <= T]


class Cmc:
    def __init__(self):
        self.ids = json.load(open(f"{cfg.OUT}/meta/cmc_ids.json"))
        self.h = {}
        self.pick = {}

    def hist(self, cid):
        if cid not in self.h:
            p = f"{cfg.OUT}/cmc/{cid}.json"
            self.h[cid] = json.load(open(p)) if os.path.exists(p) else []
        return self.h[cid]

    def at(self, cid, day, max_age=3):
        """(цена, монет в обращении, капитализация) на последнее закрытие не позже day и не старше max_age сут."""
        h = self.hist(cid)
        if not h:
            return None
        if cid not in self.pick:
            self.pick[cid] = [x[0] for x in h]
        i = int(np.searchsorted(self.pick[cid], day, "right")) - 1
        if i < 0:
            return None
        d, circ, cl, mc = h[i]
        if (pd.Timestamp(day) - pd.Timestamp(d)).days > max_age:
            return None
        return cl, circ, mc

    def mcap_bot(self, fs, px, T):
        """Правило бота (_c4_mcap): тот же тикер, цена CMC к цене фьючерса (с множителем) 0,8–1,25 — наибольшая
        капитализация. Список CMC бот обновляет раз в сутки — здесь закрытие прошлых суток UTC."""
        _, mult = cfg.base_mult(fs)
        day = cfg.iso(T // DAY * DAY - 1, "%Y-%m-%d")
        best = None
        for cid in self.ids.get(fs, []):
            x = self.at(cid, day)
            if not x:
                continue
            p, _, mc = x
            if p and mc and p > 0 and mc > 0 and 0.8 <= px / (p * mult) <= 1.25 and (best is None or mc > best):
                best = mc
        return best

    def old_pick(self, fs, a):
        """Выбор монеты CMC как s216.mcap_table: медиана отношения цены CMC к цене фьючерса по общим дням (≥ 20)
        в 0,8–1,25, ближайшая к 1."""
        key = ("old", fs)
        if key in self.pick:
            return self.pick[key]
        _, mult = cfg.base_mult(fs)
        m = (a["qv"] > 0) & (a["t"] % DAY == DAY - 900)
        px = dict(zip([cfg.iso(x, "%Y-%m-%d") for x in a["t"][m] // DAY * DAY], a["c"][m] / mult))
        best = None
        for cid in self.ids.get(fs, []):
            q = {d: cl for d, _, cl, _ in self.hist(cid) if cl and d <= "2026-11-01"}      # окна s171/k3.EDGES
            j = [d for d in q if d in px]
            if len(j) < 20:
                continue
            r = float(np.median([q[d] / px[d] for d in j]))
            if 0.8 <= r <= 1.25 and (best is None or abs(np.log(r)) < abs(np.log(best[1]))):
                best = (cid, r)
        self.pick[key] = best[0] if best else None
        return self.pick[key]

    def mcap_old(self, fs, a, T):
        cid = self.old_pick(fs, a)
        if cid is None:
            return None
        day = cfg.iso(T - DAY, "%Y-%m-%d")
        v = [x[1] * x[2] for x in self.hist(cid) if x[1] and x[2] and x[0] <= day]
        return v[-1] if v else None


# ---------------------------------------------------------------- прогон
def run(mode, t0, t1):
    T00 = time.time()
    posts, t_arch = panel.load_posts()
    st = panel.build_st(posts)
    CT = panel.Contracts(); CT.install()
    if mode in ("old", "oldfull"):
        obs = panel.observations_research(st, CT, t0, t1)
        fut_static = {}

        def fut_res(c):
            if c not in fut_static:
                fut_static[c] = next((p + c for p in ("", "1000", "1000000") if p + c in CT.lv), None)
            return fut_static[c]
    else:
        obs = panel.observations(st, CT, t0, t1)
    print(f"{mode}: постов {len(posts)}, наблюдений {len(obs)}, {time.time() - T00:.0f} с", flush=True)
    cache = pickle.load(open(f"{cfg.OUT}/old_cache.pkl", "rb")) if mode == "old" else None
    stub = mode in ("old", "oldfull")
    cmc = Cmc()
    b = cfg.k15("BTC"); bt = b["t"] + 900; bc = b["c"]
    wave = {}
    by = {}
    for T, coin, fs in obs:
        by.setdefault(fs, []).append((T, coin))
    rows = []
    for n, fs in enumerate(sorted(by)):
        a_live = cfg.k15(fs)
        a = a_live                # заглушек до начала торгов в s2/k2y.pkl нет (сетка перпа начинается с первой свечи) — как у API
        k15, k1h, pos = kl_rows(a)
        t = a["t"]
        if mode == "old":
            AC = met_load(fs, cache["C"].get(fs, set())); AD = met_load(fs, cache["D"].get(fs, set()))
        else:
            A = met_load(fs)
        ft, fr = cfg.fund(fs)
        asset = cfg.rate_asset(fs)
        for T, coin in by[fs]:
            i = int(np.searchsorted(t, T - 900))
            if i >= len(t) or t[i] != T - 900:
                rows.append(dict(T=T, coin=coin, s=fs, votes=-1)); continue
            kl15 = k15[max(0, i - 699):i + 1]
            jh = pos[i]
            kl1h = k1h[max(0, jh - 749):jh + 1] if jh >= 0 else []
            m = (ft >= T - 31 * DAY) & (ft <= T)
            fund = list(zip(ft[m].tolist(), fr[m].tolist()))
            if mode == "live":                               # ответ API: Binance хранит 30 сут
                met = met_api(A, T - 30 * DAY + H, T - H); tkr = tkr_api(A, T - H)
            elif mode == "live00":                           # полные окна на строках HH:00 (как записано до поправки)
                met = met_00(A, T - 30 * DAY + H, T - H)
                r = A.get(T - H); tkr = float(r[6]) if r is not None and r[6] == r[6] else None
            elif mode == "oldfull":                          # прежний бэктест, но все сутки окна: меняются только окна
                met = met_00(A, T - H - 32 * DAY, T - H)
                r = A.get(T - H); tkr = float(r[6]) if r is not None and r[6] == r[6] else None
            else:                                            # прежний кэш: только бывшие в нём сутки (как s225/c4_fidelity)
                Ax = AC if T < cfg.D0 else AD
                met = met_00(Ax, T - H - 32 * DAY, T - H)
                r = Ax.get(T - H); tkr = float(r[6]) if r is not None and r[6] == r[6] else None
            px = float(a["c"][i])
            mcap = cmc.mcap_old(fs, a_live, T) if stub else cmc.mcap_bot(fs, px, T)
            ib = int(np.searchsorted(bt, T, "right")) - 1; jb = int(np.searchsorted(bt, T - DAY, "right")) - 1
            if T not in wave:
                wave[T] = scanner._c4_wave(st, T, fut_res if stub else (lambda c, T=T: CT.fut(c, T)))
            F = scanner.c4_features(T, coin, fs, st, kl15, kl1h, fund, met, tkr, rates_api(asset, T), mcap,
                                    (float(bc[ib]), float(bc[jb])), wave[T])
            if F is None:
                rows.append(dict(T=T, coin=coin, s=fs, votes=-1)); continue
            fired = []
            for k, rule in enumerate(scanner.C4_RULES):
                ok = True
                for f, op, q in rule:
                    x = F.get(f)
                    if x is None or x != x or not (x <= q if op == "le" else x >= q):
                        ok = False; break
                if ok:
                    fired.append(k)
            v = scanner.c4_votes(F)
            assert v == len(fired)
            r = dict(T=T, coin=coin, s=fs, votes=v, fired=tuple(fired), px=px, n_met=len(met), n15=len(kl15),
                     mcap=mcap if mcap else np.nan)
            for f in FEATS:
                x = F.get(f)
                r[f] = np.nan if x is None else float(x)
            rows.append(r)
        cfg.drop(fs)
        if n % 50 == 0:
            print(f"  {n}/{len(by)} перпов, {len(rows)} наблюдений, {time.time() - T00:.0f} с", flush=True)
    R = pd.DataFrame(rows).sort_values(["T", "s"]).reset_index(drop=True)
    R.to_pickle(f"{cfg.OUT}/obs_{mode}.pkl")
    ok = R[R.votes >= 0]
    print(f"готово: наблюдений {len(R)}, без свечи в T или строки панели {int((R.votes < 0).sum())}; голосов ≥ 3: "
          f"{int((ok.votes >= 3).sum())}; заполнено: " + ", ".join(f"{f} {ok[f].notna().mean():.0%}" for f in FEATS)
          + f"; {time.time() - T00:.0f} с", flush=True)


if __name__ == "__main__":
    mode = sys.argv[1]
    t0 = cfg.ts(sys.argv[2]) if len(sys.argv) > 2 else cfg.C0
    t1 = cfg.ts(sys.argv[3]) if len(sys.argv) > 3 else cfg.END
    run(mode, t0, t1)
