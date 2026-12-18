#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de la clave de preparación M01-M03 — cierre transitivo de imports y contrato completo (M-A2-20)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: La clave cambia si cambia algo que M01-M03 usan
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: sobre COPIAS del árbol en un directorio temporal (nunca sobre el repositorio): modifica `ddd_core/territorial_validation.py` y exige que
  la clave cambie (con 1.0.x no cambiaba); añade imports nuevos de `ddd_core` y `deslinde` (directos, transitivos, relativos, `import a.b` y dentro
  de una función) a M01-M03 y exige que entren en la clave; comprueba que ni M04/M05 ni un parámetro de M04 que M02 no lee la mueven; y, con un
  subproceso que importa M01-M03 de verdad, que todo fichero de `ddd_core`/`deslinde` que se carga está en el cierre (la verdad la da el intérprete,
  no el AST que usa la herramienta). También fija que la clave es CONSERVADORA a propósito (revisión R3): `validation` y `territory_contract` entran
  enteros, así que `k_districts`, `population_floor_ratio`, `population_cap_ratio` y `province_districts`, que M01-M03 no leen, la mueven, y la
  herramienta lo dice en su docstring.
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A2-19) comprobó que `calcular_clave_preparacion.py` solo hasheaba M01-M03 y `ddd_core/config.py`, no lo demás que
  importan, ni `validation`, `territory_contract` ni `modulo_04`. Los ficheros mínimos esperados son una lista escrita a mano tras leer los imports de
  M01-M03 el 18-12-2026, no la salida de la herramienta.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))
_spec = importlib.util.spec_from_file_location("calcular_clave_preparacion_p33", ROOT / "motor/herramientas/calcular_clave_preparacion.py")
CLAVE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CLAVE)

CONTRATO = ROOT / "motor/ejemplos/soria_2025/contrato_soria_2025.yaml"
# Ficheros que M01-M03 usan, leídos a mano de sus `import` el 18-12-2026 (nombres lógicos bajo motor/). No es la lista completa: es el mínimo.
MINIMO = {
    "modulos/01_preparar_base_territorial.py", "modulos/02_construir_adyacencias.py", "modulos/03_construir_grafo.py",
    "ddd_core/config.py", "ddd_core/territorial_validation.py", "ddd_core/topology_preflight.py", "ddd_core/comarcas.py",
    "ddd_core/lectura_texto.py", "paquetes/deslinde/src/deslinde/entradas.py",
}
NO_ENTRAN = {"modulos/04_generar_semillas.py", "modulos/05_optimizar_distritos.py", "modulos/06_consolidar_distritos.py"}


def _copiar_arbol(destino: Path) -> Path:
    """Copia mínima del motor: los módulos M01-M06, ddd_core, deslinde, la herramienta de huellas y el manifiesto de fuentes."""
    motor = destino / "motor"
    (motor / "modulos").mkdir(parents=True)
    for modulo in sorted((ROOT / "motor/modulos").glob("0[1-6]_*.py")):
        shutil.copy2(modulo, motor / "modulos" / modulo.name)
    shutil.copytree(ROOT / "motor/ddd_core", motor / "ddd_core", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "motor/paquetes/deslinde/src/deslinde", motor / "paquetes/deslinde/src/deslinde", ignore=shutil.ignore_patterns("__pycache__"))
    (motor / "inputs").mkdir()
    shutil.copy2(ROOT / "motor/inputs/MANIFEST.sha256", motor / "inputs/MANIFEST.sha256")
    shutil.copy2(CONTRATO, destino / "contrato.yaml")
    return destino


def _agregar(ruta: Path, texto: str) -> None:
    with ruta.open("a", encoding="utf-8") as fh:
        fh.write(texto)


