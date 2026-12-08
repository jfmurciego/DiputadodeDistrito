"""T-105: Gestor de Campañas 2.0 (D-22), entradas en español → plan en seco; lo no disponible falla al planificar.

VERSIÓN: 1.0.2 · FECHA: 2026-11-12
CAMBIOS: 1.0.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.0.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR: archivo/legacy/tests/test_gestor_campanas_2_v1.0.0_20261112.py
Valores esperados de fuentes independientes: provincias por comunidad del INE (Aragón 22, 44, 50) y los 49 gemelos
del mapa de 350 de T-102 (sin Baleares, Las Palmas ni Santa Cruz de Tenerife).
"""
import json
import subprocess
import sys
import unittest

import yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import gestor_campanas_2 as g  # noqa: E402
import legislatura_vigente as lv  # noqa: E402

BASE = {"eleccion": "legislatura vigente", "tipo": "nacional", "territorios": "todos",
        "inicio": "reutilizar progreso", "publicar": "no", "ensemble": "ninguno", "mapa": "407"}


def ids(**kw):
    return g.resolve({**BASE, **kw}, ROOT)["ids"]


class Seleccion(unittest.TestCase):
    def test_todo_el_congreso(self):
        self.assertEqual(len(ids()), 52)

    def test_una_comunidad_da_sus_provincias(self):
        self.assertEqual(ids(territorios="Aragón"), ["nac22", "nac44", "nac50"])

    def test_lista_por_nombre_codigo_y_matricula(self):
        self.assertEqual(ids(territorios="HU, 42, Vizcaya"), ["nac22", "nac42", "nac48"])

    def test_autonomico_por_nombre_y_codigo(self):
        self.assertEqual(ids(tipo="autonómico", territorios="Galicia,13"), ["aut12", "aut13"])
        self.assertEqual(len(ids(tipo="autonómico")), 19)

    def test_mapa_350(self):
        self.assertEqual(len(ids(mapa="350")), 49)
        self.assertEqual(ids(mapa="350", territorios="Soria"), ["congreso350_soria"])
        with self.assertRaisesRegex(g.NoDisponible, "islas"):
            ids(mapa="350", territorios="Canarias")

    def test_relevo_con_ids_exactos_y_auto(self):
        r = g.resolve({**BASE, "mapa": "350", "inicio": "desde el principio",
                       "territorios": "congreso350_soria@auto,congreso350_teruel"}, ROOT)
        self.assertEqual(r["inicio"], {"congreso350_soria": "auto", "congreso350_teruel": "desde_el_principio"})

    def test_parte_desconocida(self):
        with self.assertRaisesRegex(g.lv.GestorError, "Narnia"):
            ids(territorios="Narnia")


