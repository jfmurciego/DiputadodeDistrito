# -*- coding: utf-8 -*-
"""Mudanza del repositorio (T-750, D-293): no queda ninguna ruta vieja y la herramienta es idempotente.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Prueba de la mudanza
FECHA: 2026-12-06
ESTADO: candidato
CAMBIOS: fichero nuevo.
MOTIVO: la mudanza de la raíz (herramientas/mudanza.py) debe fallar si algún fichero conserva una ruta vieja.
ANTERIOR: ninguna (fichero nuevo)
"""
import importlib.util
import json
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("mudanza", RAIZ / "herramientas" / "mudanza.py")
mudanza = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mudanza)


class Mudanza(unittest.TestCase):
    def test_origenes_ya_no_existen(self):
        mapa = mudanza.cargar_mapa()
        for e in mapa["mover"]:
            if "*" in e["origen"]:
                self.assertEqual([p.name for p in RAIZ.glob(e["origen"])], [], e["origen"])
            else:
                self.assertFalse((RAIZ / e["origen"]).exists(), f"sigue en la raíz: {e['origen']}")
            self.assertTrue((RAIZ / e["destino"]).exists() or e["destino"].endswith("/"), e["destino"])

    def test_no_queda_ruta_vieja(self):
        # Solo en un árbol con git (la imagen de CI no lo trae).
        if not (RAIZ / ".git").exists():
            self.skipTest("sin .git")
        self.assertEqual(mudanza.rutas_viejas(), [])

    def test_reescritura(self):
        mapa = mudanza.cargar_mapa()
        orig = {"visor": "web/visor", "Dockerfile": "operacion/Dockerfile"}
        casos = {
            "python visor/x.py": "python web/visor/x.py",
            "ROOT / \"visor\" / \"a\"": "ROOT / \"web/visor\" / \"a\"",
            "docs/ESTUDIOS/visor/x": "docs/ESTUDIOS/visor/x",  # subcarpeta de otra: no se toca
            "el visor muestra": "el visor muestra",  # prosa
            "web/visor/x": "web/visor/x",  # idempotente
            "docker build -f Dockerfile .": "docker build -f operacion/Dockerfile .",
        }
        for entrada, esperado in casos.items():
            self.assertEqual(mudanza.reescribir(entrada, "x.py", mapa, orig)[0], esperado)

    def test_se_quedan_documentados(self):
        mapa = mudanza.cargar_mapa()
        for carpeta in ("modulos", "ddd_core", "ddd_motor2", "paquetes", "configuracion", "territorios"):
            self.assertIn(carpeta, mapa["se_quedan"])
            self.assertTrue((RAIZ / carpeta).is_dir(), carpeta)
        self.assertEqual(sorted(p.name for p in RAIZ.glob("*.md")), ["CLAUDE.md", "README.md"])


if __name__ == "__main__":
    unittest.main()
