#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: neutralidad del dibujo: el trazado de los distritos nunca depende de los resultados electorales (M-A5-01, auditoría 18-12-2026)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: protege la garantía nº 1 (`documentacion/documentacion_publica/docs/garantias.md`, `motor/README.md`: «el dibujo de los distritos
  nunca depende de los resultados electorales; los votos se cuentan después»), que hasta hoy no tenía ninguna prueba.
  (1) Estática (AST + literales, sin ejecutar nada): ningún fichero del dibujo importa un módulo electoral ni nombra una ruta o un
      dato electoral; los imports de `herramientas/` están fijados y ninguno es electoral.
  (2) Dinámica: M04 + M05 sobre una provincia sintética dan el mismo trazado con el acceso a los datos electorales permitido (y
      registrado) que con ese acceso bloqueado como si el directorio de resultados no existiera, y la traza de ficheros abiertos no
      contiene ni una ruta electoral.
  (3) Control negativo: el analizador y la traza se prueban con un fuente y una lectura inyectados (el «mutante»), para que no pasen vacíos.
ALCANCE DEL DIBUJO: `motor/modulos/01..06`, `motor/ddd_motor2`, `motor/ddd_ensemble`, `motor/paquetes/deslinde/src` (el núcleo de formación
  que importan M01 y M04) y `motor/ddd_core` salvo los tres `electoral_*` (contrato, relleno de huecos y reconciliación de M07).
  El resto de `ddd_core` (`congreso_*`, `national_campaign_planner`, `m04_*`, `m05_*`, `m06_schema`…) es territorial: contratos, topología,
  validación y motores; «electoral_district_count» de `congreso_contract` es el K de distritos, no un resultado.
FUERA DE ALCANCE (declarado, no probado): el cierre transitivo a través de `herramientas/`. `ddd_motor2/generadores.py` importa de forma
  perezosa `bateria_motor` y `banco_generadores`, y por ahí se llega a utilidades electorales (`campana_estado` → `fuente_infoelectoral_mesas`,
  `composicion_m06` → `resultados_ligeros`); son herramientas de laboratorio y preparación, no el algoritmo, y la prueba dinámica cubre la ruta real.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOTOR = ROOT / "motor"

# ---------------------------------------------------------------- qué es electoral
# Los únicos ficheros de `motor/ddd_core` que son electorales (los usa M07): se declaran para que uno nuevo no entre sin decidirlo.
ELECTORALES_DDD_CORE = ("electoral_contract.py", "electoral_gap_filler.py", "electoral_reconciliation.py")

# Módulos (último componente del nombre importado) que leen, transforman o publican resultados.
IMPORT_ELECTORAL = re.compile(
    r"^(electoral_\w+|0[78]_\w+|doble_vuelta\w*|reagregacion\w*|reagregar_\w+|resultados_\w+|contrato_historico_epoca|bloques_\w+|"
    r"alias_partidos\w*|alias_boe\w*|alias_siglas\w*|datos_abiertos\w*|paquete_datos_abiertos|generar_datos_abiertos|homologacion\w*|"
    r"fuente_nazioenbehatokia|fuente_infoelectoral\w*|adaptador_\w+|historico_\w+|auditar_equivalencia_votos|cuadre_historico\w*|"
    r"publicar_doble_vuelta|p75_\w+|siel_\w+|extraer_candidaturas\w*|candidaturas_\w+)$")

# Rutas y nombres de datos electorales (búsqueda sin distinguir mayúsculas en cada cadena del código; los docstrings no cuentan).
LITERAL_ELECTORAL = re.compile(
    r"datos/(resultados|abiertos|homologacion_siglas)|datos/fuentes/(infoelectoral|observatorio|oficiales_autonomicas|sadei|crem|larioja|castilla)|"
    r"resultados_oficiales|bloques_partidos|alias_partidos|alias_siglas_boe|homologacion_siglas|candidaturas_congreso|contratos_infoelectoral|"
    r"contratos_minsait|doble_vuelta|votos_partido|infoelectoral|nazioenbehatokia|minsait|07_agregar_resultados|08_integrar_resultados|"
    r"electoral_(contract|reconciliation|gap_filler)|reagregacion_|resultados_partidos|resultados_ligeros", re.I)

