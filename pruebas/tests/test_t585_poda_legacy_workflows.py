"""T-585 PR 2 (D-235): `archivo/legacy/workflows/` no vuelve a crecer por encima del límite de la regla de poda.

Regla (archivo/docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/DISENO.md, §B5): se conserva la copia a la que apunta ANTERIOR en cada
workflow vigente, la citada por tests, fixtures, herramientas, skills, reglas o docs, y la última versión de cada
workflow retirado. El resto se borra (sigue en la historia de git). Tras la poda T-705 quedan 219 ficheros; el límite
deja seis de margen para las subidas de versión en curso.
Lee el árbol de ficheros (sin git). T-705: la imagen de CI (`.dockerignore` 1.4.6) solo trae los .yml de la raíz de
`archivo/legacy/workflows/` y `retirados_20261031/`; allí el recuento total (238 en main) nunca se veía y el test pasaba en
verde sin vigilar el límite. Ahora hay dos comprobaciones: en la imagen, el recuento visible contra LIMITE_IMAGEN (=
LIMITE menos los 21 ficheros de las carpetas por fecha, que no crecen); en el árbol completo, el total contra LIMITE y
esas carpetas contra su tope. Ninguna se salta: se aplican las dos que corresponden al árbol que haya.
"""
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ROOT / "archivo/legacy" / "workflows"
REGEX_ANTERIOR = r"(?m)^#\s*ANTERIOR\b[^:\n]*:\s*(.*)$"
LIMITE = 225  # literal de la regla aprobada; no se recalcula del repositorio
CARPETAS_FUERA_DE_IMAGEN = 21  # r038 10, consolidacion-interfaz 4, cleanup 3, interfaz 2, local_first 1, p0_operational 1
LIMITE_IMAGEN = LIMITE - CARPETAS_FUERA_DE_IMAGEN  # lo que la imagen de CI puede ver: raíz *.yml + retirados_20261031/


def contar(carpeta: Path) -> int:
    return sum(1 for p in carpeta.rglob("*") if p.is_file())


def contar_visible(carpeta: Path) -> int:
    """Lo que ve la imagen de CI según `.dockerignore`: los .yml de la raíz y retirados_20261031/."""
    raiz = sum(1 for p in carpeta.glob("*.yml") if p.is_file())
    return raiz + contar(carpeta / "retirados_20261031")


def es_arbol_completo(carpeta: Path) -> bool:
    """Árbol del repositorio (no la imagen): existen las carpetas por fecha que `.dockerignore` deja fuera."""
    return (carpeta / "r038").is_dir()


class PodaLegacyWorkflows(unittest.TestCase):
    def test_no_supera_el_limite(self):
        self.assertTrue(LEGACY.is_dir(), "falta archivo/legacy/workflows/")
        msg = "borra las copias no citadas (ver la regla en .claude/rules/workflows.md)"
        v = contar_visible(LEGACY)
        self.assertLessEqual(v, LIMITE_IMAGEN, f"archivo/legacy/workflows/ visible en la imagen: {v}; límite {LIMITE_IMAGEN}: {msg}")
        if es_arbol_completo(LEGACY):
            n = contar(LEGACY)
            self.assertLessEqual(n, LIMITE, f"archivo/legacy/workflows/ tiene {n} ficheros; límite {LIMITE}: {msg}")
            self.assertLessEqual(n - v, CARPETAS_FUERA_DE_IMAGEN,
                                 f"las carpetas por fecha tienen {n - v}; tope {CARPETAS_FUERA_DE_IMAGEN}: {msg}")

    def test_anterior_de_vigentes_existe(self):
        for w in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
            for linea in re.findall(REGEX_ANTERIOR, w.read_text(encoding="utf-8")):
                for ruta in re.findall(r"archivo/legacy/workflows/[^\s,;`)'\"]+", linea):
                    self.assertTrue((ROOT / ruta.rstrip(".")).is_file(), f"{w.name}: falta {ruta}")

    def test_control_negativo_regex_acepta_las_dos_formas(self):
        for linea in ("# ANTERIOR: archivo/legacy/workflows/a_v1.0.0.yml", "# ANTERIOR (1.3.4): archivo/legacy/workflows/a_v1.3.4.yml"):
            self.assertTrue(re.findall(REGEX_ANTERIOR, linea), linea)

    def test_control_negativo_el_recuento_de_imagen_ve_solo_raiz_y_retirados(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "a_v1.0.0.yml").write_text("a")
            (d / "retirados_20261031").mkdir()
            (d / "retirados_20261031" / "b.yml").write_text("b")
            (d / "r038").mkdir()
            (d / "r038" / "c.yml").write_text("c")
            self.assertEqual(contar(d), 3)
            self.assertEqual(contar_visible(d), 2)
            self.assertTrue(es_arbol_completo(d))

    def test_control_negativo_el_contador_detecta_el_exceso(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for i in range(LIMITE + 1):
                (d / f"x_v1.0.{i}.yml").write_text("a")
            self.assertGreater(contar(d), LIMITE)


if __name__ == "__main__":
    unittest.main()
