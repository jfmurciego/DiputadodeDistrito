#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
HERRAMIENTA: Clave de preparación territorial
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Caché selectiva M01-M03 — cierre transitivo de imports y contrato completo
FECHA: 2026-12-18
QUÉ HACE: calcula una huella SHA-256 de fuentes, configuración y código que pueden cambiar M01-M03: el contrato que leen los tres módulos y
  los ficheros de M01-M03 más todo lo que importan, de forma transitiva (AST), de `ddd_core`, `deslinde` y demás paquetes del motor.
CLAVE CONSERVADORA A PROPÓSITO: los bloques `validation` y `territory_contract` entran ENTEROS, no solo las claves que M01-M03 leen. Una lista de
  claves leídas queda obsoleta en silencio en cuanto un módulo lea una más, y una clave que no cambia cuando debía deja pasar una preparación
  vieja; equivocarse por exceso solo cuesta rehacer una preparación. Por eso la clave se mueve también con claves que M01-M03 NO leen (comprobado
  con grep en los tres módulos y en su cierre de importaciones): `territory_contract.k_districts`, `population_floor_ratio`,
  `population_cap_ratio`, `target_tolerance_ratio`, `k_source`, `k_rationale`, `status`; `validation.province_districts`,
  `population_floor_ratio`, `population_cap_ratio`, `target_tolerance_ratio`, `expected_districts`, `expected_province_codes` y el resto de los
  `require_*` de M06. (`ddd_core/config.py`, que M01-M03 importan, define `hard_limits()`, que lee floor, cap y tolerancia, pero M01-M03 no la
  llaman.) Lo que SÍ leen: de `validation`, `require_non_null_population`, `source_baseline`, `province_field`, `municipality_field`,
  `municipality_name_field`, `hard_partition_mode`, `source_province_field`, `source_municipality_field`, `source_municipality_name_field`,
  `require_one_graph_component_per_province`, `require_connected_municipalities`, `audit_graph_components`, `audit_admin_level_1_components`,
  `audit_admin_level_2_components` y `topology_accreditation`; de `territory_contract`, `topology_mode`. Afinar la clave a solo esas claves es
  posible, pero cambia todas las claves otra vez y obliga a mantener la lista; no se hace sin decisión del propietario.
POR QUÉ EXISTE: cambiar M04/M05 o parámetros electorales no debe invalidar una preparación territorial costosa e idéntica; y cambiar algo que
  M01-M03 sí usan (p. ej. `ddd_core/territorial_validation.py`) debe invalidarla.
ESTADO: vigente — R015 de gobernanza; auditoría P33 (M-A2-20).
CAMBIOS: 1.1.0 (auditoría P33; M-A2-20) — (1) el código que entra en la clave es el cierre transitivo de imports (AST) de M01-M03 y no una lista
  de cinco ficheros: `ddd_core/territorial_validation.py`, `topology_preflight.py`, `comarcas.py`, `lectura_texto.py`, `escritura_atomica.py` y
  `deslinde/entradas.py` ya entran; un import nuevo de esos paquetes entra solo. (2) El contrato que entra incluye lo que M01-M03 leen y
  antes no entraba: `validation`, `territory_contract`, los campos de `modulo_04` que lee M02 (`province_field`, `hard_partition_lookup`), los
  años y el nivel de contrato de `meta`, `resolved_source_contract.runtime` y los pasos heredados `steps.step1..3`. (3) `--ficheros` lista el
  cierre. (4) Revisión R3: `validation` y `territory_contract` entran enteros y la clave es conservadora a propósito (ver CLAVE CONSERVADORA en
  QUÉ HACE: se mueve con claves que M01-M03 no leen); solo se documenta, el algoritmo no cambia. TODAS las claves cambian respecto de 1.0.x (no
  hay ninguna caché vigente que las use: ningún workflow actual llama a esta herramienta).
  1.0.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
  1.0.1: normaliza cabecera y predecesor legacy; no modifica algoritmo ni contrato funcional.
MOTIVO: 1.1.0 — la auditoría del 18-12 (H-A2-19) comprobó que la clave no cambiaba al modificar `territorial_validation.py`, que M01-M03
  importan, ni al cambiar `validation.*`: la regla «cambia la clave si cambia algo que M01-M03 usan» no se cumplía.
  1.0.1 — cerrar la deuda de auditoría y hacer verificable la disciplina de versiones.
