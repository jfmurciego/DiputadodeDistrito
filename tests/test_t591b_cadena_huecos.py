"""T-591b (D-252): la cadena de P00 Campaña cubre tres huecos que dejaba la 00 antigua.

(b) Fuente electoral no apta (P12 con `allow_source_gap_success`, SKIPPED_ELECTORAL_SOURCE_INVALID): mapa sano y
    parte electoral pendiente (TERRITORIAL_READY_ELECTORAL_PENDING), no un territorio apartado.
(c) Par incompatible (el par acredita otro paquete territorial que el de la cadena): igual
    (TERRITORIAL_READY_PAIR_INCOMPATIBLE), como `select_territorial_for_prepared_pair` en la 00.
(d) P30 recibe el digest acreditado por la puerta 02 para leer la copia durable de R2 (T-573).
Cada caso falla con la cadena 1.2.0 (copia en legacy) y pasa con la vigente. Los pasos de shell nuevos se ejecutan
bajo `bash -eo pipefail`, como en GitHub.
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
VIGENTE = ROOT / ".github" / "workflows" / "p00-cadena.yml"
ANTERIOR = ROOT / "legacy" / "workflows" / "p00-cadena_v1.2.0_20261201.yml"
D1, D2 = "a" * 64, "b" * 64


def leer(ruta):
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


def paso(job, id_):
    return next((p for p in job["steps"] if p.get("id") == id_), None)


def ejecutar(script, env, cwd=None):
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "out"
        out.touch()
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=cwd or d, capture_output=True, text=True,
                           env={**os.environ, **env, "GITHUB_OUTPUT": str(out)})
        salidas = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l)
        return r.returncode, salidas


def condicion(expr, valores):
    """Evalúa un `if` de GitHub hecho de `a == 'x'`, `a != 'x'`, `&&`, `||` y `!cancelled()` (cierto)."""
    e = expr.strip()
    e = re.sub(r"^\$\{\{\s*|\s*\}\}$", "", e).replace("!cancelled()", "True")
    e = re.sub(r"([\w.\-]+) (==|!=) '([^']*)'", lambda m: repr((valores.get(m.group(1), "") == m.group(3)) == (m.group(2) == "==")), e)
    return eval(e.replace("&&", " and ").replace("||", " or "), {})  # solo literales True/False tras sustituir


def hueco_b_cubierto(d):
    j = d["jobs"]
    if j["p12"]["with"].get("allow_source_gap_success") is not True:  # la P12 ya lo admitía en la 1.2.0
        return False
    s = paso(j["cerrar_p10"], "electoral")
    if s is None:
        return False
    rc, out = ejecutar(s["run"], {"ELECTORAL": "true", "P12": "success", "P12_OUTCOME": "SKIPPED_ELECTORAL_SOURCE_INVALID",
                                  "PAR": "skipped", "PAR_COMPATIBLE": ""})
    v = {"needs.cerrar_p20.result": "success", "needs.cerrar_p20.outputs.sano": "true", "needs.plan.outputs.electoral": "true",
         "needs.cerrar_p10.outputs.electoral_pendiente": out.get("pendiente", "")}
    return (rc == 0 and out == {"pendiente": "true", "estado": "TERRITORIAL_READY_ELECTORAL_PENDING"}
            and not condicion(j["puerta_03"]["if"], v)
            and condicion(paso(j["cerrar_p30"], "cerrar_territorial")["if"], v)
            and not condicion(paso(j["cerrar_p30"], "cerrar")["if"], v))


def hueco_c_cubierto(d):
    j = d["jobs"]
    s = paso(j["par"], "compat")
    if s is None:
        return False
    with tempfile.TemporaryDirectory() as d_:
        Path(d_, ".ddd-pair-plan.json").write_text('{"plans":[{"territorial_candidate":{"artifact_sha256":"sha256:%s"}}]}' % D2)
        rc, out = ejecutar(s["run"], {"DIGEST_CADENA": "sha256:" + D1}, cwd=d_)
    if (rc, out) != (0, {"compatible": "false"}):
        return False
    rc, out = ejecutar(paso(j["cerrar_p10"], "electoral")["run"],
                       {"ELECTORAL": "true", "P12": "success", "P12_OUTCOME": "READY", "PAR": "success", "PAR_COMPATIBLE": "false"})
    return rc == 0 and out == {"pendiente": "true", "estado": "TERRITORIAL_READY_PAIR_INCOMPATIBLE"}


def hueco_d_cubierto(d):
    return d["jobs"]["p30"]["with"].get("territorial_product_artifact_digest") == "${{ needs.puerta_02.outputs.artifact_digest }}"


class Huecos(unittest.TestCase):
    def setUp(self):
        self.d = leer(VIGENTE)
        self.j = self.d["jobs"]

    def test_la_1_2_0_tiene_los_tres_huecos(self):
        if not ANTERIOR.is_file():  # la imagen de CI solo trae parte de legacy/
            self.skipTest("sin copia legacy de la 1.2.0")
        viejo = leer(ANTERIOR)
        self.assertFalse(hueco_b_cubierto(viejo))
        self.assertFalse(hueco_c_cubierto(viejo))
        self.assertFalse(hueco_d_cubierto(viejo))

    def test_b_fuente_electoral_no_apta_deja_el_mapa_y_la_electoral_pendiente(self):
        self.assertTrue(hueco_b_cubierto(self.d))

    def test_c_par_incompatible_deja_el_mapa_y_la_electoral_pendiente(self):
        self.assertTrue(hueco_c_cubierto(self.d))
        # los pasos que materializan y registran el par no corren con el par incompatible
        for s in self.j["par"]["steps"]:
            if s.get("name") in ("Verificar artefactos efectivos completos", "Capturar el registro (campaña)") or s.get("id") == "par":
                self.assertEqual(s.get("if"), "${{ steps.compat.outputs.compatible == 'true' }}", s.get("name"))

    def test_d_p30_recibe_el_digest_de_la_puerta_02(self):
        self.assertTrue(hueco_d_cubierto(self.d))

    def test_modo_normal_sin_cambios(self):
        """Fuente apta y par compatible: electoral no pendiente, puerta 03 y cierre electoral como antes."""
        with tempfile.TemporaryDirectory() as d_:
            Path(d_, ".ddd-pair-plan.json").write_text('{"plans":[{"territorial_candidate":{"artifact_sha256":"%s"}}]}' % D1)
            self.assertEqual(ejecutar(paso(self.j["par"], "compat")["run"], {"DIGEST_CADENA": "sha256:" + D1}, cwd=d_),
                             (0, {"compatible": "true"}))
        rc, out = ejecutar(paso(self.j["cerrar_p10"], "electoral")["run"],
                           {"ELECTORAL": "true", "P12": "success", "P12_OUTCOME": "READY", "PAR": "success", "PAR_COMPATIBLE": "true"})
        self.assertEqual((rc, out), (0, {"pendiente": "false", "estado": ""}))
        v = {"needs.cerrar_p20.result": "success", "needs.cerrar_p20.outputs.sano": "true", "needs.plan.outputs.electoral": "true",
             "needs.cerrar_p10.outputs.electoral_pendiente": "false"}
        self.assertTrue(condicion(self.j["puerta_03"]["if"], v))
        self.assertTrue(condicion(paso(self.j["cerrar_p30"], "cerrar")["if"], v))
        self.assertFalse(condicion(paso(self.j["cerrar_p30"], "cerrar_territorial")["if"], v))

    def test_identidad_ausente_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as d_:
            Path(d_, ".ddd-pair-plan.json").write_text('{"plans":[{"territorial_candidate":{}}]}')
            rc, out = ejecutar(paso(self.j["par"], "compat")["run"], {"DIGEST_CADENA": "sha256:" + D1}, cwd=d_)
        self.assertEqual(rc, 67)
        self.assertEqual(out, {})

    def test_p12_fallido_sigue_apartando(self):
        """Un P12 que falla técnicamente no se reclasifica como electoral pendiente."""
        rc, out = ejecutar(paso(self.j["cerrar_p10"], "electoral")["run"],
                           {"ELECTORAL": "true", "P12": "failure", "P12_OUTCOME": "", "PAR": "skipped", "PAR_COMPATIBLE": ""})
        self.assertEqual(out["pendiente"], "false")
        self.assertIn("p12", paso(self.j["cerrar_p10"], "cerrar")["env"]["OBLIGATORIOS"].split(" || ")[-1])


if __name__ == "__main__":
    unittest.main()