# Los únicos módulos de `motor/herramientas` que el dibujo importa hoy: batería de laboratorio y movilidad. Añadir uno exige decidirlo aquí.
HERRAMIENTAS_PERMITIDAS = {"bateria_motor", "banco_generadores", "movilidad_em_union"}


def ficheros_del_dibujo() -> list[Path]:
    nucleo = sorted(p for p in (MOTOR / "ddd_core").glob("*.py") if p.name not in ELECTORALES_DDD_CORE)
    return [*sorted((MOTOR / "modulos").glob("0[1-6]_*.py")), *sorted((MOTOR / "ddd_motor2").rglob("*.py")),
            *sorted((MOTOR / "ddd_ensemble").rglob("*.py")), *sorted((MOTOR / "paquetes/deslinde/src").rglob("*.py")), *nucleo]


def _docstrings(arbol: ast.AST) -> set[int]:
    """Ids de los nodos Constant que son docstring (módulo, clase o función): no son código que lea nada."""
    ids = set()
    for n in ast.walk(arbol):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body:
            e = n.body[0]
            if isinstance(e, ast.Expr) and isinstance(e.value, ast.Constant) and isinstance(e.value.value, str):
                ids.add(id(e.value))
    return ids


def _nombres_importados(n: ast.AST) -> list[str]:
    """Todos los nombres de módulo que nombra un import, completos y por componentes (`a.b.c` → a.b.c, a, b, c y cada alias)."""
    if isinstance(n, ast.Import):
        crudos = [a.name for a in n.names]
    else:
        base = n.module or ""
        crudos = [base] + [f"{base}.{a.name}" if base else a.name for a in n.names]
    out = []
    for c in crudos:
        out += [c, *c.split(".")]
    return [x for x in out if x]


def analizar(fuente: str) -> list[tuple[int, str, str]]:
    """Infracciones (línea, tipo, texto) de un fuente del dibujo: import electoral, import de `herramientas` no permitido o dato electoral nombrado."""
    arbol = ast.parse(fuente)
    docs = _docstrings(arbol)
    malas = []
    for n in ast.walk(arbol):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            nombres = _nombres_importados(n)
            malos = sorted({x for x in nombres if IMPORT_ELECTORAL.match(x)})
            if malos:
                malas.append((n.lineno, "import electoral", ", ".join(malos)))
            for x in nombres:
                if (MOTOR / "herramientas" / f"{x}.py").is_file() and x not in HERRAMIENTAS_PERMITIDAS:
                    malas.append((n.lineno, "import de herramientas no permitido", x))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            m = LITERAL_ELECTORAL.search(n.value)
            if m:
                malas.append((n.lineno, "dato electoral nombrado", n.value[:80]))
    return sorted(set(malas))


def herramientas_importadas(fuente: str) -> set[str]:
    return {x for n in ast.walk(ast.parse(fuente)) if isinstance(n, (ast.Import, ast.ImportFrom))
            for x in _nombres_importados(n) if (MOTOR / "herramientas" / f"{x}.py").is_file()}


class Estatica(unittest.TestCase):
    def test_el_alcance_no_esta_vacio_ni_se_ha_movido(self):
        ficheros = ficheros_del_dibujo()
        self.assertEqual(len(sorted((MOTOR / "modulos").glob("0[1-6]_*.py"))), 6)
        self.assertEqual(len(sorted((MOTOR / "modulos").glob("0[78]_*.py"))), 2)  # M07 y M08 existen y quedan fuera
        for carpeta in ("ddd_motor2", "ddd_ensemble", "paquetes/deslinde/src", "ddd_core"):
            self.assertTrue([p for p in ficheros if (MOTOR / carpeta) in p.parents], carpeta)
        self.assertGreater(len(ficheros), 100)

    def test_los_electoral_de_ddd_core_estan_declarados(self):
        self.assertEqual(sorted(p.name for p in (MOTOR / "ddd_core").glob("electoral_*.py")), sorted(ELECTORALES_DDD_CORE))

    def test_ningun_fichero_del_dibujo_importa_ni_nombra_datos_electorales(self):
        malas = {}
        for p in ficheros_del_dibujo():
            infracciones = analizar(p.read_text(encoding="utf-8"))
            if infracciones:
                malas[str(p.relative_to(ROOT))] = infracciones[:3]
        self.assertEqual(malas, {}, "el dibujo importa o nombra un dato electoral: rompe la garantía nº 1")

    def test_los_imports_de_herramientas_estan_fijados(self):
        usados = set()
        for p in ficheros_del_dibujo():
            usados |= herramientas_importadas(p.read_text(encoding="utf-8"))
        self.assertEqual(usados, HERRAMIENTAS_PERMITIDAS)
        self.assertEqual([x for x in HERRAMIENTAS_PERMITIDAS if IMPORT_ELECTORAL.match(x)], [])

    def test_el_motor_de_gerrychain_declara_que_no_consume_campos_electorales(self):
        arbol = ast.parse((MOTOR / "ddd_core/m05_gerrychain_strategy.py").read_text(encoding="utf-8"))
        valores = [v for n in ast.walk(arbol) if isinstance(n, ast.Dict) for k, v in zip(n.keys, n.values)
                   if isinstance(k, ast.Constant) and k.value == "electoral_fields_consumed"]
        self.assertTrue(valores, "la declaración desapareció del informe de M05")
        self.assertEqual([ast.literal_eval(v) for v in valores], [[]] * len(valores))


