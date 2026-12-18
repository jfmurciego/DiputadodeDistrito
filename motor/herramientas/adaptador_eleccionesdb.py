#!/usr/bin/env python3
"""Adaptador del snapshot SQLite de EleccionesDB al paquete electoral común de la P12 (nueve autonómicas, `ELECTIONS`). Falla cerrado.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Primera versión gobernada: siete comprobaciones que fallan cerrado
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.0 (M-A1-01, auditoría 18-12): el fichero no llevaba cabecera; esta es la primera (copia previa sin cabecera en archivo/legacy). `build` rechaza,
  con un código estable `EDB_*` y la fila, lo que antes aceptaba en silencio: fila de voto repetida (EDB_VOTO_DUPLICADO), votos de un territorio o de un
  partido ausente de su tabla (EDB_VOTO_TERRITORIO_AUSENTE, EDB_VOTO_PARTIDO_AUSENTE), secciones declaradas sin ninguna fila de votos (EDB_SECCION_SIN_VOTOS),
  provincia que no existe en la tabla INE o que no es de la comunidad de la elección (EDB_PROVINCIA_INVALIDA, EDB_PROVINCIA_FUERA_DE_CCAA) y partido sin siglas ni
  denominación, que caía al id numérico (EDB_SIGLA_VACIA). Para una entrada válida la salida (CSV, contrato, diccionario y manifiesto salvo `generated_at`)
  es idéntica byte a byte; el CLI no cambia.
MOTIVO: H-A1-05 de la auditoría: sobre el snapshot de terceros (H-A1-03) el único control era el pin del sha256, así que un duplicado o un huérfano del origen
  entraba como verdad (380 → 480 votos con una fila repetida; −100 votos con un territorio ausente).
QUÉ HACE: lee `elecciones`, `elecciones_fuentes`, `territorios`, `resumen_territorial`, `partidos` y `votos_territoriales`, y escribe `data/` (CSV largo), `contract/` y `manifest.json`.
NO HACE: descargar el snapshot ni contrastar con totales oficiales independientes (H-A1-06); no cambia ningún criterio del motor.
ANTERIOR: archivo/legacy/herramientas/adaptador_eleccionesdb_pre_versionado_20261218.py
Uso: python motor/herramientas/adaptador_eleccionesdb.py --sqlite S.sqlite --election-id ID --out DIR --retrieved-at ISO [--snapshot-sha256 H] [--edition 2025]
"""
from __future__ import annotations
import argparse,csv,hashlib,json,sqlite3
from datetime import datetime,timezone,timedelta
from pathlib import Path

# Única configuración territorial: el algoritmo es común para todas las elecciones.
# ELECTIONS_SNAPSHOT = lo que contiene el snapshot (pin ELECCIONESDB_SNAPSHOT_SHA256 de P10): el constructor del snapshot y `build` lo usan,
# así que quitar una elección de aquí cambiaría el sha256 del snapshot. ELECTIONS = lo que la P12 sirve desde él (T-741).
ELECTIONS_SNAPSHOT={
 'illes_balears_parlament_2023':(235,'04','aut04','2023-05-28'),
 'canarias_parlamento_2023':(236,'05','aut05','2023-05-28'),
 'cantabria_parlamento_2023':(237,'06','aut06','2023-05-28'),
 'castilla_la_mancha_cortes_2023':(238,'08','aut08','2023-05-28'),
 'comunidad_madrid_asamblea_2023':(240,'13','aut13','2023-05-28'),
 'region_murcia_asamblea_2023':(241,'14','aut14','2023-05-28'),
 'navarra_parlamento_2023':(242,'15','aut15','2023-05-28'),
 'la_rioja_parlamento_2023':(243,'17','aut17','2023-05-28'),
 'comunidad_valenciana_corts_2023':(244,'10','aut10','2023-05-28'),
 'pais_vasco_parlamento_2024':(250,'16','aut16','2024-04-21'),
 'ceuta_asamblea_local_2023':(247,'18','aut18','2023-05-28'),
 'melilla_asamblea_local_2023':(247,'19','aut19','2023-05-28'),
}

