"""T-626 (D-252 c): con el electoral activo, si el job `par` de la cadena falla (exit 60-67), ese territorio no sigue
a puerta 03 ni a P30: el mapa queda sano y lo electoral pendiente, como con el par incompatible (T-591b).
Los pasos de shell se ejecutan bajo `bash -eo pipefail`, como en GitHub."""
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_t591b_cadena_huecos import VIGENTE, condicion, ejecutar, leer, paso

ANTERIOR = Path(__file__).resolve().parents[2] / "archivo/legacy" / "workflows" / "p00-cadena_v1.3.0_20261201.yml"


def par_con_exit(job_par, codigo):
    """Ejecuta el paso real `par` con un `python` de mentira que sale con `codigo`; devuelve su rc.
    Con 0, el `python` de mentira deja el JSON del par con el commit HEAD de un repositorio temporal."""
    with tempfile.TemporaryDirectory() as d:
        bin_ = Path(d, "bin")
        bin_.mkdir()
        py = bin_ / "python"
        if codigo == 0:
            git = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True, text=True).stdout.strip()
            git("init", "-q")
            git("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "--allow-empty", "-m", "x")
            head = git("rev-parse", "HEAD")
            Path(d, "motor").mkdir()  # T-754: receipt_path es relativo a motor/
            Path(d, "motor", "receipt.json").write_text("{}")
            py.write_text('#!/bin/bash\nif [[ "$*" == *--persist* ]]; then\n'
                          f'echo \'{{"receipt_path":"receipt.json","pair_sha256":"{"e" * 64}","promotion_sha":"{head}"}}\' > .ddd-prepared-source-pair.json\nfi\nexit 0\n')
        else:
            py.write_text(f"#!/bin/bash\nexit {codigo}\n")
        py.chmod(py.stat().st_mode | stat.S_IEXEC)
        out = Path(d, "out")
        out.touch()
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", paso(job_par, "par")["run"]], cwd=d, capture_output=True, text=True,
                           env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "TERRITORY": "x", "GITHUB_OUTPUT": str(out)})
        return r.returncode


def cierre(j, electoral, par):
    """Salidas de «Cerrar P10» y si siguen puerta 03, P30 y el cierre electoral; el par fue `par` (resultado del job)."""
    rc, out = ejecutar(paso(j["cerrar_p10"], "electoral")["run"],
                       {"ELECTORAL": electoral, "P12": "success", "P12_OUTCOME": "READY", "PAR": par,
                        "PAR_COMPATIBLE": "true" if par == "success" else ""})
    v = {"needs.cerrar_p20.result": "success", "needs.cerrar_p20.outputs.sano": "true", "needs.plan.outputs.electoral": electoral,
         "needs.cerrar_p10.outputs.electoral_pendiente": out.get("pendiente", "")}
    puerta_03 = condicion(j["puerta_03"]["if"], v)
    v["needs.puerta_03.result"] = "success" if puerta_03 else "skipped"
    return rc, out, puerta_03, condicion(j["p30"]["if"], v), condicion(paso(j["cerrar_p30"], "cerrar_territorial")["if"], v)


class ParFalla(unittest.TestCase):
    def setUp(self):
        self.j = leer(VIGENTE)["jobs"]

    def test_par_en_61_deja_el_mapa_y_la_electoral_pendiente(self):
        self.assertEqual(par_con_exit(self.j["par"], 61), 61)  # el paso real falla con ese código
        rc, out, puerta_03, p30, territorial = cierre(self.j, "true", "failure")
        self.assertEqual(rc, 0)
        self.assertEqual(out, {"pendiente": "true", "estado": "TERRITORIAL_READY_PAIR_FAILED"})
        self.assertFalse(puerta_03)
        self.assertFalse(p30)
        self.assertTrue(territorial)  # el manifiesto: mapa sano con la huella `electoral` pendiente
        self.assertNotIn("par", paso(self.j["cerrar_p10"], "cerrar")["env"]["OBLIGATORIOS"])  # no aparta el territorio

    def test_todos_los_exit_60_a_67_cuentan_como_fallo_del_par(self):
        for codigo in range(60, 68):
            self.assertEqual(par_con_exit(self.j["par"], codigo), codigo)

    def test_par_en_0_sigue_como_hoy(self):
        self.assertEqual(par_con_exit(self.j["par"], 0), 0)  # el paso real termina bien
        rc, out, puerta_03, p30, territorial = cierre(self.j, "true", "success")
        self.assertEqual((rc, out), (0, {"pendiente": "false", "estado": ""}))
        self.assertTrue(puerta_03)
        self.assertTrue(p30)
        self.assertFalse(territorial)

    def test_sin_electoral_un_par_fallido_no_cambia_nada(self):
        rc, out, puerta_03, p30, territorial = cierre(self.j, "false", "failure")
        self.assertEqual(out["pendiente"], "false")
        self.assertFalse(puerta_03)  # sin electoral no hay puerta 03 (como antes)

    def test_par_saltado_o_cancelado_no_es_fallo(self):
        for par in ("skipped", "cancelled"):
            rc, out, *_ = cierre(self.j, "true", par)
            self.assertEqual(out["pendiente"], "false", par)

    def test_la_1_3_0_dejaba_seguir_a_puerta_03_con_el_par_fallido(self):
        if not ANTERIOR.is_file():  # la imagen de CI solo trae parte de archivo/legacy/
            self.skipTest("sin copia legacy de la 1.3.0")
        rc, out, puerta_03, p30, territorial = cierre(leer(ANTERIOR)["jobs"], "true", "failure")
        self.assertEqual(out["pendiente"], "false")
        self.assertTrue(puerta_03)


if __name__ == "__main__":
    unittest.main()