ANTERIOR: archivo/legacy/herramientas/calcular_clave_preparacion_v1.0.2_20261218.py
"""
import argparse,ast,hashlib,json
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
import yaml
ROOT=Path(__file__).resolve().parents[2]
ENTRADAS=('modulos/01_preparar_base_territorial.py','modulos/02_construir_adyacencias.py','modulos/03_construir_grafo.py')
# Paquetes importables del repositorio -> carpeta (nombre lógico, bajo la raíz del motor). Los módulos de M01-M03 los ponen en sys.path.
PAQUETES={'ddd_core':'ddd_core','ddd_motor2':'ddd_motor2','ddd_ensemble':'ddd_ensemble','herramientas':'herramientas','deslinde':'paquetes/deslinde/src/deslinde'}
FICHEROS_FIJOS=('inputs/MANIFEST.sha256',)
PASOS_HEREDADOS=('step1_build_sections','step2_export_edges','step3_build_graph')
CAMPOS_M04_QUE_LEE_M02=('province_field','hard_partition_lookup')
def _resolver(base:Path,dotted:str):
    """Nombre lógico del fichero del módulo `dotted` (`x/y.py` o `x/y/__init__.py`), o None si no es de un paquete del repositorio o no existe."""
    top,*resto=dotted.split('.');carpeta=PAQUETES.get(top)
    if carpeta is None:return None
    ruta='/'.join([carpeta,*resto])
    for candidato in (ruta+'.py',ruta+'/__init__.py'):
        if (base/candidato).is_file():return candidato
    return None
def _paquete_de(logico:str):
    """Partes del paquete importable al que pertenece el fichero `logico` (() si no está en ninguno), para los imports relativos."""
    for nombre,carpeta in PAQUETES.items():
        if logico.startswith(carpeta+'/'):
            dentro=logico[len(carpeta)+1:].split('/')[:-1]
            return (nombre,*dentro)
    return ()
def _importados(base:Path,logico:str):
    """Ficheros del repositorio (nombres lógicos) que importa el fichero `logico`, en cualquier punto de su código y con sus paquetes padre."""
    arbol=ast.parse((base/logico).read_text(encoding='utf-8'),filename=logico);paquete=_paquete_de(logico);hallados=set()
    for nodo in ast.walk(arbol):
        modulos=[]
        if isinstance(nodo,ast.Import):modulos=[(a.name,True) for a in nodo.names]
        elif isinstance(nodo,ast.ImportFrom):
            if nodo.level:
                inicio=paquete[:len(paquete)-(nodo.level-1)] if nodo.level-1<=len(paquete) else ()
                if not inicio:continue
                raiz='.'.join([*inicio,*([nodo.module] if nodo.module else [])])
            else:raiz=nodo.module or ''
            modulos=[(raiz,True)]+[(raiz+'.'+a.name,False) for a in nodo.names if a.name!='*']
        for dotted,obligatorio in modulos:
            if not dotted or dotted.split('.')[0] not in PAQUETES:continue
            fichero=_resolver(base,dotted)
            if fichero is None:
                if obligatorio and '.' in dotted:raise SystemExit(f"IMPORT_NO_RESUELTO: {logico} importa {dotted}, que no existe en {PAQUETES[dotted.split('.')[0]]}")
                continue
            partes=dotted.split('.')
            for n in range(1,len(partes)+1):  # importar a.b.c ejecuta a/__init__.py y a/b/__init__.py
                padre=_resolver(base,'.'.join(partes[:n]))
                if padre:hallados.add(padre)
    return hallados
def cierre_de_imports(root:Path=ROOT,entradas=ENTRADAS):
    """Nombres lógicos (ordenados) de `entradas` y de todo lo que importan, de forma transitiva, de los paquetes del repositorio."""
    base=raiz_motor(Path(root));vistos=set(entradas);pendientes=list(entradas)
    for logico in entradas:
        if not (base/logico).is_file():raise SystemExit(f"CLAVE_PREPARACION: falta {logico} bajo {base}")
    while pendientes:
        for dep in _importados(base,pendientes.pop()):
            if dep not in vistos:vistos.add(dep);pendientes.append(dep)
    return sorted(vistos)
def ficheros_de_la_clave(root:Path=ROOT):
    """Ficheros (nombres lógicos) cuyo contenido entra en la clave: el manifiesto de fuentes y el cierre de imports de M01-M03."""
    return [*FICHEROS_FIJOS,*cierre_de_imports(root)]
def contrato_leido(cfg):
    """Partes del contrato que leen M01-M03 (y las funciones de `ddd_core` que llaman): lo único que puede cambiar su salida."""
    cfg=cfg or {};meta=cfg.get('meta') or {};mods=cfg.get('modulos') or {};pasos=cfg.get('steps') or {}
    m04=mods.get('modulo_04_generar_semillas') or pasos.get('step4_generate_seeds') or {}
    return {'meta':{k:meta.get(k) for k in ('run_name','territory','year','scope')},
            'meta_fuentes':{k:meta.get(k) for k in ('source_population_year','source_section_year','contract_level')},
            'input':(cfg.get('io') or {}).get('input',{}),
            'm01':mods.get('modulo_01_preparar_base_territorial',{}),'m02':mods.get('modulo_02_construir_adyacencias',{}),'m03':mods.get('modulo_03_construir_grafo',{}),
            'pasos_heredados':{k:pasos.get(k) for k in PASOS_HEREDADOS},
            'm04_que_lee_m02':{k:m04.get(k) for k in CAMPOS_M04_QUE_LEE_M02},
            'validation':cfg.get('validation'),'territory_contract':cfg.get('territory_contract'),
            'runtime':(cfg.get('resolved_source_contract') or {}).get('runtime')}
def calcular(params:Path,root:Path=ROOT)->str:
    """Clave de preparación (SHA-256 hexadecimal) del contrato `params` (relativo a `root` o absoluto) con el código bajo `root`."""
    root=Path(root);p=(root/params).resolve();cfg=yaml.safe_load(p.read_text(encoding='utf-8'))
    h=hashlib.sha256(json.dumps(contrato_leido(cfg),ensure_ascii=False,sort_keys=True,separators=(',',':'),default=str).encode())
    base=raiz_motor(root)
    for rel in ficheros_de_la_clave(root):
        q=base/rel
        if q.exists():h.update(rel.encode());h.update(q.read_bytes())
    return h.hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--params');ap.add_argument('--ficheros',action='store_true',help='lista los ficheros que entran en la clave y termina');a=ap.parse_args()
    if a.ficheros:print('\n'.join(ficheros_de_la_clave()));return
    if not a.params:ap.error('--params es obligatorio')
    print(calcular(Path(a.params)))
if __name__=='__main__':main()