class ClaveCambiaConLoQueUsaM01M03(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="ddd_test_clave_")
        self.raiz = _copiar_arbol(Path(self._td.name))
        self.motor = self.raiz / "motor"

    def tearDown(self):
        self._td.cleanup()

    def clave(self) -> str:
        return CLAVE.calcular(Path("contrato.yaml"), self.raiz)

    def test_la_clave_es_un_sha256_y_es_estable(self):
        a = self.clave()
        self.assertRegex(a, r"^[0-9a-f]{64}$")
        self.assertEqual(a, self.clave())

    def test_cambiar_territorial_validation_cambia_la_clave(self):
        antes = self.clave()
        _agregar(self.motor / "ddd_core/territorial_validation.py", "\n# cambio de prueba en una copia\n")
        self.assertNotEqual(self.clave(), antes)

    def test_cada_fichero_del_minimo_esta_en_el_cierre_y_su_cambio_mueve_la_clave(self):
        cierre = set(CLAVE.cierre_de_imports(self.raiz))
        self.assertLessEqual(MINIMO, cierre)
        for logico in sorted(MINIMO):
            with self.subTest(fichero=logico):
                antes = self.clave()
                _agregar(self.motor / logico, "\n# cambio de prueba en una copia\n")
                self.assertNotEqual(self.clave(), antes)

    def test_m04_m05_m06_no_mueven_la_clave(self):
        antes = self.clave()
        self.assertTrue(NO_ENTRAN.isdisjoint(CLAVE.cierre_de_imports(self.raiz)))
        for logico in sorted(NO_ENTRAN):
            _agregar(self.motor / logico, "\n# cambio de prueba en una copia\n")
        _agregar(self.motor / "ddd_core/m04_seed_engine.py", "\n# cambio de prueba en una copia\n")
        self.assertEqual(self.clave(), antes)

    def test_un_import_nuevo_de_ddd_core_en_m03_entra_en_la_clave(self):
        (self.motor / "ddd_core/auxiliar_nuevo.py").write_text("VALOR = 1\n", encoding="utf-8")
        _agregar(self.motor / "modulos/03_construir_grafo.py", "\nfrom ddd_core.auxiliar_nuevo import VALOR  # noqa: E402\n")
        self.assertIn("ddd_core/auxiliar_nuevo.py", CLAVE.cierre_de_imports(self.raiz))
        antes = self.clave()
        (self.motor / "ddd_core/auxiliar_nuevo.py").write_text("VALOR = 2\n", encoding="utf-8")
        self.assertNotEqual(self.clave(), antes)

    def test_imports_transitivos_relativos_de_paquete_y_dentro_de_una_funcion_entran(self):
        (self.motor / "ddd_core/hermano_nuevo.py").write_text("VALOR = 1\n", encoding="utf-8")
        (self.motor / "ddd_core/tercero_nuevo.py").write_text("VALOR = 1\n", encoding="utf-8")
        _agregar(self.motor / "ddd_core/lectura_texto.py", "\nfrom . import hermano_nuevo  # noqa: E402\n")  # relativo
        _agregar(self.motor / "ddd_core/hermano_nuevo.py", "import ddd_core.tercero_nuevo\n")  # `import a.b`, a dos saltos de M01
        _agregar(self.motor / "modulos/02_construir_adyacencias.py", "\ndef _perezoso():\n    from deslinde import tablas\n    return tablas\n")
        cierre = set(CLAVE.cierre_de_imports(self.raiz))
        self.assertLessEqual({"ddd_core/hermano_nuevo.py", "ddd_core/tercero_nuevo.py", "paquetes/deslinde/src/deslinde/tablas.py"}, cierre)
        for logico in ("ddd_core/tercero_nuevo.py", "paquetes/deslinde/src/deslinde/tablas.py"):
            with self.subTest(fichero=logico):
                antes = self.clave()
                _agregar(self.motor / logico, "\n# cambio de prueba en una copia\n")
                self.assertNotEqual(self.clave(), antes)

    def test_un_import_que_no_existe_para_con_un_codigo(self):
        _agregar(self.motor / "modulos/01_preparar_base_territorial.py", "\nfrom ddd_core.no_existe import algo  # noqa: E402\n")
        with self.assertRaisesRegex(SystemExit, "IMPORT_NO_RESUELTO"):
            CLAVE.cierre_de_imports(self.raiz)

    def test_una_biblioteca_externa_no_entra(self):
        cierre = CLAVE.cierre_de_imports(self.raiz)
        self.assertEqual([x for x in cierre if not x.startswith(("modulos/", "ddd_core/", "paquetes/deslinde/"))], [])


