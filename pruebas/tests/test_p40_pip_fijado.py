#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas de que `p40-publicacion.yml` no instala nada sin versión exacta (M-A6-04).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ COMPRUEBA: (1) el comprobador, con textos sintéticos: un `pip install` con versión exacta (`==`) o con `-r`/`--requirement` a un fichero pasa; sin versión, con rango (`>=`, `~=`), con una variable,
  un directorio (`.`) o con `-U pip` no pasa; ignora comentarios, lo que va tras `&&`, `;`, `|` y un comentario al final de la línea; une las líneas con `\\` al final; cuenta cada instalación de un texto.
  (2) en el repositorio: `p40-publicacion.yml` tiene instalaciones, todas con versión exacta o con un lock que existe, y cada versión que fija también la fija `operacion/requirements.lock` con el mismo valor
  (si cambia el lock, hay que cambiar el workflow en la misma PR). Ninguna prueba fija una versión concreta: lo que cambia con los locks se compara entre sí.
MOTIVO: el paso «Preparar dependencias y materializador verificable» de la publicación instalaba `pyproj` sin versión: cada publicación podía construir el sitio con otra versión de la librería (H-A6-04
  de la auditoría del 17-12-2026), y nada vigilaba que no volviera a pasar.
"""
import re
import shlex
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P40 = ROOT / ".github/workflows/p40-publicacion.yml"
LOCK = ROOT / "operacion/requirements.lock"

RE_PIP = re.compile(r"\bpip3?\s+install\b(?P<args>.*)")
RE_OPERADOR = re.compile(r"\s*(?:&&|\|\||;|\|)\s*")
RE_PREFIJO = re.compile(r"^\s*(?:-\s+)?(?:run:\s*)?")  # `- run: ` de un paso de YAML
NO_INSTALAN = ("echo", "printf", "grep", "egrep", "fgrep", "cat", "test", "[", "[[")  # solo mencionan `pip install`
RE_EXACTO = re.compile(r"^(?P<nombre>[A-Za-z0-9][A-Za-z0-9._-]*)(\[[A-Za-z0-9,._-]+\])?==(?P<version>[A-Za-z0-9][A-Za-z0-9.!+_-]*)$")
RE_FIJA = re.compile(r"^(?P<nombre>[A-Za-z0-9][A-Za-z0-9._-]*)==(?P<version>[^\s;#]+)")
FICHERO = ("-r", "--requirement")
CON_VALOR = {"-c", "--constraint", "-e", "--editable", "-t", "--target", "-i", "--index-url", "--extra-index-url", "-f", "--find-links",
             "--prefix", "--root", "--platform", "--python-version", "--implementation", "--abi", "--only-binary", "--no-binary", "--hash"}


def instalaciones(texto: str) -> list[dict]:
    """Cada `pip install` del texto: {linea, requisitos (los que no son opción), ficheros (los de -r/--requirement)}. Ignora comentarios y lo que sigue a un operador de shell."""
    lineas, pendiente, desde = [], "", 0
    for n, linea in enumerate(texto.splitlines(), 1):
        if linea.lstrip().startswith("#"):
            continue
        if not pendiente:
            desde = n
        if linea.rstrip().endswith("\\"):
            pendiente += linea.rstrip()[:-1] + " "
            continue
        lineas.append((desde, pendiente + linea))
        pendiente = ""
    salida = []
    for n, linea in lineas:
        for segmento in RE_OPERADOR.split(linea):
            m = RE_PIP.search(segmento)
            palabras = RE_PREFIJO.sub("", segmento).split(None, 1)
            if not m or (palabras and palabras[0] in NO_INSTALAN):
                continue
            args = m.group("args").split(" #")[0]
            try:
                partes = shlex.split(args)
            except ValueError:
                partes = args.split()
            requisitos, ficheros, i = [], [], 0
            while i < len(partes):
                p = partes[i]
                if p in FICHERO and i + 1 < len(partes):
                    ficheros.append(partes[i + 1])
                    i += 2
                elif p.startswith("--requirement="):
                    ficheros.append(p.split("=", 1)[1])
                    i += 1
                elif p in CON_VALOR:
                    i += 2
                elif p.startswith("-"):
                    i += 1
                else:
                    requisitos.append(p)
                    i += 1
            salida.append({"linea": n, "requisitos": requisitos, "ficheros": ficheros})
    return salida


def problemas(texto: str) -> list[str]:
    """Un requisito que no es `nombre==versión` (sin versión, con rango, variable, ruta) o una instalación que no pide nada."""
    malos = []
    for inst in instalaciones(texto):
        if not inst["requisitos"] and not inst["ficheros"]:
            malos.append(f"línea {inst['linea']}: `pip install` sin nada que instalar")
        malos += [f"línea {inst['linea']}: «{r}» sin versión exacta" for r in inst["requisitos"] if not RE_EXACTO.match(r)]
    return malos


def fijadas(texto: str) -> dict[str, str]:
    """{nombre normalizado: versión} de las líneas `nombre==versión` de un fichero de requisitos."""
    return {m.group("nombre").lower().replace("_", "-"): m.group("version")
            for m in (RE_FIJA.match(linea.strip()) for linea in texto.splitlines()) if m}


class Comprobador(unittest.TestCase):
    def test_versiones_exactas_y_locks_pasan(self):
        texto = ("python -m pip install --disable-pip-version-check pyproj==3.7.2 PyYAML==6.0.2\n"
                 "python -m pip install --disable-pip-version-check -r operacion/requirements.lock\n"
                 "pip install --no-deps --require-hashes --requirement operacion/requirements-exacto.lock\n"
                 "pip install --requirement=operacion/requirements.lock\n"
                 "pip3 install 'shapely[speedups]==2.1.1'\n")
        self.assertEqual(problemas(texto), [])
        self.assertEqual(len(instalaciones(texto)), 5)
        self.assertEqual([i["ficheros"] for i in instalaciones(texto)][1:4], [["operacion/requirements.lock"], ["operacion/requirements-exacto.lock"], ["operacion/requirements.lock"]])

    def test_sin_version_con_rango_variable_o_ruta_no_pasan(self):
        for malo in ("pip install pyproj", "pip install pyproj>=3.7", "pip install pyproj~=3.7", "pip install pyproj==3.*", "pip install pyproj==",
                     "pip install $PAQUETE", "pip install .", "pip install -U pip", "pip install git+https://example.org/x.git",
                     "pip install pyproj==3.7.2 PyYAML"):
            self.assertTrue(problemas(malo), malo)

    def test_dice_cual_y_en_que_linea(self):
        texto = "echo hola\n  python -m pip install --disable-pip-version-check pyproj PyYAML==6.0.2\n"
        self.assertEqual(problemas(texto), ["línea 2: «pyproj» sin versión exacta"])

    def test_una_instalacion_sin_nada_que_instalar_no_pasa(self):
        self.assertEqual(problemas("pip install --upgrade"), ["línea 1: `pip install` sin nada que instalar"])

    def test_ignora_comentarios_y_lo_que_va_despues_de_un_operador(self):
        self.assertEqual(problemas("# pip install pyproj\n   # python -m pip install otra\n"), [])
        self.assertEqual(problemas("pip install a==1 && pip list | grep sin_version"), [])
        self.assertEqual(problemas("pip install a==1; echo pip install"), [])
        self.assertEqual(problemas("- run: echo \"no hagas pip install pyproj\""), [])
        self.assertTrue(problemas("xargs pip install pyproj"))  # lo que no se reconoce como mención se comprueba
        self.assertTrue(problemas("then sudo pip install pyproj"))
        self.assertEqual(problemas("pip install a==1  # pyproj sin versión, T-764"), [])
        self.assertEqual(len(instalaciones("pip install a==1 && pip install b==2")), 2)

    def test_une_las_lineas_con_barra_invertida(self):
        self.assertEqual(problemas("pip install \\\n   pyproj==3.7.2 \\\n   PyYAML==6.0.2\n"), [])
        self.assertEqual(problemas("pip install \\\n   pyproj \\\n   PyYAML==6.0.2\n"), ["línea 1: «pyproj» sin versión exacta"])

    def test_las_opciones_con_valor_no_cuentan_como_requisito(self):
        texto = "pip install --index-url https://example.org/simple --constraint c.txt --hash sha256:ab pyproj==3.7.2"
        self.assertEqual(instalaciones(texto)[0]["requisitos"], ["pyproj==3.7.2"])

    def test_fijadas_lee_nombre_y_version_del_lock(self):
        lock = "# cabecera\npandas==2.3.2\nPyYAML==6.0.2  # nota\nmi_paquete==1.0 ; python_version>'3'\n  geopandas==1.1.1\nsin_version\n"
        self.assertEqual(fijadas(lock), {"pandas": "2.3.2", "pyyaml": "6.0.2", "mi-paquete": "1.0", "geopandas": "1.1.1"})


class EnElRepositorio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = P40.read_text(encoding="utf-8")
        cls.inst = instalaciones(cls.texto)

    def test_p40_instala_algo_y_el_comprobador_lo_ve(self):
        self.assertTrue(self.inst, "el comprobador no encuentra ningún `pip install` en p40-publicacion.yml: ¿cambió la forma de instalar?")
        self.assertTrue(any(i["requisitos"] for i in self.inst) and any(i["ficheros"] for i in self.inst))

    def test_toda_instalacion_de_p40_fija_la_version(self):
        self.assertEqual(problemas(self.texto), [], "cada `pip install` de p40-publicacion.yml lleva `paquete==versión` o `-r` a un lock")

    def test_los_locks_que_instala_p40_existen(self):
        for inst in self.inst:
            for f in inst["ficheros"]:
                self.assertTrue((ROOT / f).is_file(), f"línea {inst['linea']}: {f} no existe")

    def test_lo_que_fija_p40_y_tambien_el_lock_coincide_con_el_lock(self):
        lock = fijadas(LOCK.read_text(encoding="utf-8"))
        vistos = 0
        for inst in self.inst:
            for r in inst["requisitos"]:
                m = RE_EXACTO.match(r)
                nombre = m.group("nombre").lower().replace("_", "-")
                if nombre in lock:
                    vistos += 1
                    self.assertEqual(m.group("version"), lock[nombre],
                                     f"línea {inst['linea']}: {r} no es la versión de operacion/requirements.lock ({nombre}=={lock[nombre]})")
        self.assertTrue(vistos, "p40-publicacion.yml ya no fija ningún paquete que también fije operacion/requirements.lock")


if __name__ == "__main__":
    unittest.main()
