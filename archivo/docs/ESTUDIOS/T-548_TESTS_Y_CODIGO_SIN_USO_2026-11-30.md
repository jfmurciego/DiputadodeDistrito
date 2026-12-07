## T-548 · Tests clasificados y código sin cita ni uso (inventario)

Fecha: 2026-11-30 · Base: `origin/main` @ 906d6ba · Criterio: informe de T-509, apartado 4 (T-548) y hallazgos D-3, D-6 · Solo lectura: no se borra ni se mueve nada.

### 1. Resumen
- **Tests.** 4789 funciones de test en 527 ficheros, 16306 aserciones. **3034 aserciones (18.6 %) son «este literal está en este texto»**: confirma el 17–18 % del informe de T-509 (objetivo: < 10 %, es decir ≤ 1630, unas 1404 menos).
- **Estado vivo.** 102 tests en 72 ficheros leen salidas regeneradas por las ejecuciones (`resultados/`, `territorios/`, `datos/`, `datos_abiertos/`, `publicado/`, `inputs/`) o documentos que la planificación reescribe (`docs/PLAN.md`, `docs/ESTADO.md`, `CLAUDE.md`) sin pasar por un fixture congelado: son los que rompe una regeneración (casos tipo T-253/T-322). Ninguno de esos tiene `skipTest` condicional (T-322 los quitó); los 39 `skipTest` restantes están en 27 ficheros sin estado vivo.
- **Código.** De 398 ficheros `.py` de código (sin tests ni `legacy/`), 104 no tienen cita viva (ni workflow, ni otro código, ni configuración): 77 solo los cita un test, 11 solo documentos, 15 solo zonas históricas y 1 ninguna.

### 2. Clasificación de los tests (por función)
| Clase | Funciones | % | Qué es |
|---|---|---|---|
| COMPORTAMIENTO | 3600 | 75.2 | Importa o ejecuta código del proyecto y comprueba un resultado |
| TEXTO | 787 | 16.4 | ≥ 50 % de sus aserciones son «literal en texto» |
| ESTADO_VIVO_GENERADO | 100 | 2.1 | Lee la raíz viva de salidas regeneradas |
| ESTADO_VIVO_DOCUMENTO | 2 | 0.0 | Lee PLAN/ESTADO/CLAUDE/registro |
| ESTRUCTURA | 10 | 0.2 | Analiza workflows sin literales (yaml/estructura) |
| INDETERMINADO | 290 | 6.1 | Sin aserción (60) o sin señal estática |

- Las 3034 aserciones de texto están repartidas: 353 ficheros tienen al menos una; los 30 con más suman 1155 (38 %). Los 10 primeros: `test_ejecucion_completa.py` (115), `legacy/ci_followup_20261026/test_ejecucion_completa_cff5d3c.py` (113), `test_gestor_campana_nacional.py` (58), `legacy/ci_followup_20261026/test_gestor_campana_nacional_cff5d3c.py` (56), `test_pre_m04_evidence_pipeline.py` (54), `_test_gestor_campana_core.py` (50), `test_design_a_matriz_sintetica.py` (49), `test_m05_gerrychain_strategy.py` (40), `test_workflow_interfaz_institucional.py` (38), `test_dashboard_pages.py` (37). Por tanto el < 10 % se alcanza actuando sobre unas pocas decenas de ficheros, no sobre los 527.
- 143 de las 4789 funciones están en `tests/legacy/` (archivo); no se separan en las cifras de arriba.
- Ficheros que no importan ni ejecutan código del proyecto: 78 (el informe de T-509 dio 116 con otra definición de «importa»).