class ClaveCambiaConElContrato(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = yaml.safe_load(CONTRATO.read_text(encoding="utf-8"))
        cls.base["modulos"]["modulo_04_generar_semillas"] = {"province_field": "CPRO", "seed": 1, "hard_partition_lookup": None}
        cls.base["modulos"]["modulo_05_optimizar_distritos"] = {"seed": 1}

    def clave(self, cfg) -> str:
        with tempfile.TemporaryDirectory(prefix="ddd_test_clave_cfg_") as td:
            (Path(td) / "c.yaml").write_text(yaml.safe_dump(cfg, sort_keys=True, allow_unicode=True), encoding="utf-8")
            return CLAVE.calcular(Path(td) / "c.yaml", ROOT)  # ruta absoluta del contrato; el código es el del repositorio

    def variante(self, ruta: str, valor):
        cfg = copy.deepcopy(self.base)
        destino = cfg
        *camino, ultimo = ruta.split(".")
        for c in camino:
            destino = destino.setdefault(c, {})
        destino[ultimo] = valor
        return cfg

    def test_lo_que_leen_m01_m03_mueve_la_clave(self):
        referencia = self.clave(self.base)
        for ruta, valor in (
            ("validation.require_one_graph_component_per_province", True),
            ("validation.audit_graph_components", False),
            ("territory_contract.topology_mode", "archipelago"),
            ("modulos.modulo_04_generar_semillas.province_field", "REGION"),
            ("modulos.modulo_04_generar_semillas.hard_partition_lookup", "x.json"),
            ("meta.source_population_year", 2024),
            ("meta.contract_level", "otro"),
            ("resolved_source_contract.runtime.population_field", "POP_2025"),
            ("modulos.modulo_02_construir_adyacencias.min_shared_border_m", 2.0),
        ):
            with self.subTest(campo=ruta):
                self.assertNotEqual(self.clave(self.variante(ruta, valor)), referencia)

    def test_lo_que_no_leen_m01_m03_no_mueve_la_clave(self):
        referencia = self.clave(self.base)
        for ruta, valor in (
            ("modulos.modulo_04_generar_semillas.seed", 99),
            ("modulos.modulo_05_optimizar_distritos.seed", 99),
            ("modulos.modulo_06_consolidar_distritos", {"x": 1}),
            ("autorizacion", "otra"),
        ):
            with self.subTest(campo=ruta):
                self.assertEqual(self.clave(self.variante(ruta, valor)), referencia)

    def test_la_clave_es_conservadora_a_proposito_y_la_herramienta_lo_dice(self):
        # Revisión R3: `validation` y `territory_contract` entran ENTEROS, así que la clave se mueve con claves que M01-M03 no leen. Es la decisión
        # documentada en la herramienta (invalidar de más es seguro; una lista de claves leídas se queda obsoleta en silencio), no un fallo. Esta
        # prueba fija las tres cosas: la docstring lo dice, esas claves no las nombra ningún módulo de M01-M03 y aun así mueven la clave.
        doc = CLAVE.__doc__ or ""
        self.assertIn("CLAVE CONSERVADORA A PROPÓSITO", doc)
        textos = {entrada: (ROOT / "motor" / entrada).read_text(encoding="utf-8") for entrada in CLAVE.ENTRADAS}
        referencia = self.clave(self.base)
        for ruta, valor in (
            ("territory_contract.k_districts", 99),
            ("territory_contract.population_floor_ratio", 0.5),
            ("territory_contract.population_cap_ratio", 9.0),
            ("validation.province_districts", {"42": 99}),
        ):
            nombre = ruta.rsplit(".", 1)[1]
            with self.subTest(campo=ruta):
                self.assertIn(nombre, doc)  # la herramienta avisa de que esta clave mueve la clave sin que M01-M03 la lean
                self.assertEqual([entrada for entrada, texto in textos.items() if nombre in texto], [])  # ni M01, ni M02, ni M03 la nombran
                self.assertNotEqual(self.clave(self.variante(ruta, valor)), referencia)

    def test_un_valor_de_fecha_del_yaml_no_rompe_la_clave(self):
        cfg = self.variante("validation.decision_date", "2026-12-18")
        texto = yaml.safe_dump(cfg, allow_unicode=True).replace("'2026-12-18'", "2026-12-18")  # fecha YAML sin comillas: datetime.date
        with tempfile.TemporaryDirectory(prefix="ddd_test_clave_fecha_") as td:
            (Path(td) / "c.yaml").write_text(texto, encoding="utf-8")
            self.assertRegex(CLAVE.calcular(Path(td) / "c.yaml", ROOT), r"^[0-9a-f]{64}$")

    def test_todos_los_contratos_vigentes_dan_una_clave(self):
        contratos = sorted((ROOT / "motor/territorios").glob("*/config/*_2025.yaml"))
        self.assertGreater(len(contratos), 50)
        cierre = CLAVE.ficheros_de_la_clave(ROOT)
        self.assertIn("ddd_core/territorial_validation.py", cierre)
        claves = set()
        for contrato in contratos[:25] + contratos[-5:]:
            claves.add(CLAVE.calcular(contrato.relative_to(ROOT), ROOT))
        self.assertGreater(len(claves), 20)  # contratos distintos, claves distintas


class CierreFrenteAlInterprete(unittest.TestCase):
    """La comprobación independiente: lo que Python carga al importar M01-M03 no puede quedar fuera del cierre que calcula la herramienta."""

    def test_todo_fichero_cargado_de_ddd_core_o_deslinde_esta_en_el_cierre(self):
        codigo = (
            "import importlib.util, json, sys\n"
            "from pathlib import Path\n"
            f"raiz = Path({str(ROOT)!r})\n"
            "sys.path.insert(0, str(raiz / 'motor'))\n"
            "sys.dont_write_bytecode = True\n"
            "for n, f in (('m1', '01_preparar_base_territorial.py'), ('m2', '02_construir_adyacencias.py'), ('m3', '03_construir_grafo.py')):\n"
            "    s = importlib.util.spec_from_file_location(n, raiz / 'motor' / 'modulos' / f)\n"
            "    s.loader.exec_module(importlib.util.module_from_spec(s))\n"
            "motor = (raiz / 'motor').resolve()\n"
            "cargados = sorted({Path(m.__file__).resolve().relative_to(motor).as_posix() for m in list(sys.modules.values())\n"
            "                   if getattr(m, '__file__', None) and Path(m.__file__).resolve().is_relative_to(motor)})\n"
            "print(json.dumps(cargados))\n"
        )
        p = subprocess.run([sys.executable, "-I", "-c", codigo], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stderr)
        cargados = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertTrue(any(x.startswith("ddd_core/") for x in cargados) and any("deslinde" in x for x in cargados), cargados)  # control: de verdad se cargaron
        cierre = set(CLAVE.cierre_de_imports(ROOT))
        sin_cubrir = [x for x in cargados if not x.startswith("modulos/") and x not in cierre]
        self.assertEqual(sin_cubrir, [], "M01-M03 cargan ficheros del motor que la clave de preparación no hashea")

    def test_la_linea_de_ordenes_imprime_la_clave_y_el_cierre(self):
        clave = subprocess.run([sys.executable, "-I", str(ROOT / "motor/herramientas/calcular_clave_preparacion.py"), "--params",
                                "motor/ejemplos/soria_2025/contrato_soria_2025.yaml"], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        self.assertEqual(clave.returncode, 0, clave.stderr)
        self.assertRegex(clave.stdout.strip(), r"^[0-9a-f]{64}$")
        self.assertEqual(clave.stdout.strip(), CLAVE.calcular(Path("motor/ejemplos/soria_2025/contrato_soria_2025.yaml"), ROOT))
        lista = subprocess.run([sys.executable, "-I", str(ROOT / "motor/herramientas/calcular_clave_preparacion.py"), "--ficheros"],
                               capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        self.assertEqual(lista.returncode, 0, lista.stderr)
        self.assertIn("ddd_core/territorial_validation.py", lista.stdout.splitlines())
        self.assertIn("inputs/MANIFEST.sha256", lista.stdout.splitlines())


if __name__ == "__main__":
    unittest.main()