# T-741: el export upstream de EleccionesDB ya no existe y Ceuta y Melilla salen de su fuente oficial por mesa (Interior, locales 2023-05; contratos de
# motor/configuracion/contratos_infoelectoral.yaml). La P12 las decide por ELECTIONS, así que dejan de ir por el snapshot; este sigue conteniéndolas.
SERVIDAS_POR_INTERIOR=frozenset({'ceuta_asamblea_local_2023','melilla_asamblea_local_2023'})
# T-745: La Rioja sale del CSV oficial por mesa del Gobierno de La Rioja (contrato de contratos_infoelectoral.yaml, `formato: csv_detalle_votos_mesa_larioja`).
SERVIDAS_POR_FUENTE_OFICIAL=SERVIDAS_POR_INTERIOR|{'la_rioja_parlamento_2023'}
ELECTIONS={k:v for k,v in ELECTIONS_SNAPSHOT.items() if k not in SERVIDAS_POR_FUENTE_OFICIAL}

# M-A1-01: comunidad (CODAUTO) → provincias (CPRO) del INE, sacadas de datos/fuentes/ine_codigos_territoriales_2026-11-10/cod_ccaa_provincia.htm
# (su sha256 consta en el SHA256SUMS de esa carpeta); pruebas/tests/test_adaptadores_fallo_cerrado.py las contrasta con ese fichero.
PROVINCIAS_POR_CCAA={
 '01':('04','11','14','18','21','23','29','41'),'02':('22','44','50'),'03':('33',),'04':('07',),'05':('35','38'),'06':('39',),
 '07':('05','09','24','34','37','40','42','47','49'),'08':('02','13','16','19','45'),'09':('08','17','25','43'),'10':('03','12','46'),
 '11':('06','10'),'12':('15','27','32','36'),'13':('28',),'14':('30',),'15':('31',),'16':('01','20','48'),'17':('26',),'18':('51',),'19':('52',),
}
PROVINCIAS_INE=frozenset(p for ps in PROVINCIAS_POR_CCAA.values() for p in ps)

class EleccionesDBError(ValueError):
 """Entrada rechazada por `build`: `codigo` (EDB_*, estable) y `fila` (identificadores de la fila) para aislar la causa en un ensayo real."""
 def __init__(self,codigo:str,detalle:str,fila=None):
  super().__init__(f'{codigo}: {detalle}'); self.codigo=codigo; self.fila=fila

def sha256(path:Path)->str:
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()

def _normalize_date(value)->str:
 """Normaliza ISO o serial Unix-days usado por el export SQLite de EleccionesDB."""
 if value is None or value=='': return ''
 if isinstance(value,(int,float)):
  return (datetime(1970,1,1,tzinfo=timezone.utc)+timedelta(days=float(value))).date().isoformat()
 text=str(value).strip()
 try:
  numeric=float(text)
 except ValueError:
  return text[:10]
 return (datetime(1970,1,1,tzinfo=timezone.utc)+timedelta(days=numeric)).date().isoformat()

def _verified_retrieved_at(value:str|None)->str:
 text=str(value or '').strip()
 if not text: raise ValueError('retrieved_at verificable ausente para EleccionesDB')
 try:
  parsed=datetime.fromisoformat(text.replace('Z','+00:00'))
 except ValueError as exc:
  raise ValueError(f'retrieved_at EleccionesDB inválido: {text!r}') from exc
 if parsed.tzinfo is None:
  raise ValueError('retrieved_at EleccionesDB debe incluir zona horaria')
 return parsed.astimezone(timezone.utc).isoformat().replace('+00:00','Z')

def _columns(con,table): return {r[1] for r in con.execute(f'PRAGMA table_info({table})')}
def _party_expr(con):
 cols=_columns(con,'partidos')
 if 'siglas' in cols: return "COALESCE(NULLIF(p.siglas,''),NULLIF(p.denominacion,''),CAST(p.id AS TEXT))"
 return 'CAST(p.id AS TEXT)'
def _party_empty_expr(con):
 # M-A1-01: 1 si el partido no tiene siglas ni denominación (la etiqueta caería al id numérico). Sin columna `siglas` el esquema ya etiqueta por id: no se exige.
 if 'siglas' in _columns(con,'partidos'): return "(NULLIF(p.siglas,'') IS NULL AND NULLIF(p.denominacion,'') IS NULL)"
 return '0'

