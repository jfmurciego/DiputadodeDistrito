"""T-585 PR 2 (D-235): `legacy/workflows/` no vuelve a crecer por encima del límite de la regla de poda.

Regla (docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/DISENO.md, §B5): se conserva la copia a la que apunta ANTERIOR en cada
workflow vigente, la citada por tests, fixtures, herramientas, skills, reglas o docs, y la última versión de cada
workflow retirado. El resto se borra (sigue en la historia de git). Tras la poda quedan 218 ficheros; el límite deja
siete de margen para las subidas de versión en curso.
Lee el árbol de ficheros (sin git). La imagen de CI incluye los .yml de la raíz de `legacy/workflows/` (`.dockerignore`
1.4.6): allí el recuento no ve las carpetas por fecha, pero sí todo lo que puede crecer y los ANTERIOR de los vigentes.
"""
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "legacy" / "workflows"
REGEX_ANTERIOR = r"(?m)^#\s*ANTERIOR\b[^:\n]*:\s*(.*)$"
LIMITE = 225  # literal de la regla aprobada; no se recalcula del repositorio


def contar(carpeta: Path) -> int:
    return sum(1 for p in carpeta.rglob("*") if p.is_file())


class PodaLegacyWorkflows(unittest.TestCase):
    def test_no_supera_el_limite(self):
        self.assertTrue(LEGACY.is_dir(), "falta legacy/workflows/")
        n = contar(LEGACY)
        self.assertLessEqual(n, LIMITE, f"legacy/workflows/ tiene {n} ficheros; límite {LIMITE}: "
                             "borra las copias no citadas (ver la regla en .claude/rules/workflows.md)")

    def test_anterior_de_vigentes_existe(self):
        for w in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
            for linea in re.findall(REGEX_ANTERIOR, w.read_text(encoding="utf-8")):
                for ruta in re.findall(r"legacy/workflows/[^\s,;`)'\"]+", linea):
                    self.assertTrue((ROOT / ruta.rstrip(".")).is_file(), f"{w.name}: falta {ruta}")

    def test_control_negativo_regex_acepta_las_dos_formas(self):
        for linea in ("# ANTERIOR: legacy/workflows/a_v1.0.0.yml", "# ANTERIOR (1.3.4): legacy/workflows/a_v1.3.4.yml"):
            self.assertTrue(re.findall(REGEX_ANTERIOR, linea), linea)

    def test_control_negativo_el_contador_detecta_el_exceso(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for i in range(LIMITE + 1):
                (d / f"x_v1.0.{i}.yml").write_text("a")
            self.assertGreater(contar(d), LIMITE)


if __name__ == "__main__":
    unittest.main()