class MutanteEstatico(unittest.TestCase):
    """Control negativo: el analizador SÍ detecta lo que debe detectar (si no, la prueba anterior pasaría vacía)."""
    LIMPIO = '"""Docstring que cita datos/resultados sin leerlos."""\nimport json\nfrom ddd_core import config\n\ndef f():\n    return config\n'

    def test_un_fuente_limpio_no_da_infracciones_y_el_docstring_no_cuenta(self):
        self.assertEqual(analizar(self.LIMPIO), [])

    def test_detecta_imports_electorales_inyectados(self):
        casos = {
            "from ddd_core.electoral_reconciliation import reconcile_sections": "import electoral",
            "from ddd_core import electoral_gap_filler": "import electoral",
            "import electoral_contract as ec": "import electoral",
            "from . import doble_vuelta": "import electoral",
            "from herramientas import resultados_partidos": "import electoral",
            "import reagregacion_historico": "import electoral",
            "from herramientas.alias_partidos_generales import cargar": "import electoral",
            "from herramientas import cuadre_historico_espana": "import electoral",
        }
        for linea, tipo in casos.items():
            with self.subTest(linea):
                self.assertIn(tipo, {t for _, t, _ in analizar(self.LIMPIO + "\n" + linea + "\n")})

    def test_detecta_rutas_y_datos_electorales_inyectados(self):
        casos = ['p = "datos/resultados/historico/202307/x.csv"', 'p = f"datos/abiertos/{t}/resultados.csv"',
                 'p = "motor/configuracion/resultados_oficiales_congreso_2023.csv"', 'n = "07_agregar_resultados_electorales"',
                 'm = importlib.import_module("ddd_core.electoral_reconciliation")', 'p = "bloques_partidos_2026-11-25.csv"',
                 'p = "datos/homologacion_siglas/x.csv"', 'p = "ALIAS_PARTIDOS_GENERALES.csv"']
        for linea in casos:
            with self.subTest(linea):
                self.assertEqual({t for _, t, _ in analizar(self.LIMPIO + "\n" + linea + "\n")}, {"dato electoral nombrado"})

    def test_detecta_un_import_de_herramientas_no_declarado(self):
        nombre = next(p.stem for p in sorted((MOTOR / "herramientas").glob("*.py"))
                      if p.stem not in HERRAMIENTAS_PERMITIDAS and not IMPORT_ELECTORAL.match(p.stem))
        self.assertEqual([t for _, t, _ in analizar(f"import {nombre}\n")], ["import de herramientas no permitido"])

    def test_detecta_la_inyeccion_en_un_fichero_real_del_dibujo(self):
        for ruta in ("modulos/05_optimizar_distritos.py", "ddd_core/m04_formacion_global.py", "ddd_motor2/competir.py"):
            real = (MOTOR / ruta).read_text(encoding="utf-8")
            self.assertEqual(analizar(real), [], ruta)
            inyectado = real + "\nfrom ddd_core.electoral_reconciliation import reconcile_sections\nRUTA = 'datos/resultados/x.csv'\n"
            self.assertEqual(len(analizar(inyectado)), 2, ruta)


