import csv,collections,math
for p in ["madrid","malaga","alicante","barcelona","murcia"]:
    rows=list(csv.DictReader(open(f"motor/datos/composicion/congreso_{p}.csv")))
    mp=collections.Counter();md=collections.defaultdict(set);dp=collections.Counter();dm=collections.defaultdict(set)
    for r in rows:
        m=r["seccion"][:5];mp[m]+=int(r["poblacion"]);md[m].add(r["distrito"]);dp[r["distrito"]]+=int(r["poblacion"]);dm[r["distrito"]].add(m)
    K=len(dp);t=sum(dp.values())/K
    print(f"\n{p} K={K}")
    sin=[];con=[]
    for m,P in mp.items():
        if P<0.85*t: continue
        ns=[n for n in range(1,60) if 0.85*n*t<=P<=1.15*n*t]
        (sin if not ns else con).append((m,round(P/t,2),ns,len(md[m])))
    print(" grandes con reparto exacto en n distritos puros posible:",[(m,x,ns,n) for m,x,ns,n in con if n not in ns][:10],"| ya puros:",sum(1 for m,x,ns,n in con if n in ns))
    print(" grandes SIN reparto puro (mezcla inevitable):",[(m,x,n) for m,x,ns,n in sin])
    mix=sum(1 for d in dm if len(dm[d])>1 and any(len(md[m])>1 for m in dm[d]))
    print(" distritos con fragmento de municipio partido mezclado con otros:",mix,"de",K)