def _comprobar_votos(con,edb_id,sections,votes):
 """M-A1-01: lo que el JOIN o el CSV aceptaban en silencio. Cada comprobación lleva su código; ninguna escribe nada. El error cuenta todas las filas
 afectadas y lista las 20 primeras, para que un solo ensayo real las muestre."""
 huerfanos=con.execute('''SELECT v.territorio_id,v.partido_id,t.id IS NULL FROM votos_territoriales v
                          LEFT JOIN territorios t ON t.id=v.territorio_id LEFT JOIN partidos p ON p.id=v.partido_id
                          WHERE v.eleccion_id=? AND (t.id IS NULL OR p.id IS NULL) ORDER BY v.territorio_id,v.partido_id''',(edb_id,)).fetchall()
 for codigo,filas,donde in (('EDB_VOTO_TERRITORIO_AUSENTE',[h for h in huerfanos if h[2]],'territorio que no está en `territorios`'),
                            ('EDB_VOTO_PARTIDO_AUSENTE',[h for h in huerfanos if not h[2]],'partido que no está en `partidos`')):
  if filas: raise EleccionesDBError(codigo,f'{len(filas)} votos de la elección {edb_id} ligados a un {donde}; p. ej. '+'; '.join(f'territorio_id={h[0]}, partido_id={h[1]}' for h in filas[:20]),
                                    {'territorio_id':filas[0][0],'partido_id':filas[0][1],'filas':[(h[0],h[1]) for h in filas[:20]]})
 vistos=set(); repetidas=[]
 for v in votes:
  clave=(v['territorio_id'],v['partido_id'])
  if clave in vistos: repetidas.append(clave)
  vistos.add(clave)
 if repetidas:
  raise EleccionesDBError('EDB_VOTO_DUPLICADO',f'{len(repetidas)} filas repetidas (voto repetido en `votos_territoriales`, o id repetido en `territorios` o `partidos`); p. ej. '
                          +'; '.join(f'territorio_id={a}, partido_id={b}, CUSEC={sections.get(a)}' for a,b in repetidas[:20]),
                          {'territorio_id':repetidas[0][0],'partido_id':repetidas[0][1],'filas':repetidas[:20]})
 for v in votes:
  if v['sigla_vacia']:
   raise EleccionesDBError('EDB_SIGLA_VACIA',f'el partido_id={v["partido_id"]} no tiene siglas ni denominación (territorio_id={v["territorio_id"]}, CUSEC={sections.get(v["territorio_id"])})',{'territorio_id':v['territorio_id'],'partido_id':v['partido_id']})
 con_votos={v['territorio_id'] for v in votes}
 sin_votos=[t for t in sections if t not in con_votos]
 if sin_votos:
  raise EleccionesDBError('EDB_SECCION_SIN_VOTOS',f'{len(sin_votos)} de {len(sections)} secciones de resumen_territorial sin ninguna fila de votos; p. ej. '
                          +'; '.join(f'territorio_id={t}, CUSEC={sections[t]}' for t in sin_votos[:20]),
                          {'territorio_id':sin_votos[0],'cusec':sections[sin_votos[0]],'cusecs':[sections[t] for t in sin_votos[:20]]})

