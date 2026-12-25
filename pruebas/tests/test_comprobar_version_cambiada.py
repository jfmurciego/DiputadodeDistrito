#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas del guardián de la PR «un fichero versionado que cambia sube su VERSIÓN» (hallazgo del 20-12 de la auditoría).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ COMPRUEBA: con repositorios de Git sintéticos y sin red, qué hace `motor/herramientas/comprobar_version_cambiada.py`: (1) lee la
  cabecera en comentario o en docstring, solo en las 80 primeras líneas y solo con la palabra en mayúsculas; (2) falla si un fichero
  `.py` de `motor/` o `pruebas/` con cabecera cambia sin cambiar su VERSIÓN, también renombrado con cambios, y si pierde la cabecera;
  (3) deja pasar lo que sube, los ficheros nuevos y borrados, los renombrados sin cambios, lo que no tiene cabecera y lo que está fuera
  del alcance (`archivo/`, fixtures, `.yml`, otras carpetas); (4) compara con la base común, no con la punta de `main`: lo que `main` metió
  después de abrir la PR no cuenta contra ella; (5) la exención escrita en la entrada de registro de la propia PR vale solo con motivo, solo
  si la PR la añade o la modifica y avisa si no casa con nada; (6) falla cerrado sin base común o con una base desconocida; (7) `--modo aviso`
  no falla; (8) avisa si el ANTERIOR de lo que sube apunta a una copia de `archivo/legacy/` que no existe.
MOTIVO: sin estas pruebas el guardián podría dejar pasar justo lo que se escribió para detener (un cambio sin VERSIÓN, como #1585).
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("comprobar_version_cambiada", ROOT / "motor/herramientas/comprobar_version_cambiada.py")
cv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cv)

# solo el directorio de las copias, sin nombre de fichero: test_t545_legacy exige que toda ruta literal completa a una copia exista de verdad
COPIAS = "archivo/legacy/herramientas/"
HERRAMIENTA = "motor/herramientas/a.py"
OTRA = "motor/herramientas/b.py"
TEST = "pruebas/tests/test_a.py"
REGISTRO = "documentacion/registro/2026-12-20_rama.md"


def docstring(version: str, cuerpo: str = "x = 1") -> str:
    return f'"""Modulo.\n\nPROYECTO: Diputado de Distrito\nVERSIÓN: {version} · FECHA: 2026-12-20 · ESTADO: candidato\nANTERIOR: ninguna (fichero nuevo)\n"""\n{cuerpo}\n'


def comentario(version: str, cuerpo: str = "x = 1") -> str:
    return f"# PROYECTO: Diputado de Distrito\n# VERSIÓN: {version}\n# ANTERIOR: ninguna (fichero nuevo)\n{cuerpo}\n"


def sin_cabecera(cuerpo: str = "x = 1") -> str:
    return f"# un modulo sin cabecera versionada\n{cuerpo}\n"


class Repo:
    """Un repositorio de Git en un directorio temporal, con la rama `main` y las operaciones que usan las pruebas."""

    def __init__(self, directorio: str):
        self.d = Path(directorio)
        self.git("init", "-q", "-b", "main")

    def git(self, *args: str) -> str:
        r = subprocess.run(["git", "-C", str(self.d), "-c", "user.email=a@b.c", "-c", "user.name=t", "-c", "commit.gpgsign=false", *args],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
        return r.stdout.strip()

    def escribir(self, ruta: str, texto: str) -> None:
        destino = self.d / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto, encoding="utf-8")

    def borrar(self, ruta: str) -> None:
        (self.d / ruta).unlink()

    def commit(self, mensaje: str = "c") -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", mensaje)
        return self.git("rev-parse", "HEAD")