#### Tests de estado vivo (por fichero, número de funciones)
- `tests/test_preflight_caceres_n08.py`: 4
- `tests/test_territory_contract_admission.py`: 4
- `tests/test_asturias_electoral_reconciliation.py`: 3
- `tests/test_cyl_electoral_2026.py`: 3
- `tests/test_galicia_incorporacion_electoral.py`: 3
- `tests/test_m05_gerrychain_strategy.py`: 3
- `tests/test_materializacion_contratos_nacionales.py`: 3
- `tests/test_reagregacion_autonomicas.py`: 3
- `tests/legacy/ci_followup_20261026/test_materializacion_contratos_nacionales_cff5d3c.py`: 2
- `tests/test_asturias_m04_partitioning.py`: 2
- `tests/test_dashboard_activation_alternative.py`: 2
- `tests/test_dashboard_pages.py`: 2
- `tests/test_eleccionesdb_provisional_guard.py`: 2
- `tests/test_m02_wfs_contact_regression.py`: 2
- `tests/test_m04_oversized_municipality_hard_bounds.py`: 2
- `tests/test_t220_renombrado.py`: 2
- `tests/test_t257_paquete_deslinde.py`: 2
- `tests/test_topology_preflight.py`: 2
- `tests/test_valencia_m02_native_crs.py`: 2
- `tests/test_visor_v2_botones.py`: 2
- `tests/test_00_manifest_scope.py`: 1
- `tests/test_adaptador_clm_2023.py`: 1
- `tests/test_adaptador_crem_murcia_2023.py`: 1
- `tests/test_bateria_motor.py`: 1
- `tests/test_capitales_partidos_judiciales.py`: 1
- `tests/test_catalogo_procedencia.py`: 1
- `tests/test_comunidades_interes_contract.py`: 1
- `tests/test_congreso_candidate_certifier.py`: 1
- `tests/test_congreso_politica_aprobada.py`: 1
- `tests/test_congreso_preflight_adapter.py`: 1
- `tests/test_congreso_topology.py`: 1
- `tests/test_doble_vuelta_votos_aut.py`: 1
- `tests/test_eleccionesdb_retrieved_at.py`: 1
- `tests/test_ensemble_integration.py`: 1
- `tests/test_estado_produccion_y_visor.py`: 1
- `tests/test_etiquetas_territoriales_humanas.py`: 1
- `tests/test_exencion_suelo_municipal.py`: 1
- `tests/test_extremadura_preparacion_declarativa.py`: 1
- `tests/test_f10_receipt_contract.py`: 1
- `tests/test_f10_valencia_2023_durable_receipt.py`: 1
- `tests/test_factory_production_interface.py`: 1
- `tests/test_galicia_electoral_vigente.py`: 1
- `tests/test_galicia_local_e2e_regression.py`: 1
- `tests/test_hemiciclo_sitio.py`: 1
- `tests/test_homologacion_siglas_autonomicas.py`: 1
- `tests/test_motor2_naturalidad.py`: 1
- `tests/test_murcia_m02_native_crs.py`: 1
- `tests/test_national_ine_original_parts.py`: 1
- `tests/test_nombres_distrito.py`: 1
- `tests/test_notacion_territorial.py`: 1
- `tests/test_numeracion_publica.py`: 1
- `tests/test_oleada_c_c1_foundations.py`: 1
- `tests/test_partidos_judiciales.py`: 1
- `tests/test_preparacion_electoral_industrial.py`: 1
- `tests/test_preparar_portada_v3.py`: 1
- `tests/test_prepared_source_pair_execution.py`: 1
- `tests/test_promocion_automatica_catalogo.py`: 1
- `tests/test_r039_electoral_contract.py`: 1
- `tests/test_reanudacion_m08_huerfano.py`: 1
- `tests/test_resolver_territorio.py`: 1
- `tests/test_resultados_partidos.py`: 1
- `tests/test_skills_coherencia.py`: 1
- `tests/test_t113_gestor_historico.py`: 1
- `tests/test_t225_congreso_2025.py`: 1
- `tests/test_t297_deslinde_1_1.py`: 1
- `tests/test_t365_historico_epoca.py`: 1
- `tests/test_t403_relevo_skills.py`: 1
- `tests/test_t419_publicar_doble_vuelta.py`: 1
- `tests/test_t557_licencia_polyform.py`: 1
- `tests/test_t564_contratos_2026.py`: 1
- `tests/test_territorial_only_selector.py`: 1
- `tests/test_topology_bridge_contracts.py`: 1

Revisar a mano los de `territorios/`: algunos leen configuración o evidencia versionada y no una salida que cambie con la regeneración (falso positivo posible). El manifiesto completo de funciones no `COMPORTAMIENTO` está en `docs/ESTUDIOS/T-548_inventario/T-548_tests.csv`.