def build(db:Path,election_id:str,out:Path,snapshot_sha256:str|None=None,edition:str='2025',retrieved_at:str|None=None)->dict:
 if election_id not in ELECTIONS_SNAPSHOT: raise ValueError(f'Elección no autorizada para adaptador EleccionesDB: {election_id}')
 edb_id,ccaa,territory,expected_date=ELECTIONS_SNAPSHOT[election_id]
 verified_retrieved_at=_verified_retrieved_at(retrieved_at)
 actual_snapshot=sha256(db)
 if snapshot_sha256 and actual_snapshot!=snapshot_sha256: raise ValueError('Huella del snapshot EleccionesDB no coincide')
 con=sqlite3.connect(db); con.row_factory=sqlite3.Row
 e=con.execute('SELECT * FROM elecciones WHERE id=?',(edb_id,)).fetchone()
 if not e: raise ValueError(f'Elección EleccionesDB ausente: {edb_id}')
 raw_date=e['fecha'] if 'fecha' in e.keys() else None
 date=_normalize_date(raw_date)
 if date and date!=expected_date: raise ValueError(f'Fecha electoral incorrecta: {date} (raw={raw_date}) != {expected_date}')
 srcs=con.execute('SELECT * FROM elecciones_fuentes WHERE eleccion_id=?',(edb_id,)).fetchall()
 if not srcs: raise ValueError('Elección sin procedencia original verificable')
 publishers=[]
 for s in srcs:
  d=dict(s); label=str(d.get('fuente') or '').strip(); url=str(d.get('url_fuente') or '').strip()
  if label or url: publishers.append({'fuente':label,'url':url,'observaciones':str(d.get('observaciones') or '')})
 if not publishers: raise ValueError('Procedencia electoral vacía')
 rows=con.execute('''SELECT t.id,t.codigo_ccaa,t.codigo_provincia,t.codigo_municipio,t.codigo_distrito,t.codigo_seccion
                    FROM resumen_territorial r JOIN territorios t ON t.id=r.territorio_id
                    WHERE r.eleccion_id=? AND t.tipo='seccion'
                      AND printf('%02d',CAST(t.codigo_ccaa AS INTEGER))=?
                    ORDER BY t.id''',(edb_id,ccaa)).fetchall()
 if not rows:
  observed=[str(r[0] or '').zfill(2) for r in con.execute("""SELECT DISTINCT t.codigo_ccaa
    FROM resumen_territorial r JOIN territorios t ON t.id=r.territorio_id
    WHERE r.eleccion_id=? AND t.tipo='seccion' ORDER BY t.codigo_ccaa""",(edb_id,)).fetchall()]
  if observed: raise ValueError(f'Territorio equivocado en elección {edb_id}: CCAA esperada={ccaa}, observadas={observed}')
  raise ValueError('Elección con cero secciones')
 sections={}
 for r in rows:
  if str(r['codigo_ccaa'] or '').zfill(2)!=ccaa: raise ValueError(f'Territorio equivocado en elección {edb_id}: CCAA={r["codigo_ccaa"]}')
  parts=[str(r[k] or '').strip() for k in ('codigo_provincia','codigo_municipio','codigo_distrito','codigo_seccion')]
  if not all(parts) or not all(x.isdigit() for x in parts): raise ValueError(f'Sección no identificable: {dict(r)}')
  prov=parts[0].zfill(2); mun=parts[1].zfill(3); dist=parts[2].zfill(2); sec=str(int(parts[3])).zfill(3)
  if prov not in PROVINCIAS_INE: raise EleccionesDBError('EDB_PROVINCIA_INVALIDA',f'provincia {parts[0]!r} (territorio_id={r["id"]}) no está en la tabla INE de provincias',dict(r))
  if prov not in PROVINCIAS_POR_CCAA.get(ccaa,()): raise EleccionesDBError('EDB_PROVINCIA_FUERA_DE_CCAA',f'provincia {prov} (territorio_id={r["id"]}) no pertenece a la comunidad {ccaa} de {election_id}',dict(r))
  cusec=prov+mun+dist+sec
  if len(cusec)!=10: raise ValueError(f'CUSEC inválido: {cusec}')
  sections[r['id']]=cusec
 pexpr=_party_expr(con)
 votes=con.execute(f'''SELECT v.territorio_id,v.partido_id,{pexpr} party,{_party_empty_expr(con)} sigla_vacia,v.votos FROM votos_territoriales v
                       JOIN territorios t ON t.id=v.territorio_id JOIN partidos p ON p.id=v.partido_id
                       WHERE v.eleccion_id=? AND t.tipo='seccion'
                         AND printf('%02d',CAST(t.codigo_ccaa AS INTEGER))=?
                       ORDER BY v.territorio_id,p.id''',(edb_id,ccaa)).fetchall()
 if not votes: raise ValueError('Elección con cero votos por sección')
 _comprobar_votos(con,edb_id,sections,votes)
 out.mkdir(parents=True,exist_ok=True)
 data_dir=out/'data'; contract_dir=out/'contract'
 data_dir.mkdir(parents=True,exist_ok=True); contract_dir.mkdir(parents=True,exist_ok=True)
 csv_path=data_dir/'resultados_electorales_normalizados.csv'; parties=set(); records=0; total_votes=0
 with csv_path.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['CUSEC_KEY','party','votes'],delimiter=';'); w.writeheader()
  for v in votes:
   if v['territorio_id'] not in sections: raise ValueError(f'Voto ligado a sección no identificable: {v["territorio_id"]}')
   party=str(v['party'] or '').strip()
   if not party: raise ValueError('Voto sin partido identificable')
   n=int(v['votos'] or 0)
   if n<0: raise ValueError('Votos negativos')
   w.writerow({'CUSEC_KEY':sections[v['territorio_id']],'party':party,'votes':n}); parties.add(party); records+=1; total_votes+=n
 if records==0 or total_votes==0: raise ValueError('Paquete sin votos válidos')

 dictionary=contract_dir/'party_dictionary.json'
 dictionary.write_text(json.dumps({
  'schema_family':'ddd-party-dictionary',
  'schema_version':'1.0.0',
  'unknown_party_policy':'reject',
  'parties':[{'canonical_id':p,'display_name':p,'aliases':[],'classification':''} for p in sorted(parties)],
 },ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

 source_url=next((str(x.get('url') or '').strip() for x in publishers if str(x.get('url') or '').strip()),'')
 publisher=' + '.join(str(x.get('fuente') or '').strip() for x in publishers if str(x.get('fuente') or '').strip()) or 'EleccionesDB'
 contract=contract_dir/'election_contract.json'
 contract_payload={
  'schema_family':'ddd-election',
  'schema_version':'1.0.0',
  'election_id':election_id,
  'territory_id':territory,
  'title':election_id,
  'election_date':expected_date,
  'input_mode':'verifiable_file',
  'boundary_independence':True,
  'sources':[{
   'path':'data/resultados_electorales_normalizados.csv',
   'sha256':sha256(csv_path),
   'publisher':publisher,
   'source_url':source_url,
   'retrieved_at':verified_retrieved_at,
   'adapter':{'kind':'long_csv','separator':';','section_field':'CUSEC_KEY','party_field':'party','votes_field':'votes'},
   'upstream_snapshot':{
    'adapter':'eleccionesdb_sqlite/1.0',
    'eleccionesdb_election_id':edb_id,
    'codigo_ccaa':ccaa,
    'snapshot_sha256':actual_snapshot,
    'retrieved_at':verified_retrieved_at,
    'provenance':publishers,
   },
  }],
  'party_dictionary':{'path':'contract/party_dictionary.json','sha256':sha256(dictionary)},
  'reconciliation':{'policy':'fail_unless_declared','allowed_result_only_sections':[],'allowed_map_only_sections':[]},
  'source_verification':{
   'status':'VERIFIED_SOURCE_CHAIN',
   'sections':len(set(sections.values())),
   'records':records,
   'candidate_votes':total_votes,
   'snapshot_sha256':actual_snapshot,
  },
 }
 contract.write_text(json.dumps(contract_payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

 selected_sha=sha256(csv_path)
 manifest={
  'schema':'ddd-electoral-package/1.0',
  'decision':'ACQUIRE',
  'adapter':'eleccionesdb_sqlite/1.0',
  'territory_id':territory,
  'edition':str(edition),
  'election_id':election_id,
  'election_date':expected_date,
  'source_status':'VERIFIED_SOURCE_CHAIN',
  'selected_source':{
   'path':'data/resultados_electorales_normalizados.csv',
   'sha256':selected_sha,
   'bytes':csv_path.stat().st_size,
   'source_class':'verified_snapshot',
  },
  'embedded_contract':{
   'election_contract':'contract/election_contract.json',
   'party_dictionary':'contract/party_dictionary.json',
   'contract_sha256':sha256(contract),
   'party_dictionary_sha256':sha256(dictionary),
  },
  'eleccionesdb_election_id':edb_id,
  'snapshot_sha256':actual_snapshot,
  'retrieved_at':verified_retrieved_at,
  'source_sha256':selected_sha,
  'sections':len(set(sections.values())),
  'records':records,
  'parties':len(parties),
  'candidate_votes':total_votes,
  'provenance':publishers,
  'generated_at':datetime.now(timezone.utc).isoformat(),
 }
 (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 con.close(); return manifest

def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--sqlite',type=Path,required=True); ap.add_argument('--election-id',required=True); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--snapshot-sha256'); ap.add_argument('--edition',default='2025'); ap.add_argument('--retrieved-at',required=True)
 a=ap.parse_args(); print(json.dumps(build(a.sqlite,a.election_id,a.out,a.snapshot_sha256,a.edition,a.retrieved_at),ensure_ascii=False,indent=2))
if __name__=='__main__': main()
