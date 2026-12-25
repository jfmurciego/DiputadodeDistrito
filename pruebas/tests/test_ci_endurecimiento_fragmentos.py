#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test de los fragmentos de workflow de la PR protegida de endurecimiento de CI (auditoría 18-12)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: tres líneas de workflow que otras PR de la auditoría dejaron fuera por ser rutas protegidas: (1) el pin de PyYAML se lee del lock con
  `grep -oE '^PyYAML==[^ ]+'` (vale con el lock actual y con uno con hashes, cuya línea acaba en ` \\`); (2) la P40 instala shapely y exporta
  `DDD_EXIGIR_GEOMETRIA=1` antes de `paquete_datos_abiertos.py validar` (la puerta geométrica de la PR «puerta geométrica»); (3) Dependabot vigila la
  imagen base con `no-automerge`. Los dos primeros requieren esas PR fusionadas para tener efecto, pero son inofensivos sin ellas: el test comprueba
  cada estado (con y sin la herramienta) con una aserción explícita, sin saltos.
"""
import re
import subprocess
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
BASH = "bash"

LOCK_ACTUAL = "pandas==2.3.2\nPyYAML==6.0.2\ngeopandas==1.1.1\n"
LOCK_CON_HASHES = ("pandas==2.3.2 \\\n    --hash=sha256:aaaa \\\n    --hash=sha256:bbbb\n"
                   "PyYAML==6.0.2 \\\n    --hash=sha256:cccc \\\n    --hash=sha256:dddd\n"
                   "geopandas==1.1.1 \\\n    --hash=sha256:eeee\n")


def pasos(fichero):
    d = yaml.safe_load((WF / fichero).read_text(encoding="utf-8"))
    return [(jn, s) for jn, j in d["jobs"].items() for s in (j.get("steps") or [])]


def expresion_pyyaml(fichero):
    """La sustitución `$(grep … operacion/requirements.lock)` con la que el workflow lee el pin de PyYAML."""
    for _, s in pasos(fichero):
        m = re.search(r'pip install[^\n]*"(\$\(grep [^\n]*PyYAML==[^\n]*operacion/requirements\.lock\))"', s.get("run", ""))
        if m:
            return m.group(1)
    raise AssertionError(f"{fichero}: no lee el pin de PyYAML del lock")


def leer(expresion, contenido):
    """Valor de la sustitución, ejecutada bajo `bash -eo pipefail` sobre un lock de prueba (`operacion/requirements.lock` en un directorio temporal)."""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "operacion").mkdir()
        (Path(t) / "operacion/requirements.lock").write_text(contenido, encoding="utf-8")
        r = subprocess.run([BASH, "-eo", "pipefail", "-c", f'x="{expresion}"; printf "%s" "$x"'], cwd=t, text=True, capture_output=True)
        return r.returncode, r.stdout


class PinDePyYAML(unittest.TestCase):
    FICHEROS = ("p90-automatico.yml", "p80-verificacion-motor.yml")

    def test_da_el_pin_limpio_con_el_lock_actual_y_con_hashes(self):
        for f in self.FICHEROS:
            e = expresion_pyyaml(f)
            for nombre, lock in (("actual", LOCK_ACTUAL), ("con hashes", LOCK_CON_HASHES)):
                with self.subTest(workflow=f, lock=nombre):
                    self.assertEqual(leer(e, lock), (0, "PyYAML==6.0.2"))

    def test_con_el_lock_real_da_el_pin_del_resto_de_workflows(self):
        real = (ROOT / "operacion/requirements.lock").read_text(encoding="utf-8")
        esperado = "PyYAML==6.0.2"  # el mismo literal que fijan p00-campana, p20, p40 y p70 en sus `pip install`
        self.assertIn(f"pip install --disable-pip-version-check {esperado}", (WF / "p40-publicacion.yml").read_text(encoding="utf-8"))
        for f in self.FICHEROS:
            with self.subTest(workflow=f):
                self.assertEqual(leer(expresion_pyyaml(f), real), (0, esperado))

    def test_control_negativo_la_lectura_vieja_no_valia_con_hashes(self):
        vieja_p90 = "$(grep -E '^PyYAML==' operacion/requirements.lock)"
        self.assertEqual(leer(vieja_p90, LOCK_ACTUAL), (0, "PyYAML==6.0.2"))
        codigo, salida = leer(vieja_p90, LOCK_CON_HASHES)
        self.assertEqual(salida, "PyYAML==6.0.2 \\", "con hashes arrastraba la barra de continuación y pip fallaba")

    def test_sin_pin_en_el_lock_falla_cerrado_como_antes(self):
        """grep sin coincidencias sale con 1: bajo `bash -e` la asignación aborta (en el workflow, pip recibe un argumento vacío y falla)."""
        for f in self.FICHEROS:
            with self.subTest(workflow=f):
                self.assertEqual(leer(expresion_pyyaml(f), "pandas==2.3.2\n"), (1, ""))


class PuertaGeometricaEnP40(unittest.TestCase):
    def bloque(self):
        candidatos = [s["run"] for _, s in pasos("p40-publicacion.yml") if "paquete_datos_abiertos.py validar" in s.get("run", "")]
        self.assertEqual(len(candidatos), 1, "debe haber un solo paso que valida el paquete de datos abiertos")
        return candidatos[0]

    def test_instala_shapely_y_exporta_la_variable_antes_de_validar(self):
        run = self.bloque()
        lineas = [l.strip() for l in run.splitlines()]
        instalar = "python -m pip install --disable-pip-version-check shapely==2.1.1"
        exportar = "export DDD_EXIGIR_GEOMETRIA=1"
        validar = "python motor/herramientas/paquete_datos_abiertos.py validar /tmp/site-candidate/datos"
        for l in (instalar, exportar, validar):
            self.assertEqual(lineas.count(l), 1, l)
        self.assertLess(lineas.index("python motor/herramientas/paquete_datos_abiertos.py empaquetar /tmp/site-candidate/datos"), lineas.index(instalar))
        self.assertLess(lineas.index(instalar), lineas.index(exportar))
        self.assertLess(lineas.index(exportar), lineas.index(validar))
        self.assertEqual(subprocess.run([BASH, "-n"], input=run, text=True, capture_output=True).returncode, 0)

    def test_el_pin_de_shapely_es_el_del_lock_de_operacion(self):
        lock = (ROOT / "operacion/requirements.lock").read_text(encoding="utf-8")
        self.assertRegex(lock, r"(?m)^shapely==2\.1\.1\b")  # literal de la auditoría (GEOS 3.13.1 viene en la rueda)
        self.assertIn("shapely==2.1.1", self.bloque())

    def test_la_variable_solo_importa_si_la_puerta_de_la_otra_pr_esta_fusionada(self):
        herramienta = (ROOT / "motor" / "herramientas" / "paquete_datos_abiertos.py").read_text(encoding="utf-8")
        puerta = ROOT / "motor" / "herramientas" / "validar_geojson_publico.py"
        if puerta.is_file():  # la PR «puerta geométrica» ya está: el validar lee la variable
            self.assertIn("DDD_EXIGIR_GEOMETRIA", herramienta, "la puerta existe pero `validar` no lee DDD_EXIGIR_GEOMETRIA")
        else:  # sin ella el cableado es inerte (variable que nadie lee y un pin ya instalado por otros jobs)
            self.assertNotIn("DDD_EXIGIR_GEOMETRIA", herramienta, "lee la variable sin tener la puerta: ¿falta validar_geojson_publico.py?")


class DependabotDocker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
        cls.por_ecosistema = {u["package-ecosystem"]: u for u in d["updates"]}

    def test_vigila_la_imagen_base_sin_fusion_automatica_ni_saltos_de_version(self):
        self.assertEqual(set(self.por_ecosistema), {"github-actions", "pip", "docker"})
        u = self.por_ecosistema["docker"]
        self.assertEqual(u["directory"], "/operacion")
        self.assertEqual(u["schedule"], {"interval": "weekly"})
        self.assertIn("no-automerge", u["labels"], "operacion/ no está en RUTAS_PROTEGIDAS: sin la etiqueta la CI en verde la fusionaría sola")
        self.assertEqual(u["ignore"], [{"dependency-name": "*", "update-types": ["version-update:semver-major", "version-update:semver-minor"]}])

    def test_el_dockerfile_que_vigila_existe_y_tiene_from(self):
        self.assertRegex((ROOT / "operacion/Dockerfile").read_text(encoding="utf-8"), r"(?m)^FROM python:")

    def test_la_etiqueta_es_la_que_respeta_la_fusion_automatica(self):
        import sys
        sys.path.insert(0, str(ROOT / "motor" / "herramientas"))
        import decidir_auto_merge as dam
        self.assertEqual(dam.ETIQUETA, self.por_ecosistema["docker"]["labels"][0])


if __name__ == "__main__":
    unittest.main()