### 3. Código sin cita viva (104 ficheros, 18939 líneas)
| Categoría | Ficheros | Líneas | Significado |
|---|---|---|---|
| SIN_CITA | 1 | 39 | Ninguna cita en todo el árbol versionado |
| SOLO_DOCUMENTO | 11 | 1250 | Solo documentos vivos |
| SOLO_HISTORICO | 15 | 1955 | Solo `legacy/`, registro, auditorías, fixtures |
| SOLO_TEST | 77 | 15695 | Solo los cita un test (de ellos, 67 un único test) |
| CON_CITA_VIVA | 294 | 88911 | Workflow, otro código o configuración |

- **SIN_CITA:** `herramientas/validar_esquema_m06.py` (39).
- **SOLO_DOCUMENTO:** `herramientas/auditar_bloqueos_m05.py` (94), `herramientas/auditar_conectividad_m04.py` (89), `herramientas/auditar_fragilidad_topologica.py` (105), `herramientas/auditar_geometria_componentes.py` (178), `herramientas/auditar_ine_andalucia_secciones_2025_2026.py` (229), `herramientas/consolidar_f10_andalucia_bop_siel_2026.py` (82), `herramientas/cuantificar_riesgo_interanual_siel_andalucia.py` (158), `herramientas/diagnosticar_puertas_congreso.py` (32), `herramientas/pulir_topologia_m04.py` (156), `herramientas/ver_visor_v2_local.py` (63), `receta_cierre.py` (64).
- **SOLO_HISTORICO:** `herramientas/aplicar_mejor_movimiento_topologico_m04.py` (60), `herramientas/auditar_articulaciones_m05.py` (251), `herramientas/auditar_compatibilidad_interanual_f10.py` (77), `herramientas/auditar_inyecciones_outliers_m05.py` (123), `herramientas/auditar_relevo_d25_2x2.py` (95), `herramientas/auditar_relevos_bundles_outliers_m05.py` (97), `herramientas/auditar_relevos_outliers_m05.py` (117), `herramientas/auditar_swaps_1x2_m05.py` (171), `herramientas/auditar_swaps_2x2_m05.py` (105), `herramientas/auditar_swaps_m05.py` (87), `herramientas/extraer_candidaturas_boe.py` (150), `herramientas/generar_config_bootstrap.py` (55), `herramientas/reparar_propiedad_geojson_zip.py` (49), `herramientas/validar_poblacion_ine_2026_aragon.py` (454), `herramientas/verificar_almacen_fuentes_local.py` (64).
- **SOLO_TEST** (77; 70 en `herramientas/`, 6 en `ddd_core/`): lista completa en el CSV. En `ddd_core/`: `ddd_core/congreso_candidate_certifier.py`, `ddd_core/congreso_cnig_receipt.py`, `ddd_core/congreso_ign_api_snapshot.py`, `ddd_core/congreso_ign_historical_wms.py`, `ddd_core/congreso_national_composer.py`, `ddd_core/national_campaign_planner.py`.
- Las 98 de 104 sin cita viva son ejecutables a mano (`__main__`): «sin cita» no es «sin uso» (ejemplo, `ver_visor_v2_local.py`). Por eso el criterio de T-548 («0 ficheros sin cita ni motivo») pide, para cada uno, retirarlo o añadirlo a una lista de herramientas manuales con su motivo; no se decide aquí.
- Cuadre con el informe de T-509 (D-6): 20 sin ninguna cita + 9 solo en documentos = 29; aquí 27 (cuento los históricos aparte); 78 sin cita de código ni workflows; aquí 104 (el recuento difiere por el alcance: 398 ficheros frente a 384).

