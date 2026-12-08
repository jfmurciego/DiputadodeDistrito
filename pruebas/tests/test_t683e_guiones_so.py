# VERSIÓN: 1.0.0
# CAMBIOS: 1.0.0: fichero nuevo (T-683e): las funciones de comparación y validación de los guiones del espejo, extraídas del propio guion y ejecutadas con las herramientas REALES del sistema (BSD en macOS, GNU en Linux, PowerShell 5.1 en Windows) sobre un JSON de una sola línea de ~12 MB.
# ANTERIOR: ninguna (fichero nuevo)
"""T-683e: el guion del Mac de T-683 falló en el Mac del propietario con «head: illegal byte count -- 0» y dio NO_DETERMINISTA con dos descargas que solo difieren en el timeStamp.

Solo biblioteca estándar (el job de macOS/Windows de la PR no instala dependencias). Los valores esperados son literales: lo que se construye aquí es JSON escrito a mano, no la salida del código bajo prueba.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAC_683 = ROOT / "archivo" / "docs" / "ESTUDIOS" / "T683_ESPEJO_INE" / "espejo_mac.sh"
MAC_691 = ROOT / "archivo" / "docs" / "ESTUDIOS" / "T691_ESPEJO_CENSO2011" / "espejo_mac.sh"
PS_683 = ROOT / "archivo" / "docs" / "ESTUDIOS" / "T683_ESPEJO_INE" / "espejo_windows.ps1"
TAM_REAL = 12_080_421  # bytes de los ficheros reales del propietario (CPRO=01, 2023)


def funcion_sh(texto: str, nombre: str) -> str:
    lineas = texto.splitlines()
    for i, l in enumerate(lineas):
        if l.startswith(nombre + "() {"):
            if not l.rstrip().endswith("{"):
                return l  # función de una línea
            for j in range(i + 1, len(lineas)):
                if lineas[j] == "}":
                    return "\n".join(lineas[i:j + 1])
    raise AssertionError(f"no encuentro la función {nombre}")


def funcion_ps(texto: str, nombre: str) -> str:
    lineas = texto.splitlines()
    for i, l in enumerate(lineas):
        if l.startswith(f"function {nombre}("):
            if l.rstrip().endswith("}") and l.count("{") == l.count("}"):
                return l
            for j in range(i + 1, len(lineas)):
                if lineas[j] == "}":
                    return "\n".join(lineas[i:j + 1])
    raise AssertionError(f"no encuentro la función {nombre}")


def feature(i: int, relleno: int) -> str:
    return '{"type":"Feature","properties":{"CPRO":"01","CUSEC":"01%09d","NOMBRE":"%s"}}' % (i, "x" * relleno)


def ogc(timestamp: str, n: int = 296, tam: int = TAM_REAL, ts_primero: bool = True, cambio_feature: int = -1, matched: int = None) -> bytes:
    """FeatureCollection de UNA sola línea de ~tam bytes (como la del INE): n features con relleno, `timeStamp` de primer nivel antes o después de las features."""
    relleno = max((tam - n * 80) // n, 1)
    feats = ",".join(feature(i, relleno + (1 if i == cambio_feature else 0)) for i in range(n))
    m = n if matched is None else matched
    ts = '"timeStamp":"%s",' % timestamp
    cuerpo = '{"type":"FeatureCollection",%s"numberMatched":%d,"numberReturned":%d,"features":[%s]}' % (ts if ts_primero else "", m, n, feats)
    if not ts_primero:
        cuerpo = cuerpo[:-1] + ',"timeStamp":"%s"}' % timestamp
    return cuerpo.encode("utf-8")


class Shell(unittest.TestCase):
    """Las funciones del guion del Mac, tal cual, con el sh y el zsh del sistema (en macOS: /bin/sh y /bin/zsh con las herramientas BSD)."""

    @classmethod
    def setUpClass(cls):
        if sys.platform == "win32":
            raise unittest.SkipTest("shell: solo macOS y Linux")
        cls.tmp = Path(tempfile.mkdtemp())
        cls.a = cls.tmp / "a.json"
        cls.b = cls.tmp / "b.json"
        cls.a.write_bytes(ogc("2026-12-03T10:00:00.000Z"))
        cls.b.write_bytes(ogc("2026-12-03T10:00:07.123Z"))
        cls.shells = [s for s in ("sh", "zsh") if shutil.which(s)]
        (cls.tmp / "nuevo").mkdir()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def ejecutar(self, guion: Path, funciones: list, llamada: str, shell: str):
        texto = guion.read_text(encoding="utf-8")
        codigo = "LC_ALL=C\nexport LC_ALL\nTRABAJO='%s'\n" % self.tmp + "\n".join(funcion_sh(texto, f) for f in funciones) + "\n" + llamada + "\n"
        return subprocess.run([shell, "-c", codigo], capture_output=True, text=True, timeout=300)

    def test_el_fichero_de_prueba_es_de_una_linea_y_del_orden_de_los_reales(self):
        datos = self.a.read_bytes()
        self.assertEqual(datos.count(b"\n"), 0)
        self.assertGreater(len(datos), 11_900_000)
        self.assertLess(len(datos), 12_300_000)
        self.assertEqual(len(self.a.read_bytes()), len(self.b.read_bytes()) - 0)  # mismos bytes: solo cambia el valor del timeStamp (misma longitud)
        self.assertNotEqual(self.a.read_bytes(), self.b.read_bytes())

    def test_dos_descargas_que_solo_difieren_en_el_timestamp_se_dan_por_iguales_con_las_herramientas_del_sistema(self):
        for sh in self.shells:
            for ts_primero in (True, False):
                with self.subTest(shell=sh, timestamp_primero=ts_primero):
                    (self.tmp / "p.json").write_bytes(ogc("2026-12-03T10:00:00.000Z", ts_primero=ts_primero))
                    (self.tmp / "q.json").write_bytes(ogc("2026-12-03T10:00:07.123Z", ts_primero=ts_primero))
                    r = self.ejecutar(MAC_683, ["solo_cambia_timestamp"], "solo_cambia_timestamp '%s/p.json' '%s/q.json'; echo rc=$?" % (self.tmp, self.tmp), sh)
                    self.assertIn("rc=0", r.stdout, r.stdout + r.stderr)
                    self.assertNotIn("illegal byte count", r.stderr)

    def test_dos_ficheros_identicos_dan_0(self):
        for sh in self.shells:
            with self.subTest(shell=sh):
                r = self.ejecutar(MAC_683, ["solo_cambia_timestamp"], "solo_cambia_timestamp '%s' '%s'; echo rc=$?" % (self.a, self.a), sh)
                self.assertIn("rc=0", r.stdout, r.stdout + r.stderr)

    def test_si_perl_falla_no_se_dan_por_iguales(self):
        """Con `perl | shasum` dos fallos dan el mismo hash de la entrada vacía y se daban por iguales."""
        bin_ = self.tmp / "sin_perl"
        bin_.mkdir(exist_ok=True)
        # la comprobación de la 1.ª fase (-ne) funciona; la sustitución de la 2.ª (-pe) falla
        (bin_ / "perl").write_text('#!/bin/sh\ncase "$*" in *-ne*) exec "%s" "$@" ;; *) exit 7 ;; esac\n' % shutil.which("perl"), encoding="utf-8")
        (bin_ / "perl").chmod(0o755)
        for sh in self.shells:
            with self.subTest(shell=sh):
                r = self.ejecutar(MAC_683, ["solo_cambia_timestamp"], "PATH='%s':$PATH; solo_cambia_timestamp '%s' '%s'; echo rc=$?" % (bin_, self.a, self.b), sh)
                self.assertIn("rc=1", r.stdout, r.stdout + r.stderr)

    def test_cualquier_otra_diferencia_sigue_siendo_no_determinista(self):
        casos = {"una feature distinta": ogc("2026-12-03T10:00:07.123Z", cambio_feature=100),
                 "numberMatched distinto": ogc("2026-12-03T10:00:07.123Z", matched=295)}
        for sh in self.shells:
            for nombre, otro in casos.items():
                with self.subTest(shell=sh, caso=nombre):
                    (self.tmp / "q.json").write_bytes(otro)
                    r = self.ejecutar(MAC_683, ["solo_cambia_timestamp"], "solo_cambia_timestamp '%s' '%s/q.json'; echo rc=$?" % (self.a, self.tmp), sh)
                    self.assertIn("rc=1", r.stdout, r.stdout + r.stderr)

    def test_un_timestamp_dentro_de_una_feature_o_repetido_no_vale(self):
        base = ogc("2026-12-03T10:00:00.000Z", n=3, tam=3000).decode()
        anidado = base.replace('"CPRO":"01"', '"CPRO":"01","timeStamp":"x"', 1)  # una aparición más, dentro de una feature
        sin_ts = base.replace('"timeStamp":"2026-12-03T10:00:00.000Z",', "")
        for sh in self.shells:
            for nombre, malo in (("dos apariciones", anidado), ("ninguna", sin_ts)):
                with self.subTest(shell=sh, caso=nombre):
                    (self.tmp / "m.json").write_text(malo, encoding="utf-8")
                    (self.tmp / "n.json").write_text(malo, encoding="utf-8")
                    r = self.ejecutar(MAC_683, ["solo_cambia_timestamp"], "solo_cambia_timestamp '%s/m.json' '%s/n.json'; echo rc=$?" % (self.tmp, self.tmp), sh)
                    self.assertIn("rc=1", r.stdout, r.stdout + r.stderr)

    def test_validacion_de_una_provincia_de_12_mb_en_una_linea(self):
        funciones = ["sha", "tam", "valida_provincia"]
        for sh in self.shells:
            with self.subTest(shell=sh, caso="completa"):
                r = self.ejecutar(MAC_683, funciones, "valida_provincia '%s' 01; echo rc=$?" % self.a, sh)
                self.assertIn("rc=0", r.stdout, r.stdout + r.stderr)
            with self.subTest(shell=sh, caso="numberMatched distinto"):
                (self.tmp / "c.json").write_bytes(ogc("2026-12-03T10:00:00.000Z", n=10, tam=20000, matched=11))
                r = self.ejecutar(MAC_683, funciones, "valida_provincia '%s/c.json' 01; echo rc=$?" % self.tmp, sh)
                self.assertIn("rc=1", r.stdout)
                self.assertIn("ESPEJO_INCOMPLETO", r.stderr)
            with self.subTest(shell=sh, caso="otra provincia"):
                (self.tmp / "d.json").write_bytes(ogc("2026-12-03T10:00:00.000Z", n=10, tam=20000))
                r = self.ejecutar(MAC_683, funciones, "valida_provincia '%s/d.json' 02; echo rc=$?" % self.tmp, sh)
                self.assertIn("rc=1", r.stdout)
            with self.subTest(shell=sh, caso="JSON cortado"):
                (self.tmp / "e.json").write_bytes(self.a.read_bytes()[:5000])
                r = self.ejecutar(MAC_683, funciones, "valida_provincia '%s/e.json' 01; echo rc=$?" % self.tmp, sh)
                self.assertIn("rc=1", r.stdout)

    def test_es_html_en_los_dos_guiones(self):
        (self.tmp / "h.html").write_text("<!DOCTYPE html><html>error</html>", encoding="utf-8")
        for guion in (MAC_683, MAC_691):
            for sh in self.shells:
                with self.subTest(guion=guion.parent.name, shell=sh):
                    r = self.ejecutar(guion, ["es_html"], "es_html '%s/h.html' && echo html; es_html '%s' || echo datos" % (self.tmp, self.a), sh)
                    self.assertEqual(r.stdout.split(), ["html", "datos"], r.stderr)

    def test_diagnostico_del_censo_con_head_od_y_cmp_del_sistema(self):
        (self.tmp / "u1.zip").write_bytes(b"PK\x03\x04abcdefghijklmnopqrstuvwxyz")
        (self.tmp / "u2.zip").write_bytes(b"PK\x03\x04abcdefghijKlmnopqrstuvwxyz")
        (self.tmp / "nuevo").mkdir(exist_ok=True)
        for sh in self.shells:
            with self.subTest(shell=sh):
                r = self.ejecutar(MAC_691, ["sha", "tam", "diagnostico"], "diagnostico NO_DETERMINISTA pieza aa bb cc 5 '%s/u1.zip' '%s/u2.zip' > /dev/null; cat '%s/nuevo/diagnostico_NO_DETERMINISTA_pieza.txt'" % (self.tmp, self.tmp, self.tmp), sh)
                self.assertIn("primeros16=504b0304616263646566676869", r.stdout, r.stdout + r.stderr)  # literal: PK\x03\x04abcdefghij... en hexadecimal
                self.assertIn("differ", r.stdout)

    def test_ningun_guion_del_mac_usa_lo_que_bsd_y_gnu_entienden_distinto(self):
        for guion in (MAC_683, MAC_691):
            codigo = "\n".join(l for l in guion.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#"))
            self.assertNotRegex(codigo, r"grep -[A-Za-z]*b\b", guion.name)  # `grep -b`
            self.assertNotRegex(codigo, r"sed -i|sha256sum|readlink -f|date -d|\bstat -c|xargs -r|sort -V|grep -P", guion.name)
            self.assertNotRegex(codigo, r"head -c \"?\$\{?t_off", guion.name)  # un desplazamiento calculado puede ser 0
            self.assertNotRegex(codigo, r"!(?!=)", guion.name)  # zsh interactivo: «event not found» (`!=` de [ ] no lo dispara)


@unittest.skipUnless(sys.platform == "win32" and (shutil.which("powershell") or shutil.which("pwsh")), "solo Windows con PowerShell")
class PowerShell(unittest.TestCase):
    """Las funciones del guion de Windows con el PowerShell del sistema (en windows-latest: 5.1)."""

    def test_igual_salvo_timestamp_y_valida_provincia_con_ficheros_de_12_mb(self):
        texto = PS_683.read_text(encoding="utf-8")
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "a.json").write_bytes(ogc("2026-12-03T10:00:00.000Z"))
        (tmp / "b.json").write_bytes(ogc("2026-12-03T10:00:07.123Z"))
        (tmp / "c.json").write_bytes(ogc("2026-12-03T10:00:07.123Z", cambio_feature=100))
        (tmp / "d.json").write_bytes(ogc("2026-12-03T10:00:00.000Z", n=10, tam=20000, matched=11))
        linea_latin1 = next(l for l in texto.splitlines() if l.startswith("$LATIN1 ="))
        ps = "\n".join([linea_latin1, funcion_ps(texto, "Sha256-Texto"), funcion_ps(texto, "Igual-Salvo-TimeStamp"), funcion_ps(texto, "Valida-Provincia"),
                        "$ErrorActionPreference = 'Stop'",
                        "Write-Output ('igual=' + (Igual-Salvo-TimeStamp '%s' '%s'))" % (tmp / "a.json", tmp / "b.json"),
                        "Write-Output ('otra=' + (Igual-Salvo-TimeStamp '%s' '%s'))" % (tmp / "a.json", tmp / "c.json"),
                        "Write-Output ('valida=[' + (Valida-Provincia '%s' '01') + ']')" % (tmp / "a.json"),
                        "Write-Output ('incompleta=' + (Valida-Provincia '%s' '01'))" % (tmp / "d.json")])
        (tmp / "t.ps1").write_text(ps, encoding="ascii")
        exe = shutil.which("powershell") or shutil.which("pwsh")
        r = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(tmp / "t.ps1")], capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("igual=True", r.stdout)
        self.assertIn("otra=False", r.stdout)
        self.assertIn("valida=[]", r.stdout)
        self.assertIn("incompleta=ESPEJO_INCOMPLETO: numberMatched=11", r.stdout)

