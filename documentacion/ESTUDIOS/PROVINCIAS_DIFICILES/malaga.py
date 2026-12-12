import sys,json,time,collections
from pathlib import Path
R=Path("/home/claude/DiputadodeDistrito")
sys.path[:0]=[str(R),str(R/"motor/paquetes/deslinde/src")]
from deslinde import formacion as F
d=json.load(open(R/"pruebas/tests/fixtures/t666_malaga_2025/malaga_2025.json"))
secs=[F.Seccion(s,p,"29",m) for s,p,m in d["secciones"]]
ar=[tuple(a) for a in d["aristas"]]
def cfg(exentos=(),floor=0.85,cap=1.15,mix=1):
    return {"validation":{"expected_districts":15,"population_floor_ratio":floor,"population_cap_ratio":cap,"target_tolerance_ratio":cap-1,
     "require_single_province_per_district":True,"province_districts":{"29":15},"require_municipality_discipline":True,
     "max_mixed_districts_per_split_municipality":mix,"population_floor_exempt_municipalities":list(exentos),"require_graph_contiguity":True}}
def run(nom,c,esc=False):
    t=time.time()
    r=F.formar(secs,ar,F.reglas_desde_contrato(c,sum(s.poblacion for s in secs),1.15),nombres=d["nombres"],tiempos={"nivel1":60.0,"nivel2":30.0,"reloj":500.0},escalera=esc)
    out={"caso":nom,"estado":r.estado,"seg":round(time.time()-t)}
    if r.plan:
        T=sum(s.poblacion for s in secs)/15
        dp=collections.Counter();md=collections.defaultdict(set)
        for s in secs: dp[r.plan[s.id]]+=s.poblacion; md[s.municipio].add(r.plan[s.id])
        out["min"]=round(min(dp.values())/T-1,3);out["max"]=round(max(dp.values())/T-1,3)
        out["partidos"]={m:len(v) for m,v in md.items() if len(v)>1}
        out["suma_abs_desv"]=round(sum(abs(v/T-1) for v in dp.values()),3)
    if r.certificado: out["cert"]=r.certificado.get("lectura","")[:200]
    out["escalera"]=[ (p.get("peldano"),p.get("zona")) for p in r.informe.get("escalera",[])] if isinstance(r.informe.get("escalera"),list) else r.informe.get("escalera")
    print(json.dumps(out,ensure_ascii=False),flush=True)




import sys as _s
c=_s.argv[1]
{"hoy":lambda:run("hoy_exento_fuengirola",cfg(("29054",))),
 "esc":lambda:run("sin_exencion_escalera",cfg(),esc=True),
 "suelo70":lambda:run("sin_exencion_suelo0.70",cfg(floor=0.70)),
 "mix2":lambda:run("sin_exencion_mix2",cfg(mix=2))}[c]()