### 4. Método y límites (reproducible)
- Base: `git ls-files` sobre `origin/main`; `rg` no sirve porque el `.ignore` de #1051 oculta `legacy/`, `docs/AUDITORIAS/`, `tests/fixtures/`, etc.
- Alcance del código: `*.py` versionados fuera de `tests/`, `legacy/`, `docs/`, `.claude/`, fixtures y de ficheros `test_*.py`.
- «Cita»: el nombre del fichero (sin `.py`) aparece como palabra completa en otro fichero de texto versionado. Clases del citador: workflow (`.github/`), código (`.py`), configuración (yaml, json, sh, Dockerfile…), test, documento (`.md`, `docs/`), histórico (`legacy/`, registro, auditorías, fixtures). Sin cita viva = ni workflow, ni código, ni configuración. Un nombre construido en ejecución no se detecta; un código citado solo por otro código muerto cuenta como vivo.
- Test de texto: `assertIn/assertNotIn/assertRegex` con literal, o `assert "…" in x`. Estado vivo: acceso a `ROOT / "<carpeta viva>"` (o constante de módulo derivada) en una función que no menciona fixtures ni raíz congelada (`frozen_root`, `raiz_previo_r3`). Análisis estático por AST: no ejecuta la suite; 6 % queda indeterminado.
- Ficheros: `docs/ESTUDIOS/T-548_inventario/T-548_codigo.csv` (un fichero de código por fila) y `T-548_tests.csv` (funciones que no son `COMPORTAMIENTO`; el guion regenera el completo).
- Reproducir (desde la raíz del repositorio): copiar el guion del apéndice a un fichero fuera del árbol, `python inventario_t548.py <carpeta_salida>`; tarda unos 20 s.

### 5. Qué sale de aquí para las PR siguientes (sin hacerlas)
1. Tests de texto: actuar sobre los 30 ficheros que concentran el 38 % de las aserciones de texto (actionlint + test de estructura por familia, según D-3).
2. Estado vivo: pasar los 102 tests a fixture congelado (patrón `tests/_raiz_congelada.py`), tras revisar los falsos positivos.
3. Código: test de guardia «todo `.py` tiene cita viva o motivo en una lista»; hoy falla con 104 nombres. Cada retirada exige copia en `legacy/` (regla vigente) y comprobar la huella M05 antes y después (`herramientas/huella_checkpoint_m05.py`).