# ---------------------------------------------------------------- dinámica
ELECTORAL_RUTA = (
    r"(^|/)datos/(resultados|abiertos|homologacion_siglas)(/|$)|/datos/fuentes/(infoelectoral|observatorio|oficiales_autonomicas|sadei|crem|larioja|castilla)"
    r"|resultados_oficiales_congreso|alias_partidos|alias_siglas_boe|bloques_partidos|homologacion_siglas|candidaturas_congreso"
    r"|/modulos/0[78]_|/ddd_core/electoral_|/herramientas/(doble_vuelta|reagregacion|resultados_)")

GANCHO = r'''
import os, re, sys
_log, _rx = os.environ.get("DDD_NEUTRALIDAD_LOG"), os.environ.get("DDD_NEUTRALIDAD_RUTA")
_raiz, _bloquear = os.environ.get("DDD_NEUTRALIDAD_RAIZ", ""), os.environ.get("DDD_NEUTRALIDAD_BLOQUEAR") == "1"
if _log and _rx:
    _rx, _dentro = re.compile(_rx), [False]
    def _gancho(evento, args):
        if _dentro[0] or evento not in ("open", "os.listdir", "os.scandir", "glob.glob") or not args:
            return
        ruta = args[0]
        if isinstance(ruta, bytes):
            ruta = os.fsdecode(ruta)
        if not isinstance(ruta, str):
            return
        ruta = ruta.replace(os.sep, "/")
        electoral = bool(_rx.search(ruta))
        if electoral or (_raiz and ruta.startswith(_raiz)):
            _dentro[0] = True  # el open del propio registro vuelve a pasar por el gancho
            try:
                with open(_log, "a", encoding="utf-8") as f:
                    f.write(("ELECTORAL " if electoral else "REPO ") + ruta + "\n")
            finally:
                _dentro[0] = False
            if electoral and _bloquear:
                raise FileNotFoundError(2, "directorio de resultados ausente (prueba de neutralidad)", ruta)
    sys.addaudithook(_gancho)
'''
MODULOS = ["preparar_base_territorial", "construir_adyacencias", "construir_grafo", "generar_semillas", "optimizar_distritos"]


def _script(n: int) -> Path:
    return MOTOR / "modulos" / f"{n:02d}_{MODULOS[n - 1]}.py"


def _huella(zip_path: Path) -> str:
    """sha256 de la asignación sección → distrito del GeoJSON (el zip lleva fecha: se compara su contenido)."""
    with zipfile.ZipFile(zip_path) as z:
        nombre = next(n for n in z.namelist() if n.endswith((".geojson", ".json")))
        carac = json.loads(z.read(nombre))["features"]
    pares = sorted((str(f["properties"]["CUSEC_KEY"]), str(f["properties"]["district_id"])) for f in carac)
    return hashlib.sha256(json.dumps(pares).encode("utf-8")).hexdigest()


def _distritos(zip_path: Path) -> set[str]:
    with zipfile.ZipFile(zip_path) as z:
        nombre = next(n for n in z.namelist() if n.endswith((".geojson", ".json")))
        return {str(f["properties"]["district_id"]) for f in json.loads(z.read(nombre))["features"]}


