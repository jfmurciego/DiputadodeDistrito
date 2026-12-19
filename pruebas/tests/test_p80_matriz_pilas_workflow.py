#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test de gobernanza M-A3-06 y M-A3-09 — job `matriz_pilas` y matriz `huella` de `.github/workflows/p80-verificacion-motor.yml` (1.7.0)
VERSIÓN: 1.0.0
FECHA: 2026-12-19
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: P80 1.7.0 añade un job con un bloque de shell nuevo y no puede ejecutarse antes de fusionarlo (lección 11-12, #726/T-267: un bloque de shell
  nuevo sin su ejecución bajo `bash -eo pipefail` muere en silencio). Se vigila (1) que el job solo corre con su alcance, de solo lectura y sin
  secretos, R2 ni artefactos; (2) que sus argumentos son los de `matriz_pilas.py` y sus territorios los del registro de pilas; (3) el bloque ejecutado
  de verdad bajo `bash -eo pipefail` con `python` simulado (rc 0 y fallos: la matriz que difiere, el registro ilegible, una pila sin requisitos) y
  (4) que la matriz `huella` del job `plan` marca los mismos territorios que el `if` a mano de la 1.6.1 (copia legacy): P80 1.7.0 no cambia lo que se
  ejecuta. Cuáles son esos territorios (tres hoy; la lista de cinco con presupuesto de bateria_motor.py es una propuesta) es criterio del
  propietario: si adopta otra lista, este test falla a propósito y obliga a alinear ACEPTACION_MOTOR2.md y DESLINDE_1_0.md. No cambia ningún criterio del motor.
