"""T-735 — RUTAS_ROBOT admite las tres rutas YAML de la preparación territorial de 2025 de aut01..aut19 (Ceuta y Melilla incluidas).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: P00 47367120519 («Desde el principio», aut18 y aut19): «Registrar fuentes territoriales preparadas» salió con
  CAPTURA_RUTA_NO_ROBOT al escribir `motor/territorios/aut18/config/aut18_2025.yaml`. T-612b (D-249) solo había ampliado nac01..nac52; el
  propietario autorizó aut01..aut19 en el chat de la tarea (05-12). No es regresión de #1205.
QUÉ PRUEBA: (1) la lista que leen captura y cierre (`campana_estado.rutas_robot`) y el `grep -vE` del job `cambios` admiten las tres
  rutas de aut01..aut19 y rechazan las vecinas (control negativo); (2) el ensayo de la captura de P11 con git real para aut18:
  contrato reescrito + declaración nueva + evidencia nueva pasan sin CAPTURA_RUTA_NO_ROBOT, y con una ruta ajena el mismo
  recorrido sigue fallando; (3) `plan_cierre` admite esas rutas. Rutas literales; sin estado vivo.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT))

import campana_estado as ce  # noqa: E402
import campana_registro as cr  # noqa: E402
from tests.test_t379_3b_campana_registro import Base  # noqa: E402

SHA = "0123456789abcdef" * 4
ADMITIDAS = [
    "motor/territorios/aut18/config/aut18_2025.yaml",
    "motor/territorios/aut19/config/aut19_2025.yaml",
    "motor/territorios/aut18/config/fuentes_oficiales.yaml",
    f"motor/territorios/aut18/evidencia/fuentes_territoriales/2025/{SHA}/47367120519/fuentes_oficiales.yaml",
    f"motor/territorios/aut19/evidencia/fuentes_territoriales/2025/{SHA}/1/fuentes_oficiales.yaml",
    "motor/territorios/aut01/config/aut01_2025.yaml",
    "motor/territorios/aut10/config/fuentes_oficiales.yaml",
]
RECHAZADAS = [
    "motor/territorios/aut20/config/aut20_2025.yaml",                      # fuera de aut01..aut19
    "motor/territorios/aut00/config/fuentes_oficiales.yaml",
    "motor/territorios/aut18/config/aut19_2025.yaml",                      # NN del nombre distinto del de la carpeta
    "motor/territorios/aut19/config/aut18_2025.yaml",
    "motor/territorios/aut18/config/aut18_2023.yaml",                      # otra edición
    "motor/territorios/aut18/config/contrato.yaml",                        # otro fichero de config/
    "motor/territorios/aut18/config/sub/fuentes_oficiales.yaml",
    f"motor/territorios/aut18/evidencia/otra_carpeta/2025/{SHA}/1/fuentes_oficiales.yaml",
    f"motor/territorios/aut18/evidencia/fuentes_territoriales/2023/{SHA}/1/fuentes_oficiales.yaml",
    f"motor/territorios/aut18/evidencia/fuentes_territoriales/2025/{SHA[:-1]}/1/fuentes_oficiales.yaml",
    f"motor/territorios/aut18/evidencia/fuentes_territoriales/2025/{SHA.upper()}/1/fuentes_oficiales.yaml",
    f"motor/territorios/aut18/evidencia/fuentes_territoriales/2025/{SHA}/x1/fuentes_oficiales.yaml",
    f"motor/territorios/aut18/evidencia/fuentes_territoriales/2025/{SHA}/1/otro.yaml",
    "motor/territorios/aut18/evidencia/fuentes_oficiales.yaml",
    "motor/territorios/aut18/config/../../motor/herramientas/x.yaml",           # salida con «..»
    "motor/territorios/nac18/config/aut18_2025.yaml",                      # carpeta de provincia con nombre de comunidad
]


class RutasRobotPython(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patron = ce.rutas_robot(ROOT)

    def test_admite_las_tres_rutas(self):
        for r in ADMITIDAS:
            with self.subTest(r=r):
                self.assertTrue(self.patron.match(r))

    def test_rechaza_las_vecinas(self):
        for r in RECHAZADAS:
            with self.subTest(r=r):
                self.assertIsNone(self.patron.match(r))

    def test_lo_anterior_sigue_igual(self):
        self.assertTrue(self.patron.match("motor/territorios/nac43/config/nac43_2025.yaml"))
        self.assertIsNone(self.patron.match("motor/configuracion/catalogo_preparacion.yaml"))
        self.assertIsNone(self.patron.match("motor/herramientas/intruso.py"))

    def test_el_cierre_admite_las_rutas(self):
        alm = ce.AlmacenLocal(Path("/nonexistent-t735"))
        plan = ce.plan_cierre(alm, "900", "refs/heads/main", "1", False, ADMITIDAS)
        self.assertEqual(plan["ficheros"], sorted(ADMITIDAS))
        with self.assertRaises(ce.EstadoError):
            ce.plan_cierre(alm, "900", "refs/heads/main", "1", False, [RECHAZADAS[0]])


@unittest.skipUnless(shutil.which("grep"), "sin grep")
class RutasRobotGrep(unittest.TestCase):
    def test_grep_da_lo_mismo(self):
        texto = (ROOT / ".github/workflows/p90-automatico.yml").read_text(encoding="utf-8")
        expr = re.search(r"RUTAS_ROBOT:\s*'([^']+)'", texto).group(1)
        entrada = "\n".join(ADMITIDAS + RECHAZADAS) + "\n"
        r = subprocess.run(["grep", "-vE", expr], input=entrada, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.splitlines(), RECHAZADAS)


CONTRATO = "motor/territorios/aut18/config/aut18_2025.yaml"
DECLARACION = "motor/territorios/aut18/config/fuentes_oficiales.yaml"
EVIDENCIA = f"motor/territorios/aut18/evidencia/fuentes_territoriales/2025/{SHA}/47367120519/fuentes_oficiales.yaml"


class CapturaDeP11EnAut18(Base):
    """Ensayo del paso «Capturar el registro (campaña)» de P11 con git real: lo que la preparación escribe para Ceuta."""

    def setUp(self):
        super().setUp()
        from tests.test_t379_3b_campana_registro import escribir, git
        escribir(self.origen, CONTRATO, "package_sha256: viejo\n")
        escribir(self.origen, DECLARACION, "fuentes: viejas\n")
        git(self.origen, "add", "-A")
        git(self.origen, "commit", "-qm", "aut18")

    def test_p11_de_aut18_pasa_sin_captura_ruta_no_robot(self):
        cap = self.registrar_en_ensayo("aut18", 10, {
            CONTRATO: "package_sha256: nuevo\n",
            DECLARACION: "fuentes: nuevas\n",
            EVIDENCIA: "fuentes: nuevas\n",
        }, nombre="p11_registrar")
        tipos = {e["ruta"]: e["tipo"] for e in cap["entradas"]}
        self.assertEqual(tipos, {CONTRATO: "texto", DECLARACION: "texto", EVIDENCIA: "nuevo"})

    def test_control_negativo_una_ruta_ajena_sigue_fallando(self):
        with self.assertRaises(cr.RegistroError) as e:
            self.registrar_en_ensayo("aut18", 10, {CONTRATO: "package_sha256: nuevo\n", "motor/herramientas/intruso.py": "x\n"},
                                     nombre="p11_registrar")
        self.assertIn("CAPTURA_RUTA_NO_ROBOT", str(e.exception))
        with self.assertRaises(cr.RegistroError):
            self.registrar_en_ensayo("aut18", 11, {"motor/territorios/aut20/config/aut20_2025.yaml": "x\n"}, nombre="p11_registrar")


if __name__ == "__main__":
    unittest.main()
