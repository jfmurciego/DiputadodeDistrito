# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.1.2
# CAMBIOS 1.1.2: T-591a-3c: la 00 y la Legislatura se borran; sus aserciones se retiran con gemelo o motivo (ver docs/registro).
# CAMBIOS 1.1.1 (T-377, D-138): «P30 Distritos — P33 Alternativas» (06) se retira: ya no hay referencias por nombre a ella ni su entorno `produccion`.
# CAMBIOS 1.1.0: T-215 (paso 4 del corte), nombres v5: la 05 es «P50 Publicación» y la 06 «P30 Distritos — P33 Alternativas»
#   (siguen exigiendo `produccion`); el forense dispara con «P00 Campaña» (D-61/D-78), sin tolerancia al nombre viejo.
# FECHA: 2026-11-10
# ANTERIOR: legacy/tests/test_corte_5_0_0_equivalencias_v1.1.1_20261201.py
"""T-198: guardas previas al corte 5.0.0 (D-61): referencias entre flujos y entornos de producción."""
import re
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import generar_equivalencias_5_0_0 as gen  # noqa: E402

WF = ROOT / ".github" / "workflows"
NOMBRE_05 = "P40 Publicación"  # T-372


def _nombres():
    out = {}
    for f in sorted(WF.glob("*.yml")):
        m = re.search(r"^name:\s*(.+?)\s*$", f.read_text(encoding="utf-8"), re.M)
        out[f.name] = m.group(1).strip("'\"") if m else None
    return out


class ReferenciasPorNombre(unittest.TestCase):
    def test_workflow_run_y_github_workflow_nombran_flujos_existentes(self):
        existentes = set(_nombres().values())
        encontradas = []
        for f in sorted(WF.glob("*.yml")):
            txt = "\n".join(l for l in f.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#"))
            refs = re.findall(r"""github\.workflow\s*==\s*(?:'([^']+)'|"([^"]+)")""", txt)
            refs = [a or b for a, b in refs]
            for lista in re.findall(r"^\s*workflows:\s*\[(.*?)\]", txt, re.M | re.S):
                refs += [a or b for a, b in re.findall(r"'([^']+)'|\"([^\"]+)\"", lista)]
            for r in refs:
                encontradas.append((f.name, r))
                self.assertIn(r, existentes, f"{f.name} nombra un flujo inexistente: {r!r}")
        esperadas = sorted([
            ("p40-publicacion.yml", NOMBRE_05),
            ("p40-publicacion.yml", NOMBRE_05),  # T-554: `if` de la puerta `confirmar` (solo el botón de P40, no la 00)
            ("p40-publicacion.yml", NOMBRE_05),  # T-554: `if` de `preparar` (exige la puerta cuando el botón no simula)
            ("p90-automatico.yml", "P00 Campaña"),  # forense, D-61/D-78 (T-366)
        ])
        self.assertEqual(sorted(encontradas), esperadas, "referencia por nombre nueva o perdida: revisa y actualiza la lista")

    def test_05_y_06_siguen_exigiendo_produccion(self):
        casos = {
            "p40-publicacion.yml": (NOMBRE_05, 1),
        }
        for fich, (nombre, n) in casos.items():
            txt = (WF / fich).read_text(encoding="utf-8")
            self.assertEqual(_nombres()[fich], nombre)
            lineas = [l for l in txt.splitlines() if re.match(r"\s*environment:", l) and "produccion" in l]
            self.assertEqual(len(lineas), n, fich)
            for l in lineas:
                self.assertIn(f"github.workflow == '{nombre}'", l, fich)
                self.assertIn("workflow_dispatch", l)




class Equivalencias(unittest.TestCase):
    def test_documento_generado_al_dia(self):
        doc = ROOT / "docs" / "ARQUITECTURA" / "EQUIVALENCIAS_5_0_0.md"
        self.assertEqual(doc.read_text(encoding="utf-8"), gen.generar(), "ejecuta tests/generar_equivalencias_5_0_0.py")

    def test_recuentos_y_sufijo_350(self):
        self.assertEqual(len(gen.territorios()), 71)
        v = gen.variantes_350()
        self.assertEqual(len(v), 49)
        for viejo, padre, nuevo in v:
            self.assertTrue(viejo.startswith("congreso350_"))
            self.assertEqual(nuevo, padre.lower() + "-350")

    def test_flujos_de_la_tabla_existen_en_disco(self):
        nombres = _nombres()
        retirados = {"activacion-por-eleccion.yml",  # T-589: retirado; la tabla del corte lo conserva como historia
                     "gestor-campanas.yml",  # T-591a-2: ídem
                     "ejecucion-completa-proyecto.yml", "preparacion-legislatura-vigente.yml"}  # T-591a-3c: ídem
        for fich, _, _, nombre_v5 in gen.FLUJOS:
            if fich in retirados:
                self.assertNotIn(fich, nombres)
                continue
            self.assertEqual(nombres.get(fich), nombre_v5, fich)

    def test_nombres_visibles_unicos_y_con_codigo_v5(self):
        """Lista de Actions: cada flujo del corte con código de fase o ARC/Interno, sin nombres repetidos."""
        nombres = _nombres()
        # Única excepción (T-379 PR 3, diseño T-378 §9): P00 nueva y la 00 se llaman «P00 Campaña» mientras convivan
        # (el disparo de P90 por nombre sirve para las dos); la PR de retirada borra la 00.
        self.assertNotIn("ejecucion-completa-proyecto.yml", nombres)  # T-591a-3c: retirada; la P00 es p00-campana.yml
        self.assertEqual(len(set(nombres.values())), len(nombres), "dos flujos con el mismo nombre visible")
        for fich, _, flujo, nombre_v5 in gen.FLUJOS:
            self.assertTrue(nombre_v5.lstrip("_").startswith(flujo.split(" ")[0]), fich)
        self.assertEqual(nombres["p70-archivo.yml"], "P70 Archivo")  # T-368
        self.assertEqual(nombres["p90-automatico.yml"], "PAUT Automáticos")  # T-366, T-596 (D-239)
        internos = [n for f, n in nombres.items() if f.startswith("_reutilizable-")]
        self.assertTrue(internos and all(re.match(r"^Interno · P\d0 ", n) for n in internos), internos)


if __name__ == "__main__":
    unittest.main()