def escenario(base: dict[str, str], cambios: dict[str, str | None], renombres: dict[str, str] | None = None) -> tuple[tempfile.TemporaryDirectory, Repo, str, str]:
    """Rama `main` con `base`; rama `pr` que aplica `cambios` (None borra) y `renombres` (antes -> después, con git mv). Devuelve base y cabeza."""
    tmp = tempfile.TemporaryDirectory()
    repo = Repo(tmp.name)
    for ruta, texto in base.items():
        repo.escribir(ruta, texto)
    base_sha = repo.commit("base")
    repo.git("checkout", "-q", "-b", "pr")
    for antes, despues in (renombres or {}).items():
        (repo.d / despues).parent.mkdir(parents=True, exist_ok=True)
        repo.git("mv", antes, despues)
    for ruta, texto in cambios.items():
        if texto is None:
            repo.borrar(ruta)
        else:
            repo.escribir(ruta, texto)
    return tmp, repo, base_sha, repo.commit("pr")


class Cabecera(unittest.TestCase):
    def test_comentario_docstring_y_sin_acento(self):
        self.assertEqual(cv.version_de(comentario("1.2.3")), "1.2.3")
        self.assertEqual(cv.version_de(docstring("2.0.1")), "2.0.1")
        self.assertEqual(cv.version_de("# VERSION: 3.4\n"), "3.4")
        self.assertEqual(cv.version_de("VERSIÓN: v5.6.7 (UI 5.6.7)\n"), "5.6.7")

    def test_lo_que_no_es_la_cabecera_no_cuenta(self):
        self.assertIsNone(cv.version_de(None))
        self.assertIsNone(cv.version_de(sin_cabecera()))
        self.assertIsNone(cv.version_de("NOMBRE DE VERSIÓN: 9.9.9\n"))     # otra clave
        self.assertIsNone(cv.version_de("versión: 1.0.0 en minúsculas\n"))  # solo la clave en mayúsculas
        self.assertIsNone(cv.version_de("# VERSIÓN: sin número\n"))
        self.assertIsNone(cv.version_de("\n" * 80 + "VERSIÓN: 1.0.0\n"))      # fuera de las 80 primeras líneas
        self.assertEqual(cv.version_de("\n" * 79 + "VERSIÓN: 1.0.0\n"), "1.0.0")  # la línea 80 aún cuenta

    def test_alcance(self):
        for ruta in (HERRAMIENTA, TEST, "motor/ddd_core/m.py", "pruebas/evals/x.py"):
            self.assertTrue(cv.del_alcance(ruta), ruta)
        for ruta in (COPIAS + "a_v1.0.0.py", "pruebas/tests/fixtures/f.py", "web/visor/x.py", "documentacion/x.md",
                     "motor/herramientas/x.yml", "motor/configuracion/x.json", "motor/__pycache__/x.py", "motor/a/__pycache__/x.py"):
            self.assertFalse(cv.del_alcance(ruta), ruta)