def _provincia_sintetica(raiz: Path, mundo: str) -> Path:
    """Cuatro secciones contiguas y K=2 (la misma de `test_pipeline_sintetico_m01_m06`); devuelve el YAML de parámetros del mundo."""
    import geopandas as gpd
    import yaml
    from shapely.geometry import box
    ids = ["0100101001", "0100201001", "0100301001", "0100401001"]
    out = raiz / "out"
    out.mkdir(exist_ok=True)
    if not (raiz / "seccionado.zip").exists():
        (raiz / "src").mkdir()
        g = gpd.GeoDataFrame({"CUSEC": ids, "CPRO": ["01"] * 4, "NPRO": ["Sintética"] * 4, "CUMUN": ["01001", "01002", "01003", "01004"],
                              "NMUN": ["A", "B", "C", "D"], "CUDIS": ["01"] * 4}, geometry=[box(i, 0, i + 1, 1) for i in range(4)], crs="EPSG:4326")
        g.to_file(raiz / "src/secciones.shp")
        with zipfile.ZipFile(raiz / "seccionado.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted((raiz / "src").glob("secciones.*")):
                z.write(p, p.name)
        (raiz / "poblacion.csv").write_text("Secciones,Total,Periodo,Sexo,Edad\n" + "".join(
            f"{s},100,2025,Total,Todas las edades\n" for s in ids), encoding="utf-8")
    pop = "POP_{population_year}"
    cfg = {
        "meta": {"run_name": "neutralidad", "year": 2025, "source_population_year": 2025, "source_section_year": 2025, "scope": "provincial"},
        "io": {"project_root": {"path": str(raiz)}, "input": {
            "seccionado": {"path": str(raiz / "seccionado.zip"), "layer": "", "section_key_col": "CUSEC"},
            "population_cip": {"paths": [str(raiz / "poblacion.csv")], "sep": ",", "section_key_col": "Secciones", "pop_col": "Total",
                               "filters": {"year_col": "Periodo", "sexo_col": "Sexo", "edad_col": "Edad",
                                           "sexo_total_values": ["Total"], "edad_total_values": ["Todas las edades"]}}}},
        "modulos": {
            "modulo_01_preparar_base_territorial": {"province_codes": ["01"], "drop_missing_population": False, "out_geojson": "out/m01.geojson.zip", "out_report": "out/m01.json"},
            "modulo_02_construir_adyacencias": {"in_geojson": "out/m01.geojson.zip", "id_field": "CUSEC_KEY", "out_edges_jsonl": "out/m02.jsonl", "predicate": "touches",
                                                "working_crs": "EPSG:3035", "min_shared_border_m": 0.0, "buffer_m": 0.0, "simplify_m": 0.0, "max_candidates": 0, "log_every": 0},
            "modulo_03_construir_grafo": {"in_geojson": "out/m01.geojson.zip", "in_edges_jsonl": "out/m02.jsonl", "id_field": "CUSEC_KEY", "pop_field": pop,
                                          "out_graph_json": "out/m03.json", "out_report": "out/m03_report.json"},
            "modulo_04_generar_semillas": {"in_graph_json": "out/m03.json", "in_geojson": "out/m01.geojson.zip", "id_field": "CUSEC_KEY", "pop_field": pop,
                                           "province_field": "CPRO", "municipality_field": "CUMUN", "municipality_name_field": "NMUN", "district_apportionment": "hamilton",
                                           "k_districts": 2, "municipality_atomicity_limit_ratio": 1.5, "seed": 12345,
                                           "out_geojson": f"out/m04_{mundo}.geojson.zip", "out_report": f"out/m04_{mundo}.json"},
            "modulo_05_optimizar_distritos": {"in_graph_json": "out/m03.json", "in_geojson": f"out/m04_{mundo}.geojson.zip", "id_field": "CUSEC_KEY", "pop_field": pop,
                                              "district_field": "district_id", "province_field": "CPRO", "municipality_field": "CUMUN", "greedy_moves_limit": 20,
                                              "anneal_iters": 100, "seed": 12345, "anneal_seed_offset": 0, "anneal_outside_penalty": 0.01, "anneal_maxdev_weight": 0.05,
                                              "anneal_churn_weight": 0.0016, "anneal_temp_start": 0.02, "anneal_temp_end": 0.0005, "swap_polish_max": 0,
                                              "out_geojson": f"out/m05_{mundo}.geojson.zip", "out_report": f"out/m05_{mundo}.json"}},
        "validation": {"expected_districts": 2, "population_floor_ratio": 0.50, "population_cap_ratio": 1.50, "target_tolerance_ratio": 0.50,
                       "province_districts": {"01": 2}, "province_field": "CPRO", "municipality_field": "CUMUN", "municipality_name_field": "NMUN",
                       "require_graph_contiguity": True, "require_one_graph_component_per_province": True, "require_connected_municipalities": True,
                       "require_single_province_per_district": True, "require_municipality_discipline": True, "max_mixed_districts_per_split_municipality": 1},
    }
    params = raiz / f"params_{mundo}.yaml"
    params.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return params


def _correr(n: int, params: Path, log: Path, ayuda: Path, bloquear: bool = False) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONHASHSEED="0", DDD_NEUTRALIDAD_LOG=str(log), DDD_NEUTRALIDAD_RUTA=ELECTORAL_RUTA,
               DDD_NEUTRALIDAD_RAIZ=ROOT.as_posix() + "/", DDD_NEUTRALIDAD_BLOQUEAR="1" if bloquear else "0",
               PYTHONPATH=os.pathsep.join(filter(None, [str(ayuda), os.environ.get("PYTHONPATH", "")])))
    return subprocess.run([sys.executable, str(_script(n)), "--params", str(params)], cwd=ROOT, env=env, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)