class NoDisponible(unittest.TestCase):
    def test_historico_ensemble_25_y_350(self):
        casos = [({"eleccion": "histórico: generales 2016", "tipo": "autonómico"}, "nacional"), ({"ensemble": "25"}, "D-138"),
                 ({"mapa": "350", "publicar": "sí"}, "D-18"), ({"mapa": "350", "tipo": "autonómico"}, "nacional"),
                 ({"ensemble": "10"}, "D-138")]
        for kw, msg in casos:
            with self.subTest(kw=kw), self.assertRaisesRegex(g.NoDisponible, msg):
                g.resolve({**BASE, **kw}, ROOT)

    def test_ensemble_retirado(self):  # T-377 (D-138): sin P28, el 10 tampoco existe aunque hubiera configuración
        with self.assertRaisesRegex(g.NoDisponible, "D-138"):
            g.resolve({**BASE, "ensemble": "10", "territorios": "Salamanca"}, ROOT)
        self.assertNotIn("ensemble", g.resolve({**BASE, "territorios": "Salamanca"}, ROOT))

    def test_cli_falla_sin_lanzar(self):
        p = subprocess.run([sys.executable, "motor/herramientas/gestor_campanas_2.py", "plan", "--sin-api",
                            *[f"--{k}={v}" for k, v in {**BASE, "ensemble": "25"}.items()],
                            "--salida", "/dev/null"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("::error::Los ensembles (P28 Alternativas) se retiraron (D-138)", p.stderr)


class Workflow(unittest.TestCase):
    def test_sin_claves_duplicadas(self):
        """PyYAML se queda con la última clave repetida; GitHub rechaza el fichero (run sin jobs)."""
        import yaml

        class Estricto(yaml.SafeLoader):
            pass

        def mapping(loader, node):
            keys = [loader.construct_object(k) for k, _ in node.value]
            dup = {k for k in keys if keys.count(k) > 1}
            if dup:
                raise AssertionError(f"claves duplicadas en línea {node.start_mark.line + 1}: {dup}")
            return loader.construct_mapping(node)

        Estricto.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
        # T-591a-2: el Gestor se retira; la regla vale para todos los workflows vivos (la P00 incluida).
        for wf in sorted((ROOT / ".github/workflows").glob("*.yml")):
            with self.subTest(workflow=wf.name):
                yaml.load(wf.read_text(encoding="utf-8"), Loader=Estricto)


class Plan(unittest.TestCase):
    def test_plan_en_seco_muestra_entradas_y_cadena(self):
        # T-594: con la elección de 2023 (registro congelado), igual que antes; con la viva (2026, datos oficiales
        # pendientes), el Gestor solo ofrece rehacer los mapas y sin publicar aunque se pida.
        import tempfile
        from tests.test_t568_vigente_2026 import raiz_2023
        with tempfile.TemporaryDirectory() as td:
            plan = g.build({**BASE, "territorios": "Huesca", "inicio": "desde el principio", "publicar": "sí"}, {}, raiz_2023(Path(td)))
        self.assertEqual([(r["territory_id"], r["accion"], r["publicar"]) for r in plan["territorios"]],
                         [("nac22", "desde_el_principio", True)])
        md = g.markdown(plan, True)
        self.assertIn("SOLO PLAN (no se lanza nada)", md)
        self.assertIn("5) Publicar: sí", md)
        json.dumps(plan)  # el plan viaja como JSON al paso de lanzamiento
        vivo = g.build({**BASE, "territorios": "Huesca", "inicio": "desde el principio", "publicar": "sí"}, {}, ROOT)
        self.assertEqual([(r["territory_id"], r["accion"], r["publicar"]) for r in vivo["territorios"]],
                         [("nac22", "solo_mapas", False)])


class CampanaCompleta(unittest.TestCase):
    """T-130: una orden = vigente (nacional y/o autonómica) + histórico de las cinco generales, en seco."""
    C = {**BASE, "eleccion": "campaña completa", "tipo": "nacional y autonómico", "territorios": "todos"}

    def test_una_orden_planifica_todo(self):
        plan = g.build(self.C, {}, ROOT)
        # 52 provincias + 19 comunidades (INE/Constitución) y 5 elecciones × 52 provincias.
        self.assertEqual(len(plan["territorios"]), 52 + 19)
        h = plan["historico"]
        gen = [r for r in h["include"] if r["tipo"] == "general"]
        om_gen = [k for k in h["omitidos"] if not k.startswith("autonomicas:")]
        self.assertEqual(len(gen) + len(om_gen), 5 * 52)
        self.assertEqual({r["clave"] for r in gen}, {"201111", "201512", "201606", "201904", "201911"})
        self.assertEqual(plan["pendiente"], [])

    def test_historico_autonomico_con_el_calendario_de_cada_comunidad(self):
        h = g.build(self.C, {}, ROOT)["historico"]
        aut = {r["territorio"]: r["elecciones"] for r in h["include"] if r["tipo"] == "autonomico"}
        # Fechas del calendario con fuente y sha256 (sin la vigente de cada comunidad).
        self.assertEqual(aut["aut12"], ["201210", "201609", "202007"])
        self.assertEqual(aut["aut13"], ["201105", "201505", "201905", "202105"])
        self.assertEqual(aut["aut07"], ["201105", "201505", "201905", "202202"])

    def test_solo_nacional_no_trae_autonomico_y_solo_autonomico_no_trae_generales(self):
        nac = g.build({**self.C, "tipo": "nacional"}, {}, ROOT)["historico"]["include"]
        self.assertEqual({r["tipo"] for r in nac}, {"general"})
        aut = g.build({**self.C, "tipo": "autonómico"}, {}, ROOT)["historico"]["include"]
        self.assertEqual({r["tipo"] for r in aut}, {"autonomico"})

    def test_rechazos(self):
        casos = [({"ensemble": "25"}, "D-138"), ({"mapa": "350"}, "407"),
                 ({"territorios": "Aragón"}, "todos"),
                 ({"eleccion": "legislatura vigente"}, "campaña completa")]
        for kw, msg in casos:
            with self.subTest(kw=kw), self.assertRaisesRegex(g.NoDisponible if msg != "todos" else lv.GestorError, msg):
                g.resolve({**self.C, **kw}, ROOT)

    def test_workflow_matriz_con_clave_y_tope_de_256(self):
        # T-591a-2: el histórico pasa del Gestor a «P00 Campaña» (p00-campana.yml, T-591a-1).
        wf = yaml.safe_load((ROOT / ".github/workflows/p00-campana.yml").read_text(encoding="utf-8"))
        for job in ("historico_prueba", "historico", "historico_2"):
            self.assertIn("matrix.clave", json.dumps(wf["jobs"][job]["steps"]), job)
        plan_step = json.dumps(wf["jobs"]["historico_plan"]["steps"], ensure_ascii=False)
        self.assertIn("0:250", plan_step)  # tope de 256 por matriz
        self.assertIn("250:", plan_step)
        # «historico_autonomico.py ejecutar» (campaña completa del Gestor): función retirada, sin uso en 30 días (T-591a-2).


class PlanSoloConPyYAML(unittest.TestCase):
    """T-134 (run 42705439861): el job «Legislatura vigente» solo instala PyYAML; planificar no puede importar shapely."""
    BLOQUEO = ("import sys\nfor m in ('shapely', 'geopandas', 'pandas', 'numpy', 'pyproj', 'networkx', 'gerrychain'):\n"
               "    sys.modules[m] = None\nsys.argv = ['gestor_campanas_2.py'] + sys.argv[1:]\n"
               "sys.path.insert(0, 'motor/herramientas')\nimport gestor_campanas_2 as g\nraise SystemExit(g.main())\n")

    def plan(self, *args):
        return subprocess.run([sys.executable, "-c", self.BLOQUEO, "plan", "--sin-api", *args], cwd=ROOT,
                              capture_output=True, text=True)

    def test_plan_vigente_sin_shapely(self):
        r = self.plan("--eleccion=legislatura vigente", "--tipo=nacional", "--territorios=todos",
                      "--inicio=reutilizar progreso", "--publicar=no", "--ensemble=ninguno", "--mapa=407",
                      "--salida=/dev/null")
        self.assertEqual(r.returncode, 0, r.stderr[-800:])

    def test_plan_campana_completa_con_historico_autonomico_sin_shapely(self):
        r = self.plan("--eleccion=campaña completa", "--tipo=nacional y autonómico", "--territorios=todos",
                      "--inicio=reutilizar progreso", "--publicar=no", "--ensemble=ninguno", "--mapa=407",
                      "--salida=/dev/null")
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("autonómicas desde 2011", r.stdout)


if __name__ == "__main__":
    unittest.main()
