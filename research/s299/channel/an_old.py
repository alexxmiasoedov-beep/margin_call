"""📢: повтор в соглашениях прошлого расчёта (s12/lib.ann_trade): занята 7 суток от входа независимо от стопа; стоп −25,5%;
фандинг за все 7 суток даже после стопа; перп не торгуется (заглушки) → сделка с нулевым ходом; у конца данных — обрезанная сделка."""
import pickle, re, sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit"); sys.path.insert(0, "/home/user/mc_audit/r_channel")
import aud
from ch import BAR, DAY, H, PREF_BOT, stats, ts
import an_bt

st = aud.Store("P3"); syms = set(st.syms()); END_T = int(st.k("BTC")["t"][-1])     # время открытия последней свечи архива
ev = an_bt.ann_events()
rows = []; dead = []
for kind, c, t0, title in ev:
    s = next((p + c for p in PREF_BOT if p + c in syms), None)
    if s is None or s in an_bt.TF:
        continue
    te = int((t0 + 15 * 60) // BAR + 1) * BAR
    if te >= END_T - DAY:
        continue
    k = st.k(s); t = k["t"]
    f8 = an_bt.f8_at(st, s, te)
    if f8 is not None and f8 < -0.001:
        continue
    tx = te + 7 * DAY
    ft, fr = st.fund(s)
    fs = float(fr[(ft > te) & (ft <= tx)].sum())
    if te < t[0] or te > t[-1] + BAR:
        # перп ещё не торгуется или уже снят: в архиве с заглушками — «сделка» по неизменной цене (кроме случая, когда перп запустят в течение 7 сут)
        dead.append((kind, s, ts(t0), "до запуска" if te < t[0] else "после снятия"))
        if te < t[0] and tx > t[0]:
            continue                                        # редкий случай — не воспроизводим
        rows.append(dict(kind=kind, s=s, T=te, net=fs - 0.001, why="заглушка")); continue
    je = int(np.searchsorted(t, te)); je = min(je, len(t) - 1)                  # свеча, открывающаяся в te (после снятия — последняя)
    e = k["o"][je] if t[je] == te else k["c"][-1]
    jx = int(np.searchsorted(t, min(tx, END_T)))
    if jx < len(t) and t[jx] == min(tx, END_T):
        x = k["o"][jx]
    else:
        x = k["c"][-1]; jx = len(t)                                             # снят раньше — цена расчёта (последняя)
    seg = k["h"][je:jx] / e - 1 if jx > je else np.array([0.0])
    hit = (seg >= 0.25).any()
    rows.append(dict(kind=kind, s=s, T=te, net=(-0.255 if hit else -(x / e - 1)) + fs - 0.001, why="стоп" if hit else "время"))
o = pd.DataFrame(rows).sort_values("T")
busy = {}; keep = []
for i, r in o.iterrows():
    if busy.get(r.s, 0) > r["T"]:
        continue
    busy[r.s] = r["T"] + 7 * DAY; keep.append(i)
j = o.loc[keep]
print("перп не торгуется в момент входа:", dead)
print(stats(j.net, j["T"], cut=an_bt.CUT12, label="соглашения s12", months=(j["T"].max() - j["T"].min()) / (30.4375 * DAY)) + f" | сумма {j.net.sum():+.1f}; заглушек {(j.why == 'заглушка').sum()}")
print("   по типам: " + "; ".join(f"{k}: {g.net.mean() * 100:+.1f}% ({len(g)}, в плюсе {(g.net > 0).mean():.0%})" for k, g in j.groupby("kind"))
      + " | по годам: " + "; ".join(f"{y}: {g.net.mean() * 100:+.1f}% ({len(g)})" for y, g in j.groupby(pd.to_datetime(j["T"], unit="s").dt.year)))
