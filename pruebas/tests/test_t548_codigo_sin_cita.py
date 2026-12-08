"""T-548 (D1): todo fichero de código tiene una cita viva (workflow, otro código o configuración) o un motivo escrito.

La lista de motivos es `archivo/docs/ESTUDIOS/T-548_inventario/codigo_sin_cita_motivos.csv`. Una cita es el nombre del fichero
(sin `.py`) como palabra completa en otro fichero versionado; un nombre construido en ejecución no se detecta, por eso
el motivo existe. El método es el del inventario (`archivo/docs/ESTUDIOS/T-548_TESTS_Y_CODIGO_SIN_USO_2026-11-30.md`, apartado 4).
Lee el árbol versionado con git: sin git (imagen de la suite) se salta.
"""
import csv
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOTIVOS = ROOT / "archivo" / "docs" / "ESTUDIOS" / "T-548_inventario" / "codigo_sin_cita_motivos.csv"
FUERA_DE_CODIGO = ("pruebas/tests/", "archivo/legacy/", "docs/", "archivo/docs/", ".claude/", "motor/paquetes/", "web/visor/", "lanzadores/")
FIXTURES = ("fixtures/", "/fixtures")
CONFIG = (".yml", ".yaml", ".json", ".sh", ".toml", ".cfg", ".ini", ".ps1", ".txt")
DECISIONES = {"manual", "candidato_retirada"}


def _versionados():
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [p for p in out.decode("utf-8").split("\0") if p]


def _es_codigo(p):
    return (p.endswith(".py") and not p.startswith(FUERA_DE_CODIGO) and not any(f in p for f in FIXTURES)
            and not Path(p).name.startswith("test_") and Path(p).name != "__init__.py")


def _es_citador(p):
    if p == "motor/configuracion/catalogo_preparacion.yaml":
        return False  # estado vivo que regeneran las campañas; un test que lo abre entra en la repetición de T-696
    if p.startswith((".github/",)):
        return True
    if p.startswith(("pruebas/tests/", "archivo/legacy/", "docs/", "archivo/docs/")) or any(f in p for f in FIXTURES):
        return False
    return p.endswith(".py") or p.endswith(CONFIG) or Path(p).name.startswith("operacion/Dockerfile")


def _leer_motivos():
    with MOTIVOS.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class CodigoSinCita(unittest.TestCase):
    def test_los_motivos_estan_completos(self):
        filas = _leer_motivos()
        self.assertGreater(len(filas), 0)
        vistos = set()
        for fila in filas:
            with self.subTest(fichero=fila["fichero"]):
                self.assertNotIn(fila["fichero"], vistos, "fichero repetido en la lista de motivos")
                vistos.add(fila["fichero"])
                self.assertIn(fila["decision"], DECISIONES)
                self.assertGreater(len(fila["motivo"].strip()), 20, "motivo vacío o demasiado corto")

    def test_todo_codigo_sin_cita_tiene_motivo(self):
        ficheros = _versionados()
        if ficheros is None or not (ROOT / ".git").exists():
            self.skipTest("sin git: la imagen de la suite no trae el árbol versionado")
        codigo = [p for p in ficheros if _es_codigo(p)]
        palabras = {}
        for p in ficheros:
            if _es_citador(p):
                try:
                    if (ROOT / p).stat().st_size <= 2_000_000:
                        palabras[p] = set(re.findall(r"\w+", (ROOT / p).read_text(encoding="utf-8", errors="ignore")))
                except OSError:
                    continue
        sin_cita = [p for p in codigo
                    if not any(Path(p).stem in w for q, w in palabras.items() if q != p)]
        con_motivo = {f["fichero"] for f in _leer_motivos()}
        faltan = sorted(set(sin_cita) - con_motivo)
        self.assertEqual(
            faltan, [],
            "código sin cita viva ni motivo: añade una cita (workflow, código o configuración) o una fila con su motivo en "
            + str(MOTIVOS.relative_to(ROOT)))

    def test_los_motivos_apuntan_a_ficheros_que_existen(self):
        for fila in _leer_motivos():
            with self.subTest(fichero=fila["fichero"]):
                self.assertTrue((ROOT / fila["fichero"]).is_file(), "motivo de un fichero que ya no existe: quita la fila")


if __name__ == "__main__":
    unittest.main()
