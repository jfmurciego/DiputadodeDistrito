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
                quedan = [p for p in (RAIZ / e["origen"]).rglob("*") if p.is_file() and not mudanza._coincide(p.relative_to(RAIZ).as_posix(), mapa.get("no_mover", []))] \
                    if (RAIZ / e["origen"]).is_dir() else ([RAIZ / e["origen"]] if (RAIZ / e["origen"]).exists() else [])
                self.assertEqual(quedan, [], f"sigue en la raíz: {e['origen']}")
            self.assertTrue((RAIZ / e["destino"]).exists() or e["destino"].endswith("/"), e["destino"])

    def test_no_queda_ruta_vieja(self):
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
            'rel="dashboard/"': 'rel="dashboard/"',  # URL del sitio publicado (p40: se concatena a PAGE_URL)
            '<a href="dashboard/">': '<a href="dashboard/">',
            'fetch("/visor/x.json")': 'fetch("/visor/x.json")',  # URL absoluta del sitio
            "https://x.invalid/visor/v4/": "https://x.invalid/visor/v4/",
            "ruta marcada visor/v4/app.js  # mudanza:sitio": "ruta marcada visor/v4/app.js  # mudanza:sitio",
        }
        for entrada, esperado in casos.items():
            self.assertEqual(mudanza.reescribir(entrada, "x.py", mapa, orig)[0], esperado)

    def test_el_sitio_publicado_conserva_sus_urls(self):
        p40 = (RAIZ / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8")
        self.assertIn('rel="dashboard/"', p40)
        self.assertNotIn('rel="web/', p40)
        self.assertIn("/tmp/site-candidate/dashboard/", p40)
        self.assertNotIn("/tmp/site-candidate/web/", p40)

    def test_la_excepcion_de_gobernanza_solo_cubre_lo_mecanico(self):
        """R015 acotada (T-750): la lista exenta de VERSIÓN/legacy solo trae ficheros con rutas reescritas mecánicamente."""
        mapa = mudanza.cargar_mapa()
        lista = (RAIZ / "herramientas/mudanza_ficheros_reescritos.txt").read_text(encoding="utf-8").split()
        self.assertEqual(lista, sorted(set(lista)))
        for f in lista:
            self.assertTrue((RAIZ / f).is_file(), f"en la lista pero no existe: {f}")
        self.assertEqual(sorted(set(lista) & set(mapa["no_mecanicos"])), [])
        for f in ("operacion/Dockerfile", "operacion/procedimiento.sh", "operacion/ddd-local.sh", "tests/test_t297_deslinde_1_1.py"):
            self.assertNotIn(f, lista)
        for f in lista:  # nada exento puede estar bajo lo que no se reescribe (huellas, historial)
            self.assertFalse(mudanza._exento(f, mapa) and not f.startswith(("legacy/workflows/", "tests/fixtures/")), f)  # los fixtures de workflows los reescribe `refijar`

    def test_el_filtro_de_productos_publicos_ve_visor_v2(self):
        import re
        p90 = (RAIZ / ".github/workflows/p90-automatico.yml").read_text(encoding="utf-8")
        regex = re.search(r"productos='([^']+)'", p90).group(1)
        for ruta in ("visor/v2/index.html", "web/visor/v4/app.js", "datos/resultados/finales/x.json"):
            self.assertRegex(ruta, regex)

    def test_se_quedan_documentados(self):
        mapa = mudanza.cargar_mapa()
        for carpeta in ("modulos", "ddd_core", "ddd_motor2", "paquetes", "configuracion", "territorios"):
            self.assertIn(carpeta, mapa["se_quedan"])
            self.assertTrue((RAIZ / carpeta).is_dir(), carpeta)
        self.assertEqual(sorted(p.name for p in RAIZ.glob("*.md")), ["CLAUDE.md", "README.md"])


if __name__ == "__main__":
    unittest.main()