class Comparacion(unittest.TestCase):
    def comprobar(self, base, cambios, renombres=None):
        tmp, repo, b, h = escenario(base, cambios, renombres)
        self.addCleanup(tmp.cleanup)
        return cv.comprobar(repo.d, b, h)

    def test_un_cambio_sin_subir_la_version_falla(self):
        r = self.comprobar({HERRAMIENTA: docstring("1.2.0")}, {HERRAMIENTA: docstring("1.2.0", "x = 2")})
        self.assertEqual([e["ruta"] for e in r["errores"]], [HERRAMIENTA])
        self.assertIn("conserva la VERSIÓN 1.2.0", r["errores"][0]["mensaje"])
        self.assertIn("Sin subir VERSIÓN", r["errores"][0]["mensaje"])
        self.assertEqual((r["revisados"], r["subieron"]), (1, 0))

    def test_cambiar_solo_la_fecha_o_el_texto_de_la_cabecera_tampoco_vale(self):
        r = self.comprobar({HERRAMIENTA: docstring("1.2.0")}, {HERRAMIENTA: docstring("1.2.0").replace("2026-12-20", "2026-12-21")})
        self.assertEqual(len(r["errores"]), 1)

    def test_subir_la_version_pasa_en_comentario_y_en_docstring(self):
        r = self.comprobar({HERRAMIENTA: docstring("1.2.0"), TEST: comentario("1.0.0")},
                           {HERRAMIENTA: docstring("1.3.0", "x = 2"), TEST: comentario("1.0.1", "y = 2")})
        self.assertEqual((r["errores"], r["revisados"], r["subieron"]), ([], 2, 2))

    def test_bajar_la_version_en_una_reversion_pasa(self):
        r = self.comprobar({HERRAMIENTA: docstring("1.3.0", "x = 2")}, {HERRAMIENTA: docstring("1.2.0")})
        self.assertEqual((r["errores"], r["subieron"]), ([], 1))

    def test_perder_la_cabecera_falla(self):
        r = self.comprobar({HERRAMIENTA: docstring("1.2.0")}, {HERRAMIENTA: sin_cabecera("x = 2")})
        self.assertEqual(len(r["errores"]), 1)
        self.assertIn("ha perdido su cabecera VERSIÓN (era 1.2.0)", r["errores"][0]["mensaje"])

    def test_solo_el_fichero_que_no_sube_falla(self):
        r = self.comprobar({HERRAMIENTA: docstring("1.0.0"), OTRA: docstring("2.0.0")},
                           {HERRAMIENTA: docstring("1.0.0", "x = 2"), OTRA: docstring("2.1.0", "x = 2")})
        self.assertEqual([e["ruta"] for e in r["errores"]], [HERRAMIENTA])
        self.assertEqual(r["subieron"], 1)

    def test_lo_que_no_se_mira(self):
        base = {HERRAMIENTA: docstring("1.0.0"), OTRA: sin_cabecera(), "pruebas/tests/fixtures/f.py": docstring("1.0.0"),
                (COPIAS + "a_v0.9.0.py"): docstring("0.9.0"), "motor/herramientas/x.yml": "# VERSIÓN: 1.0.0\n",
                "web/visor/v.py": docstring("1.0.0"), "motor/herramientas/borrada.py": docstring("1.0.0")}
        cambios = {OTRA: sin_cabecera("x = 2"), "pruebas/tests/fixtures/f.py": docstring("1.0.0", "x = 2"),
                   (COPIAS + "a_v0.9.0.py"): docstring("0.9.0", "x = 2"), "motor/herramientas/x.yml": "# VERSIÓN: 1.0.0\nz: 1\n",
                   "web/visor/v.py": docstring("1.0.0", "x = 2"), "motor/herramientas/nueva.py": docstring("1.0.0"), "motor/herramientas/borrada.py": None}
        r = self.comprobar(base, cambios)
        self.assertEqual(r["errores"], [])
        self.assertEqual((r["revisados"], r["sin_cabecera"]), (0, 1))  # OTRA cambia pero no tenía cabecera

    def test_un_renombrado_sin_cambios_no_cuenta_y_con_cambios_si(self):
        base = {HERRAMIENTA: docstring("1.0.0", "\n".join(f"x{i} = {i}" for i in range(30)))}
        r = self.comprobar(base, {}, renombres={HERRAMIENTA: "motor/herramientas/c.py"})
        self.assertEqual((r["errores"], r["revisados"]), ([], 0))
        r = self.comprobar(base, {"motor/herramientas/c.py": docstring("1.0.0", "\n".join(f"x{i} = {i}" for i in range(30)) + "\ny = 1")},
                           renombres={HERRAMIENTA: "motor/herramientas/c.py"})
        self.assertEqual([e["ruta"] for e in r["errores"]], ["motor/herramientas/c.py"])
        r = self.comprobar(base, {"motor/herramientas/c.py": docstring("1.1.0", "\n".join(f"x{i} = {i}" for i in range(30)) + "\ny = 1")},
                           renombres={HERRAMIENTA: "motor/herramientas/c.py"})
        self.assertEqual((r["errores"], r["subieron"]), ([], 1))

    def test_un_renombrado_desde_o_hacia_fuera_del_alcance_no_cuenta(self):
        copia = COPIAS + "a_v1.0.0_20261220.py"
        cuerpo = "\n".join(f"x{i} = {i}" for i in range(30))
        # una copia del archivo que vuelve a `motor/` con retoques: es un fichero nuevo para el guardián, no un cambio sin subir la VERSIÓN
        r = self.comprobar({copia: docstring("1.0.0", cuerpo)}, {HERRAMIENTA: docstring("1.0.0", cuerpo + "\ny = 1")}, renombres={copia: HERRAMIENTA})
        self.assertEqual((r["errores"], r["revisados"]), ([], 0))
        # y al revés: lo que pasa al archivo con retoques deja de estar en el alcance
        r = self.comprobar({HERRAMIENTA: docstring("1.0.0", cuerpo)}, {copia: docstring("1.0.0", cuerpo + "\ny = 1")}, renombres={HERRAMIENTA: copia})
        self.assertEqual((r["errores"], r["revisados"]), ([], 0))

    def test_compara_con_la_base_comun_y_no_con_la_punta_de_main(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Repo(tmp.name)
        repo.escribir(HERRAMIENTA, docstring("1.0.0"))
        repo.escribir(OTRA, docstring("1.0.0"))
        repo.commit("base")
        repo.git("checkout", "-q", "-b", "pr")
        repo.escribir(OTRA, docstring("1.1.0", "x = 2"))
        cabeza = repo.commit("pr")
        repo.git("checkout", "-q", "main")
        repo.escribir(HERRAMIENTA, docstring("1.1.0", "x = 3"))   # main sigue y sube otro fichero después de abrir la PR
        punta = repo.commit("main avanza")
        r = cv.comprobar(repo.d, punta, cabeza)
        self.assertEqual((r["errores"], r["revisados"], r["subieron"]), ([], 1, 1))


class Exenciones(unittest.TestCase):
    BASE = {HERRAMIENTA: docstring("1.0.0"), OTRA: docstring("1.0.0")}
    CAMBIO = {HERRAMIENTA: docstring("1.0.0", "x = 2"), OTRA: docstring("1.0.0", "x = 2")}

    def comprobar(self, registro: str | None, base=None, cambios=None):
        base = dict(base or self.BASE)
        cambios = dict(cambios or self.CAMBIO)
        if registro is not None:
            cambios[REGISTRO] = registro
        tmp, repo, b, h = escenario(base, cambios)
        self.addCleanup(tmp.cleanup)
        return cv.comprobar(repo.d, b, h)

    def test_sin_exencion_fallan_los_dos(self):
        self.assertEqual(len(self.comprobar(None)["errores"]), 2)

    def test_la_exencion_con_motivo_vale_para_lo_que_nombra(self):
        r = self.comprobar(f"## 2026-12-20 — T-1 — x\n\nSin subir VERSIÓN: {HERRAMIENTA} — cambio mecánico de rutas (D-295)\n")
        self.assertEqual([e["ruta"] for e in r["errores"]], [OTRA])
        self.assertEqual(r["exentos"], 1)
        self.assertTrue(any(a["ruta"] == HERRAMIENTA and a["nivel"] == "notice" for a in r["avisos"]))

    def test_patron_lista_negrita_y_guion_largo_o_medio(self):
        for linea in (f"- Sin subir VERSIÓN: motor/herramientas/*.py — mudanza de rutas D-293",
                      f"**Sin subir VERSIÓN:** {HERRAMIENTA}, {OTRA} — mudanza de rutas D-293",
                      f"**Sin subir VERSIÓN**: {HERRAMIENTA} {OTRA} — mudanza de rutas D-293",
                      f"Sin subir la VERSIÓN: motor/** – mudanza de rutas D-293"):
            r = self.comprobar(linea + "\n")
            self.assertEqual((r["errores"], r["exentos"]), ([], 2), linea)

    def test_sin_motivo_o_con_motivo_corto_no_vale(self):
        for linea in (f"Sin subir VERSIÓN: {HERRAMIENTA}", f"Sin subir VERSIÓN: {HERRAMIENTA} — n/a", f"Sin subir VERSIÓN: {HERRAMIENTA} — corto"):
            r = self.comprobar(linea + "\n")
            self.assertEqual(len(r["errores"]), 2, linea)

    def test_un_motivo_corto_avisa(self):
        r = self.comprobar(f"Sin subir VERSIÓN: {HERRAMIENTA} — corto\n")
        self.assertTrue(any("menos de 10 caracteres" in a["mensaje"] for a in r["avisos"]))

    def test_una_exencion_que_no_casa_con_nada_avisa_y_no_exime(self):
        r = self.comprobar("Sin subir VERSIÓN: motor/ddd_core/otra.py — este fichero no cambia en la PR\n")
        self.assertEqual(len(r["errores"]), 2)
        self.assertTrue(any("no casa con ningún fichero" in a["mensaje"] for a in r["avisos"]))

    def test_una_exencion_que_ya_estaba_en_la_base_no_vale(self):
        base = dict(self.BASE)
        base[REGISTRO] = f"Sin subir VERSIÓN: motor/** — escrita en una PR anterior, no en esta\n"
        r = self.comprobar(None, base=base)
        self.assertEqual(len(r["errores"]), 2)

    def test_una_exencion_en_un_fichero_que_no_es_del_registro_no_vale(self):
        r = self.comprobar(None, cambios={**self.CAMBIO, "documentacion/otra.md": f"Sin subir VERSIÓN: motor/** — no está en el registro de la PR\n"})
        self.assertEqual(len(r["errores"]), 2)


    def test_el_motivo_de_diez_caracteres_vale_y_el_de_nueve_no(self):
        r = self.comprobar(f"Sin subir VERSIÓN: motor/** — 0123456789\n")
        self.assertEqual((r["errores"], r["exentos"]), ([], 2))
        r = self.comprobar(f"Sin subir VERSIÓN: motor/** — 012345678\n")
        self.assertEqual((len(r["errores"]), r["exentos"]), (2, 0))

    def test_una_exencion_usada_no_avisa_de_que_no_casa(self):
        r = self.comprobar(f"Sin subir VERSIÓN: motor/herramientas/*.py — mudanza de rutas D-293\n")
        self.assertEqual((r["errores"], r["exentos"]), ([], 2))
        self.assertFalse(any("no casa" in a["mensaje"] or "no vale" in a["mensaje"] for a in r["avisos"]))
        self.assertEqual(sorted(a["ruta"] for a in r["avisos"]), sorted([HERRAMIENTA, OTRA]))

    def test_la_exencion_de_un_renombrado_casa_con_el_nombre_nuevo_o_con_el_viejo(self):
        nombre_nuevo = "motor/herramientas/c.py"
        cuerpo = "\n".join(f"x{i} = {i}" for i in range(30))
        for patron in (nombre_nuevo, HERRAMIENTA):
            tmp, repo, b, h = escenario({HERRAMIENTA: docstring("1.0.0", cuerpo)},
                                        {nombre_nuevo: docstring("1.0.0", cuerpo + "\ny = 1"), REGISTRO: f"Sin subir VERSIÓN: {patron} — renombrado con retoques\n"},
                                        renombres={HERRAMIENTA: nombre_nuevo})
            self.addCleanup(tmp.cleanup)
            r = cv.comprobar(repo.d, b, h)
            self.assertEqual((r["errores"], r["exentos"]), ([], 1), patron)

    def test_el_patron_distingue_mayusculas(self):
        r = self.comprobar("Sin subir VERSIÓN: motor/Herramientas/*.PY — el patrón difiere solo en mayúsculas\n")
        self.assertEqual((len(r["errores"]), r["exentos"]), (2, 0))

    def test_la_palabra_sin_acento_tambien_vale(self):
        r = self.comprobar(f"Sin subir VERSION: {HERRAMIENTA} — mudanza de rutas D-293\n")
        self.assertEqual(([e["ruta"] for e in r["errores"]], r["exentos"]), ([OTRA], 1))

    def test_la_frase_a_mitad_de_un_parrafo_o_entre_comillas_no_es_una_exencion(self):
        for texto in (f"Nota: Sin subir VERSIÓN: motor/** — no es una línea de exención\n",
                      f"La sintaxis es `Sin subir VERSIÓN: motor/** — motivo largo de ejemplo`.\n",
                      f"> Sin subir VERSIÓN: motor/** — una cita no es una exención\n"):
            r = self.comprobar(texto)
            self.assertEqual((len(r["errores"]), r["exentos"]), (2, 0), texto)

class Avisos(unittest.TestCase):
    def test_avisa_si_el_anterior_apunta_a_una_copia_que_no_existe(self):
        nuevo = docstring("1.1.0", "x = 2").replace("ANTERIOR: ninguna (fichero nuevo)", f"ANTERIOR: {COPIAS}a_v1.0.0_20261220.py")
        tmp, repo, b, h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: nuevo})
        self.addCleanup(tmp.cleanup)
        r = cv.comprobar(repo.d, b, h)
        self.assertEqual(r["errores"], [])
        self.assertTrue(any("no existe" in a["mensaje"] and "1.0.0" in a["mensaje"] for a in r["avisos"]))

    def test_una_subida_normal_no_avisa(self):
        for anterior in ("ninguna (fichero nuevo)", "documentacion/otra.md", COPIAS + "a_v1.0.0_20261220.py"):
            base = docstring("1.0.0")
            nuevo = docstring("1.1.0", "x = 2").replace("ANTERIOR: ninguna (fichero nuevo)", f"ANTERIOR: {anterior}")
            copia = {COPIAS + "a_v1.0.0_20261220.py": base} if anterior.startswith("archivo/") else {}
            tmp, repo, b, h = escenario({HERRAMIENTA: base}, {HERRAMIENTA: nuevo, **copia})
            self.addCleanup(tmp.cleanup)
            r = cv.comprobar(repo.d, b, h)
            self.assertEqual((r["errores"], r["avisos"]), ([], []), anterior)

    def test_no_avisa_si_la_copia_existe(self):
        copia = COPIAS + "a_v1.0.0_20261220.py"
        nuevo = docstring("1.1.0", "x = 2").replace("ANTERIOR: ninguna (fichero nuevo)", f"ANTERIOR: {copia}")
        tmp, repo, b, h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: nuevo, copia: docstring("1.0.0")})
        self.addCleanup(tmp.cleanup)
        r = cv.comprobar(repo.d, b, h)
        self.assertEqual((r["errores"], r["avisos"]), ([], []))


