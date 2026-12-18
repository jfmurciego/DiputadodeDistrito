#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: T-687 — M05, M06 y el validador aceptan los peldaños ②, ③ y ④ de la escalera D-268 solo con certificado
VERSIÓN: 1.0.3
CAMBIOS: 1.0.3 (auditoría 18-12, M-A4CERT-04): el contrato sintético declara las claves que el validador 1.4.0 exige y antes omitía en silencio
  (`require_graph_contiguity`, `require_m06_population_conservation`, `require_m06_assignment_identity_with_m05` y `source_baseline` con la
  población y las secciones del caso); sin ellas el validador da FAIL `CLAVE_CONTRATO_AUSENTE`. Ninguna aserción cambia.
FECHA: 2026-12-18
ANTERIOR: archivo/legacy/tests/test_t687_escalera_certificado_v1.0.2_20261218.py
CAMBIOS 1.0.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR 1.0.2: archivo/legacy/tests/test_t687_escalera_certificado_v1.0.0_20261204.py
CAMBIOS 1.0.1: el test de empaquetado ya no fija cuántos contratos de producción hay (era > 50 sobre contratos vivos):
  exige al menos uno y que el certificado quede dentro del checkpoint en todos.
CRITERIOS: (1) el mismo plan pasa con certificado y da rojo sin él; (2) un certificado que nombra unidades distintas de
  las relajadas da rojo; además, un certificado ligado a otro plan o de un peldaño no admitido falla cerrado.
CASO: una provincia (11), K=3, 6 secciones en fila. A (140 hab., indivisible) va sola y pasa del techo (②); B (50 hab.)
  está partida en dos trozos mixtos (③ y ④, como Puerto Real en Cádiz); C (110 hab.) tiene dos distritos mixtos (④).
  Objetivo 100, suelo 0,5, techo 1,15.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ddd_core import escalera_d268 as E  # noqa: E402

# sección, municipio, población, distrito, unidad
SECCIONES = [("1100101001", "11001", 70, 1, "11:11001:M"), ("1100101002", "11001", 70, 1, "11:11001:M"),
             ("1100201001", "11002", 25, 2, "11:11002:U1"), ("1100301001", "11003", 55, 2, "11:11003:U1"),
             ("1100301002", "11003", 55, 3, "11:11003:R"), ("1100201002", "11002", 25, 3, "11:11002:R")]
NOMBRES = {"11001": "A", "11002": "B", "11003": "C"}


def _previo(clase="global"):
    return {"clase": clase, "regla": "R-POB", "zona": ["11001"], "lectura": "sintético"}


def _escalera(a="11001", b="11002", c="11003"):
    return [{"peldaño": 2, "unidad": a, "provincia": "11", "nombre": "A",
             "certificado_previo": _previo("indivisible_sobre_techo")},
            {"peldaño": 3, "unidad": b, "provincia": "11", "nombre": "B", "certificado_previo": _previo()},
            {"peldaño": 4, "unidad": "11002", "provincia": "11", "nombre": "B", "certificado_previo": _previo()},
            {"peldaño": 4, "unidad": c, "provincia": "11", "nombre": "C", "certificado_previo": _previo()}]


def _geojson(asignacion=None):
    feats = []
    for i, (sid, mun, pop, d, u) in enumerate(SECCIONES):
        x0 = float(i)
        feats.append({"type": "Feature",
                      "geometry": {"type": "Polygon",
                                   "coordinates": [[[x0, 40.0], [x0 + 1, 40.0], [x0 + 1, 40.5], [x0, 40.5], [x0, 40.0]]]},
                      "properties": {"CUSEC": sid, "CPRO": "11", "CUMUN": mun, "NMUN": NOMBRES[mun], "POP_2025": pop,
                                     "district_id": (asignacion or {}).get(sid, d), "ddd_unit_id": u,
                                     "ddd_closed_urban": False}})
    return {"type": "FeatureCollection", "features": feats}


