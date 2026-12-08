"""T-764: todo job que lanza la cadena de época (`contrato_historico_epoca.py cadena`, que forma distritos con OR-Tools) instala
`operacion/requirements-exacto.lock` igual que p20-distritos.yml, y después del lock normal. Run 48045495281: nac28 cayó con FORMACION_SIN_ORTOOLS."""
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
EXACTO = "python -m pip install --disable-pip-version-check --no-deps --require-hashes --requirement operacion/requirements-exacto.lock"
NORMAL = "-r operacion/requirements.lock"


def fallos(wf: dict) -> list[str]:
    """Jobs que llaman a la cadena y no instalan el lock exacto (con sus flags) tras el lock normal."""
    malos = []
    for nombre, job in wf["jobs"].items():
        runs = [s.get("run", "") for s in job.get("steps", [])]
        if not any("contrato_historico_epoca.py cadena" in r for r in runs):
            continue
        i_n = next((i for i, r in enumerate(runs) if NORMAL in r), None)
        i_e = next((i for i, r in enumerate(runs) if "--no-deps" in r and "--require-hashes" in r and "operacion/requirements-exacto.lock" in r), None)
        if i_n is None or i_e is None or i_e <= i_n:
            malos.append(nombre)
    return malos


class HistoricoInstalaOrtools(unittest.TestCase):
    def setUp(self):
        self.wf = yaml.safe_load((ROOT / ".github/workflows/p00-campana.yml").read_text(encoding="utf-8"))

    def test_los_tres_jobs_historicos_instalan_el_lock_exacto(self):
        con_cadena = [n for n, j in self.wf["jobs"].items() if any("contrato_historico_epoca.py cadena" in s.get("run", "") for s in j.get("steps", []))]
        self.assertEqual(sorted(con_cadena), ["historico", "historico_2", "historico_prueba"])
        self.assertEqual(fallos(self.wf), [])
        for n in con_cadena:
            self.assertTrue(any(s.get("run", "").startswith(EXACTO) for s in self.wf["jobs"][n]["steps"]), n)

    def test_mismo_lock_y_flags_que_p20(self):
        p20 = (ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8")
        self.assertIn("--no-deps --require-hashes --requirement operacion/requirements-exacto.lock", p20)
        self.assertIn("ortools==", (ROOT / "operacion/requirements-exacto.lock").read_text(encoding="utf-8"))

    def test_control_negativo_sin_el_lock_exacto_o_antes_del_normal(self):
        sin = yaml.safe_load(yaml.safe_dump(self.wf))
        sin["jobs"]["historico"]["steps"] = [s for s in sin["jobs"]["historico"]["steps"] if "requirements-exacto" not in s.get("run", "")]
        self.assertEqual(fallos(sin), ["historico"])
        orden = yaml.safe_load(yaml.safe_dump(self.wf))
        st = orden["jobs"]["historico_2"]["steps"]
        i = next(i for i, s in enumerate(st) if "requirements-exacto" in s.get("run", ""))
        st[i - 1], st[i] = st[i], st[i - 1]
        self.assertEqual(fallos(orden), ["historico_2"])


if __name__ == "__main__":
    unittest.main()
