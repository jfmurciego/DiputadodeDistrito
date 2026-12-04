"""T-397 (D-155): nombres visibles de los workflows vivos (lista de Actions sin basura).

T-397b (D-159): con botón (workflow_dispatch en la UI) → «P…» sin «_»; sin botón → «_P…» (al final de la lista).
Literales de la decisión, no recalculados del código. Las `_reutilizable-*` (workflow_call, «Interno · P<n>0 …») quedan fuera:
las fija test_corte_5_0_0_equivalencias y no tienen botón ni se buscan; renombrarlas exigiría tocar 3 ficheros compartidos y sus fixtures.
"""
import re
import unittest
from pathlib import Path

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows"
NOMBRE = re.compile(r"^name:\s*(.+?)\s*$", re.M)


def nombre(f: Path) -> str:
    return NOMBRE.search(f.read_text(encoding="utf-8")).group(1).strip("'\"")


class NombresWorkflows(unittest.TestCase):
    def vivos(self):
        return [f for f in sorted(WF.glob("*.yml")) if not f.name.startswith("_reutilizable-")]

    CON_BOTON = {
        "p10-fuentes.yml": "P10 Fuentes", "p20-distritos.yml": "P20 Distritos",
        "p30-resultados-electorales.yml": "P30 Resultados electorales", "p40-publicacion.yml": "P40 Publicación",
        "p50-publicacion-academica.yml": "P50 Publicación académica", "p70-archivo.yml": "P70 Archivo",
        "p80-verificacion-motor.yml": "P80 Verificación del motor",
        "p00-campana.yml": "P00 Campaña",  # T-379 PR 3 (diseño T-378 §9: mismo nombre que la 00 mientras convivan)
    }
    SIN_BOTON = {
    }
    # Pendientes de T-379 2a (#888, turno exclusivo): se pasan a SIN_BOTON después de fusionarla.
    PENDIENTES_2A = {
    }
    # T-614: retirados con nombre fijado por el propietario; conservan su botón (workflow_dispatch) pero llevan «_» y « · ».
    RETIRADOS = {}  # T-591a-3c: la 00 y la Legislatura se borraron (última versión en legacy/workflows/)

    def test_con_boton_sin_guion_bajo(self):
        for f, esperado in self.CON_BOTON.items():
            self.assertEqual(nombre(WF / f), esperado, f)
            self.assertRegex(esperado, r"^P\d0 ")

    def test_sin_boton_con_guion_bajo(self):
        for f, esperado in self.SIN_BOTON.items():
            self.assertEqual(nombre(WF / f), esperado, f)
            self.assertRegex(esperado, r"^_P\d0 ")

    def test_pendientes_2a_sin_cambiar(self):
        for f, esperado in self.PENDIENTES_2A.items():
            self.assertEqual(nombre(WF / f), esperado, f)

    def test_cadena_paso_interno(self):
        """T-591b (opción A del Planificador): la cadena es el único paso interno de la P00, sin botón."""
        self.assertEqual(nombre(WF / "p00-cadena.yml"), "P00 Campaña · paso interno (no se lanza)")

    def test_retirados_t614_nombre_y_boton_reales(self):
        for f, esperado in self.RETIRADOS.items():
            self.assertEqual(nombre(WF / f), esperado, f)
            self.assertRegex((WF / f).read_text(encoding="utf-8"), r"(?m)^  workflow_dispatch:", f)

    def test_pruebas_de_sistema_t683e(self):
        """T-683e (aprobado por el Planificador): pruebas en macOS y Windows de los guiones del espejo; solo pull_request, sin botón."""
        self.assertEqual(nombre(WF / "espejo-guiones-so.yml"), "_Pruebas · guiones del espejo (macOS y Windows)")

    def test_p90_automatico_conserva_su_nombre(self):
        """T-596 (D-239): se llama «PAUT Automáticos» y lleva dentro la fusión (por `repository_dispatch`, no `workflow_run`)."""
        self.assertEqual(nombre(WF / "p90-automatico.yml"), "PAUT Automáticos")

    def test_todos_cubiertos_y_sin_interno(self):
        conocidos = set(self.CON_BOTON) | set(self.SIN_BOTON) | set(self.PENDIENTES_2A) | set(self.RETIRADOS) | {"p90-automatico.yml", "p00-cadena.yml", "espejo-guiones-so.yml"}
        self.assertEqual({f.name for f in self.vivos()}, conocidos)
        for f in self.vivos():
            self.assertNotIn("Interno", nombre(f), f.name)

    def test_control_negativo(self):
        """El patrón rechaza un nombre sin botón sin «_» y uno con botón con «_»."""
        self.assertIsNone(re.match(r"^_P\d0 ", "P90 Automático — Revisor de PR"))
        self.assertIsNone(re.match(r"^P\d0 ", "_P90 Automático — Revisor de PR"))

    def test_nombres_unicos(self):
        # Única excepción: P00 nueva repite «P00 Campaña» de la 00 mientras convivan (T-379 PR 3, diseño T-378 §9).
        self.assertFalse((WF / "ejecucion-completa-proyecto.yml").exists())  # T-591a-3c: ya no hay nombre que repetir
        ns = [nombre(f) for f in WF.glob("*.yml")]
        self.assertEqual(len(ns), len(set(ns)), ns)

    def test_nadie_busca_los_nombres_viejos(self):
        for f in WF.glob("*.yml"):
            t = f.read_text(encoding="utf-8")
            for lista in re.findall(r"^\s*workflows:\s*\[(.*?)\]", t, re.M | re.S):
                self.assertNotIn("Fusión automática", lista, f.name)
                self.assertNotIn("Revisor de PR", lista, f.name)
                self.assertNotIn("Elección", lista, f.name)
                self.assertNotIn("Legislatura", lista, f.name)


if __name__ == "__main__":
    unittest.main()
