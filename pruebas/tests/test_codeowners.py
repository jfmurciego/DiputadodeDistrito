#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test de gobernanza M-A9GOB-09 — `.github/CODEOWNERS` vivo y alineado con `RUTAS_PROTEGIDAS`
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A9GOB-05) encontró 6 de 14 patrones de CODEOWNERS sin ningún fichero (`/ddd_core/`, `/modulos/`, …) y
  sin cubrir `.claude/`, `CLAUDE.md`, `LICENSE`, `operacion/`. Mientras «Require review from Code Owners» siga desactivado (decisión del
  propietario) el fichero es declarativo: este test lo mantiene vivo y alineado con `RUTAS_PROTEGIDAS` (lo que el auto-merge nunca fusiona
  solo). Falla si un patrón no casa con ningún fichero, si falta una ruta crítica o si una ruta protegida queda sin dueño.
  No activa nada en GitHub ni toca `decidir_auto_merge.py`.
"""
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import decidir_auto_merge as dam  # noqa: E402

CODEOWNERS = ROOT / ".github" / "CODEOWNERS"

# Rutas críticas (literales de la auditoría M-A9GOB-09 y de lo que ya protegía el fichero): cada una debe existir y tener dueño.
CRITICAS = (
    "motor/ddd_core/config.py",
    "motor/modulos/05_optimizar_distritos.py",
    "motor/configuracion/controles_obligatorios.yaml",
    "pruebas/tests/test_controles_obligatorios.py",
    ".github/workflows/p40-publicacion.yml",
    ".github/CODEOWNERS",
    ".github/dependabot.yml",
    ".claude/hooks/guardia_git.py",
    ".claude/settings.json",
    ".claude/rules/gobernanza.md",
    "CLAUDE.md",
    "LICENSE",
    "CITATION.cff",
    "documentacion/AVISOS_LICENCIA.md",
    "operacion/Dockerfile",
    "operacion/requirements.lock",
    "archivo/docs/ESTUDIOS/T145_PODA_R2/SHA256_APROBADO.txt",
)
# Rutas de `RUTAS_PROTEGIDAS` que hoy no casan con ningún fichero: `CODEOWNERS` suelto (el fichero vive en `.github/`, ya protegido) y las
# rutas viejas de la mudanza (`# mudanza:vieja`). Solo puede encoger: una ruta protegida nueva sin ficheros es casi siempre una errata.
PROTEGIDAS_SIN_FICHERO = {
    "CODEOWNERS",
    "tests/test_controles_obligatorios.py", "tests/test_auto_merge.py", "tests/test_t596_paut.py",  # mudanza:vieja
    "tests/test_t550_exigir_revision.py", "tests/test_t550_enganche_revisor.py",  # mudanza:vieja
}


def patrones(texto):
    """[(patrón, [dueños])] de un CODEOWNERS (sin comentarios ni líneas en blanco)."""
    out = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#"):
            trozos = linea.split()
            out.append((trozos[0], trozos[1:]))
    return out


def traducir(patron):
    """Patrón de CODEOWNERS (sintaxis de gitignore) → regex sobre rutas relativas con «/»: ancla con «/» inicial o intermedio,
    `*` no cruza directorios, `**` sí, y un patrón casa con el fichero o con todo lo que cuelga de un directorio que case."""
    solo_directorio = patron.endswith("/")
    ancla = patron.startswith("/") or "/" in patron.rstrip("/")
    p = patron.strip("/")
    i, rx = 0, ""
    while i < len(p):
        if p.startswith("**/", i):
            rx += "(?:.*/)?"
            i += 3
        elif p.startswith("/**", i) and i + 3 == len(p):
            rx += "/.*"
            i += 3
        elif p.startswith("**", i):
            rx += ".*"
            i += 2
        elif p[i] == "*":
            rx += "[^/]*"
            i += 1
        elif p[i] == "?":
            rx += "[^/]"
            i += 1
        else:
            rx += re.escape(p[i])
            i += 1
    if not ancla:
        rx = "(?:.*/)?" + rx
    return re.compile(rx + ("/.*" if solo_directorio else "(?:/.*)?"))


def casa(patron, ruta):
    return traducir(patron).fullmatch(ruta) is not None


def muertos(lista, ficheros):
    """Patrones que no casan con ningún fichero."""
    return [p for p, _ in lista if not any(traducir(p).fullmatch(f) for f in ficheros)]


def dueños(lista, ruta):
    """Dueños de una ruta: los del último patrón que casa (como GitHub)."""
    res = []
    for p, d in lista:
        if casa(p, ruta):
            res = d
    return res


def ficheros_del_repo():
    out = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d != ".git"]
        for f in files:
            out.append((Path(base) / f).relative_to(ROOT).as_posix())
    return sorted(out)


class Codeowners(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lista = patrones(CODEOWNERS.read_text(encoding="utf-8"))
        cls.ficheros = ficheros_del_repo()
        cls.existentes = set(cls.ficheros)

    def test_cada_patron_casa_con_algun_fichero(self):
        self.assertTrue(self.lista)
        self.assertEqual(muertos(self.lista, self.ficheros), [], "patrones de CODEOWNERS sin ningún fichero: quítalos o corrige la ruta")

    def test_formato_y_sin_repetidos(self):
        vistos = set()
        for p, d in self.lista:
            self.assertTrue(p.startswith("/"), f"{p}: sin ancla «/» inicial (casaría en cualquier carpeta)")
            self.assertTrue(d and all(x.startswith("@") for x in d), f"{p}: sin dueño @usuario")
            self.assertNotIn(p, vistos, f"{p}: repetido")
            vistos.add(p)

    def test_rutas_criticas_presentes_y_con_dueno(self):
        for ruta in CRITICAS:
            with self.subTest(ruta=ruta):
                self.assertIn(ruta, self.existentes, "la ruta crítica de la lista ya no existe: actualiza CRITICAS")
                self.assertTrue(dueños(self.lista, ruta), f"{ruta} sin dueño en CODEOWNERS")
        self.assertTrue(any(dueños(self.lista, f) for f in self.ficheros if re.fullmatch(r"motor/territorios/[^/]+/config/.+", f)),
                        "las configuraciones de territorio (motor/territorios/*/config/) no tienen dueño")

    def test_rutas_protegidas_del_auto_merge_cubiertas(self):
        """Todo lo que `RUTAS_PROTEGIDAS` impide fusionar solo tiene dueño en CODEOWNERS (prefijo o ruta exacta, como `protegidas()`)."""
        sin_fichero = set()
        for ruta in dam.RUTAS_PROTEGIDAS:
            propios = [f for f in self.ficheros if f.startswith(ruta)]
            if not propios:
                sin_fichero.add(ruta)
            for f in propios:
                with self.subTest(protegida=ruta, fichero=f):
                    self.assertTrue(dueños(self.lista, f), f"{f} (ruta protegida «{ruta}») sin dueño en CODEOWNERS")
        self.assertLessEqual(sin_fichero, PROTEGIDAS_SIN_FICHERO, "ruta protegida sin ningún fichero (¿errata?)")

    # Controles negativos: el test debe ponerse en rojo.
    def test_negativo_el_buscador_de_muertos_detecta_los_seis_de_la_auditoria(self):
        viejos = patrones(
            "/ddd_core/ @a\n/modulos/ @a\n/configuracion/controles_obligatorios.yaml @a\n/territorios/*/config/ @a\n"
            "/tests/test_controles_obligatorios.py @a\n/.zenodo.json @a\n/motor/ddd_core/ @a\n/CITATION.cff @a\n")
        self.assertEqual(muertos(viejos, self.ficheros), [
            "/ddd_core/", "/modulos/", "/configuracion/controles_obligatorios.yaml", "/territorios/*/config/",
            "/tests/test_controles_obligatorios.py", "/.zenodo.json"])

    def test_negativo_una_ruta_protegida_sin_dueno_se_ve(self):
        sin_operacion = [(p, d) for p, d in self.lista if p != "/operacion/"]
        self.assertFalse(dueños(sin_operacion, "operacion/Dockerfile"))
        self.assertFalse(dueños([("/.github/workflows/", ["@a"])], ".github/dependabot.yml"))

    def test_traductor_de_patrones(self):
        for patron, ruta, esperado in (
            ("/operacion/", "operacion/Dockerfile", True),
            ("/operacion/", "motor/operacion/Dockerfile", False),
            ("/operacion/", "operacion", False),  # con «/» final solo casa lo de dentro de un directorio
            ("/LICENSE", "LICENSE", True),
            ("/LICENSE", "documentacion/LICENSE", False),
            ("/.claude/", ".claude/hooks/guardia_git.py", True),
            ("/.claude/", ".claudex/a", False),
            ("/motor/territorios/*/config/", "motor/territorios/aut01/config/a.yaml", True),
            ("/motor/territorios/*/config/", "motor/territorios/aut01/otro/a.yaml", False),
            ("/motor/territorios/*/config/", "motor/territorios/a/b/config/a.yaml", False),
            ("/CLAUDE.md", "CLAUDE.md", True),
            ("/.github/CODEOWNERS", ".github/CODEOWNERS", True),
            ("**/config/", "motor/territorios/aut01/config/a.yaml", True),
        ):
            with self.subTest(patron=patron, ruta=ruta):
                self.assertEqual(casa(patron, ruta), esperado)


if __name__ == "__main__":
    unittest.main()
