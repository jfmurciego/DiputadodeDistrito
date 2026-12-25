"""M-A9GOB-11: las cifras del artículo salen de las fuentes (`cifras.json`), no se escriben a mano.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0 (auditoría 18-12-2026, M-A9GOB-11): fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: (1) `paper.md` cita las mismas cifras que `documentacion/ARTICULO_JOSS/cifras.json` (territorios, distritos, módulos,
  perfil de límites, versiones del lock); (2) `cifras.json` es lo que generaría hoy el repositorio (las exactas, iguales; las de
  tamaño del código, a ≤10 %) y nadie lo editó a mano; (3) territorios y distritos coinciden con fuentes que NO usa la herramienta:
  la `k` de los `nac*` de la política, las filas de `datos/abiertos/nacNN/resultados.csv`, los `M0N_*.md` de documentacion/MODULOS y
  el perfil de límites escrito en POLITICA_K_LIMITES_Y_ESQUEMA.md; (4) controles negativos con textos y raíces sintéticos de valores
  literales: «49 provincial scenarios … 325 districts» cae, una frase vigilada que desaparece cae, un `cifras.json` editado cae.
  No cambia ningún criterio del motor: solo lee. Los textos de impacto, IA y financiación del artículo son del autor.
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import cifras_articulo as C  # noqa: E402

INDEX_SINTETICO = {"territorios": {"nac01": {"n_distritos": 2, "distritos": [{}, {}]},
                                   "nac02": {"n_distritos": 3, "distritos": [{}, {}, {}]},
                                   "nac03": {"n_distritos": 4, "distritos": [{}, {}, {}, {}]}}}
POLITICA_SINTETICA = ("schema: x\ndefaults:\n  population_floor_ratio: 0.80\n  population_cap_ratio: 1.75\n"
                      "  target_tolerance_ratio: 0.12\n  municipality_atomicity_limit_ratio: 1.75\nterritories:\n  nac01:\n    k: 2\n")
CIFRAS_LITERALES = {"exactas": {"territorios": 52, "distritos": 407, "modulos": 8, "limites_perfil_general": "0.80 / 1.75 / 0.12",
                                "gerrychain": "1.0.0", "networkx": "3.6.1"},
                    "aproximadas": {"lineas_codigo_motor": 100000, "tests": 7000, "modulos_de_prueba": 700}}
FRASES_BIEN = ("The repository also publishes open data for 52 provincial scenarios for the 2023 general election, "
               "with 407 districts in total and per-file hashes.")


def raiz_sintetica(destino: Path) -> Path:
    """Árbol mínimo con los ficheros que lee la herramienta; valores esperados escritos a mano en cada prueba."""
    def poner(ruta: str, texto: str) -> None:
        f = destino / ruta
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texto, encoding="utf-8")
    poner("datos/abiertos/INDEX.json", json.dumps(INDEX_SINTETICO))
    poner("motor/modulos/01_a.py", "x = 1\n\ny = 2\n")  # 2 líneas no vacías
    poner("motor/modulos/02_b.py", "z = 3\n")  # 1
    poner("motor/herramientas/h.py", "a = 1\nb = 2\n   \nc = 3\n")  # 3
    poner("motor/territorios/t/excluido.py", "no = 1\n" * 50)  # no cuenta
    poner("motor/inputs/excluido.py", "no = 1\n" * 50)  # no cuenta
    poner("motor/configuracion/politica_generacion_territorial_2025.yaml", POLITICA_SINTETICA)
    poner("operacion/requirements-gerrychain-m05.lock", "# lock\ngerrychain==1.0.0\nnetworkx==3.6.1\nnumpy==2.4.6\n")
    poner("pruebas/tests/test_a.py", "class A:\n    def test_uno(self): pass\n    def test_dos(self): pass\n    def ayuda(self): pass\n")
    poner("pruebas/tests/test_b.py", "class B:\n    def test_tres(self): pass\n")
    poner("pruebas/tests/helper.py", "class C:\n    def test_no_cuenta(self): pass\n")
    return destino


class ArticuloFrenteACifras(unittest.TestCase):
    def test_el_articulo_cita_las_cifras_de_cifras_json(self):
        cifras = json.loads((ROOT / C.CIFRAS).read_text(encoding="utf-8"))
        paper = (ROOT / C.PAPER).read_text(encoding="utf-8")
        self.assertEqual(C.discrepancias(paper, cifras), [])
        citadas = {c for c, _, _ in C.cifras_citadas(paper)}
        self.assertLessEqual({"territorios", "distritos"}, citadas)  # no pasa en vacío: las dos frases vigiladas siguen en el texto

    def test_cifras_json_es_lo_que_generaria_el_repositorio(self):
        guardadas = json.loads((ROOT / C.CIFRAS).read_text(encoding="utf-8"))
        vivas = C.calcular(ROOT)
        self.assertEqual(guardadas["exactas"], vivas["exactas"])
        self.assertEqual(C.desvio_de_aproximadas(guardadas, vivas), [])
        self.assertEqual(C.comprobar(ROOT), [])

    def test_la_herramienta_escribe_los_mismos_bytes_dos_veces(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / "a.json", Path(t) / "b.json"
            C.generar(ROOT, a)
            C.generar(ROOT, b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(json.loads(a.read_text(encoding="utf-8"))["exactas"],
                             json.loads((ROOT / C.CIFRAS).read_text(encoding="utf-8"))["exactas"])


class CifrasFrenteAFuentesIndependientes(unittest.TestCase):
    """Fuentes que la herramienta no lee: la política (`k` de los nac*), los resultados publicados por territorio y los M0N_*.md."""

    @classmethod
    def setUpClass(cls):
        cls.cifras = json.loads((ROOT / C.CIFRAS).read_text(encoding="utf-8"))["exactas"]

    def test_territorios_y_distritos_son_los_k_de_la_politica(self):
        ter = yaml.safe_load((ROOT / C.POLITICA).read_text(encoding="utf-8"))["territories"]
        nac = {k: v["k"] for k, v in ter.items() if k.startswith("nac")}
        self.assertEqual(len(nac), self.cifras["territorios"])
        self.assertEqual(sum(nac.values()), self.cifras["distritos"])
        indice = json.loads((ROOT / C.INDEX).read_text(encoding="utf-8"))["territorios"]
        self.assertEqual({k: v["n_distritos"] for k, v in indice.items()}, nac)

    def test_las_filas_de_resultados_por_territorio_suman_los_distritos(self):
        carpetas = sorted(p for p in (ROOT / "datos/abiertos").glob("nac*") if (p / "resultados.csv").is_file())
        filas = 0
        for p in carpetas:
            with open(p / "resultados.csv", encoding="utf-8", newline="") as f:
                filas += sum(1 for _ in csv.DictReader(f))
        self.assertEqual(len(carpetas), self.cifras["territorios"])
        self.assertEqual(filas, self.cifras["distritos"])

    def test_modulos_son_los_documentados_en_documentacion_modulos(self):
        numeros = {int(p.name[1:3]) for p in (ROOT / "documentacion/MODULOS").glob("M0[1-9]_*.md")}
        self.assertEqual(numeros, set(range(1, self.cifras["modulos"] + 1)))

    def test_el_perfil_de_limites_es_el_escrito_en_la_politica_de_k(self):
        texto = (ROOT / "documentacion/POLITICA_K_LIMITES_Y_ESQUEMA.md").read_text(encoding="utf-8")
        self.assertIn(f"`{self.cifras['limites_perfil_general']}`", texto)


class ControlesNegativos(unittest.TestCase):
    def test_las_cifras_viejas_del_articulo_caen(self):
        viejo = FRASES_BIEN.replace("52 provincial", "49 provincial").replace("407 districts", "325 districts")
        errores = C.discrepancias(viejo, CIFRAS_LITERALES)
        self.assertEqual(len(errores), 2, errores)
        self.assertIn("«49» (territorios) ≠ 52", errores[0])
        self.assertIn("«325» (distritos) ≠ 407", errores[1])
        self.assertEqual(C.discrepancias(FRASES_BIEN, CIFRAS_LITERALES), [])

    def test_las_frases_en_espanol_y_los_separadores_de_miles_tambien_se_comparan(self):
        texto = (FRASES_BIEN + " Datos abiertos con hash para 49 escenarios provinciales y 325 distritos. "
                 "It is organised as seven modules. Limits (general profile 0.80 / 1.75 / 0.15). GerryChain 1.0.1, NetworkX 3.6.1. "
                 "The suite has 7,000 automated tests and 99.999 lines of code.")
        claves = sorted(e.split("(")[1].split(")")[0] for e in C.discrepancias(texto, CIFRAS_LITERALES))
        self.assertEqual(claves, ["distritos", "gerrychain", "limites_perfil_general", "lineas_codigo_motor", "modulos", "territorios"])

    def test_una_frase_vigilada_que_desaparece_cae(self):
        errores = C.discrepancias("A paper with no figures.", CIFRAS_LITERALES)
        self.assertEqual(len(errores), 2)
        self.assertTrue(all("ya no cita" in e for e in errores))

    def test_un_cifras_json_editado_a_mano_cae(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = raiz_sintetica(Path(t))
            (raiz / "documentacion/ARTICULO_JOSS").mkdir(parents=True)
            (raiz / C.PAPER).write_text("with 3 provincial scenarios and 4 districts in total", encoding="utf-8")
            C.generar(raiz)
            self.assertEqual(C.comprobar(raiz), [f"{C.PAPER}:1: «4» (distritos) ≠ 9 de cifras.json"])
            f = raiz / C.CIFRAS
            ok = json.loads(f.read_text(encoding="utf-8"))
            for editar in (lambda c: c["exactas"].__setitem__("territorios", 9),
                           lambda c: c["aproximadas"].__setitem__("tests", 6)):
                malo = json.loads(json.dumps(ok))
                editar(malo)
                f.write_text(C.serializar(malo), encoding="utf-8")
                self.assertTrue(C.comprobar(raiz), "una edición a mano de cifras.json debe fallar")
            f.write_text(C.serializar(ok), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(C.main(["comprobar", "--raiz", str(raiz)]), 1)  # el artículo sintético cita 4 distritos y son 9
            self.assertIn("::error::", err.getvalue())
            (raiz / C.PAPER).write_text("with 3 provincial scenarios and 9 districts in total", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(C.main(["comprobar", "--raiz", str(raiz)]), 0)


class HerramientaConValoresLiterales(unittest.TestCase):
    def test_calcula_los_valores_escritos_a_mano_del_arbol_sintetico(self):
        with tempfile.TemporaryDirectory() as t:
            c = C.calcular(raiz_sintetica(Path(t)))
        self.assertEqual(c["exactas"], {"territorios": 3, "distritos": 9, "modulos": 2, "limites_perfil_general": "0.80 / 1.75 / 0.12",
                                        "gerrychain": "1.0.0", "networkx": "3.6.1"})
        self.assertEqual(c["aproximadas"], {"lineas_codigo_motor": 6, "tests": 3, "modulos_de_prueba": 2})

    def test_un_indice_incoherente_o_unos_modulos_no_contiguos_fallan_en_vez_de_dar_una_cifra(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = raiz_sintetica(Path(t))
            malo = json.loads(json.dumps(INDEX_SINTETICO))
            malo["territorios"]["nac02"]["n_distritos"] = 4  # declara 4 y lista 3
            (raiz / C.INDEX).write_text(json.dumps(malo), encoding="utf-8")
            with self.assertRaisesRegex(C.ErrorCifras, "nac02 declara n_distritos=4 y lista 3"):
                C.calcular(raiz)
            (raiz / C.INDEX).write_text(json.dumps(INDEX_SINTETICO), encoding="utf-8")
            (raiz / "motor/modulos/02_b.py").rename(raiz / "motor/modulos/03_b.py")
            with self.assertRaisesRegex(C.ErrorCifras, "no contigua"):
                C.calcular(raiz)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(C.main(["generar", "--raiz", str(raiz)]), 1)


if __name__ == "__main__":
    unittest.main()
