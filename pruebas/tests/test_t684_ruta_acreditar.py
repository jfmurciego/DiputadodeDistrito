"""PROYECTO: Diputado de Distrito
PRUEBA: T-684, la ruta «acreditar» de la P00 llega a la evidencia pre-M04 y la P20 principal la recibe.
VERSIÓN: 1.0.1
FECHA: 2026-12-02
ANTERIOR: archivo/legacy/tests/test_t684_ruta_acreditar_v1.0.0_20261202.py
CAMBIOS 1.0.1: T-598b: P24 sube la evidencia a R2 con producto_r2.py; el nombre está en `env.PRODUCTO` (antes `with.name`).
CAMBIOS 1.0.0: fichero nuevo (D-273).
MOTIVO: run 46907855327 (nac08). Tras una P10 separada, el catálogo tenía la evidencia de pre-generación PENDING y el
  plan pidió acreditar. Pero en p20-distritos.yml `resolve`, `official_sources` y `m01` no llevaban función de estado, y
  GitHub salta en cadena un job así cuando cualquier antecesor (aunque sea indirecto) se ha saltado. En la ruta
  «acreditar» `interfaz` y `resolver_interfaz` se saltan, así que todo, de `resolve` hasta pre_m04_evidence, salía
  saltado. Además, p00-cadena no pasaba el artefacto de la evidencia a la P20 principal, y la puerta leía la PENDING
  del catálogo (GENERATION_CONTRACT_BLOCK: CAP_PRE_M04_EVIDENCE).
Lee los YAML reales y no toca nada.
"""
from __future__ import annotations

import copy
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
P20 = ROOT / ".github/workflows/p20-distritos.yml"
P00 = ROOT / ".github/workflows/p00-cadena.yml"
FUNCIONES_DE_ESTADO = ("always()", "cancelled()", "failure()")  # `!cancelled()` contiene «cancelled()»


def _leer(ruta: Path) -> dict:
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


def _needs(job: dict) -> list[str]:
    n = job.get("needs") or []
    return [n] if isinstance(n, str) else list(n)


def _antecesores(jobs: dict, nombre: str) -> set[str]:
    vistos: set[str] = set()
    pila = list(_needs(jobs[nombre]))
    while pila:
        j = pila.pop()
        if j not in vistos:
            vistos.add(j)
            pila.extend(_needs(jobs[j]))
    return vistos


def heredan_saltado(doc: dict, saltados: set[str], hasta: str) -> list[str]:
    """Jobs hacia `hasta` que GitHub saltaría en cadena: tienen un antecesor saltado y su `if` no lleva función de estado."""
    jobs = doc["jobs"]
    camino = _antecesores(jobs, hasta) | {hasta}
    malos = []
    for nombre in sorted(camino - saltados):
        if not (_antecesores(jobs, nombre) & saltados):
            continue
        cond = str(jobs[nombre].get("if") or "")
        if not any(f in cond for f in FUNCIONES_DE_ESTADO):
            malos.append(nombre)
    return malos


def _evaluar_nombre(expr: str, acreditar: str, territorio: str, run_id: str) -> str:
    """Evalúa `${{ needs.plan.outputs.acreditar == 'true' && format('…{0}-{1}', …territory_id, github.run_id) || '' }}`."""
    m = re.fullmatch(
        r"\$\{\{ needs\.plan\.outputs\.acreditar == 'true' && format\('([^']*)', needs\.plan\.outputs\.territory_id, "
        r"github\.run_id\) \|\| '' \}\}",
        expr.strip(),
    )
    if not m:
        raise AssertionError(f"expresión no reconocida: {expr!r}")
    return m.group(1).format(territorio, run_id) if acreditar == "true" else ""


class RutaAcreditarP20(unittest.TestCase):
    """En la ruta «acreditar» (`params` sin `territory_id`) se saltan `interfaz` y `resolver_interfaz`."""

    SALTADOS = {"interfaz", "resolver_interfaz"}

    def test_la_ruta_acreditar_llega_a_la_evidencia_pre_m04(self):
        doc = _leer(P20)
        self.assertEqual(heredan_saltado(doc, self.SALTADOS, "pre_m04_evidence"), [])

    def test_resolve_solo_corre_si_entrada_acaba_bien(self):
        cond = str(_leer(P20)["jobs"]["resolve"].get("if") or "")
        self.assertIn("!cancelled()", cond)
        self.assertIn("needs.entrada.result == 'success'", cond)

    def test_control_negativo_detecta_el_fallo_de_nac08(self):
        doc = copy.deepcopy(_leer(P20))
        doc["jobs"]["resolve"].pop("if", None)
        for j in ("official_sources", "m01"):
            doc["jobs"][j]["if"] = doc["jobs"][j]["if"].replace("!cancelled() && ", "")
        self.assertEqual(heredan_saltado(doc, self.SALTADOS, "pre_m04_evidence"), ["m01", "official_sources", "resolve"])

    def test_la_ruta_generar_no_cambia_de_condiciones(self):
        # En la ruta normal nada se salta antes de `entrada`: el `!cancelled()` añadido no abre jobs nuevos,
        # porque cada uno sigue exigiendo el éxito de su antecesor.
        jobs = _leer(P20)["jobs"]
        self.assertIn("needs.resolve.result == 'success'", jobs["official_sources"]["if"])
        self.assertIn("needs.official_sources.result == 'success'", jobs["m01"]["if"])


class P00PasaLaEvidenciaAcreditada(unittest.TestCase):
    def _nombre_subido_por_p20(self) -> str:
        jobs = _leer(P20)["jobs"]
        for paso in jobs["pre_m04_evidence"]["steps"]:
            if paso.get("name") == "Publicar evidencia pre-M04 inmutable":
                return (paso.get("with") or {}).get("name") or paso["env"]["PRODUCTO"]  # T-598b: a R2
        self.fail("P24 ya no publica «Publicar evidencia pre-M04 inmutable»")

    def test_p20_recibe_el_artefacto_de_acreditar(self):
        cadena = _leer(P00)["jobs"]
        self.assertEqual(cadena["acreditar"]["uses"], "./.github/workflows/p20-distritos.yml")
        self.assertIn("acreditar", _needs(cadena["p20"]))
        expr = cadena["p20"]["with"].get("generation_preflight_artifact_name")
        self.assertIsNotNone(expr, "la P20 principal no recibe la evidencia M03U del job acreditar")
        subido = self._nombre_subido_por_p20().replace(
            "${{ needs.resolve.outputs.territory_id }}", "nac08").replace("${{ github.run_id }}", "46907855327")
        self.assertEqual(_evaluar_nombre(expr, "true", "nac08", "46907855327"), subido)
        self.assertEqual(_evaluar_nombre(expr, "false", "nac08", "46907855327"), "")

    def test_p20_sigue_exigiendo_la_puerta(self):
        self.assertIs(_leer(P00)["jobs"]["p20"]["with"].get("require_generation_gate"), True)


if __name__ == "__main__":
    unittest.main()
