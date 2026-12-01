import pickle, sys, numpy as np, time
M = pickle.load(open("/home/user/mc_data/s7/margin.pkl","rb"))
print(type(M), M.keys())
G = M["G"]; PT = M["PT"]
print(len(G), "coins; PT", type(PT), len(PT), PT[:5], PT[-5:])
f = lambda x: time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(x))
print(f(PT[0]), f(PT[-1]))
d = np.diff(np.asarray(PT))
print("post gaps: median", np.median(d), "pcts", np.percentile(d,[1,5,25,50,75,95,99,99.9]), "max", d.max()/3600,"h")
for c in list(G)[:5]:
    g = G[c]; print(c, g.shape, g.dtype); print(g[:5]); 
n = sum(len(g) for g in G.values()); print("rows", n)
# NaN/inf stats
B = np.concatenate([g[:,1] for g in G.values()]); R = np.concatenate([g[:,2] for g in G.values()]); BR = np.concatenate([g[:,3] for g in G.values()]); P5 = np.concatenate([g[:,4] for g in G.values()])
for nm, x in (("bor",B),("rep",R),("br",BR),("c5",P5)):
    print(nm, "nan", np.isnan(x).sum(), "inf", np.isinf(x).sum(), "zero", (x==0).sum(), "min", np.nanmin(x), "max", np.nanmax(x[np.isfinite(x)]))
# big gaps
big = np.flatnonzero(d > 1800)
print("gaps > 30 min:", len(big))
for i in big[:60]:
    print("  ", f(PT[i]), "->", f(PT[i+1]), round(d[i]/3600,2), "h")
