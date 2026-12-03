# -*- coding: utf-8 -*-
"""T-715 (P20 1.0.13): los cuatro trabajos de cabecera de P20 van en uno solo, sin cambiar lo que hacen.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
- `Equivalencia`: deshacer la fusión (tests/_t715.deshacer) da EXACTAMENTE la 1.0.12 congelada (fixture con sha256; en CI no
  hay `legacy/`): mismos pasos, comandos, `env`, artefactos, `needs` del motor. Controles negativos: un comando, un `if` o
  un `needs` cambiados se detectan.
- `Rutas`: evalúa los `if` del trabajo combinado en las cuatro rutas (00 «generar», botón, 00 «acreditar», ninguna) y exige
  los mismos pasos que corrían en la 1.0.12 en los cuatro trabajos.
- `MotivoDelFallo`: un fallo provocado en un paso interno deja su propio ::error con código (bash -eo pipefail, como corre
  `shell: bash`) y el paso final «Motivo del fallo» deja `P20_FALLO_<ID>` con el trabajo de la 1.0.12 al que pertenecía.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tests import _t715
from tests._uses_sin_version import cargar as cargar_sin_version

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows" / "p20-distritos.yml"
FIX = ROOT / "tests" / "fixtures" / "t715" / "p20-distritos_1.0.12.yml"
SHA_1_0_12 = "cc7ff191df5b0ae1107881ee45fdfa2240526e2f0cc0020075da27a0b2e25685"
VIEJOS = ("interfaz", "resolver_interfaz", "entrada")


def nuevo():
    return cargar_sin_version(WF.read_text(encoding="utf-8"))


def congelado():
    texto = FIX.read_text(encoding="utf-8")
    assert hashlib.sha256(texto.encode("utf-8")).hexdigest() == SHA_1_0_12, "fixture 1.0.12 alterada"
    return cargar_sin_version(texto)


def paso(doc, id_):
    return next(s for s in doc["jobs"]["resolve"]["steps"] if s.get("id") == id_)


class Equivalencia(unittest.TestCase):
    def test_deshacer_da_la_1_0_12(self):
        self.assertEqual(_t715.deshacer("p20-distritos", nuevo()), congelado())

    def test_un_solo_trabajo_de_cabecera(self):
        jobs = nuevo()["jobs"]
        for j in VIEJOS:
            self.assertNotIn(j, jobs)
        self.assertEqual(jobs["resolve"]["name"], "P20 Preparar contrato y tramo")
        self.assertNotIn("needs", jobs["resolve"])
        texto = json.dumps({k: v for k, v in jobs.items() if k != "resolve"}, ensure_ascii=False)
        self.assertNotIn("needs.entrada", texto)
        self.assertNotIn("needs.interfaz", texto)
        self.assertNotIn("needs.resolver_interfaz", texto)

    def test_control_negativo_comando(self):
        d = nuevo()
        s = paso(d, "checkpoint")
        s["run"] = s["run"].replace("search_from=4", "search_from=5", 1)
        self.assertNotEqual(_t715.deshacer("p20-distritos", d), congelado())

    def test_control_negativo_if(self):
        d = nuevo()
        paso(d, "publicar_m04_derivado")["if"] = "${{ steps.interfaz.outcome == 'success' && (true) }}"
        self.assertNotEqual(_t715.deshacer("p20-distritos", d), congelado())

    def test_control_negativo_needs(self):
        d = nuevo()
        d["jobs"]["m02"]["needs"] = ["resolve"]
        self.assertNotEqual(_t715.deshacer("p20-distritos", d), congelado())

    def test_control_negativo_salida_de_entrada(self):
        d = nuevo()
        d["jobs"]["resolve"]["outputs"]["entrada_motor"] = "${{ steps.entrada.outputs.optimization_algorithm }}"
        self.assertNotEqual(_t715.deshacer("p20-distritos", d), congelado())

    def test_sin_fusion_no_toca_nada(self):
        viejo = congelado()
        self.assertEqual(_t715.deshacer("p20-distritos", copy.deepcopy(viejo)), viejo)
        self.assertEqual(_t715.deshacer("p30-resultados-electorales", {"jobs": {}}), {"jobs": {}})


def evaluar(expr: str | None, inputs: dict, outcomes: dict, fallo: bool = False) -> bool:
    """Evalúa los `if` de este trabajo (subconjunto de expresiones de GitHub que usa) con la regla de `success()` implícita."""
    if expr is None:
        return not fallo
    e = re.fullmatch(r"\$\{\{ (.*) \}\}", expr.strip())
    e = e.group(1) if e else expr.strip()
    tiene_estado = bool(re.search(r"\b(always|failure|success|cancelled)\(\)", e))
    e = re.sub(r"format\('\{0\}', inputs\.([a-z_]+)\)", lambda m: repr(str(inputs.get(m.group(1), ""))), e)
    e = re.sub(r"steps\.([a-z_]+)\.outcome", lambda m: repr(outcomes.get(m.group(1), "")), e)
    e = re.sub(r"steps\.[a-z_]+\.outputs\.[a-z_]+", "''", e)
    e = re.sub(r"inputs\.([a-z_]+)", lambda m: repr(inputs.get(m.group(1), "")), e)
    e = e.replace("always()", "True").replace("cancelled()", "False").replace("failure()", repr(fallo)).replace("&&", " and ").replace("||", " or ")
    e = re.sub(r"!(?!=)", " not ", e)
    v = bool(eval(e, {}, {}))  # noqa: S307 (expresiones del propio workflow)
    return v if tiene_estado else (v and not fallo)


def pasos_que_corren(doc, inputs):
    job = doc["jobs"]["resolve"]
    if not evaluar(job["if"], inputs, {}):
        return None
    outcomes, corren = {}, []
    for s in job["steps"]:
        if evaluar(s.get("if"), inputs, outcomes):
            outcomes[s["id"]] = "success"
            corren.append(s["id"])
        else:
            outcomes[s["id"]] = "skipped"
    return corren


# Sin checkpoint derivado, sin evidencia explícita ni puerta pedida (los tres pasos que dependen de datos o entradas).
CONDICIONALES = ("publicar_m04_derivado", "evidencia_pre_m04", "puerta_generacion")


class Rutas(unittest.TestCase):
    GENERAR = ["checkout", "interfaz", *[i for i in _t715.RI if i not in CONDICIONALES], "entrada", *_t715.RESOLVE]

    def test_condicionales_con_sus_entradas(self):
        corren = pasos_que_corren(nuevo(), {"territory_id": "nac28", "generation_preflight_artifact_name": "x",
                                            "require_generation_gate": True})
        self.assertIn("evidencia_pre_m04", corren)
        self.assertIn("puerta_generacion", corren)
        self.assertIsNone(pasos_que_corren(nuevo(), {"generation_preflight_artifact_name": "x"}))
        self.assertNotIn("puerta_generacion", pasos_que_corren(nuevo(), {"params": "p", "require_generation_gate": True}))

    def test_generar_desde_la_00(self):
        self.assertEqual(pasos_que_corren(nuevo(), {"territory_id": "nac28", "params": ""}), self.GENERAR)

    def test_boton(self):
        esperado = ["checkout", "pyyaml", *self.GENERAR[1:]]
        self.assertEqual(pasos_que_corren(nuevo(), {"territorio": "nac28"}), esperado)

    def test_acreditar(self):
        self.assertEqual(pasos_que_corren(nuevo(), {"params": "territorios/nac28/config/x.yaml"}),
                         ["checkout", "entrada", *_t715.RESOLVE])

    def test_sin_territorio_ni_contrato_no_corre(self):
        self.assertIsNone(pasos_que_corren(nuevo(), {}))

    def test_el_1_0_12_coincide_por_trabajo(self):
        """La misma tabla en la 1.0.12: qué trabajos de cabecera corrían en cada ruta."""
        viejo = congelado()["jobs"]
        def corre(job, inputs, previos):
            expr = viejo[job].get("if", "")
            for j, r in previos.items():
                expr = expr.replace(f"needs.{j}.result", repr(r))
            return evaluar(expr, inputs, {})
        for inputs, generar in (({"territory_id": "nac28"}, True), ({"territorio": "nac28"}, True),
                                ({"params": "territorios/nac28/config/x.yaml"}, False)):
            i = corre("interfaz", inputs, {})
            ri = i and corre("resolver_interfaz", inputs, {"interfaz": "success"})
            self.assertEqual(i, generar)
            self.assertEqual(ri, generar)
            self.assertTrue(corre("entrada", inputs, {"resolver_interfaz": "success" if generar else "skipped"}))


class MotivoDelFallo(unittest.TestCase):
    def _motivo(self, pasos: dict) -> subprocess.CompletedProcess:
        run = paso(nuevo(), "motivo")["run"]
        return subprocess.run(["bash", "-eo", "pipefail", "-c", run], text=True, capture_output=True,
                              env={**os.environ, "PASOS": json.dumps(pasos)})

    def test_tabla_cubre_todos_los_pasos(self):
        run = paso(nuevo(), "motivo")["run"]
        tabla = re.search(r"<<'TABLA'\n(.*?)\nTABLA", run, re.S).group(1).splitlines()
        filas = dict(l.split("|", 1) for l in tabla)
        ids = [s["id"] for s in nuevo()["jobs"]["resolve"]["steps"] if s["id"] != "motivo"]
        self.assertEqual(list(filas), ids)
        self.assertEqual(filas, _t715.BLOQUES)

    def test_cada_paso_deja_su_codigo(self):
        for id_, bloque in _t715.BLOQUES.items():
            with self.subTest(id_):
                r = self._motivo({id_: {"outcome": "failure", "conclusion": "failure", "outputs": {}}, "otro": {"outcome": "success"}})
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(r.stdout.strip(), f"::error title={bloque}::P20_FALLO_{id_.upper()}: falló el paso «{id_}» de "
                                                   f"«{bloque}»; su motivo propio es el ::error anterior de ese paso.")

    def test_sin_paso_fallido(self):
        r = self._motivo({"checkout": {"outcome": "success"}, "entrada": {"outcome": "skipped"}})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("P20_FALLO_SIN_PASO", r.stdout)

    def test_fallo_provocado_en_entrada_deja_su_codigo(self):
        """El paso interno «Normalizar la entrada del motor» falla con su código de siempre (2, P20_ENTRADA_SIN_CONTRATO)."""
        s = paso(nuevo(), "entrada")
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, **{k: "" for k in s["env"]}, "RUTA": "acreditar", "GITHUB_OUTPUT": str(Path(tmp) / "out"),
                   "GITHUB_RUN_ID": "1"}
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", s["run"]], text=True, capture_output=True, env=env)
        self.assertEqual(r.returncode, 2)
        self.assertIn("::error::P20_ENTRADA_SIN_CONTRATO", r.stderr)
        m = self._motivo({"entrada": {"outcome": "failure"}})
        self.assertIn("::error title=P20 Entrada del motor::P20_FALLO_ENTRADA", m.stdout)

    def test_fallo_provocado_en_range_deja_su_codigo(self):
        s = paso(nuevo(), "range")
        run = s["run"].replace("${{ steps.entrada.outputs.motor }}", "motor9")
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "GITHUB_OUTPUT": str(Path(tmp) / "out"), "MODE": "execute", "FROM_STAGE": "M01", "TO_STAGE": "M06"}
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", run], text=True, capture_output=True, env=env)
        self.assertEqual(r.returncode, 20)
        self.assertIn("::error::motor desconocido: motor9", r.stdout)


if __name__ == "__main__":
    unittest.main()