class FallaCerrado(unittest.TestCase):
    def test_una_base_desconocida_lanza_error(self):
        tmp, repo, _b, h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: docstring("1.0.0", "x = 2")})
        self.addCleanup(tmp.cleanup)
        with self.assertRaises(cv.ErrorDeGit):
            cv.comprobar(repo.d, "0" * 40, h)

    def test_sin_ancestro_comun_lanza_error(self):
        tmp, repo, b, _h = escenario({HERRAMIENTA: docstring("1.0.0")}, {OTRA: docstring("1.0.0")})
        self.addCleanup(tmp.cleanup)
        repo.git("checkout", "-q", "--orphan", "otra")
        repo.git("rm", "-rfq", ".")
        repo.escribir(HERRAMIENTA, docstring("1.0.0", "x = 9"))
        huerfana = repo.commit("sin historia común")
        with self.assertRaises(cv.ErrorDeGit) as e:
            cv.comprobar(repo.d, b, huerfana)
        self.assertIn("ancestro común", str(e.exception))


    def _git_que_falla_en(self, subcomando: str):
        real = cv._git

        def falso(raiz, *args):
            if subcomando in args:
                return subprocess.CompletedProcess(args, 128, stdout=b"", stderr=b"fatal: fallo simulado")
            return real(raiz, *args)
        return falso

    def test_un_diff_que_falla_lanza_error(self):
        tmp, repo, b, h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: docstring("1.0.0", "x = 2")})
        self.addCleanup(tmp.cleanup)
        with mock.patch.object(cv, "_git", self._git_que_falla_en("diff")), self.assertRaises(cv.ErrorDeGit) as e:
            cv.comprobar(repo.d, b, h)
        self.assertIn("git diff falló", str(e.exception))

    def test_un_fichero_que_git_no_deja_leer_lanza_error_y_no_se_da_por_bueno(self):
        tmp, repo, b, h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: docstring("1.0.0", "x = 2")})
        self.addCleanup(tmp.cleanup)
        with mock.patch.object(cv, "_git", self._git_que_falla_en("show")), self.assertRaises(cv.ErrorDeGit) as e:
            cv.comprobar(repo.d, b, h)
        self.assertIn(HERRAMIENTA, str(e.exception))

    def test_si_git_no_responde_lanza_error(self):
        tmp, repo, b, h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: docstring("1.0.0", "x = 2")})
        self.addCleanup(tmp.cleanup)
        for fallo in (FileNotFoundError("git"), subprocess.TimeoutExpired("git", 120)):
            with mock.patch.object(cv.subprocess, "run", side_effect=fallo), self.assertRaises(cv.ErrorDeGit) as e:
                cv.comprobar(repo.d, b, h)
            self.assertIn("git no responde", str(e.exception))

