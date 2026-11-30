"""T-585 PR 2 (D-235): `legacy/workflows/` no vuelve a crecer por encima del límite de la regla de poda.

Regla (docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/DISENO.md, §B5): se conserva la copia a la que apunta ANTERIOR en cada
workflow vigente, la citada por tests, fixtures, herramientas, skills, reglas o docs, y la última versión de cada
workflow retirado. El resto se borra (sigue en la historia de git). Tras la poda quedan 201 ficheros; el límite deja
nueve de margen para las subidas de versión en curso.
La imagen de CI excluye `legacy/` salvo lo declarado en `.dockerignore`: allí solo se ven las copias declaradas, así que
la comprobación del recuento solo es concluyente en el árbol completo (local y job guardián).
"""
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "legacy" / "workflows"
LIMITE = 210  # literal de la regla aprobada; no se recalcula del repositorio
COMPLETO = (ROOT / ".git").exists()


def contar(carpeta: Path) -> int:
    return sum(1 for p in carpeta.rglob("*") if p.is_file())


class PodaLegacyWorkflows(unittest.TestCase):
    @unittest.skipUnless(COMPLETO and LEGACY.is_dir(), "árbol incompleto (imagen de CI)")
    def test_no_supera_el_limite(self):
        n = contar(LEGACY)
        self.assertLessEqual(n, LIMITE, f"legacy/workflows/ tiene {n} ficheros; límite {LIMITE}: "
                             "borra las copias no citadas (ver la regla en .claude/rules/workflows.md)")

    @unittest.skipUnless(COMPLETO and LEGACY.is_dir(), "árbol incompleto (imagen de CI)")
    def test_anterior_de_vigentes_existe(self):
        for w in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
            for linea in re.findall(r"(?m)^#\s*ANTERIOR:\s*(.*)$", w.read_text(encoding="utf-8")):
                for ruta in re.findall(r"legacy/workflows/[^\s,;`)'\"]+", linea):
                    self.assertTrue((ROOT / ruta.rstrip(".")).is_file(), f"{w.name}: falta {ruta}")

    def test_control_negativo_el_contador_detecta_el_exceso(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for i in range(LIMITE + 1):
                (d / f"x_v1.0.{i}.yml").write_text("a")
            self.assertGreater(contar(d), LIMITE)


if __name__ == "__main__":
    unittest.main()
