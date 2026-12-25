"""Política de seguridad del repositorio (auditoría M-A9GOB-01): SECURITY.md en la raíz y ajustes de GitHub documentados.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: el repositorio es público y guarda en Actions las claves de R2, el token de Zenodo y el de Claude, pero no tenía
  política de seguridad (`community/profile`: `security_policy: null`) ni la guía de ajustes pedía activar el escaneo de
  secretos ni el aviso privado de vulnerabilidades. GitHub reconoce `SECURITY.md` en la raíz (`.github/` es ruta protegida).
QUÉ COMPRUEBA: (1) `SECURITY.md` existe en la raíz; (2) nombra el canal de contacto (aviso privado de GitHub y, mientras no
  esté activo, la incidencia sin detalles técnicos); (3) no contiene ninguna dirección de correo salvo dominios de ejemplo;
  (4) declara alcance, versión soportada, plazos y qué no es una vulnerabilidad; (5) `documentacion/GUIA_AJUSTES_GITHUB.md`
  cita los cuatro ajustes que solo puede activar el propietario, cada uno con su ruta de menú.
NO COMPRUEBA: que los ajustes estén activos en GitHub (se comprueba con `gh api`, comandos en la guía).
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECURITY = ROOT / "SECURITY.md"
GUIA = ROOT / "documentacion" / "GUIA_AJUSTES_GITHUB.md"

CORREO = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")
DOMINIOS_DE_EJEMPLO = {"example.com", "example.org", "example.net"}

# Los cuatro ajustes con el nombre que muestra la interfaz de GitHub.
AJUSTES = ("Secret scanning", "Push protection", "Private vulnerability reporting", "Dependabot security updates")


def correos_no_permitidos(texto: str) -> list[str]:
    """Direcciones de correo del texto cuyo dominio no es de ejemplo (un `mailto:` también se detecta por su dirección)."""
    return [c for c in CORREO.findall(texto) if c.rsplit("@", 1)[1].lower() not in DOMINIOS_DE_EJEMPLO]


def _leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


class PoliticaDeSeguridad(unittest.TestCase):
    def test_existe_security_md_en_la_raiz(self):
        self.assertTrue(SECURITY.is_file(), "falta SECURITY.md en la raíz (GitHub solo la reconoce en la raíz, docs/ o .github/; .github/ es ruta protegida)")

    def test_nombra_el_canal_de_contacto(self):
        texto = _leer(SECURITY)
        self.assertIn("Report a vulnerability", texto)  # botón del aviso privado de GitHub
        self.assertIn("Security Advisories", texto)
        self.assertIn("Private vulnerability reporting", texto)  # lo activa el propietario (guía de ajustes)
        self.assertIn("Seguridad: solicitud de contacto", texto)  # canal mientras el aviso privado no esté activo
        self.assertRegex(texto, r"(?i)sin detalles t[eé]cnicos")

    def test_no_contiene_correos_personales(self):
        texto = _leer(SECURITY)
        self.assertEqual(correos_no_permitidos(texto), [])
        self.assertNotIn("mailto:", texto)

    def test_el_detector_de_correos_distingue_personales_y_de_ejemplo(self):
        self.assertEqual(correos_no_permitidos("escribe a persona@gmail.com o a Otra.Persona+x@universidad.es"),
                         ["persona@gmail.com", "Otra.Persona+x@universidad.es"])
        self.assertEqual(correos_no_permitidos("formato: nombre@example.com, otro@EXAMPLE.org"), [])
        self.assertEqual(correos_no_permitidos("menciona a @usuario y a «Report a vulnerability»"), [])

    def test_declara_alcance_version_plazos_y_exclusiones(self):
        texto = _leer(SECURITY)
        self.assertIn("AGPL-3.0-only", texto)
        self.assertIn("sin valor oficial", texto)  # los mapas son simulaciones
        self.assertRegex(texto, r"(?is)versiones soportadas.*`main`")
        self.assertRegex(texto, r"(?i)acuse[^.\n]*7 días")
        self.assertRegex(texto, r"(?i)evaluaci[oó]n[^.\n]*30 días")
        self.assertRegex(texto, r"(?i)no es una vulnerabilidad")


class GuiaDeAjustesDeGitHub(unittest.TestCase):
    def test_cita_los_cuatro_ajustes_con_su_ruta_de_menu(self):
        texto = _leer(GUIA)
        for ajuste in AJUSTES:
            with self.subTest(ajuste=ajuste):
                lineas = [l for l in texto.splitlines() if ajuste in l]
                self.assertTrue(lineas, f"la guía no cita el ajuste «{ajuste}»")
                self.assertTrue(any("Settings" in l for l in lineas), f"el ajuste «{ajuste}» no lleva su ruta de menú (Settings → …)")

    def test_la_guia_enlaza_la_pagina_de_seguridad_y_explica_el_porque(self):
        texto = _leer(GUIA)
        self.assertIn("/settings/security_analysis", texto)
        self.assertIn("SECURITY.md", texto)  # el aviso privado es el canal que nombra la política
        self.assertIn("private-vulnerability-reporting", texto)  # comprobación por API del aviso privado


if __name__ == "__main__":
    unittest.main()