class Territorio:
    """Contrato y salidas sintéticas en un directorio temporal."""

    def __init__(self, raiz: Path):
        self.raiz = raiz
        c = raiz / "cache"
        c.mkdir()
        self.m04 = c / "t687_m04_semillas.geojson.zip"
        self.grafo = c / "t687_m03_grafo.json"
        nodos = [{"id": s, "pop": p} for s, _, p, _, _ in SECCIONES]
        aristas = [{"u": SECCIONES[i][0], "v": SECCIONES[i + 1][0]} for i in range(len(SECCIONES) - 1)]
        self.grafo.write_text(json.dumps({"nodes": nodos, "edges": aristas}), encoding="utf-8")
        self.escribir_m04()
        s5 = {"in_geojson": str(self.m04), "in_graph_json": str(self.grafo), "id_field": "CUSEC", "pop_field": "POP_2025",
              "district_field": "district_id", "province_field": "CPRO", "municipality_field": "CUMUN",
              "out_geojson": str(c / "t687_m05_distritos_optimizados.geojson.zip"),
              "out_report": str(c / "t687_m05_informe.json"), "anneal_iters": 200, "greedy_moves_limit": 50}
        s6 = {"in_geojson": s5["out_geojson"], "id_field": "CUSEC", "district_field": "district_id",
              "pop_field": "POP_2025", "province_field": "CPRO", "municipality_field": "CUMUN",
              "municipality_name_field": "NMUN", "expected_districts": 3,
              "out_summary_csv": str(c / "t687_m06_resumen.csv"), "out_geojson": str(c / "t687_m06_secciones.geojson.zip"),
              "out_district_geojson": str(c / "t687_m06_distritos.geojson.zip"),
              "out_catalog_csv": str(c / "t687_m06_catalogo.csv"), "out_composition_csv": str(c / "t687_m06_composicion.csv")}
        self.cfg = {"meta": {"run_name": "t687", "territory_id": "t687"},
                    "validation": {"expected_districts": 3, "population_floor_ratio": 0.5, "population_cap_ratio": 1.15,
                                   "target_tolerance_ratio": 0.5, "require_single_province_per_district": True,
                                   "require_municipality_discipline": True, "province_districts": {"11": 3},
                                   "municipality_field": "CUMUN", "province_field": "CPRO",
                                   "require_graph_contiguity": True, "require_m06_population_conservation": True,
                                   "require_m06_assignment_identity_with_m05": True,
                                   "source_baseline": {"population_total": sum(x[2] for x in SECCIONES),
                                                       "target_section_count": len(SECCIONES)}},
                    "modulos": {"modulo_03_construir_grafo": {"out_graph_json": str(self.grafo)},
                                "modulo_04_generar_semillas": {"out_geojson": str(self.m04), "id_field": "CUSEC"},
                                "modulo_05_optimizar_distritos": s5, "modulo_06_consolidar_distritos": s6}}
        self.params = raiz / "t687.yaml"
        self.params.write_text(yaml.safe_dump(self.cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def escribir_m04(self, asignacion=None):
        with zipfile.ZipFile(self.m04, "w") as z:
            z.writestr("t687_m04_semillas.geojson", json.dumps(_geojson(asignacion)))

    def certificar(self, escalera=None):
        cert = E.construir(escalera or _escalera(), self.m04, "CUSEC", territorio="t687")
        E.ruta_certificado(self.m04).write_text(json.dumps(cert, ensure_ascii=False), encoding="utf-8")
        return cert

    def correr(self, guion):
        return subprocess.run([sys.executable, str(ROOT / guion), "--params", str(self.params), "--run-id",
                               f"t687-{id(self)}"] if guion.startswith("motor/herramientas") else
                              [sys.executable, str(ROOT / guion), "--params", str(self.params)],
                              cwd=str(ROOT), capture_output=True, text=True, timeout=300,
                              env={**__import__("os").environ, "PYTHONHASHSEED": "0"})

    def cadena(self):
        """M05 → M06 → validador. Devuelve (código del validador, informe, salida)."""
        for guion in ("motor/modulos/05_optimizar_distritos.py", "motor/modulos/06_consolidar_distritos.py"):
            r = self.correr(guion)
            if r.returncode:
                return r.returncode, None, r.stdout + r.stderr
        r = self.correr("motor/herramientas/validar_ejecucion.py")
        carpeta = ROOT / "ejecuciones" / f"t687-{id(self)}"
        informe = json.loads((carpeta / "VALIDACION.json").read_text(encoding="utf-8"))
        shutil.rmtree(carpeta, ignore_errors=True)
        return r.returncode, informe, r.stdout + r.stderr


class ReglaComun(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.t = Territorio(Path(self.td.name))

    def tearDown(self):
        self.td.cleanup()

    def test_sin_certificado_vacia(self):
        self.assertTrue(E.cargar(self.t.cfg).vacia)
        self.assertTrue(E.cargar({}).vacia)

    def test_relajaciones_por_peldano(self):
        self.t.certificar()
        r = E.cargar(self.t.cfg)
        self.assertEqual((r.techo, r.partir, r.mixtos), ({"11001"}, {"11002"}, {"11002", "11003"}))
        self.assertTrue(r.distrito_sin_techo(["11001", "11002"]))
        self.assertFalse(r.distrito_sin_techo(["11002", "11003"]))
        self.assertEqual(r.max_mixtos("11003:11-C01"), 2)
        self.assertEqual(r.max_mixtos("11001"), 1)

    def test_certificado_mal_formado_falla_cerrado(self):
        malos = {"peldaño ①": [{**_escalera()[0], "peldaño": 1}],
                 "clase que no justifica": [{**_escalera()[1], "certificado_previo": _previo("enclave_bajo_suelo")}],
                 "sin unidades": [{**_escalera()[3], "unidad": " "}]}
        for nombre, esc in malos.items():
            with self.subTest(nombre), self.assertRaises(E.EscaleraError):
                E.construir(esc, self.t.m04, "CUSEC")
        cert = self.t.certificar()
        for cambio in ({"schema": "otro/1"}, {"relajaciones": []}):
            with self.subTest(cambio), self.assertRaises(E.EscaleraError):
                E.validar({**cert, **cambio})

    def test_no_es_una_dispensa_generica(self):
        """(revisión) cada unidad nombrada existe en el plan y necesita de verdad su relajación."""
        casos = {"unidad que no está en el plan": (_escalera(a="11999"), "no está en el plan"),
                 "② en un distrito bajo el techo": (_escalera(a="11002"), "no pasa del techo"),
                 "③ en un municipio dentro de su máximo": (_escalera(b="11003"), "su máximo"),
                 "④ en un municipio sin mixtos de más": (_escalera(c="11001"), "mixto")}
        for nombre, (esc, error) in casos.items():
            with self.subTest(nombre):
                self.t.certificar(esc)
                with self.assertRaisesRegex(E.EscaleraError, error):
                    E.cargar(self.t.cfg)
                with self.assertRaisesRegex(E.EscaleraError, error):  # también al construirlo (M04)
                    E.construir(esc, self.t.m04, "CUSEC", cfg=self.t.cfg)
        self.t.certificar()
        self.assertFalse(E.cargar(self.t.cfg).vacia)

    def test_ligado_al_plan_no_al_fichero(self):
        self.t.certificar()
        # reescribir el zip sin cambiar el plan (p. ej., la normalización de ddd_unit_id) no rompe el certificado
        self.t.escribir_m04()
        self.assertFalse(E.cargar(self.t.cfg).vacia)
        # otro plan: falla cerrado
        self.t.escribir_m04({"1100201002": 2})
        with self.assertRaisesRegex(E.EscaleraError, "otro plan"):
            E.cargar(self.t.cfg)


class Cadena(unittest.TestCase):
    """Criterios (1) y (2) de punta a punta: M05 → M06 → validador."""

    def _territorio(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        return Territorio(Path(td.name))

    def test_mismo_plan_pasa_con_certificado_y_rojo_sin_el(self):
        sin = self._territorio()
        rc, inf, salida = sin.cadena()
        self.assertNotEqual(rc, 0, salida)
        self.assertEqual(inf["estado"], "FAIL")
        self.assertTrue(inf["above_cap"], inf)
        razones = {v["municipality_id"]: v["reasons"] for v in inf["municipality_violations"]}
        self.assertIn("11001", razones)  # ② R-MUN-MIN
        self.assertNotIn("escalera_d268", inf)

        con = self._territorio()
        con.certificar()
        rc, inf, salida = con.cadena()
        self.assertEqual(rc, 0, salida)
        self.assertEqual(inf["estado"], "PASS", inf)
        self.assertEqual(inf["escalera_d268"]["peldaño_2_techo"], ["11001"])
        self.assertEqual(inf["escalera_d268"]["districts_without_cap"], ["1"])
        resumen = (con.raiz / "cache" / "t687_m06_resumen.csv").read_text(encoding="utf-8")
        self.assertIn("population_cap_exempt", resumen.splitlines()[0])
        m05 = json.loads((con.raiz / "cache" / "t687_m05_informe.json").read_text(encoding="utf-8"))
        self.assertEqual(m05["escalera_d268"]["peldaño_4_mixtos"], ["11002", "11003"])
        self.assertEqual(m05["population_baseline_status"], "PASS")

    def test_certificado_con_otras_unidades_da_rojo(self):
        casos = {"② en otro municipio": _escalera(a="11002"), "③ en otro municipio": _escalera(b="11003"),
                 "④ en otro municipio": _escalera(c="11002")}
        for nombre, esc in casos.items():
            with self.subTest(nombre):
                t = self._territorio()
                t.certificar(esc)
                rc, inf, salida = t.cadena()
                self.assertNotEqual(rc, 0, salida)
                if inf is not None:
                    self.assertEqual(inf["estado"], "FAIL")

    def test_certificado_de_otro_plan_da_rojo(self):
        t = self._territorio()
        t.certificar()
        cert = json.loads(E.ruta_certificado(t.m04).read_text(encoding="utf-8"))
        cert["salida_m04"]["plan_sha256"] = "0" * 64
        E.ruta_certificado(t.m04).write_text(json.dumps(cert), encoding="utf-8")
        rc, _, salida = t.cadena()
        self.assertNotEqual(rc, 0)
        self.assertIn("escalera D-268", salida)



class Empaquetado(unittest.TestCase):
    """(revisión) el certificado viaja con la salida M04: checkpoint acumulado, artefactos de la 00 y «Reutilizar»."""

    def test_el_certificado_queda_en_las_carpetas_del_checkpoint(self):
        # P20 empaqueta io.cache.dir e io.runs.dir enteros (cache/ y run/ del artefacto ddd-state-<run>-M0x): el
        # certificado, junto a la salida M04, tiene que caer dentro de una de las dos en todo contrato de producción.
        import os
        from ddd_core.config import load_params_yaml
        vistos, fuera = 0, []
        os.environ.setdefault("DDD_RUN_ID", "t687")
        for params in sorted((ROOT / "motor/territorios").glob("*/config/*.yaml")):
            raw = yaml.safe_load(params.read_text(encoding="utf-8")) or {}
            io = raw.get("io") or {}
            s4 = ((raw.get("modulos") or {}).get("modulo_04_generar_semillas") or {})
            if not ((io.get("cache") or {}).get("dir") and (io.get("runs") or {}).get("dir") and s4.get("out_geojson")):
                continue
            cfg = load_params_yaml(str(params))
            cert = E.ruta_certificado(E.salida_m04(cfg)).resolve()
            dirs = [Path(cfg["io"]["cache"]["dir"]).resolve(), Path(cfg["io"]["runs"]["dir"]).resolve()]
            vistos += 1
            if not any(cert.is_relative_to(d) for d in dirs):
                fuera.append(params.name)
        self.assertGreater(vistos, 0)  # invariante: no depende de cuántos contratos haya hoy
        self.assertEqual(fuera, [])

    def test_p20_empaqueta_y_restaura_las_carpetas_enteras(self):
        wf = (ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8")
        # empaquetado del checkpoint acumulado (M04, M05, M06): todo, sin filtrar por nombre
        self.assertIn('cp -a "$CACHE_DIR/." .ddd-state/out/cache/', wf)
        self.assertIn('cp -a "$RUNS_DIR/." .ddd-state/out/run/', wf)
        # restauración en la etapa siguiente y al «Reutilizar progreso» (mismo paso con el artefacto de otro run)
        self.assertGreaterEqual(wf.count('cp -a .ddd-state/in/cache/. "$CACHE_DIR/"'), 2)
        self.assertGreaterEqual(wf.count('cp -a .ddd-state/in/run/. "$RUNS_DIR/"'), 2)

    def test_checkpoint_derivado_a_m04_conserva_el_certificado(self):
        from herramientas.derivar_checkpoint_acumulado import derive_checkpoint
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "estado"
            cache = st / "cache"
            for d in (cache, st / "run", st / "sources"):
                d.mkdir(parents=True)
            for n in ("x_m01_secciones_poblacion.geojson.zip", "x_m02_adyacencias.json", "x_m03_grafo.json",
                      "x_m04_semillas.geojson.zip", "x_m04_certificado_escalera.json",
                      "x_m05_distritos_optimizados.geojson.zip"):
                (cache / n).write_text("{}", encoding="utf-8")
            (st / "run" / "CHAIN_STATE.json").write_text(json.dumps({"completed_stage": 6}), encoding="utf-8")
            params = Path(td) / "p.yaml"
            params.write_text(yaml.safe_dump({"modulos": {
                "modulo_01_preparar_base_territorial": {"out_geojson": "c/x_m01_secciones_poblacion.geojson.zip"},
                "modulo_02_construir_adyacencias": {"out_json": "c/x_m02_adyacencias.json"},
                "modulo_03_construir_grafo": {"out_graph_json": "c/x_m03_grafo.json"},
                "modulo_04_generar_semillas": {"out_geojson": "c/x_m04_semillas.geojson.zip"},
                "modulo_05_optimizar_distritos": {"out_geojson": "c/x_m05_distritos_optimizados.geojson.zip"}}}),
                encoding="utf-8")
            out = Path(td) / "derivado"
            derive_checkpoint(params=params, state_root=st, output=out, target_stage=4)
            self.assertTrue((out / "cache" / "x_m04_certificado_escalera.json").exists())
            self.assertTrue((out / "cache" / "x_m04_semillas.geojson.zip").exists())
            self.assertFalse((out / "cache" / "x_m05_distritos_optimizados.geojson.zip").exists())


class AdaptadorM04(unittest.TestCase):
    """M04 1.4.0: un plan con solo ②–④ es la salida de M04, con el certificado al lado; con ①, para como antes."""

    def test_peldanos_3_y_4_son_la_salida_con_certificado(self):
        try:
            import geopandas as gpd
            import ortools  # noqa: F401
            from shapely.geometry import box
        except ImportError:
            self.skipTest("sin geopandas u OR-Tools")
        sys.path.insert(0, str(ROOT / "motor/paquetes" / "deslinde" / "src"))
        from deslinde import formacion as F
        from ddd_core import m04_formacion_global as G
        from tests.test_t666b_escalera import _cfg, _formar
        # el caso de test_peldanos_3_y_4_en_orden (T-666b): ③ y ④ en 28002
        secs = [F.Seccion("2800100001", 70, "28", "28001"), F.Seccion("2800200001", 35, "28", "28002"),
                F.Seccion("2800200002", 35, "28", "28002"), F.Seccion("2800300001", 70, "28", "28003")]
        aristas = [(secs[i].id, secs[i + 1].id, 1.0) for i in range(3)]
        cfg0 = _cfg(2, exentos=("28001", "28002", "28003"))
        res = _formar(cfg0, secs, aristas, escalera=True)
        self.assertEqual([(u["peldaño"], u["unidad"]) for u in res.informe["escalera"]], [(3, "28002"), (4, "28002")])
        with tempfile.TemporaryDirectory() as td:
            g = gpd.GeoDataFrame({"CUSEC": [s.id for s in secs], "CPRO": ["28"] * 4,
                                  "CUMUN": [s.municipio for s in secs]},
                                 geometry=[box(i, 0, i + 1, 1) for i in range(4)], crs="EPSG:25830")
            grafo = Path(td) / "g.json"
            grafo.write_text(json.dumps({"nodes": [{"id": s.id, "pop": s.poblacion} for s in secs],
                                         "edges": [{"u": u, "v": v} for u, v, _ in aristas]}), encoding="utf-8")
            out, rp = Path(td) / "x_m04_semillas.geojson.zip", Path(td) / "x_m04_informe.json"
            cfg = {**cfg0, "modulos": {"modulo_04_generar_semillas": {
                "out_geojson": str(out), "out_report": str(rp), "in_graph_json": str(grafo), "id_field": "CUSEC"}}}
            s4 = cfg["modulos"]["modulo_04_generar_semillas"]
            via = G._plan_con_escalera(cfg, s4, g, "CUSEC", res, secs, aristas, {"entrada": "test"}, {},
                                       res.informe["escalera"])
            self.assertEqual(via, "global")
            self.assertTrue(out.exists())
            self.assertFalse((Path(td) / "x_m04_certificado_infactibilidad.json").exists())
            r = E.cargar(cfg)  # ligado al plan escrito
            self.assertEqual((r.techo, r.partir, r.mixtos), (frozenset(), {"28002"}, {"28002"}))
            informe = json.loads(rp.read_text(encoding="utf-8"))
            self.assertEqual(informe["formation"]["escalera_d268"]["certificado"], "x_m04_certificado_escalera.json")
            # cada ejecución de M04 borra antes el certificado: sin él, nada se relaja
            E.ruta_certificado(out).unlink()
            self.assertTrue(E.cargar(cfg).vacia)


if __name__ == "__main__":
    unittest.main()
