import csv,collections,sys
for p in ["madrid","malaga","alicante","barcelona","murcia"]:
    rows=list(csv.DictReader(open(f"motor/datos/composicion/congreso_{p}.csv")))
    dp=collections.Counter(); mp=collections.Counter(); md=collections.defaultdict(collections.Counter)
    for r in rows:
        pop=int(r["poblacion"]);d=r["distrito"];m=r["seccion"][:5]
        dp[d]+=pop;mp[m]+=pop;md[m][d]+=pop
    K=len(dp);T=sum(dp.values());t=T/K
    print(f"\n{p}: K={K} pob={T} objetivo={t:.0f} min={min(dp.values())/t-1:+.1%} max={max(dp.values())/t-1:+.1%}")
    split=[m for m in md if len(md[m])>1]
    print(" municipios partidos:",len(split),"de",len(mp))
    big=[m for m in mp if mp[m]>=0.5*t or len(md[m])>1 and mp[m]>0.3*t]
    for m in sorted(big,key=lambda m:-mp[m]):
        ds=md[m]; ideal=mp[m]/t
        print(f"  {m} pob={mp[m]} ({ideal:.2f} dist) distritos={len(ds)} reparto={sorted(ds.values(),reverse=True)}")
