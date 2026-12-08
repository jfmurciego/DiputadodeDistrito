"""T-712 — P00 (comprobación previa) y P12 «Identificar adaptador de adquisición»: una elección sin datos oficiales da un estado explícito.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-03 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t712_p12_sin_datos_oficiales_v1.0.0_20261207.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
CAMBIOS (criterio 6): «Solo comprobar» con «Mapa y resultados» y 2026-11-29 da rojo ELECCION_SIN_DATOS_OFICIALES con la lista
  de territorios (paso real «Semáforo por territorio» de p00-campana.yml bajo `bash -eo pipefail`; solo se sustituye el almacén
  r2 por uno en directorio); con «Solo el mapa», sin esa causa; con una elección de 2023 sin la marca, sin esa causa.
QUÉ PRUEBA: ejecuta con `bash -eo pipefail` el `run:` REAL del paso (leído de p10-fuentes.yml) en un directorio temporal
  con enlaces al repositorio. Elección 2026-11-29 con `datos_oficiales: PENDIENTES` (52 nacNN del registro): sale con 4 y
  ELECCION_SIN_DATOS_OFICIALES con territorio y election_id en el log (antes, mudo). Control negativo: 2023-07 con
  contrato resuelve infoelectoral_mesas con rc 0. Valores esperados literales (Álava nac01, Huesca nac22).
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github/workflows/p10-fuentes.yml"


def _run_paso() -> str:
    jobs = yaml.safe_load(WF.read_text(encoding="utf-8"))["jobs"]
    for nombre, job in jobs.items():
        if nombre.startswith("p12_"):
            for st in job.get("steps", []):
                if st.get("id") == "mode":
                    return st["run"]
    raise AssertionError("paso mode de P12 no encontrado")


def ejecutar(territorio: str, eleccion: str, fecha: str, ensayo: str = "false") -> tuple[int, str, str]:
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        for p in ROOT.iterdir():
            if not p.name.startswith(".") and p.name not in {"legacy", "docs"}:
                (tmp / p.name).symlink_to(p)
        salida = tmp / "gh_output"
        resumen = tmp / "gh_summary"
        env = {**os.environ, "ELECTION_ID": eleccion, "TERRITORY_ID": territorio, "ELECTION_DATE": fecha,
               "ENSAYO": ensayo, "GITHUB_OUTPUT": str(salida), "GITHUB_STEP_SUMMARY": str(resumen)}
        # los resolvers escriben sus .json en el directorio de trabajo: es el temporal, no el repositorio
        p = subprocess.run(["bash", "-eo", "pipefail", "-c", _run_paso()], cwd=tmp, env=env, capture_output=True, text=True)
        adaptador = re.findall(r"adapter=(\w+)", salida.read_text() if salida.exists() else "")
        return p.returncode, p.stdout + p.stderr, (adaptador[-1] if adaptador else "")


def provincias_pendientes() -> list[tuple[str, str, str]]:
    filas = yaml.safe_load((ROOT / "motor/configuracion/registro_electoral.yaml").read_text(encoding="utf-8"))["territories"]
    return [(t, r["election_id"], str(r["election_date"])) for t, r in filas.items()
            if str(r.get("datos_oficiales", "")).upper() == "PENDIENTES"]


class P12SinDatosOficiales(unittest.TestCase):
    def test_alava_pendiente_estado_explicito(self):
        rc, log, adapter = ejecutar("nac01", "congreso_alava_2026-11-29", "2026-11-29")
        self.assertEqual(rc, 4)
        self.assertEqual(adapter, "")
        self.assertIn("ELECCION_SIN_DATOS_OFICIALES territorio=nac01 election_id=congreso_alava_2026-11-29", log)

    def test_control_negativo_2023_con_contrato(self):
        rc, log, adapter = ejecutar("nac22", "congreso_huesca_2023-07-23", "2023-07-23")
        self.assertEqual((rc, adapter), (0, "infoelectoral_mesas"), log[-400:])
        self.assertNotIn("ELECCION_SIN_DATOS_OFICIALES", log)

    def test_ensayo_sigue_su_camino(self):
        # con ENSAYO=true la marca sale con 3 (T-594): no es una parada del paso, pasa al contrato de ensayo (Huesca, minsait)
        rc, log, adapter = ejecutar("nac22", "congreso_huesca_2026-11-29", "2026-11-29", "true")
        self.assertEqual((rc, adapter), (0, "minsait_provisional"), log[-400:])
        self.assertNotIn("ELECCION_SIN_DATOS_OFICIALES", log)
        # sin contrato de ensayo (Álava) el ensayo se para con 57, sin el estado de datos pendientes
        rc, log, adapter = ejecutar("nac01", "congreso_alava_2026-11-29", "2026-11-29", "true")
        self.assertEqual((rc, adapter), (57, ""), log[-400:])
        self.assertNotIn("ELECCION_SIN_DATOS_OFICIALES", log)

    def test_ninguna_salida_de_resolver_a_dev_null(self):
        self.assertNotIn(">/dev/null", _run_paso())

    def test_las_52_provincias_del_registro_dan_estado_explicito(self):
        pend = provincias_pendientes()
        self.assertEqual(len(pend), 52)
        mudas = []
        for t, e, f in pend:
            rc, log, _ = ejecutar(t, e, f)
            if rc != 4 or f"ELECCION_SIN_DATOS_OFICIALES territorio={t} election_id={e}" not in log:
                mudas.append((t, rc))
        self.assertEqual(mudas, [])


P00 = ROOT / ".github/workflows/p00-campana.yml"


def _run_semaforo() -> str:
    for st in yaml.safe_load(P00.read_text(encoding="utf-8"))["jobs"]["comprobar"]["steps"]:
        if st.get("id") == "semaforo":
            return st["run"]
    raise AssertionError("paso semaforo no encontrado")


def semaforo(territorios: str, alcance: str) -> tuple[int, str]:
    run = _run_semaforo().replace("almacen=r2", 'almacen="dir:$RUNNER_TEMP/almacen"', 1)  # único cambio: sin R2 real
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        for p in ROOT.iterdir():
            if not p.name.startswith(".") and p.name not in {"legacy", "docs"}:
                (tmp / p.name).symlink_to(p)
        (tmp / ".ddd-p00").mkdir()
        (tmp / ".ddd-p00/hechos.json").write_text('{"campana": {"ci_verde": true, "r2_responde": true}}')
        env = {**os.environ, "TERRITORIOS": territorios, "ELECCION": "vigente", "MODO": "solo comprobar", "PUBLICAR": "false",
               "ALCANCE": alcance, "HUMO": "false", "RUNNER_TEMP": str(tmp), "GITHUB_RUN_ID": "1",
               "GITHUB_OUTPUT": str(tmp / "out"), "GITHUB_STEP_SUMMARY": str(tmp / "sum")}
        p = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=tmp, env=env, capture_output=True, text=True)
        resumen = (tmp / "sum").read_text() if (tmp / "sum").exists() else ""
        return p.returncode, p.stdout + p.stderr + resumen


def _enlazar_con_configuracion_propia(tmp: Path) -> None:
    """Enlaces al repositorio salvo motor/configuracion, que se copia (T-754: motor/ es un directorio real)."""
    for p in ROOT.iterdir():
        if not p.name.startswith(".") and p.name != "motor":
            (tmp / p.name).symlink_to(p)
    (tmp / "motor").mkdir()
    for p in (ROOT / "motor").iterdir():
        if p.name != "configuracion":
            (tmp / "motor" / p.name).symlink_to(p)
    shutil.copytree(ROOT / "motor/configuracion", tmp / "motor/configuracion")


def _raiz_mixta(tmp: Path, con_datos: tuple[str, ...]) -> None:
    """Raíz temporal con el registro real, salvo `con_datos` (elección de 2023 sin la marca PENDIENTES)."""
    _enlazar_con_configuracion_propia(tmp)
    reg = tmp / "motor/configuracion/registro_electoral.yaml"
    datos = yaml.safe_load(reg.read_text(encoding="utf-8"))
    for t in con_datos:
        fila = datos["territories"][t]
        fila.update(election_id=fila["election_id"].replace("2026-11-29", "2023-07-23"), election_date="2023-07-23")
        fila.pop("datos_oficiales", None)
    reg.write_text(yaml.safe_dump(datos, allow_unicode=True), encoding="utf-8")


class P00ComprobacionPrevia(unittest.TestCase):
    def test_campana_mixta_aparta_al_que_no_tiene_datos(self):
        sys.path.insert(0, str(ROOT))
        from herramientas import campana_estado as ce
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            _raiz_mixta(tmp, ("nac22", "nac42"))  # Huesca y Soria con datos; Álava (nac01) sigue PENDIENTES
            s = ce.comprobar("nac22, nac42, nac01", "vigente", {"campana": {"ci_verde": True, "r2_responde": True}},
                             False, tmp, "completo")
        self.assertEqual(s["apartados_sin_datos_oficiales"], ["nac01"])
        self.assertEqual((s["lanzables"], s["total"]), (2, 3))
        filas = {f["territorio"]: f for f in s["territorios"]}
        self.assertEqual(filas["nac01"]["causas"], ["ELECCION_SIN_DATOS_OFICIALES"])
        self.assertEqual(filas["nac01"]["estado"], "apartado_sin_datos_oficiales")
        self.assertEqual(filas["nac01"]["color"], "rojo")
        for t in ("nac22", "nac42"):
            self.assertNotIn("ELECCION_SIN_DATOS_OFICIALES", filas[t]["causas"])
        self.assertEqual(s["lanzados"], ["nac22", "nac42"])
        self.assertTrue(s["lanzable"], s["bloqueos"])
        self.assertEqual([b for b in s["bloqueos"] if "SIN_DATOS" in b], [])

    def test_ninguno_lanzable_sigue_en_rojo_con_la_lista(self):
        rc, log = semaforo("nac01, nac02", "completo")
        self.assertEqual(rc, 3)
        self.assertIn("Apartados por ELECCION_SIN_DATOS_OFICIALES (pendientes de datos, no fallo): nac01, nac02", log)


    def test_mapa_y_resultados_sin_datos_da_rojo_con_la_lista(self):
        rc, log = semaforo("nac01, nac02", "completo")
        self.assertEqual(rc, 3, log[-500:])
        self.assertIn("CAMPANA_NO_LANZABLE: ELECCION_SIN_DATOS_OFICIALES(nac01, nac02)", log)

    def test_solo_el_mapa_no_la_exige(self):
        rc, log = semaforo("nac01, nac02", "territorial")
        self.assertNotIn("ELECCION_SIN_DATOS_OFICIALES", log)

    def test_eleccion_2023_sin_marca_no_da_esa_causa(self):
        sys.path.insert(0, str(ROOT))
        from herramientas import campana_estado as ce
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            _enlazar_con_configuracion_propia(tmp)
            reg = tmp / "motor/configuracion/registro_electoral.yaml"
            datos = yaml.safe_load(reg.read_text(encoding="utf-8"))
            datos["territories"]["nac22"].update(election_id="congreso_huesca_2023-07-23", election_date="2023-07-23")
            datos["territories"]["nac22"].pop("datos_oficiales", None)
            reg.write_text(yaml.safe_dump(datos, allow_unicode=True), encoding="utf-8")
            s = ce.comprobar("nac22", "vigente", None, False, tmp, "completo")
            self.assertNotIn("ELECCION_SIN_DATOS_OFICIALES", s["territorios"][0]["causas"])
            self.assertFalse([b for b in s["bloqueos"] if b.startswith("ELECCION_SIN_DATOS_OFICIALES")])
            # el mismo tmp con la marca vuelve a dar rojo (control del control)
            datos["territories"]["nac22"]["datos_oficiales"] = "PENDIENTES"
            reg.write_text(yaml.safe_dump(datos, allow_unicode=True), encoding="utf-8")
            s = ce.comprobar("nac22", "vigente", None, False, tmp, "completo")
            self.assertEqual(s["territorios"][0]["color"], "rojo")


if __name__ == "__main__":
    unittest.main()
