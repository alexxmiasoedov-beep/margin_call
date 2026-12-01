"""Дополнения к итогам 🔑/🔑⁺ (вариант A): плацебо (та же монета, вход на 45/90/135 сут раньше), хедж корзиной «купил и держи»
(крипто-перпы с оборотом ≥ 5 млн $ за сутки перед входом), вклад сделок по разделам «по факту», неполный фандинг."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/mc_audit")
import aud
D="/home/user/mc_audit/r_unlock"; DAY=86400
ts=lambda d:int(pd.Timestamp(d,tz="UTC").timestamp())
ST={"P1":aud.Store("P1"),"P3":aud.Store("P3")}
A=pd.read_pickle(f"{D}/out/final_ll_A.pkl")
# плацебо
pl=[]
for (store,s),G in A.groupby(["store","perp"]):
    st=ST[store]; k=st.k(s)
    for r in G.itertuples():
        v=[]
        for b in (45,90,135):
            t=int(r.t0-b*DAY)
            if k["t"][0]+DAY>t: continue
            i=aud.idx_close_at(k,t)
            x=aud.trade(st,s,i,side=-1,tp=None,sl=0.5,bars=768) if i>=0 else None
            if x: v.append(x["net"])
        pl.append((r.Index, np.mean(v) if v else np.nan))
    st.drop(s)
A=A.join(pd.DataFrame(pl,columns=["i","pl"]).set_index("i"))
# корзина «купил и держи»
crypto3=set(pd.read_pickle(f"{D}/out/cmc_age_crypto.pkl").s)
SKIP={"BTC","BTCDOM","DEFI","USDC","FDUSD","TUSD","USDP","BUSD","USDE","USD1","DAI","XAU","XAG","XPT","XPD","PAXG","XAUT","COPPER","CL","BZ","NATGAS","USDBRL"}
BH={}
for per in ("P1","P3"):
    st=ST[per]; C={}; V={}
    for s in st.syms():
        if s in SKIP or (per=="P3" and s not in crypto3): continue
        k=st.k(s)
        if k is None: continue
        day=(k["t"]+900-1)//DAY
        g=pd.DataFrame({"d":day,"c":k["c"],"qv":k["qv"]}).groupby("d").agg(c=("c","last"),qv=("qv","sum"),n=("c","size"))
        g=g[g.n==96]; C[s]=g.c; V[s]=g.qv; st.drop(s)
    BH[per]=(pd.DataFrame(C).sort_index(), pd.DataFrame(V).sort_index())
def mvbh(store,a,b):
    C,V=BH[store]; d0=int(round(a/DAY))-1; d1=int(round(b/DAY))-1
    if d0 not in C.index or d1 not in C.index or d1<=d0: return np.nan
    ok=(V.loc[d0]>=5e6)&C.loc[d0].notna()&C.loc[d1].notna()
    r=(C.loc[d1][ok]/C.loc[d0][ok]-1).clip(-0.9,5)
    return float(r.mean()) if len(r) else np.nan
A["h_bh"]=[r.net+mvbh(r.store,r.t0,r.t1) for r in A.itertuples()]
A.to_pickle(f"{D}/out/final_ll_A.pkl")
for who,lab in (("ins","🔑 U2"),("all","🔑⁺ U6")):
    for per in ("P1","P2","P3"):
        x=A[(A.who==who)&(A.per==per)]
        y=x[x.pl.notna()]; d=aud.tstat((y.net-y.pl).values,y.t0.values)
        z=x[x.h_bh.notna()]; h=aud.tstat(z.h_bh.values,z.t0.values)
        print(f"  {lab} {per}: сверх плацебо {d['m']*100:+.2f}% (t нед {d['t']:+.1f}, n {d['n']}; плацебо {y.pl.mean()*100:+.2f}%) | хедж корзиной {h['m']*100:+.2f}% (t нед {h['t']:+.1f})")
    x=A[A.who==who]; y=x[x.pl.notna()]; d=aud.tstat((y.net-y.pl).values,y.t0.values); z=x[x.h_bh.notna()]; h=aud.tstat(z.h_bh.values,z.t0.values)
    print(f"  {lab} шесть лет: сверх плацебо {d['m']*100:+.2f}% (t нед {d['t']:+.1f}) | хедж корзиной {h['m']*100:+.2f}% (t нед {h['t']:+.1f})")
    x=A[(A.who==who)&(A.per=="P3")]
    inv=x[x.share_vis<1]
    s=aud.tstat(x[x.share_vis>=1].net.values,x[x.share_vis>=1].t0.values)
    print(f"  {lab} P3: сделок по разделам «по факту» {len(inv)} (среднее {inv.net.mean()*100:+.2f}%; {inv.perp.value_counts().to_dict()}); без них {s['m']*100:+.2f}% (t нед {s['t']:+.1f}, n {s['n']})")
    print(f"  {lab} P3: сделок с неполным фандингом (10.2026): {int((~x.fund_ok).sum())}; монет {x.perp.nunique()}; перп не по нынешнему тикеру: {int((~x.tick).sum())} ({x[~x.tick].perp.value_counts().to_dict()})")
    q=x.assign(h=pd.to_datetime(x.te,unit="s").dt.year.astype(str)+"H"+((pd.to_datetime(x.te,unit="s").dt.month-1)//6+1).astype(str)).groupby("h").net.agg(["size","mean"])
    print("   полугодия:", {k: f"{int(v['size'])}: {v['mean']*100:+.1f}%" for k,v in q.iterrows()})