class LineaDeOrdenes(unittest.TestCase):
    def correr(self, repo: Repo, *args: str) -> tuple[int, str]:
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            codigo = cv.main(["--raiz", str(repo.d), *args])
        return codigo, salida.getvalue()

    def test_falla_con_anotacion_y_resumen(self):
        tmp, repo, b, h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: docstring("1.0.0", "x = 2")})
        self.addCleanup(tmp.cleanup)
        codigo, salida = self.correr(repo, "--base", b, "--head", h)
        self.assertEqual(codigo, 1)
        self.assertIn(f"::error file={HERRAMIENTA}::", salida)
        self.assertIn("FALLO: version", salida)

    def test_pasa_con_la_cabeza_por_defecto(self):
        tmp, repo, b, _h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: docstring("1.1.0", "x = 2")})
        self.addCleanup(tmp.cleanup)
        codigo, salida = self.correr(repo, "--base", b)
        self.assertEqual((codigo, "OK: version" in salida), (0, True))

    def test_modo_aviso_no_falla_pero_lo_dice(self):
        tmp, repo, b, h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: docstring("1.0.0", "x = 2")})
        self.addCleanup(tmp.cleanup)
        codigo, salida = self.correr(repo, "--base", b, "--head", h, "--modo", "aviso")
        self.assertEqual(codigo, 0)
        self.assertIn(f"::warning file={HERRAMIENTA}::", salida)
        self.assertNotIn("::error", salida)

    def test_una_base_desconocida_sale_con_1_y_un_error(self):
        tmp, repo, _b, h = escenario({HERRAMIENTA: docstring("1.0.0")}, {HERRAMIENTA: docstring("1.1.0")})
        self.addCleanup(tmp.cleanup)
        codigo, salida = self.correr(repo, "--base", "no-existe", "--head", h)
        self.assertEqual(codigo, 1)
        self.assertIn("::error::no encuentro el commit", salida)


if __name__ == "__main__":
    unittest.main()