class TrazaDeLecturas(unittest.TestCase):
    """Control negativo de la traza: un proceso hijo que lee una ruta electoral queda registrado y, en modo bloqueo, no puede leerla."""

    def test_la_traza_ve_y_bloquea_una_lectura_electoral_inyectada(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            (t / "ayuda").mkdir()
            (t / "ayuda/sitecustomize.py").write_text(GANCHO, encoding="utf-8")
            (t / "datos/resultados").mkdir(parents=True)
            senuelo = t / "datos/resultados/x.csv"
            senuelo.write_text("distrito,partido,votos\n0,A,1\n", encoding="utf-8")
            for bloquear in (False, True):
                log = t / f"log_{bloquear}.txt"
                env = dict(os.environ, DDD_NEUTRALIDAD_LOG=str(log), DDD_NEUTRALIDAD_RUTA=ELECTORAL_RUTA, DDD_NEUTRALIDAD_RAIZ=t.as_posix() + "/",
                           DDD_NEUTRALIDAD_BLOQUEAR="1" if bloquear else "0", PYTHONPATH=str(t / "ayuda"))
                r = subprocess.run([sys.executable, "-c", f"print(len(open({str(senuelo)!r}).read()))"], env=env, text=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
                lineas = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
                self.assertEqual([l for l in lineas if l.startswith("ELECTORAL")], [f"ELECTORAL {senuelo.as_posix()}"], bloquear)
                self.assertEqual(r.returncode == 0, not bloquear, r.stderr[-300:])


class Dinamica(unittest.TestCase):
    def test_m04_y_m05_dan_el_mismo_trazado_con_y_sin_acceso_a_los_resultados(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            ayuda = raiz / "ayuda"
            ayuda.mkdir()
            (ayuda / "sitecustomize.py").write_text(GANCHO, encoding="utf-8")
            presente, ausente = _provincia_sintetica(raiz, "presente"), _provincia_sintetica(raiz, "ausente")
            log_presente, log_ausente = raiz / "log_presente.txt", raiz / "log_ausente.txt"
            for n in (1, 2, 3):  # preparación común; con la traza puesta
                p = _correr(n, presente, log_presente, ayuda)
                self.assertEqual(p.returncode, 0, f"M0{n}\n{p.stdout[-1500:]}")
            def cadena(mundo, params, log, bloquear):  # M04 y M05 de un mundo (los dos mundos van en paralelo: solo comparten la preparación)
                return [(n, mundo, _correr(n, params, log, ayuda, bloquear)) for n in (4, 5)]
            with ThreadPoolExecutor(max_workers=2) as pool:
                futuros = [pool.submit(cadena, "presente", presente, log_presente, False), pool.submit(cadena, "ausente", ausente, log_ausente, True)]
                for futuro in futuros:
                    for n, mundo, p in futuro.result():
                        self.assertEqual(p.returncode, 0, f"M0{n} ({mundo})\n{p.stdout[-1500:]}")
            for log in (log_presente, log_ausente):
                lineas = log.read_text(encoding="utf-8").splitlines()
                self.assertEqual([l for l in lineas if l.startswith("ELECTORAL")], [], "el dibujo abrió un fichero electoral")
                self.assertTrue([l for l in lineas if "/ddd_core/" in l], "la traza no ve el código del motor: la prueba estaría vacía")
            for etapa in ("m04", "m05"):
                self.assertEqual(_huella(raiz / f"out/{etapa}_presente.geojson.zip"), _huella(raiz / f"out/{etapa}_ausente.geojson.zip"), etapa)
            self.assertEqual(sorted(_distritos(raiz / "out/m05_presente.geojson.zip")), ["0", "1"])  # K = 2 (numeración interna 0..K-1): hay dibujo que comparar


if __name__ == "__main__":
    unittest.main()
