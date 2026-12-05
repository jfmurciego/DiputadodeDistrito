"""T-704B (D-284) — P26 de P20 corre dentro de la imagen ddd-production y falla cerrado si el entorno no coincide.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-04 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: (1) estructura del YAML real: P26 sin setup-python ni pip ni `python -m` en el runner; arrancar < dependencias < competir < verificar < parar
  (parar con `always()`), todos con DDD_ETAPA=P26. (2) ENSAYO: los bloques `run:` REALES de esos pasos corren con `bash -eo pipefail` y un `docker`, `sudo` y
  `aws` de prueba (registran cada llamada); un `python` de prueba en el PATH del runner hace caer el ensayo si algún paso ejecuta el motor fuera de la
  imagen. Camino bueno, intérprete distinto (rc 3), imagen de otro árbol (rc 4) y parar sin contenedor. (3) `entorno_imagen` con DDD_ETAPA=P26 da códigos P26_*.
  Ninguna ruta de la cadena debuta en real (regla del Planificador 02-12): este es el ensayo de la ruta nueva.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from herramientas import entorno_imagen as e

ROOT = Path(__file__).resolve().parents[1]
P20 = yaml.safe_load((ROOT / ".github" / "workflows" / "p20-distritos.yml").read_text(encoding="utf-8"))
SHA = "0123456789abcdef0123456789abcdef01234567"
NOMBRES = {
    "arrancar": "P26 entorno del motor 2 (imagen de producción, T-704B)",
    "cadenas": "P26 dependencias del motor 2 (las de la batería, dentro de la imagen)",
    "competir": "P26 competición del motor 2",
    "verificar": "P26 verificar que el M06 es el plan ganador",
    "parar": "P26 parar la imagen (T-704B)",
}


def pasos_p26(job="m06"):
    return [s for s in P20["jobs"][job]["steps"] if str(s.get("name", "")).startswith("P26 ") and s.get("name") != "P26 rehacer M06 con el plan ganador"]


def paso(clave, job="m06"):
    return next(s for s in P20["jobs"][job]["steps"] if s.get("name") == NOMBRES[clave])


class Estructura(unittest.TestCase):
    def test_los_cinco_pasos_estan_en_orden_en_todos_los_jobs_del_motor(self):
        for job in ("m01", "m02", "m03", "m04", "m05", "m06"):
            nombres = [s.get("name") for s in P20["jobs"][job]["steps"]]
            idx = [nombres.index(NOMBRES[k]) for k in ("arrancar", "cadenas", "competir", "verificar", "parar")]
            self.assertEqual(idx, sorted(idx), job)

    def test_p26_no_usa_setup_python_ni_pip_ni_motor_en_el_runner(self):
        for s in P20["jobs"]["m06"]["steps"]:
            if not str(s.get("name", "")).startswith("P26 "):
                continue
            self.assertNotIn("setup-python", str(s.get("uses", "")), s["name"])
            run = str(s.get("run", ""))
            self.assertNotIn("pip install", run, s["name"])
            for linea in run.splitlines():
                if re.search(r"(^|\s)python3?\s+-m\s+ddd_motor2", linea):
                    self.assertIn("p80_en_imagen.sh ejecutar", linea, f"{s['name']}: el motor corre fuera de la imagen: {linea.strip()}")

    def test_todos_llevan_la_etapa_p26_y_parar_corre_siempre(self):
        for k in NOMBRES:
            self.assertEqual(paso(k)["env"]["DDD_ETAPA"], "P26", k)
        self.assertIn("always()", paso("parar")["if"])
        for k in NOMBRES:
            self.assertIn("motor2", paso(k)["if"], k)

    def test_competir_y_verificar_usan_el_envoltorio_con_el_mismo_comando_de_antes(self):
        self.assertIn("p80_en_imagen.sh ejecutar env DDD_RUN_ID=\"$RUN_ID\" python -m ddd_motor2.produccion competir", paso("competir")["run"])
        self.assertIn("p80_en_imagen.sh ejecutar env DDD_RUN_ID=\"$RUN_ID\" python -m ddd_motor2.produccion verificar", paso("verificar")["run"])
        self.assertEqual(paso("competir")["env"]["PYTHONHASHSEED"], "0")


FALSO_DOCKER = r'''#!/usr/bin/env bash
echo "docker $*" >> "$LOG"
case "$1" in
  run)
    if [[ "$*" == *"--entrypoint sha256sum"* ]]; then
      f="${@: -1}"; f="${f#/app/}"
      if [[ -n "${FAKE_IMAGEN_OTRA:-}" ]]; then echo "$(printf x | sha256sum | cut -d' ' -f1)  /app/$f"; else echo "$(sha256sum "$PWD/$f" | cut -d' ' -f1)  /app/$f"; fi
    else echo fakeid; fi ;;
  exec)
    c="$*"
    if [[ "$c" == *"entorno_imagen.py comprobar"* ]]; then
      [[ "${FAKE_COMPROBAR_RC:-0}" == 0 ]] || { echo "::error::P26_INTERPRETE_DISTINTO: de prueba"; exit "$FAKE_COMPROBAR_RC"; }
      echo "entorno OK"
    elif [[ "$c" == *"ddd_motor2.produccion competir"* ]]; then
      d="${c#*--runs-dir }"; d="${d%% *}"; mkdir -p "$d/p30_motor2"
      echo '{"rehacer_m06": true, "ganador": "exacto", "estado": "P30_GANA_OTRO_PLAN", "valido": true, "huella_resultado": "h"}' > "$d/p30_motor2/P30.json"
      echo "P30 nac99: P30_GANA_OTRO_PLAN ganador=exacto válido=True candidatos válidos=12/12 huella=$(printf '%064d' 7) secciones cambiadas=1 rehacer_m06=true"
    fi ;;
  rm) ;;
esac
exit 0
'''


class Ensayo(unittest.TestCase):
    """Los `run:` reales, con `bash -eo pipefail`, contra un docker de prueba."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        for f in ("Dockerfile", "requirements.lock"):
            shutil.copy(ROOT / f, self.d / f)
        (self.d / "herramientas").mkdir()
        shutil.copy(ROOT / "herramientas" / "p80_en_imagen.sh", self.d / "herramientas")
        (self.d / ".ddd-logs").mkdir()
        self.bin = self.d / "bin"
        self.bin.mkdir()
        self.log = self.d / "calls.log"
        for n, c in (("docker", FALSO_DOCKER), ("aws", "#!/usr/bin/env bash\nexit 0\n"), ("sudo", "#!/usr/bin/env bash\nexit 0\n"),
                     ("python", "#!/usr/bin/env bash\necho 'P26_PYTHON_EN_EL_RUNNER: el motor corre fuera de la imagen' >&2; exit 99\n")):
            (self.bin / n).write_text(c, encoding="utf-8")
            (self.bin / n).chmod(0o755)
        self.out = self.d / "github_output"
        self.out.write_text("", encoding="utf-8")

    def paso(self, clave, **extra):
        p = paso(clave)
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "LOG": str(self.log), "GITHUB_SHA": SHA,
               "GITHUB_OUTPUT": str(self.out), "GITHUB_STEP_SUMMARY": str(self.d / "summary"), "STAGE": "M06",
               "PARAMS": "territorios/nac99/config/nac99_2026.yaml", "RUN_ID": "123", "CACHE_DIR": "c", "RUNS_DIR": "runs", **extra}
        env.update({k: str(v) for k, v in (p.get("env") or {}).items()})
        env.pop("DDD_IMAGEN", None)
        (self.d / "c").mkdir(exist_ok=True)
        (self.d / "runs").mkdir(exist_ok=True)
        return subprocess.run(["bash", "-eo", "pipefail", "-c", p["run"]], cwd=self.d, env=env, capture_output=True, text=True)

    def llamadas(self):
        return self.log.read_text(encoding="utf-8") if self.log.exists() else ""

    def test_camino_bueno_corre_todo_en_el_contenedor_p26(self):
        for k in ("arrancar", "cadenas", "competir", "verificar", "parar"):
            r = self.paso(k)
            self.assertEqual(r.returncode, 0, f"{k}: {r.stdout}{r.stderr}")
        ll = self.llamadas()
        self.assertIn("docker run -d --name ddd-p26", ll)
        self.assertIn(f"ddd-production:{SHA}", ll)
        self.assertRegex(ll, r"docker exec .*ddd-p26 python herramientas/entorno_imagen.py comprobar")
        self.assertRegex(ll, r"docker exec .*ddd-p26 bash herramientas/p80_cadenas.sh")
        self.assertRegex(ll, r"docker exec .*ddd-p26 env DDD_RUN_ID=123 python -m ddd_motor2.produccion competir --params territorios/nac99/config/nac99_2026.yaml --runs-dir runs")
        self.assertRegex(ll, r"docker exec .*ddd-p26 env DDD_RUN_ID=123 python -m ddd_motor2.produccion verificar")
        self.assertIn("docker rm -f ddd-p26", ll)
        self.assertIn("rehacer_m06=true", self.out.read_text(encoding="utf-8"))
        self.assertIn("P30 nac99:", (self.d / ".ddd-logs" / "P30.log").read_text(encoding="utf-8"))

    def test_interprete_distinto_para_cerrado_con_su_codigo_y_no_sigue(self):
        r = self.paso("arrancar", FAKE_COMPROBAR_RC="3")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("P26_INTERPRETE_DISTINTO", r.stdout + r.stderr)

    def test_imagen_de_otro_arbol_para_cerrado(self):
        r = self.paso("arrancar", FAKE_IMAGEN_OTRA="1")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("P26_IMAGEN_DISTINTA", r.stdout + r.stderr)
        self.assertNotIn("docker run -d", self.llamadas())  # no se arranca el contenedor

    def test_parar_sin_contenedor_no_falla(self):
        self.assertEqual(self.paso("parar").returncode, 0)

    def test_el_ensayo_detecta_un_python_en_el_runner(self):
        """Control negativo: el `python` de prueba del runner hace fallar cualquier paso que lo use (comprueba que el ensayo vigila)."""
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", "python -m ddd_motor2.produccion competir"], cwd=self.d,
                           env={**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}"}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 99)


class EntornoConEtapa(unittest.TestCase):
    def test_codigos_con_prefijo_de_la_etapa(self):
        with mock.patch.dict(os.environ, {"DDD_ETAPA": "P26"}):
            with self.assertRaises(e.EntornoDistinto) as c:
                e.comprobar(python_actual="3.13.18", imagen=f"ddd-production:{SHA}", sha=SHA, version_de=lambda n: "0")
            self.assertEqual(c.exception.codigo, "P26_INTERPRETE_DISTINTO")
            self.assertIn("P26", str(c.exception))

    def test_sin_etapa_sigue_siendo_p80(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DDD_ETAPA", None)
            with self.assertRaises(e.EntornoDistinto) as c:
                e.comprobar(python_actual="3.13.18", imagen=f"ddd-production:{SHA}", sha=SHA, version_de=lambda n: "0")
            self.assertEqual(c.exception.codigo, "P80_INTERPRETE_DISTINTO")


if __name__ == "__main__":
    unittest.main()
