"""T-764b: el lock exacto trae, para cada Python con que lo instala un workflow (o el Dockerfile), un hash de cada paquete con rueda por ABI.
Run 48064704617: los jobs «Histórico» de p00-campana.yml corren con el Python 3.12 de ubuntu-24.04 y el lock solo traía cp311 y cp313."""
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
# Paquetes del lock con rueda por ABI (sha256 de la rueda manylinux x86_64 en PyPI). protobuf es abi3 (cp39-abi3), el resto es py3-none-any.
POR_ABI = {
    "ortools": {
        "3.11": "9aa2c0c50a765c6a060960dcb0207bd6aeb6341f5adacb3d33e613b7e7409428",
        "3.12": "eb464a698837e7f90ca5f9b3d748b6ddf553198a70032bc77824d1cd88695d2b",
        "3.13": "38044cf39952d93cbcc02f6acdbe0a9bd3628fbf17f0d7eb0374060fa028c22e",
    }
}
PYTHON_RUNNER_POR_DEFECTO = "3.12"  # ubuntu-24.04


def hashes(texto: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for bloque in re.split(r"\n(?=\S)", texto):
        m = re.match(r"([A-Za-z0-9_.\-]+)==", bloque)
        if m:
            out[m.group(1).lower()] = set(re.findall(r"--hash=sha256:([0-9a-f]{64})", bloque))
    return out


def pythons_de_uso() -> dict[str, str]:
    """{origen: 'X.Y'} por cada job de workflow que instala el lock exacto y por el Dockerfile."""
    usos = {}
    for wf in sorted((ROOT / ".github/workflows").glob("*.yml")):
        datos = yaml.safe_load(wf.read_text(encoding="utf-8"))
        for nombre, job in (datos.get("jobs") or {}).items():
            pasos = job.get("steps") or []
            if not any("requirements-exacto.lock" in (s.get("run") or "") for s in pasos):
                continue
            py = PYTHON_RUNNER_POR_DEFECTO
            for s in pasos:
                if "setup-python" in (s.get("uses") or ""):
                    v = str((s.get("with") or {}).get("python-version", ""))
                    py = ".".join(v.split(".")[:2]) if v else py
            usos[f"{wf.name}::{nombre}"] = py
    m = re.search(r"^FROM python:(\d+\.\d+)", (ROOT / "operacion/Dockerfile").read_text(encoding="utf-8"), re.M)
    usos["operacion/Dockerfile"] = m.group(1)
    return usos


def faltan(lock: dict[str, set[str]], usos: dict[str, str]) -> list[str]:
    malos = []
    for origen, py in usos.items():
        for paquete, por_py in POR_ABI.items():
            if por_py[py] not in lock.get(paquete, set()):
                malos.append(f"{origen}: {paquete} sin hash para Python {py}")
    return malos


class LockExactoTieneHashPorAbi(unittest.TestCase):
    def setUp(self):
        self.lock = hashes((ROOT / "operacion/requirements-exacto.lock").read_text(encoding="utf-8"))
        self.usos = pythons_de_uso()

    def test_se_detectan_los_usos(self):
        self.assertEqual(self.usos["p00-campana.yml::historico"], "3.12")
        self.assertIn("p20-distritos.yml", " ".join(self.usos))
        self.assertEqual(self.usos["operacion/Dockerfile"], "3.11")

    def test_cada_uso_tiene_su_hash(self):
        self.assertEqual(faltan(self.lock, self.usos), [])

    def test_control_negativo_sin_hash_cp312(self):
        sin = {k: set(v) for k, v in self.lock.items()}
        sin["ortools"].discard(POR_ABI["ortools"]["3.12"])
        fallos = faltan(sin, self.usos)
        self.assertTrue(fallos and all("Python 3.12" in f for f in fallos), fallos)


if __name__ == "__main__":
    unittest.main()