### Apéndice · guion (`inventario_t548.py`)
```python
#!/usr/bin/env python3
"""T-548 · inventario de tests y de código sin cita. Solo lectura. Base: `git ls-files` (no `rg`, por el .ignore).
Uso (desde la raíz, con el árbol de `main` extraído):  python inventario_t548.py [salida_dir]
Escribe T-548_tests.csv (un test por fila) y T-548_codigo.csv (un fichero de código por fila) y imprime las cifras."""
import ast, csv, re, subprocess, sys, collections
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
FILES = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, check=True).stdout.split("\0")
FILES = [f for f in FILES if f]
PROJ = ("ddd_core", "herramientas", "modulos", "orchestracion", "paquetes", "infraestructura", "ddd_motor2",
        "ddd_ensemble", "g10", "territorios", "visor", "documentacion_publica", "receta_cierre")
# estado vivo = salidas regeneradas por las ejecuciones; documento vivo = ficheros que la planificación reescribe cada día
VIVO_GEN = ("resultados", "territorios", "datos", "datos_abiertos", "publicado", "inputs", "paquetes")
VIVO_DOC = ("docs/PLAN.md", "docs/ESTADO.md", "docs/REGISTRO_DE_CAMBIOS.md", "CLAUDE.md", "docs/registro")
CONGELADO = ("frozen_root", "raiz_previo_r3", "fixtures", "_raiz_congelada", "_previo_r3", "tempfile", "TemporaryDirectory", "tmp_path")
ASSERT_TXT = {"assertIn", "assertNotIn", "assertRegex", "assertNotRegex", "assertRegexpMatches"}

def is_str(n):
    return isinstance(n, ast.JoinedStr) or (isinstance(n, ast.Constant) and isinstance(n.value, str))

def text_assert(n):
    """True si la aserción es «este literal está (o no) en este texto»."""
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ASSERT_TXT:
        return bool(n.args) and (is_str(n.args[0]) or n.func.attr.endswith(("Regex", "RegexpMatches")))
    test = n.test if isinstance(n, ast.Assert) else (n.args[0] if isinstance(n, ast.Call) and n.args and
          isinstance(n.func, ast.Attribute) and n.func.attr in ("assertTrue", "assertFalse") else None)
    return isinstance(test, ast.Compare) and isinstance(test.ops[0], (ast.In, ast.NotIn)) and is_str(test.left)

def is_assert(n):
    return isinstance(n, ast.Assert) or (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
           and n.func.attr.startswith("assert"))

def first_seg(s):
    s = s.strip("/")
    for p in VIVO_DOC:
        if s == p or s.startswith(p + "/"):
            return "DOC"
    seg = s.split("/")[0]
    return "GEN" if seg in VIVO_GEN else None

def live_kind(fn, modlive):
    """Devuelve 'GEN'/'DOC'/None: lee la raíz viva (sin pasar por fixture ni raíz congelada) dentro de la función."""
    names = {x.id for x in ast.walk(fn) if isinstance(x, ast.Name)} | {x.attr for x in ast.walk(fn) if isinstance(x, ast.Attribute)}
    consts = [x.value for x in ast.walk(fn) if isinstance(x, ast.Constant) and isinstance(x.value, str)]
    if any(c in names for c in CONGELADO) or any(any(c in s for c in ("fixtures", "frozen")) for s in consts):
        return None
    kinds = set()
    for x in ast.walk(fn):
        if isinstance(x, ast.BinOp) and isinstance(x.op, ast.Div):  # ROOT / "territorios" / ...
            parts, y = [], x
            while isinstance(y, ast.BinOp) and isinstance(y.op, ast.Div):
                parts.append(y.right); y = y.left
            parts = parts[::-1]
            if isinstance(y, ast.Name) and y.id in ROOTS and parts:
                lits = [p.value for p in parts if isinstance(p, ast.Constant) and isinstance(p.value, str)]
                k = first_seg("/".join(lits[:3])) if lits else None
                if k: kinds.add(k)
        if isinstance(x, ast.Name) and x.id in modlive:
            kinds.add(modlive[x.id])
    return "GEN" if "GEN" in kinds else ("DOC" if "DOC" in kinds else None)

def module_live(tree):
    out = {}
    global ROOTS
    ROOTS = {"ROOT", "REPO", "REPO_ROOT", "RAIZ", "BASE_DIR", "BASE", "PROJECT_ROOT"}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and "__file__" in ast.unparse(n.value) and "parents" in ast.unparse(n.value): ROOTS.add(n.targets[0].id)
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            v, parts = n.value, []
            while isinstance(v, ast.BinOp) and isinstance(v.op, ast.Div):
                parts.append(v.right); v = v.left
            if isinstance(v, ast.Name) and v.id in ROOTS:
                lits = [p.value for p in parts[::-1] if isinstance(p, ast.Constant) and isinstance(p.value, str)]
                k = first_seg("/".join(lits[:3])) if lits else None
                if k: out[n.targets[0].id] = k
    return out

PROJ_CODE = ("ddd_core", "herramientas", "modulos", "orchestracion", "ddd_motor2", "ddd_ensemble", "g10", "infraestructura", "paquetes")
STEMS = {Path(x).stem for x in FILES if x.endswith(".py") and x.split("/")[0] in PROJ_CODE + ("receta_cierre.py",)}
def imports_project(tree, src=""):
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and (n.module.split(".")[0] in PROJ or n.module.split(".")[0] in STEMS): return True
        if isinstance(n, ast.Import) and any(a.name.split(".")[0] in PROJ or a.name.split(".")[0] in STEMS for a in n.names): return True
    return any(re.search(r"[\"'/]" + p + r"[\"'/]", src) for p in PROJ_CODE)

def has_skip(fn):
    for x in ast.walk(fn):
        if isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) and x.func.attr in ("skipTest",): return True
    return any("skip" in ast.unparse(d) for d in fn.decorator_list)

def read(f):
    try: return Path(f).read_text(encoding="utf-8", errors="replace")
    except OSError: return ""

# ---------- 1. tests ----------
rows = []
for f in sorted(x for x in FILES if x.startswith("tests/") and x.endswith(".py") and "/fixtures/" not in x):
    try: tree = ast.parse(read(f))
    except SyntaxError: continue
    proj, modlive = imports_project(tree, read(f)), module_live(tree)
    for fn in ast.walk(tree):
        if not (isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test")): continue
        asserts = [x for x in ast.walk(fn) if is_assert(x)]
        txt = sum(text_assert(a) for a in asserts)
        lk = live_kind(fn, modlive)
        src = ast.unparse(fn)
        reads_wf = ".github" in src or "workflows" in src
        if lk == "GEN": cls = "ESTADO_VIVO_GENERADO"
        elif lk == "DOC": cls = "ESTADO_VIVO_DOCUMENTO"
        elif asserts and txt / len(asserts) >= 0.5: cls = "TEXTO"
        elif proj and asserts: cls = "COMPORTAMIENTO"
        elif asserts and reads_wf: cls = "ESTRUCTURA"
        else: cls = "INDETERMINADO"
        rows.append(dict(fichero=f, test=fn.name, clase=cls, aserciones=len(asserts), aserciones_texto=txt,
                         skip_condicional=int(has_skip(fn) or "skipTest" in src), importa_codigo=int(proj)))
with open(OUT / "T-548_tests.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
tot_a = sum(r["aserciones"] for r in rows); tot_t = sum(r["aserciones_texto"] for r in rows)
print(f"TESTS: ficheros={len({r['fichero'] for r in rows})} funciones={len(rows)} aserciones={tot_a} de_texto={tot_t} ({100*tot_t/tot_a:.1f} %)")
c = collections.Counter(r["clase"] for r in rows)
for k, v in c.most_common(): print(f"  {k}: {v} ({100*v/len(rows):.1f} %)")
print("  estado vivo con skip condicional:", sum(1 for r in rows if r["clase"].startswith("ESTADO_VIVO") and r["skip_condicional"]))
print("  ficheros con >=1 test de estado vivo:", len({r["fichero"] for r in rows if r["clase"].startswith("ESTADO_VIVO")}))
print("  ficheros sin importar código:", len({r["fichero"] for r in rows if not r["importa_codigo"]}))

# ---------- 2. código sin cita ----------
HIST = ("legacy/", "docs/registro/", "docs/AUDITORIAS/", "docs/auditorias/", "docs/SALIDAS_CHATGPT/", "docs/REGISTRO_DE_CAMBIOS.md", "tests/fixtures/", "resultados/lotes_autonomos/")
code = [f for f in FILES if f.endswith(".py") and not f.startswith(("tests/", "legacy/", "docs/", ".claude/")) and "/fixtures/" not in f and not Path(f).name.startswith("test_")]
def klass(f):
    if f.startswith(HIST): return "historico"
    if f.startswith("tests/"): return "test"
    if f.startswith(".github/"): return "workflow"
    if f.endswith(".py"): return "codigo"
    if f.endswith((".md", ".txt", ".rst")) or f.startswith("docs/"): return "documento"
    return "config"
TEXT_EXT = (".py", ".yml", ".yaml", ".json", ".md", ".txt", ".sh", ".toml", ".cfg", ".html", ".js", ".csv", ".lock", ".ini")
corpus = {f: read(f) for f in FILES if (f.endswith(TEXT_EXT) or Path(f).name in ("Dockerfile", ".dockerignore", ".gitattributes")) and Path(f).stat().st_size < 3_000_000}
TOK = re.compile(r"[A-Za-z0-9_]+")
tokens = {g: set(TOK.findall(t)) for g, t in corpus.items()}  # una sola pasada: un nombre «está citado» si aparece como palabra completa
index = collections.defaultdict(list)
for g, ts in tokens.items():
    for w in ts: index[w].append(g)
crow = []
for f in code:
    stem = Path(f).stem
    by = collections.Counter(klass(g) for g in index.get(stem, []) if g != f)
    src = read(f)
    vivo = by["workflow"] + by["codigo"] + by["config"]
    cat = "CON_CITA_VIVA" if vivo else ("SOLO_TEST" if by["test"] else ("SOLO_DOCUMENTO" if by["documento"] else ("SOLO_HISTORICO" if by["historico"] else "SIN_CITA")))
    crow.append(dict(fichero=f, lineas=src.count("\n") + 1, categoria=cat, workflows=by["workflow"], codigo=by["codigo"], config=by["config"],
                     tests=by["test"], documentos=by["documento"], historico=by["historico"], cli=int("__main__" in src), stem_corto=int(len(stem) <= 6)))
with open(OUT / "T-548_codigo.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(crow[0])); w.writeheader(); w.writerows(crow)
print(f"CODIGO: ficheros={len(crow)} lineas={sum(r['lineas'] for r in crow)}")
cc = collections.Counter(r["categoria"] for r in crow)
for k, v in cc.most_common(): print(f"  {k}: {v} ficheros, {sum(r['lineas'] for r in crow if r['categoria']==k)} líneas")
print("  sin cita viva (workflow+código+config) =", len(crow) - cc["CON_CITA_VIVA"])
```
