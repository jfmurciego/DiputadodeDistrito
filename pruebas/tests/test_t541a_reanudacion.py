"""PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.1 · FECHA: 2026-12-07 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t541a_reanudacion_v1.0.0_20261202.py (fichero nuevo)
CAMBIOS 1.0.1 (T-750, D-293): rutas de la mudanza de la raíz (cambio mecánico y de pruebas; sin cambio de comportamiento).
T-541a (D-262): reanudar por clave y huella. Relanzar sin cambios ejecuta 0 etapas; cambiar un byte de M02 deja M01
saltada y repite M02-M06; fuentes (mismo camino, otro contenido), algoritmo, semilla, GerryChain dinámico y
operacion/requirements.lock invalidan la clave; parámetros con esquema cerrado (defectos de P20, motor2 con su huella) y --fuentes obligatorio; la identidad es la del índice canónico de T-598b; plan en seco de nac43."""
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from herramientas import reanudacion as R

RAIZ = Path(__file__).resolve().parents[2]
FUENTE_A = "a" * 64
FUENTE_B = "b" * 64
# package_sha256 del contrato nac43_2026 (líneas 204 y 281): solo como valor de ejemplo para el plan en seco.
FUENTE_NAC43 = "f36561673844a23192795d1f39b836286a20191131c12bec2a18412c3901ea42"


def _arbol(repo: Path) -> Path:
    """Árbol mínimo: seis módulos, un ddd_core compartido por M04 y M05, y el contrato de `tx` 2026. Devuelve la raíz del
    motor (T-754: `repo/motor`; `operacion/` queda en `repo`, nombre lógico `../operacion/...`)."""
    base = repo / "motor"
    base.mkdir()
    (base / "modulos").mkdir()
    (base / "ddd_core").mkdir()
    (base / "ddd_core" / "comun.py").write_text("X = 1\n", encoding="utf-8")
    for etapa, rel in R.ETAPAS.items():
        cuerpo = f"# {etapa}\n" + ("from ddd_core import comun\n" if etapa in ("M04", "M05") else "")
        (base / rel).write_text(cuerpo, encoding="utf-8")
    (base / "territorios" / "tx" / "config").mkdir(parents=True)
    (base / "ddd_core" / "m05_gerrychain_engine.py").write_text("G = 1\n", encoding="utf-8")
    (repo / "operacion").mkdir()
    (repo / "operacion/requirements.lock").write_text("ortools==9.14.6206\n", encoding="utf-8")
    (base / "territorios" / "tx" / "config" / "tx_2026.yaml").write_text(
        "meta: {territory_id: tx}\nsource: {package_sha256: " + FUENTE_A + "}\n", encoding="utf-8")
    return base


def _acciones(p):
    return [e["accion"] for e in p["etapas"]]