"""
import contextlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows" / "p80-verificacion-motor.yml"
LEGACY_1_6_1 = ROOT / "archivo" / "legacy" / "workflows" / "p80-verificacion-motor_v1.6.1_20261219.yml"
HERRAMIENTA = ROOT / "motor" / "herramientas" / "matriz_pilas.py"
REGISTRO = ROOT / "motor" / "configuracion" / "pilas_admitidas.json"
ALCANCE = "matriz de pilas"
BASH = shutil.which("bash")


def cargar() -> dict:
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def alcances_de(doc: dict, nombre: str, visto=()) -> set:
    """Alcances del botón con los que corre un job: los que nombra su `if` o, sin `if`, los de los jobs que necesita."""
    job = doc["jobs"][nombre]
    if "if" in job:
        return set(re.findall(r"inputs\.alcance == '([^']+)'", job["if"]))
    necesita = job.get("needs") or []
    necesita = [necesita] if isinstance(necesita, str) else necesita
    union = set()
    for n in necesita:
        if n not in visto:
            union |= alcances_de(doc, n, visto + (nombre,))
    return union


def paso_de(job: dict, trozo: str) -> dict:
    for p in job["steps"]:
        if trozo in p.get("name", ""):
            return p
    raise AssertionError(f"sin paso «{trozo}»")


class EstaticoMatrizPilas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = WF.read_text(encoding="utf-8")
        cls.doc = cargar()
        cls.job = cls.doc["jobs"]["matriz_pilas"]
        cls.paso = paso_de(cls.job, "Montar una pila")
        cls.registro = json.loads(REGISTRO.read_text(encoding="utf-8"))

    def test_el_boton_ofrece_la_matriz_sin_cambiar_el_defecto_ni_las_entradas(self):
        entradas = self.doc[True]["workflow_dispatch"]["inputs"]
        self.assertEqual(set(entradas), {"alcance", "territorios"})
        self.assertIn(ALCANCE, entradas["alcance"]["options"])
        self.assertEqual(entradas["alcance"]["default"], "motor vigente")
        self.assertEqual(len(entradas["alcance"]["options"]), len(set(entradas["alcance"]["options"])))

    def test_solo_corre_con_su_alcance_y_ningun_otro_job_corre_con_el(self):
        self.assertEqual(self.job["if"], "${{ inputs.alcance == 'matriz de pilas' }}")
        for nombre in self.doc["jobs"]:
            with self.subTest(job=nombre):
                con = alcances_de(self.doc, nombre)
                self.assertTrue(con, f"el job {nombre} no declara con qué alcance corre")
                if nombre == "matriz_pilas":
                    self.assertEqual(con, {ALCANCE})
                else:
                    self.assertNotIn(ALCANCE, con)

    def test_solo_lectura_sin_secretos_ni_r2_ni_entornos_ni_artefactos(self):
        self.assertEqual(self.job["permissions"], {"contents": "read"})
        self.assertNotIn("environment", self.job)
        self.assertNotIn("uses", self.job)
        trozo = yaml.safe_dump(self.job, allow_unicode=True)
        for prohibido in ("secrets.", "AWS_", "R2_", "upload-artifact", "download-artifact", "producto_ci_r2", "github.token", "GH_TOKEN",
                          "docker", "p80_en_imagen"):
            self.assertNotIn(prohibido, trozo)

    def test_timeout_de_ci_y_acciones_por_sha(self):
        self.assertIsInstance(self.job["timeout-minutes"], int)  # p18: todo job lleva `timeout-minutes`
        self.assertLessEqual(self.job["timeout-minutes"], 120)
        self.assertGreaterEqual(self.job["timeout-minutes"], 30, "la matriz tarda ~10 min medidos: menos de 30 sería cortarla")
        usos = [p["uses"] for p in self.job["steps"] if "uses" in p]
        self.assertEqual(len(usos), 2)
        for u in usos:
            self.assertRegex(u, r"@[0-9a-f]{40}( |$)", u)
        self.assertEqual(self.job["steps"][1]["with"]["python-version"], "3.11.13")  # la versión de CPython de la imagen de producción

    def test_los_argumentos_son_los_de_la_herramienta(self):
        r = subprocess.run([sys.executable, str(HERRAMIENTA), "matriz", "--help"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        run = self.paso["run"]
        for bandera in ("--pila", "--referencia", "--territorio", "--contra-registro", "--salida-json"):
            with self.subTest(bandera=bandera):
                self.assertIn(bandera, run)
                self.assertIn(bandera, r.stdout)
        r = subprocess.run([sys.executable, str(HERRAMIENTA), "requisitos", "--help"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("matriz_pilas.py requisitos", run)

    def test_los_territorios_y_la_referencia_son_los_del_registro(self):
        run = self.paso["run"]
        self.assertEqual(sorted(re.findall(r"--territorio (\w+)", run)), sorted(self.registro["territorios_medidos"]))
        self.assertEqual(re.findall(r"--referencia (\S+)", run), [self.registro["referencia"]])
        self.assertIn("--contra-registro", run)

    def test_el_bloque_pasa_bash_n(self):
        self.assertTrue(BASH, "bash es necesario para `bash -n`")
        r = subprocess.run([BASH, "-n"], input=self.paso["run"], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_la_version_anterior_es_la_copia_de_legacy(self):
        cabecera = "\n".join(self.texto.splitlines()[:12])
        self.assertIn("# VERSIÓN: 1.7.0", cabecera)
        self.assertIn("# ANTERIOR (1.6.1): archivo/legacy/workflows/p80-verificacion-motor_v1.6.1_20261219.yml", cabecera)
        self.assertTrue(LEGACY_1_6_1.is_file())
        self.assertIn("# VERSIÓN: 1.6.1", "\n".join(LEGACY_1_6_1.read_text(encoding="utf-8").splitlines()[:5]))


def _falso_python(directorio: Path):
    f = directorio / "python"
    f.write_text(
        '#!/usr/bin/env bash\n'
        'echo "$0 $*" >> "$FAKE_LOG"\n'
        'case "$1" in\n'
        '  -m) case "$2" in\n'
        '        pip) exit 0 ;;\n'
        '        venv) mkdir -p "$3/bin"; cp "$0" "$3/bin/python"; exit 0 ;;\n'
        '      esac ;;\n'
        '  -c) exec "$PYTHON_REAL" "$@" ;;\n'
        '  motor/herramientas/matriz_pilas.py)\n'
        '    case "$2" in\n'
        '      requisitos) [[ "$3" == "${FALLA_REQUISITOS:-}" ]] && { echo "ERROR: simulado" >&2; exit 1; }\n'
        '                  exec "$PYTHON_REAL" "$HERRAMIENTA" "${@:2}" ;;\n'
        '      matriz) [[ " $* " == *" --pila "* ]] || { echo "error: --pila es obligatorio (como en la herramienta real)" >&2; exit 2; }\n'
        '              echo "TABLA_SIMULADA"; exit "${RC_MATRIZ:-0}" ;;\n'
        '    esac ;;\n'
        'esac\n'
        'echo "orden inesperada: $*" >&2; exit 97\n',
        encoding="utf-8")
    f.chmod(f.stat().st_mode | stat.S_IXUSR)


class EjecucionBajoPipefail(unittest.TestCase):
    """El bloque `run:` ejecutado con `bash -eo pipefail` (como un paso con `shell: bash`) y `python` simulado: sin pip, sin red y sin motor."""

    @classmethod
    def setUpClass(cls):
        assert BASH, "bash es necesario: el paso del workflow es de bash (T-707: sin saltos silenciosos)"
        cls.doc = cargar()
        cls.bloque = paso_de(cls.doc["jobs"]["matriz_pilas"], "Montar una pila")["run"]
        cls.ids = [p["id"] for p in json.loads(REGISTRO.read_text(encoding="utf-8"))["pilas"]]

    def ejecutar(self, registro: bool = True, **extra):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            (tmp / "bin").mkdir()
            _falso_python(tmp / "bin")
            if registro:
                (tmp / "motor" / "configuracion").mkdir(parents=True)
                shutil.copyfile(REGISTRO, tmp / "motor" / "configuracion" / "pilas_admitidas.json")
            resumen, log = tmp / "resumen.md", tmp / "ordenes.log"
            entorno = {**os.environ, "PATH": f"{tmp / 'bin'}:{os.environ['PATH']}", "RUNNER_TEMP": str(tmp), "GITHUB_STEP_SUMMARY": str(resumen),
                       "FAKE_LOG": str(log), "PYTHON_REAL": sys.executable, "HERRAMIENTA": str(HERRAMIENTA), **extra}
            r = subprocess.run([BASH, "-eo", "pipefail", "-c", self.bloque], cwd=tmp, env=entorno, text=True, capture_output=True)
            ordenes = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
            return r, ordenes, (resumen.read_text(encoding="utf-8") if resumen.exists() else ""), str(tmp)

    def test_monta_una_pila_por_entrada_del_registro_y_las_pasa_a_la_matriz(self):
        r, ordenes, resumen, tmp = self.ejecutar()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertGreaterEqual(len(self.ids), 2)
        self.assertEqual(len([o for o in ordenes if " -m venv " in o]), len(self.ids))
        for i in self.ids:
            with self.subTest(pila=i):
                instalar = [o for o in ordenes if o.startswith(f"{tmp}/pila-{i}/bin/python -m pip install --quiet ")]
                self.assertEqual(len(instalar), 1, ordenes)
                self.assertIn("pandas==", instalar[0])  # la salida real de `requisitos`, línea a línea, llega a pip
                self.assertIn("pyogrio==", instalar[0])
        matriz = [o for o in ordenes if " matriz " in o]
        self.assertEqual(len(matriz), 1)
        for i in self.ids:
            self.assertIn(f"--pila {i}={tmp}/pila-{i}/bin/python", matriz[0])
        self.assertIn("--referencia lock --territorio nac42 --territorio nac01 --territorio nac22 --contra-registro", matriz[0])
        self.assertIn(f"--salida-json {tmp}/matriz_pilas.json", matriz[0])
        self.assertIn("TABLA_SIMULADA", r.stdout)
        self.assertIn("TABLA_SIMULADA", resumen)  # `tee -a "$GITHUB_STEP_SUMMARY"`

    def test_si_la_matriz_difiere_o_el_registro_no_dice_lo_medido_el_paso_falla(self):
        for rc in (1, 2):
            with self.subTest(rc=rc):
                r, _, resumen, _ = self.ejecutar(RC_MATRIZ=str(rc))
                self.assertEqual(r.returncode, rc, "el `| tee` no debe tapar el código de salida de la matriz (pipefail)")
                self.assertIn("TABLA_SIMULADA", resumen)

    def test_una_pila_sin_requisitos_para_el_paso_antes_de_medir(self):
        r, ordenes, _, _ = self.ejecutar(FALLA_REQUISITOS=self.ids[1])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertFalse([o for o in ordenes if " matriz " in o], "no debe medir con una pila a medio montar")

    def test_sin_registro_no_hay_matriz_verde(self):
        # `for id in $(python -c …)` no aborta con `set -e` si el `python -c` falla: el paso falla porque `matriz` exige `--pila` (argparse, rc 2)
        r, ordenes, _, _ = self.ejecutar(registro=False)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse([o for o in ordenes if " -m venv " in o])
        real = subprocess.run([sys.executable, str(HERRAMIENTA), "matriz"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(real.returncode, 2, "el paso depende de que la herramienta real rechace `matriz` sin `--pila`")


class MatrizHuellaDelPlan(unittest.TestCase):
    """M-A3-09: la matriz `huella` sustituye al `if` a mano por territorio sin cambiar qué territorios ejecutan la huella real."""

    @classmethod
    def setUpClass(cls):
        cls.texto = WF.read_text(encoding="utf-8")
        cls.doc = cargar()
        cls.antes = LEGACY_1_6_1.read_text(encoding="utf-8")

    def test_el_plan_pide_la_huella_y_el_paso_lee_la_matriz(self):
        lista = [p for p in self.doc["jobs"]["plan"]["steps"] if p.get("id") == "lista"][0]
        self.assertIn('bateria_motor.py lista --con-huella "${ts[@]}"', lista["run"])
        huella = paso_de(self.doc["jobs"]["competicion"], "Huella real")
        self.assertEqual(huella["if"], "${{ matrix.huella }}")
        self.assertIn("bateria_motor.py huella", huella["run"])
        self.assertNotIn("matrix.t ==", self.texto)

    def test_marca_los_mismos_territorios_que_el_if_a_mano_de_la_1_6_1(self):
        from herramientas import bateria_motor as b
        antes = set(re.findall(r"matrix\.t == '(\w+)'", self.antes))  # literal de la copia legacy: la fuente independiente
        self.assertEqual(antes, {"nac42", "nac01", "aut19"})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(b.main(["lista", "--con-huella"]), 0)
        filas = json.loads(buf.getvalue())["include"]
        self.assertEqual(len(filas), 71)
        self.assertEqual({f["t"] for f in filas if f["huella"]}, antes,
                         "P80 ejecutaría la huella real en otros territorios que la 1.6.1: la lista (HUELLA_REAL), el presupuesto y el recorte son criterio del "
                         "propietario; si los adopta, alinea este test, ACEPTACION_MOTOR2.md y DESLINDE_1_0.md")
        self.assertTrue(all(isinstance(f["huella"], bool) for f in filas))

    def test_con_territorios_pedidos_la_matriz_los_marca_igual(self):
        from herramientas import bateria_motor as b
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(b.main(["lista", "--con-huella", "nac42", "aut02"]), 0)
        self.assertEqual(json.loads(buf.getvalue()), {"include": [{"t": "nac42", "huella": True}, {"t": "aut02", "huella": False}]})


if __name__ == "__main__":
    unittest.main()
