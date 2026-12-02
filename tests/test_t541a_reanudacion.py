"""PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
T-541a (D-262): reanudar por clave y huella. Relanzar sin cambios ejecuta 0 etapas; cambiar un byte de M02 deja M01
saltada y repite M02-M06; fuentes (mismo camino, otro contenido), algoritmo, semilla, GerryChain dinámico y
requirements.lock invalidan la clave; la identidad es la del índice canónico de T-598b; plan en seco de nac43."""
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from herramientas import reanudacion as R

RAIZ = Path(__file__).resolve().parents[1]
FUENTE_A = "a" * 64
FUENTE_B = "b" * 64


def _arbol(base: Path) -> Path:
    """Árbol mínimo: seis módulos, un ddd_core compartido por M04 y M05, y el contrato de `tx` 2026."""
    (base / "modulos").mkdir()
    (base / "ddd_core").mkdir()
    (base / "ddd_core" / "comun.py").write_text("X = 1\n", encoding="utf-8")
    for etapa, rel in R.ETAPAS.items():
        cuerpo = f"# {etapa}\n" + ("from ddd_core import comun\n" if etapa in ("M04", "M05") else "")
        (base / rel).write_text(cuerpo, encoding="utf-8")
    (base / "territorios" / "tx" / "config").mkdir(parents=True)
    (base / "ddd_core" / "m05_gerrychain_engine.py").write_text("G = 1\n", encoding="utf-8")
    (base / "requirements.lock").write_text("ortools==9.14.6206\n", encoding="utf-8")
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

    def _hacer_todo(self, almacen, **kw):
        for e in R.plan(self.root, "tx", "2026", almacen, **kw)["etapas"]:
            if e["accion"] == R.EJECUTAR:
                almacen.registrar(e["clave"], "0" * 64)

    def test_sin_nada_hecho_ejecuta_las_seis(self):
        p = R.plan(self.root, "tx", "2026", R.AlmacenMemoria())
        self.assertEqual(_acciones(p), ["ejecutar"] * 6)
        self.assertEqual(p["a_ejecutar"], 6)

    def test_relanzar_sin_cambios_salta_todas(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        p = R.plan(self.root, "tx", "2026", almacen)
        self.assertEqual(_acciones(p), ["saltar"] * 6)
        self.assertEqual(p["a_ejecutar"], 0)

    def test_un_byte_en_m02_repite_m02_en_adelante_y_no_m01(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        antes = R.plan(self.root, "tx", "2026", almacen)
        with (self.root / R.ETAPAS["M02"]).open("a", encoding="utf-8") as f:
            f.write("#")
        despues = R.plan(self.root, "tx", "2026", almacen)
        self.assertEqual(_acciones(despues), ["saltar"] + ["ejecutar"] * 5)
        self.assertEqual(despues["etapas"][0]["clave"], antes["etapas"][0]["clave"])
        for a, d in zip(antes["etapas"][1:], despues["etapas"][1:]):
            self.assertNotEqual(a["huella"], d["huella"], a["etapa"])

    def test_cambio_en_ddd_core_de_m04_no_toca_m01_m03(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        (self.root / "ddd_core" / "comun.py").write_text("X = 2\n", encoding="utf-8")
        p = R.plan(self.root, "tx", "2026", almacen)
        self.assertEqual(_acciones(p), ["saltar"] * 3 + ["ejecutar"] * 3)

    def test_etapa_ausente_en_medio_arrastra_las_siguientes(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        m03 = R.plan(self.root, "tx", "2026", almacen)["etapas"][2]["clave"]
        del almacen.hechas[m03]
        self.assertEqual(_acciones(R.plan(self.root, "tx", "2026", almacen)), ["saltar"] * 2 + ["ejecutar"] * 4)

    def test_cambiar_el_contrato_lo_repite_todo(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        with (self.root / "territorios/tx/config/tx_2026.yaml").open("a", encoding="utf-8") as f:
            f.write("# x\n")
        self.assertEqual(_acciones(R.plan(self.root, "tx", "2026", almacen)), ["ejecutar"] * 6)

    def test_fuente_con_otro_contenido_y_misma_ruta_lo_repite_todo(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen, fuentes=FUENTE_A)
        self.assertEqual(R.plan(self.root, "tx", "2026", almacen, fuentes=FUENTE_A)["a_ejecutar"], 0)
        self.assertEqual(_acciones(R.plan(self.root, "tx", "2026", almacen, fuentes=FUENTE_B)), ["ejecutar"] * 6)

    def test_sin_fuentes_toma_las_del_contrato_y_falla_si_no_son_sha(self):
        self.assertEqual(R.plan(self.root, "tx", "2026", R.AlmacenMemoria())["fuentes"], FUENTE_A)
        with self.assertRaises(ValueError):
            R.plan(self.root, "tx", "2026", R.AlmacenMemoria(), fuentes="inputs/seccionado_2025.zip")

    def test_cambiar_el_algoritmo_de_m05_repite_m05_y_m06(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen, parametros={"M05": {"algoritmo": "canonico"}})
        p = R.plan(self.root, "tx", "2026", almacen, parametros={"M05": {"algoritmo": "gerrychain"}})
        self.assertEqual(_acciones(p), ["saltar"] * 4 + ["ejecutar"] * 2)

    def test_cambiar_la_semilla_de_m04_repite_m04_en_adelante(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen, parametros={"M04": {"semilla": "12345"}})
        p = R.plan(self.root, "tx", "2026", almacen, parametros={"M04": {"semilla": "12346"}})
        self.assertEqual(_acciones(p), ["saltar"] * 3 + ["ejecutar"] * 3)

    def test_parametro_de_etapa_desconocida_falla(self):
        with self.assertRaises(ValueError):
            R.plan(self.root, "tx", "2026", R.AlmacenMemoria(), parametros={"M09": {"x": 1}})

    def test_gerrychain_dinamico_repite_m05_y_m06(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        (self.root / "ddd_core" / "m05_gerrychain_engine.py").write_text("G = 2\n", encoding="utf-8")
        self.assertEqual(_acciones(R.plan(self.root, "tx", "2026", almacen)), ["saltar"] * 4 + ["ejecutar"] * 2)

    def test_cambiar_requirements_lock_lo_repite_todo(self):
        almacen = R.AlmacenMemoria()
        self._hacer_todo(almacen)
        (self.root / "requirements.lock").write_text("ortools==9.15\n", encoding="utf-8")
        self.assertEqual(_acciones(R.plan(self.root, "tx", "2026", almacen)), ["ejecutar"] * 6)

    def test_clave_con_territorio_edicion_contrato_y_etapa(self):
        p = R.plan(self.root, "tx", "2026", R.AlmacenMemoria())
        e = p["etapas"][3]
        self.assertEqual(e["clave"], f"ci-productos/reanudacion/tx/2026/{p['huella_contrato'][:12]}/M04/{e['huella']}.json")
        with self.assertRaises(ValueError):
            R.clave("../x", "2026", p["huella_contrato"], "M01", e["huella"])
        with self.assertRaises(ValueError):
            R.clave("tx", "2026", p["huella_contrato"], "M07", e["huella"])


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
            self.assertEqual(R.main(["plan", "--territorio", "nac43", "--edicion", "2026", "--json"]), 0)
        p = json.loads(out.getvalue())
        self.assertEqual([e["etapa"] for e in p["etapas"]], ["M01", "M02", "M03", "M04", "M05", "M06"])
        pre = f"ci-productos/reanudacion/nac43/2026/{p['huella_contrato'][:12]}/"
        for e in p["etapas"]:
            self.assertTrue(e["clave"].startswith(pre + e["etapa"] + "/"), e["clave"])
        self.assertEqual(p["a_ejecutar"], 6)
        # package_sha256 del contrato nac43_2026 (líneas 204 y 281 del YAML).
        self.assertEqual(p["fuentes"], "f36561673844a23192795d1f39b836286a20191131c12bec2a18412c3901ea42")

    def test_plan_nac43_con_hechas(self):
        out = io.StringIO()
        with redirect_stdout(out):
            R.main(["plan", "--territorio", "nac43", "--edicion", "2026", "--parametro", "M05.algoritmo=canonico", "--json"])
        p = json.loads(out.getvalue())
        with tempfile.TemporaryDirectory() as d:
            hechas = Path(d) / "hechas.json"
            hechas.write_text(json.dumps({e["clave"]: "0" * 64 for e in p["etapas"][:3]}), encoding="utf-8")
            r = R.plan(RAIZ, "nac43", "2026", R.AlmacenFichero(hechas), parametros={"M05": {"algoritmo": "canonico"}})
        self.assertEqual(_acciones(r), ["saltar"] * 3 + ["ejecutar"] * 3)


if __name__ == "__main__":
    unittest.main()
