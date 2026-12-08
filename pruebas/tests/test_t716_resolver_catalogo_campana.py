"""PROYECTO: Diputado de Distrito
PRUEBA: T-716, «Resolver territorio, edición y recorrido necesario» (P20, ruta «generar») lee el catálogo de la campaña.
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t716_resolver_catalogo_campana_v1.0.0_20261207.py
FECHA: 2026-12-07
ANTERIOR (1.0.0): ninguna (fichero nuevo)
MOTIVO: ensayo de cadena de T-715. El paso leía el catálogo de main (`resolve --mode generation`, que exige generación
  habilitada o producto previo): un territorio sin producto previo y no habilitado en main (pendiente o sin preparar)
  paraba con «No existe opción generation única» antes de llegar a la puerta de T-698, que sí lee el estado de la campaña.
QUÉ HACE: la plantilla de T-698 (git real, `gh` de prueba, almacén de campaña en disco, bloques `run:` REALES con
  `bash -eo pipefail`) con la cadena real P11 → P11 PENDING → P24 por territorio y, a continuación, el paso real:
    - `ReproduceElFalloReal`: el paso de la 1.0.14 (archivo/legacy/workflows/p20-distritos_v1.0.15_20261204.yml) cae en «pendiente»
      y «sin_preparar» con el mensaje del ensayo de T-715; el de la 1.0.15 pasa y llega a la puerta de T-698 (real, verde).
    - `LasCincuentaYDosProvincias`: el número real de provincias (los 52 ids `nacNN` del catálogo vivo, solo identidad),
      en estados de main mezclados y UNA P00; el territorio llega como nombre, como en la P00.
    - `FueraDeCampanaNoCambia`: sin campaña, la 1.0.15 y la 1.0.14 dan la misma salida y no se crea vista.
    - `VistaVacia`: en campaña sin capturas del territorio: 26 P20_VISTA_CAMPANA_VACIA, sin leer main.
TRAMO SIMULADO: P11 registrar (como en T-698) y, en las 52, P24 (una captura de orden 20 que habilita la fila). Ningún
  estado es el vivo de una provincia: el repositorio es sintético y del catálogo vivo solo se leen los ids.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from herramientas.campana_registro import CATALOGO
from tests.test_t690_ensayo_campana import CAMPANA, EDICION, RUN, WF, paso
from tests.test_t698_habilitacion_campana import (
    EscenarioLote, ROOT, contrato_de, contrato_fresco, fila_en_main, fila_fresca, _yaml,
)

from tests import _t754

LEGACY = ROOT / "archivo/legacy/workflows/p20-distritos_v1.0.15_20261204.yml"
PASO = "Resolver territorio, edición y recorrido necesario"
PUERTA = "Validar puerta efectiva antes de Formación inicial"
HERRAMIENTAS = shutil.which("git") and shutil.which("bash") and shutil.which("jq")


def bloque(archivo: Path, nombre: str = PASO) -> str:
    doc = yaml.safe_load(archivo.read_text(encoding="utf-8"))
    return next(s["run"] for s in doc["jobs"]["resolver_interfaz"]["steps"] if s.get("name") == nombre)


def nombre_ui(t: str) -> str:
    """El territorio llega de la P00 como NOMBRE (`needs.plan.outputs.territory_name`); aquí, el de la fila sintética."""
    return t.upper()


class EscenarioResolver(EscenarioLote):
    def habilitar(self, t: str) -> None:
        """P24 simulado (orden 20): habilita la fila del territorio en el estado de la campaña."""
        base = self._catalogo([fila_fresca(x) if x == t else fila_en_main(x, s) for x, s in self.territorios.items()])
        habilitada = fila_fresca(t)
        habilitada["editions"]["2025"]["generation_enabled"] = True
        nuevo = self._catalogo([habilitada if x == t else fila_en_main(x, s) for x, s in self.territorios.items()])
        p = self.almacen / f"campanas/{CAMPANA}/registro/{t}/20-pre_m04_evidence/1.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"campana": CAMPANA, "territorio": t, "orden": 20, "nombre": "pre_m04_evidence",
                                 "intento": 1, "entradas": [{"ruta": CATALOGO, "tipo": "texto", "base": _yaml(base),
                                                             "nuevo": _yaml(nuevo)}]}), encoding="utf-8")

    def resolver(self, t: str, run: str, campana: str = CAMPANA, ui: str | None = None) -> subprocess.CompletedProcess:
        co = self.checkout(f"resolver-{t}-{abs(hash(run))}-{campana or 'sin'}")
        salida = self.base / f"out-resolver-{t}-{abs(hash(run))}-{campana or 'sin'}"
        salida.write_text("", encoding="utf-8")
        temp = self.temp(f"resolver-{t}-{abs(hash(run))}-{campana or 'sin'}")
        entorno = dict(os.environ, PATH=f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}", PYTHONPATH=str(ROOT / "motor"),
                       RUNNER_TEMP=str(temp), GITHUB_OUTPUT=str(salida), GITHUB_RUN_ID=RUN, ALMACEN=f"dir:{self.almacen}",
                       CAMPANA=campana, UI_TERRITORY=ui or nombre_ui(t), UI_EDITION=EDICION, UI_PRODUCT="Distritos")
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=co, capture_output=True, text=True, env=entorno)
        r.salidas = dict(l.split("=", 1) for l in salida.read_text(encoding="utf-8").splitlines() if "=" in l)
        r.temp = temp
        return r


@unittest.skipUnless(HERRAMIENTAS, "git, bash y jq necesarios")
class ReproduceElFalloReal(unittest.TestCase):
    """Criterio (3): sin producto previo y sin habilitar en main, rojo con la 1.0.14 y verde con la 1.0.15 hasta la puerta."""

    TERRITORIOS = {"nac41": "pendiente", "nac42": "sin_preparar", "nac43": "habilitado_anterior"}

    def test_el_paso_anterior_cae_y_el_nuevo_llega_a_la_puerta(self):
        anterior, nuevo = _t754.aplicar_texto(bloque(LEGACY)), bloque(WF / "p20-distritos.yml")  # T-754: el paso anterior, en el árbol con motor/
        self.assertNotIn("VISTA_CAMPANA", anterior)
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioResolver(Path(td), self.TERRITORIOS)
            evidencias = {t: e.cadena(t) for t in self.TERRITORIOS}
            # Invariante del que depende `ruta_en_vista`: toda captura real que toca el contrato toca también el catálogo
            # (si no, la vista daría el catálogo de main con un contrato de campaña y `resolve` podría seguir parándose).
            for t in self.TERRITORIOS:
                for f in (e.almacen / f"campanas/{CAMPANA}/registro/{t}").rglob("*.json"):
                    rutas = [x["ruta"] for x in json.loads(f.read_text(encoding="utf-8"))["entradas"]]
                    if contrato_de(t) in rutas:
                        self.assertIn(CATALOGO, rutas, f"{t}: {f.parent.name} toca el contrato y no el catálogo")
            for t, estado in self.TERRITORIOS.items():
                viejo, nuevo_r = e.resolver(t, anterior), e.resolver(t, nuevo)
                if estado == "habilitado_anterior":  # main ya lo habilitaba: el paso anterior no cae (con el contrato de main)
                    self.assertEqual(viejo.returncode, 0, f"{t}: {viejo.stderr[-1500:]}")
                else:
                    self.assertNotEqual(viejo.returncode, 0, f"{t} ({estado}): el paso anterior debía caer")
                    self.assertIn("No existe opción generation única", viejo.stderr, t)
                self.assertEqual(nuevo_r.returncode, 0, f"{t} ({estado}): {nuevo_r.stdout[-1500:]}{nuevo_r.stderr[-2500:]}")
                self.assertEqual(nuevo_r.salidas["territory_id"], t)
                self.assertEqual(nuevo_r.salidas["params"], "motor/" + contrato_de(t))  # T-754: ruta desde la raíz
                self.assertEqual(nuevo_r.salidas["product"], "Distritos")
                # …y de ahí a la puerta de T-698 (real), con la evidencia de «acreditar» de este run.
                puerta = e.puerta(t, evidencias[t])
                self.assertEqual(puerta.returncode, 0, f"{t} ({estado}): {puerta.stdout[-1500:]}{puerta.stderr[-2500:]}")
                # El paso no toca el checkout ni main.
                co = next(e.base.glob(f"resolver-{t}-*"))
                self.assertEqual(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=co,
                                                capture_output=True, text=True).stdout, "", t)


@unittest.skipUnless(HERRAMIENTAS, "git, bash y jq necesarios")
class LasCincuentaYDosProvincias(unittest.TestCase):
    """Condición del propietario: el número real de provincias en la misma P00, con estados de main mezclados."""

    def test_el_paso_da_el_resultado_esperado_para_las_52(self):
        ids = [f"nac{n:02d}" for n in range(1, 53)]  # las 52 provincias (ids de identidad; ningún estado vivo)
        self.assertEqual(len(ids), 52)
        estados = ("pendiente", "sin_preparar", "habilitado_anterior")
        territorios = {t: estados[i % 3] for i, t in enumerate(ids)}
        nuevo = bloque(WF / "p20-distritos.yml")
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioResolver(Path(td), territorios)
            for t in ids:
                e.captura_p11(t)
                e.habilitar(t)
            for t, estado in territorios.items():
                r = e.resolver(t, nuevo)
                self.assertEqual(r.returncode, 0, f"{t} ({estado}): {r.stdout[-1000:]}{r.stderr[-2000:]}")
                self.assertEqual((r.salidas["territory_id"], r.salidas["params"]), (t, "motor/" + contrato_de(t)), t)  # T-754: ruta desde la raíz


@unittest.skipUnless(HERRAMIENTAS, "git, bash y jq necesarios")
class FueraDeCampanaNoCambia(unittest.TestCase):
    def test_sin_campana_el_paso_es_el_anterior(self):
        territorios = {"nac08": "al_dia", "nac41": "pendiente", "nac42": "sin_preparar", "nac43": "habilitado_anterior"}
        anterior, nuevo = _t754.aplicar_texto(bloque(LEGACY)), bloque(WF / "p20-distritos.yml")  # T-754: el paso anterior, en el árbol con motor/
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioResolver(Path(td), territorios)
            for t, estado in territorios.items():
                n, v = e.resolver(t, nuevo, campana=""), e.resolver(t, anterior, campana="")
                self.assertEqual((n.returncode, n.stdout, n.stderr, n.salidas), (v.returncode, v.stdout, v.stderr, v.salidas),
                                 f"{t} ({estado})")
                self.assertEqual(n.returncode == 0, estado == "habilitado_anterior", f"{t} ({estado})")
                self.assertEqual(list(n.temp.iterdir()), [], f"{t}: sin campaña no hay vista")


@unittest.skipUnless(HERRAMIENTAS, "git, bash y jq necesarios")
class VistaVacia(unittest.TestCase):
    def test_campana_sin_capturas_del_territorio_no_lee_main(self):
        nuevo = bloque(WF / "p20-distritos.yml")
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioResolver(Path(td), {"nac43": "habilitado_anterior", "nac08": "al_dia"})
            e.cadena("nac43")
            for t, campana in (("nac43", "c-t716-otra"), ("nac08", CAMPANA)):
                r = e.resolver(t, nuevo, campana=campana)
                self.assertEqual(r.returncode, 26, f"{t} {campana}: {r.stdout[-500:]}{r.stderr[-1500:]}")
                self.assertIn("P20_VISTA_CAMPANA_VACIA", r.stdout + r.stderr)
                self.assertNotIn("No existe opción", r.stdout + r.stderr, "no debe leer main")


class AuditoriaDeLecturasDeMain(unittest.TestCase):
    """Regla 2: en P20, un `catalogo_preparacion.py` sin `--catalog` en campaña solo queda donde la tabla de la PR lo
    justifica (jobs con el árbol del ensayo o sin campaña)."""

    def test_el_paso_de_resolver_usa_la_vista(self):
        run = bloque(WF / "p20-distritos.yml")
        self.assertIn("campana_registro.py vista", run)
        self.assertIn('--catalog "$CATALOGO" resolve --mode generation', run)
        self.assertNotRegex(run, r"catalogo_preparacion\.py resolve")
        # misma función que la puerta de T-698
        self.assertIn("ruta_en_vista", run)
        self.assertIn("ruta_en_vista", bloque(WF / "p20-distritos.yml", PUERTA))


if __name__ == "__main__":
    unittest.main()