class Reanudacion(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = _arbol(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _plan(self, almacen, **kw):
        kw.setdefault("fuentes", FUENTE_A)
        return R.plan(self.root, "tx", "2026", almacen, **kw)

    def _hacer_todo(self, almacen, **kw):
        for e in self._plan(almacen, **kw)["etapas"]:
            if e["accion"] == R.EJECUTAR:
                almacen.registrar(e["clave"], "0" * 64)

    def test_sin_nada_hecho_ejecuta_las_seis(self):
        p = self._plan(R.AlmacenMemoria())
        self.assertEqual(_acciones(p), ["ejecutar"] * 6)
        self.assertEqual(p["a_ejecutar"], 6)

    def test_relanzar_sin_cambios_salta_todas(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        p = self._plan(almacen)
        self.assertEqual(_acciones(p), ["saltar"] * 6)
        self.assertEqual(p["a_ejecutar"], 0)

    def test_un_byte_en_m02_repite_m02_en_adelante_y_no_m01(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        antes = self._plan(almacen)
        with (self.root / R.ETAPAS["M02"]).open("a", encoding="utf-8") as f:
            f.write("#")
        despues = self._plan(almacen)
        self.assertEqual(_acciones(despues), ["saltar"] + ["ejecutar"] * 5)
        self.assertEqual(despues["etapas"][0]["clave"], antes["etapas"][0]["clave"])
        for a, d in zip(antes["etapas"][1:], despues["etapas"][1:]):
            self.assertNotEqual(a["huella"], d["huella"], a["etapa"])

    def test_cambio_en_ddd_core_de_m04_no_toca_m01_m03(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        (self.root / "ddd_core" / "comun.py").write_text("X = 2\n", encoding="utf-8")
        p = self._plan(almacen)
        self.assertEqual(_acciones(p), ["saltar"] * 3 + ["ejecutar"] * 3)

    def test_etapa_ausente_en_medio_arrastra_las_siguientes(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        m03 = self._plan(almacen)["etapas"][2]["clave"]
        del almacen.hechas[m03]
        self.assertEqual(_acciones(self._plan(almacen)), ["saltar"] * 2 + ["ejecutar"] * 4)

    def test_cambiar_el_contrato_lo_repite_todo(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        with (self.root / "territorios/tx/config/tx_2026.yaml").open("a", encoding="utf-8") as f:
            f.write("# x\n")
        self.assertEqual(_acciones(self._plan(almacen)), ["ejecutar"] * 6)

    def test_fuente_con_otro_contenido_y_misma_ruta_lo_repite_todo(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen, fuentes=FUENTE_A)
        self.assertEqual(self._plan(almacen, fuentes=FUENTE_A)["a_ejecutar"], 0)
        self.assertEqual(_acciones(self._plan(almacen, fuentes=FUENTE_B)), ["ejecutar"] * 6)

    def test_sin_fuentes_falla_y_no_cae_al_contrato(self):
        for malas in ("", None, "inputs/seccionado_2025.zip"):
            with self.assertRaises(ValueError, msg=repr(malas)):
                self._plan(R.AlmacenMemoria(), fuentes=malas)
        with self.assertRaises(TypeError):
            R.plan(self.root, "tx", "2026", R.AlmacenMemoria())

    def test_cambiar_el_algoritmo_de_m05_repite_m05_y_m06(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen, parametros={"M05": {"motor": "m05", "algoritmo": "Canónico"}})
        p = self._plan(almacen, parametros={"M05": {"motor": "m05", "algoritmo": "GerryChain 50"}})
        self.assertEqual(_acciones(p), ["saltar"] * 4 + ["ejecutar"] * 2)

    def test_cambiar_el_motor_repite_m05_y_m06(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen, parametros={"M05": {"motor": "m05"}})
        p = self._plan(almacen, parametros={"M05": {"motor": "motor2"}})
        self.assertEqual(_acciones(p), ["saltar"] * 4 + ["ejecutar"] * 2)

    def test_sin_parametros_distinto_de_parametros_no_por_defecto(self):
        sin = self._plan(R.AlmacenMemoria())
        con = self._plan(R.AlmacenMemoria(), parametros={"M05": {"motor": "m05"}})
        self.assertNotEqual(sin["etapas"][4]["clave"], con["etapas"][4]["clave"])

    def test_omitido_igual_que_por_defecto_declarado(self):
        sin = self._plan(R.AlmacenMemoria())
        con = self._plan(R.AlmacenMemoria(), parametros={"M05": {"algoritmo": "Canónico", "motor": "motor2"}})
        self.assertEqual([e["clave"] for e in sin["etapas"]], [e["clave"] for e in con["etapas"]])
        self.assertEqual(sin["parametros"]["M05"]["algoritmo"], "Canónico")

    def test_parametro_desconocido_falla(self):
        for malos in ({"M09": {"x": 1}}, {"M04": {"semilla": "1"}}, {"M05": {"algoritmoo": "x"}}):
            with self.assertRaises(ValueError, msg=repr(malos)):
                self._plan(R.AlmacenMemoria(), parametros=malos)

    def test_motor2_solo_con_canonico_y_motor_conocido(self):
        for malos in ({"M05": {"algoritmo": "GerryChain 50"}}, {"M05": {"motor": "motor3"}}):
            with self.assertRaises(ValueError, msg=repr(malos)):
                self._plan(R.AlmacenMemoria(), parametros=malos)

    def test_motor2_codigo_y_datos_repiten_m05_y_m06(self):
        (self.root / "ddd_motor2").mkdir()
        (self.root / "ddd_motor2" / "gen.py").write_text("A = 1\n", encoding="utf-8")
        (self.root / "datos" / "composicion").mkdir(parents=True)
        (self.root / "datos" / "composicion" / "tx.csv").write_text("s,d\n1,0\n", encoding="utf-8")
        for cambio in (lambda: (self.root / "ddd_motor2" / "gen.py").write_text("A = 2\n", encoding="utf-8"),
                       lambda: (self.root / "datos" / "composicion" / "tx.csv").write_text("s,d\n1,1\n", encoding="utf-8")):
            almacen = R.AlmacenMemoria()
            self._hacer_todo(almacen)
            m05 = R.AlmacenMemoria(dict(almacen.hechas))
            self._hacer_todo(m05, parametros={"M05": {"motor": "m05"}})
            cambio()
            self.assertEqual(_acciones(self._plan(almacen)), ["saltar"] * 4 + ["ejecutar"] * 2)
            # con el canónico (m05), ddd_motor2 y la composición no entran
            self.assertEqual(self._plan(m05, parametros={"M05": {"motor": "m05"}})["a_ejecutar"], 0)

    def test_parametro_sin_defecto_es_obligatorio(self):
        esquema = dict(R.PARAMETROS)
        try:
            R.PARAMETROS["M04"] = {"x": R.OBLIGATORIO}
            with self.assertRaises(ValueError):
                self._plan(R.AlmacenMemoria())
            self.assertEqual(self._plan(R.AlmacenMemoria(), parametros={"M04": {"x": "1"}})["parametros"]["M04"], {"x": "1"})
        finally:
            R.PARAMETROS.clear()
            R.PARAMETROS.update(esquema)

    def test_gerrychain_dinamico_repite_m05_y_m06(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        (self.root / "ddd_core" / "m05_gerrychain_engine.py").write_text("G = 2\n", encoding="utf-8")
        self.assertEqual(_acciones(self._plan(almacen)), ["saltar"] * 4 + ["ejecutar"] * 2)

    def test_cambiar_requirements_lock_lo_repite_todo(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        (self.root.parent / "operacion/requirements.lock").write_text("ortools==9.15\n", encoding="utf-8")
        self.assertEqual(_acciones(self._plan(almacen)), ["ejecutar"] * 6)

    def test_clave_con_territorio_edicion_contrato_y_etapa(self):
        p = self._plan(R.AlmacenMemoria())
        e = p["etapas"][3]
        self.assertEqual(e["clave"], f"ci-productos/reanudacion/tx/2026/{p['huella_contrato'][:12]}/M04/{e['huella']}.json")
        with self.assertRaises(ValueError):
            R.clave("../x", "2026", p["huella_contrato"], "M01", e["huella"])
        with self.assertRaises(ValueError):
            R.clave("tx", "2026", p["huella_contrato"], "M07", e["huella"])


class DefectosComoP20(unittest.TestCase):
    """Los valores por defecto del esquema son los de p20-distritos.yml (entradas de workflow_call y job `entrada`)."""

    def test_defectos_iguales_que_p20(self):
        import yaml
        texto = (RAIZ / ".github" / "workflows" / "p20-distritos.yml").read_text(encoding="utf-8")
        wf = yaml.safe_load(texto)
        entradas = (wf.get("on") or wf.get(True))["workflow_call"]["inputs"]
        nombres = {"algoritmo": "optimization_algorithm", "motor": "motor",
                   "gerrychain_entrypoint": "gerrychain_entrypoint", "require_unique_hashes": "require_unique_hashes"}
        self.assertEqual(set(R.PARAMETROS["M05"]), set(nombres))
        for nuestro, suyo in nombres.items():
            d = entradas[suyo]["default"]
            self.assertEqual(R.PARAMETROS["M05"][nuestro], str(d).lower() if isinstance(d, bool) else str(d), nuestro)
        self.assertIn('echo "motor=${IN_MOTOR:-' + R.PARAMETROS["M05"]["motor"] + '}"', texto)
        self.assertIn('alg="${IN_OPTIMIZATION_ALGORITHM:-' + R.PARAMETROS["M05"]["algoritmo"] + '}"', texto)
        self.assertIn('== motor2 && "${{ needs.entrada.outputs.optimization_algorithm }}" != "Canónico"', texto)


class IdentidadComoT598b(unittest.TestCase):
    def test_indice_canonico_literal(self):
        # sha256("a") y el sha256 del índice «<sha>  x.txt\n», calculados con `sha256sum` fuera del código.
        sha_a = "ca978112ca1bbdcafac231b39a23dc4da786eff8147c4e72b9807785afee48bb"
        self.assertEqual(R.identidad({"x.txt": sha_a}),
                         "407b370c70674969a42d2e11b68793a480dbcd5f383cf28143a753aa6fe119f8")

    def test_orden_por_bytes_utf8(self):
        self.assertEqual(R.indice({"b": "2", "Á": "3", "a": "1"}), "1  a\n2  b\n3  Á\n")

    def test_igual_que_producto_r2_si_esta(self):
        try:
            from herramientas import producto_r2
        except ImportError:
            self.skipTest("producto_r2 (T-598b, #1205) aún no está en main")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x.txt").write_bytes(b"a")
            (Path(d) / "sub").mkdir()
            (Path(d) / "sub" / "ñ.txt").write_bytes(b"b")
            lineas = {r: R._sha_fichero(Path(d) / r) for r in ("x.txt", "sub/ñ.txt")}
            self.assertEqual(R.identidad(lineas), producto_r2.identidad(Path(d)))


class PlanEnSecoNac43(unittest.TestCase):
    def test_plan_nac43_2026(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(R.main(["plan", "--territorio", "nac43", "--edicion", "2026", "--fuentes", FUENTE_NAC43, "--json"]), 0)
        p = json.loads(out.getvalue())
        self.assertEqual([e["etapa"] for e in p["etapas"]], ["M01", "M02", "M03", "M04", "M05", "M06"])
        pre = f"ci-productos/reanudacion/nac43/2026/{p['huella_contrato'][:12]}/"
        for e in p["etapas"]:
            self.assertTrue(e["clave"].startswith(pre + e["etapa"] + "/"), e["clave"])
        self.assertEqual(p["a_ejecutar"], 6)
        self.assertEqual(p["fuentes"], FUENTE_NAC43)

    def test_plan_nac43_sin_fuentes_falla(self):
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            R.main(["plan", "--territorio", "nac43", "--edicion", "2026"])

    def test_plan_nac43_con_hechas(self):
        out = io.StringIO()
        with redirect_stdout(out):
            R.main(["plan", "--territorio", "nac43", "--edicion", "2026", "--fuentes", FUENTE_NAC43,
                    "--parametro", "M05.motor=m05", "--parametro", "M05.algoritmo=GerryChain 50", "--json"])
        p = json.loads(out.getvalue())
        with tempfile.TemporaryDirectory() as d:
            hechas = Path(d) / "hechas.json"
            hechas.write_text(json.dumps({e["clave"]: "0" * 64 for e in p["etapas"][:3]}), encoding="utf-8")
            r = R.plan(RAIZ / "motor", "nac43", "2026", R.AlmacenFichero(hechas), fuentes=FUENTE_NAC43,
                       parametros={"M05": {"motor": "m05", "algoritmo": "GerryChain 50"}})
        self.assertEqual(_acciones(r), ["saltar"] * 3 + ["ejecutar"] * 3)


if __name__ == "__main__":
    unittest.main()
