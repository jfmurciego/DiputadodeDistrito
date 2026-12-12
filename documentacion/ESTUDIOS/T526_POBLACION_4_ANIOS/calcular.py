import csv, glob, os, sys, json, collections
import sys
# uso: python -I calcular.py <raiz_repo> <secc.tsv> <salida>
R,SECC,OUT=sys.argv[1:4]
pob=collections.defaultdict(dict)
for l in open(SECC):
    s,y,v=l.rstrip("\n").split("\t")
    if v.isdigit(): pob[s][int(y)]=int(v)
YEARS=(2025,2023,2021)
TOLS=(0.12,0.15)
rows=[]; det=[]
for f in sorted(glob.glob(R+'/motor/datos/composicion/congreso_*.csv')):
    t=os.path.basename(f)[9:-4]
    sec=list(csv.DictReader(open(f)))
    K=len({r['distrito'] for r in sec})
    for y in YEARS:
        d=collections.Counter(); falta=0; falta_pob=0
        for r in sec:
            v=pob.get(r['seccion'],{}).get(y)
            if v is None:
                d_=pob.get(r['seccion'],{})
                if d_:
                    yy=min(d_,key=lambda a:(abs(a-y),a)); v=d_[yy]   # año más cercano con dato
                else:
                    v=int(r['poblacion'])
                falta+=1; falta_pob+=v
            d[r['distrito']]+=v
        tot=sum(d.values()); o=tot/K
        dev={k:(p-o)/o for k,p in d.items()}
        row=dict(territorio=t,K=K,anio=y,poblacion=tot,objetivo=round(o,1),sec_sin_dato=falta,pob_sin_dato=falta_pob,
                 desvio_max_pct=round(100*max(abs(x) for x in dev.values()),2),
                 desvio_medio_pct=round(100*sum(abs(x) for x in dev.values())/K,2))
        for tl in TOLS: row[f'fuera_{int(tl*100)}']=sum(abs(x)>tl for x in dev.values())
        rows.append(row)
        for k,x in dev.items(): det.append((t,y,k,d[k],round(100*x,2)))
cols=list(rows[0]); 
os.makedirs(OUT,exist_ok=True)
with open(OUT+'/resumen_52.csv','w',newline='') as g:
    w=csv.DictWriter(g,cols); w.writeheader(); w.writerows(rows)
with open(OUT+'/distritos_52.csv','w',newline='') as g:
    w=csv.writer(g); w.writerow(['territorio','anio','distrito','poblacion','desvio_pct']); w.writerows(det)
print(len({r['territorio'] for r in rows}),'territorios')
for y in YEARS:
    s=[r for r in rows if r['anio']==y]
    print(y,'K',sum(r['K'] for r in s),'f12',sum(r['fuera_12'] for r in s),'f15',sum(r['fuera_15'] for r in s),'sin_dato_sec',sum(r['sec_sin_dato'] for r in s),'pob',sum(r['pob_sin_dato'] for r in s))
