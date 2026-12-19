"""PRUEBAS: P10 1.4.0 y P40 1.16.0, consolidación de propuestas de workflows de la auditoría (M-A1-07, M-A7-05, M-A6-11, M-A1-09; 19-12-2026).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-19
ESTADO: candidato
QUÉ PRUEBA: `.github/workflows/p10-fuentes.yml` y `.github/workflows/p40-publicacion.yml` (workflows: nada de esto corre en un run real hasta que el Operador lo lanza).
  1. P10: el paso «Contraste de la población con el real decreto» (M-A1-07) va tras «Adquirir y congelar fuentes», avisa y no bloquea; se ejecuta bajo
     `bash -eo pipefail` con la herramienta real y un paquete sintético (Soria +1,95 % da el aviso; dentro de la tolerancia, no; sin paquete, tampoco bloquea).
  2. P10 y P40: ningún `run:` interpola `inputs.*` (M-A7-05); los pasos que lo usaban lo reciben por `env:` y el script lee la variable.
  3. P40: el paso «Consistencia entre sitio, registro y R2» (M-A6-11) va entre la sincronización del registro y la construcción, solo desde `main` y fuera de
     «Volver a la anterior»; se ejecuta bajo `bash -eo pipefail` contra un servidor local (al día 0, producto que el registro no tiene 46, sitio sin comprobar 47, `gh` roto
     falla cerrado) y la salida 48 de «Persistir registro…» deja `registro_pendiente=true` y el aviso, con un repositorio git local cuyo origen rechaza el push.
  4. P40: la huella del seccionado sale de `motor/inputs/MANIFEST.sha256` (M-A1-09): con las partes sintéticas, huella buena → capa generada; distinta, sin línea
     o con otro nombre → capa omitida (rc 0 y el aviso de siempre), nunca un fallo del paso.
  5. Los «deshacer» de las pruebas de equivalencia (`tests._p10_1_4_0` y `tests._p40_1_16_0`) devuelven EXACTAMENTE las copias legacy 1.3.1 y 1.15.3: lo único que
     cambia entre una versión y otra es lo de esta consolidación.
  Valores esperados: literales (la cifra de Soria del RD 1117/2025 está en `poblacion_oficial_provincias_2025-01-01.csv`; la huella de las partes sintéticas es la de
  los bytes `parte-0|parte-1|parte-2` con `sha256sum`). Los pasos se ejecutan tal cual salen del YAML; las únicas sustituciones son las de los marcadores de GitHub
  (`${{ steps.deployment.outcome }}`), las rutas fijas de `/tmp` y la espera entre reintentos (`sleep`), que cada prueba declara.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import copy
import functools
import http.server
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import yaml

from tests import _p10_1_4_0, _p40_1_16_0

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
LEGACY = ROOT / "archivo" / "legacy" / "workflows"
P10 = WF / "p10-fuentes.yml"
P40 = WF / "p40-publicacion.yml"
PASO_POBLACION = "Contraste de la población con el real decreto (M-A1-07; avisa, no bloquea)"
PASO_CONSISTENCIA = "Consistencia entre sitio, registro y R2 (M-A6-11)"
PASO_PERSISTIR = "Persistir registro sólo después del despliegue"
SHA_PARTES = "16a6e8a826f4c81ada10cf3d2e67c667df9db9ffdcb11aed48552bbadfa6815f"  # sha256sum de b"parte-0|parte-1|parte-2"
SHA_P = "a" * 64
RUTA_MAQUETA_MAPA = ("web", "visor", "v4", "mapa")
BASH = ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c"]


def cargar(ruta: Path) -> dict:
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


def pasos(wf: dict, job: str) -> list:
    return wf["jobs"][job]["steps"]


def paso(wf: dict, job: str, nombre: str) -> dict:
    hay = [s for s in pasos(wf, job) if s.get("name") == nombre]
    assert len(hay) == 1, f"«{nombre}» no está exactamente una vez en {job}"
    return hay[0]


def correr(script: str, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(BASH + [script], cwd=cwd, env=env, capture_output=True, text=True, timeout=120)


def entorno(tmp: Path, **extra) -> dict:
    """Entorno mínimo y hermético: `python3` es el intérprete de la prueba y git no lee configuración del usuario."""
    bin_ = tmp / "bin"
    bin_.mkdir(exist_ok=True)
    if not (bin_ / "python3").exists():
        (bin_ / "python3").symlink_to(sys.executable)
    base = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "LC_ALL", "TMPDIR")}
    base.update(PATH=f"{bin_}{os.pathsep}{base.get('PATH', '')}", HOME=str(tmp), GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null",
                GIT_TERMINAL_PROMPT="0", GITHUB_STEP_SUMMARY=str(tmp / "resumen.md"), GITHUB_OUTPUT=str(tmp / "salidas.txt"), RUNNER_TEMP=str(tmp))
    base.update(extra)
    return base


# ----------------------------------------------------------------------------------------------------------------------------- P10
class P10Poblacion(unittest.TestCase):
    """M-A1-07: el contraste de la población corre tras la adquisición, avisa y no bloquea."""

    @classmethod
    def setUpClass(cls):
        cls.wf = cargar(P10)
        cls.paso = paso(cls.wf, "p11_territoriales", PASO_POBLACION)

    def test_va_justo_tras_adquirir_y_no_bloquea(self):
        nombres = [s.get("name") for s in pasos(self.wf, "p11_territoriales")]
        i = nombres.index(PASO_POBLACION)
        self.assertEqual(nombres[i - 1], "Adquirir y congelar fuentes")
        self.assertEqual(nombres[i + 1], "Publicar diagnóstico de adquisición fallida")
        self.assertIs(self.paso["continue-on-error"], True)
        self.assertEqual(self.paso["if"], "${{ steps.acquire.outcome == 'success' }}")
        self.assertEqual(self.paso["run"], 'python3 motor/herramientas/contrastar_poblacion_rd.py --paquete "$EVIDENCE_DIR" --anio "$POPULATION_YEAR" --resumen "$GITHUB_STEP_SUMMARY"')
        env = self.wf["jobs"]["p11_territoriales"]["env"]
        self.assertEqual(env["EVIDENCE_DIR"], ".ddd-sources")  # la carpeta que `acquire` rellena con `inventario_fuentes.json` y `materialized/`
        self.assertEqual(env["POPULATION_YEAR"], "${{ needs.p11_resolver.outputs.population_year }}")
        self.assertIn("--acquisition-evidence \"/app/$EVIDENCE_DIR\"", [s for s in pasos(self.wf, "p11_territoriales") if s.get("id") == "acquire"][0]["run"])

    def _paquete(self, tmp: Path, poblacion_soria: int) -> Path:
        carpeta = tmp / "ddd-sources"
        (carpeta / "materialized").mkdir(parents=True)
        (carpeta / "inventario_fuentes.json").write_text('{"sources": [{"role": "population", "path": "padron.csv"}]}', encoding="utf-8")
        (carpeta / "materialized" / "padron.csv").write_text(
            "Secciones;Sexo;Edad;Periodo;Total\n"
            f"4200101001;Total;Todas las edades;2025;{poblacion_soria - 1000}\n"
            "4200101002;Total;Todas las edades;2025;1000\n", encoding="utf-8")
        return carpeta

    def _ejecutar(self, tmp: Path, paquete: Path, anio: str = "2025") -> subprocess.CompletedProcess:
        env = entorno(tmp, EVIDENCE_DIR=str(paquete), POPULATION_YEAR=anio)
        return correr(self.paso["run"], ROOT, env)

    def test_avisa_fuera_de_tolerancia_y_no_falla(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._paquete(tmp, 91987))  # Soria: 90234 en el real decreto; +1.753 = +1,943 % > 1,5 %
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("::warning::POBLACION_RD_PROVINCIA_FUERA_DE_TOLERANCIA 42 Soria", r.stdout)
            self.assertIn("| 42 Soria | 91987 | 90234 | +1753 |", (tmp / "resumen.md").read_text(encoding="utf-8"))

    def test_dentro_de_tolerancia_no_avisa(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._paquete(tmp, 90300))  # +66 = +0,073 %
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("FUERA_DE_TOLERANCIA", r.stdout)
            self.assertIn("| 42 Soria | 90300 | 90234 | +66 |", (tmp / "resumen.md").read_text(encoding="utf-8"))

    def test_sin_paquete_avisa_y_no_bloquea(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, tmp / "no-existe")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("::warning::POBLACION_RD_NO_COMPARABLE", r.stdout)

    def test_un_error_del_paso_no_para_el_job_porque_es_continue_on_error(self):
        """Control negativo: con el año vacío la herramienta falla (rc 2): lo que mantiene verde el job es `continue-on-error`, no la herramienta."""
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._paquete(tmp, 90300), anio="")
            self.assertNotEqual(r.returncode, 0)
        self.assertIs(self.paso["continue-on-error"], True)


class SinInputsEnLosRun(unittest.TestCase):
    """M-A7-05: ningún `run:` de P10 ni de P40 interpola `inputs.*`; el valor llega por `env:`."""

    PATRON = re.compile(r"\$\{\{[^}]*\binputs\.")

    def test_ningun_run_interpola_inputs(self):
        for ruta in (P10, P40):
            wf = cargar(ruta)
            for job, cuerpo in wf["jobs"].items():
                for s in cuerpo.get("steps") or []:
                    if isinstance(s.get("run"), str):
                        self.assertIsNone(self.PATRON.search(s["run"]), f"{ruta.name}: {job}: «{s.get('name') or s.get('id')}» interpola inputs.* en el script")

    def test_p10_recibe_la_variable_por_env(self):
        wf = cargar(P10)
        for nombre, comparacion in (("Validar paquete consumible antes de promoción", '[[ "$ALLOW_SOURCE_GAP_SUCCESS" == "true" ]]'),
                                    ("Aplicar decisión electoral", '[[ "$ALLOW_SOURCE_GAP_SUCCESS" != "true" ]]')):
            s = paso(wf, "p12_electorales", nombre)
            self.assertEqual(s["env"], {"ALLOW_SOURCE_GAP_SUCCESS": "${{ inputs.allow_source_gap_success }}"}, nombre)
            self.assertEqual(s["run"].count(comparacion), 1, nombre)

    def test_p40_recibe_la_variable_por_env(self):
        s = paso(cargar(P40), "publicar", "Validar sitio candidato completo")
        self.assertEqual(s["env"], {"INCLUDE_CONGRESO_ANALYTICAL_PREVIEW": "${{ inputs.include_congreso_analytical_preview }}"})
        self.assertEqual(s["run"].count('[[ "$INCLUDE_CONGRESO_ANALYTICAL_PREVIEW" == "true" ]]'), 1)

    def test_el_script_lee_la_variable_con_los_tres_valores(self):
        """La condición de P40 bajo bash: con `true` entra, con `false` o vacío no (el booleano llega como texto)."""
        linea = '[[ "$INCLUDE_CONGRESO_ANALYTICAL_PREVIEW" == "true" ]]'
        for valor, entra in (("true", 0), ("false", 1), ("", 1)):
            r = subprocess.run(BASH + [f'if {linea}; then exit 0; else exit 1; fi'], env={**os.environ, "INCLUDE_CONGRESO_ANALYTICAL_PREVIEW": valor}, capture_output=True)
            self.assertEqual(r.returncode, entra, valor)

    def test_el_patron_detecta_una_interpolacion(self):
        """Control negativo del propio patrón."""
        self.assertIsNotNone(self.PATRON.search('if [[ "${{ inputs.x }}" == "true" ]]; then'))
        self.assertIsNone(self.PATRON.search('if [[ "$X" == "true" ]]; then'))


# ----------------------------------------------------------------------------------------------------------------------------- P40
class _Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # noqa: D401 - sin ruido en la salida de la prueba
        pass


class P40Consistencia(unittest.TestCase):
    """M-A6-11: la guardia corre antes de construir, solo desde main y no en «Volver a la anterior»; sus salidas son las del resolutor."""

    @classmethod
    def setUpClass(cls):
        cls.wf = cargar(P40)
        cls.paso = paso(cls.wf, "publicar", PASO_CONSISTENCIA)

    def test_posicion_y_condicion(self):
        nombres = [s.get("name") for s in pasos(self.wf, "publicar")]
        i = nombres.index(PASO_CONSISTENCIA)
        self.assertEqual(nombres[i - 1], "Sincronizar registro durable actual")
        self.assertEqual(nombres[i + 1], "Preparar dependencias y materializador verificable")
        self.assertEqual(self.paso["if"], "${{ github.ref_name == 'main' && needs.resolver.outputs.modo != 'volver' }}")
        self.assertEqual(self.paso["shell"], "bash")
        self.assertEqual(paso(self.wf, "publicar", "Sincronizar registro durable actual")["if"], self.paso["if"])  # la misma condición que la sincronización
        self.assertNotIn("continue-on-error", self.paso)  # bloquea: 46 y 47 paran la publicación
        env = self.wf["jobs"]["publicar"]["env"]
        self.assertEqual(env["PUBLICATION_REGISTRY"], "motor/orchestracion/publicaciones_visor.json")
        self.assertIn("motor", env["PYTHONPATH"])  # `python3 -m herramientas.p40_resolver`
        self.assertEqual(self.wf["jobs"]["publicar"]["concurrency"]["group"], "ddd-pages-prod")  # dentro de la concurrencia que serializa los despliegues
        self.assertEqual(self.wf["jobs"]["publicar"]["permissions"]["pages"], "write")  # lectura de la API de Pages
        self.assertIn("python3 -m herramientas.p40_resolver consistencia --url \"$url\" --registro \"$PUBLICATION_REGISTRY\"", self.paso["run"])

    def test_el_resolutor_acepta_la_orden_y_las_salidas_no_chocan_con_las_del_workflow(self):
        from herramientas import p40_resolver
        self.assertEqual((p40_resolver.RC_REGISTRO_RETRASADO, p40_resolver.RC_PUBLICO_SIN_COMPROBAR), (46, 47))
        texto = P40.read_text(encoding="utf-8")
        for rc in (46, 47):  # las salidas 46 y 47 solo las produce la guardia: ningún otro `exit` del workflow las usa
            self.assertIsNone(re.search(rf"\bexit {rc}\b", texto), rc)

    def _sitio(self, tmp: Path, productos: dict | None, version: bool = True, viewer: bool = True) -> Path:
        carpeta = tmp / "sitio"
        (carpeta / "data").mkdir(parents=True)
        if version:
            (carpeta / "version.json").write_text('{"run": 1, "intento": 1}', encoding="utf-8")
        if viewer:
            filas = ",".join(f'{{"id": "{i}", "sha256": "{s}"}}' for i, s in (productos or {}).items())
            (carpeta / "data" / "viewer-results.json").write_text('{"results": [' + filas + "]}", encoding="utf-8")
        return carpeta

    def _ejecutar(self, tmp: Path, sitio: Path, gh_rc: int = 0) -> subprocess.CompletedProcess:
        servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Silencioso, directory=str(sitio)))
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        try:
            env = entorno(tmp, GITHUB_REPOSITORY="o/r", PUBLICATION_REGISTRY=str(tmp / "registro.json"), PYTHONPATH=str(ROOT / "motor"),
                          FAKE_URL=f"http://127.0.0.1:{servidor.server_address[1]}/")
            gh = tmp / "bin" / "gh"
            gh.write_text(f'#!/usr/bin/env bash\n[[ "$1" == api && "$2" == repos/o/r/pages ]] || exit 9\n[[ {gh_rc} == 0 ]] || exit {gh_rc}\necho "$FAKE_URL"\n', encoding="utf-8")
            gh.chmod(0o755)
            (tmp / "registro.json").write_text(f'{{"products": [{{"id": "p1", "sha256": "{SHA_P}"}}]}}', encoding="utf-8")
            # Ruta de la maqueta dentro de un directorio temporal (no lee la web real): se compone por partes para que el control
            # `test_ahorro_ci_pruebas` (los tests lectores de la web del visor V4 van al job `web`) no tome esta prueba por lectora de la web.
            trabajo = tmp.joinpath("trabajo", *RUTA_MAQUETA_MAPA)
            trabajo.mkdir(parents=True)
            (trabajo / "datos.json").write_text('{"actual": ""}', encoding="utf-8")  # sin índice de R2: la prueba no sale a internet
            return correr(self.paso["run"], tmp / "trabajo", env)
        finally:
            servidor.shutdown()
            servidor.server_close()

    def test_al_dia_sale_con_0_y_escribe_el_resumen(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._sitio(tmp, {"p1": SHA_P}))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('"estado": "AL_DIA"', r.stdout)
            resumen = (tmp / "resumen.md").read_text(encoding="utf-8")
            self.assertIn("### P40: consistencia sitio-registro-R2", resumen)
            self.assertIn('"productos_registro": 1', resumen)

    def test_sitio_con_un_producto_que_el_registro_no_tiene_sale_con_46(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._sitio(tmp, {"p1": SHA_P, "p2": "b" * 64}))
            self.assertEqual(r.returncode, 46, r.stdout + r.stderr)
            self.assertIn("P40_REGISTRO_RETRASADO", r.stderr)

    def test_sitio_con_el_mismo_producto_y_otra_huella_sale_con_46(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._sitio(tmp, {"p1": "c" * 64}))
            self.assertEqual(r.returncode, 46, r.stdout + r.stderr)

    def test_sitio_por_detras_pasa_porque_lo_repara_solo_el_sitio(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._sitio(tmp, {}))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('"estado": "POR_DETRAS"', r.stdout)

    def test_sitio_con_version_y_sin_viewer_results_sale_con_47(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._sitio(tmp, None, viewer=False))
            self.assertEqual(r.returncode, 47, r.stdout + r.stderr)
            self.assertIn("P40_PUBLICO_SIN_COMPROBAR", r.stderr)

    def test_primera_publicacion_sin_version_json_pasa(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._sitio(tmp, None, version=False, viewer=False))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("SIN_PUBLICACION", r.stdout)

    def test_si_gh_falla_el_paso_falla_cerrado_y_no_comprueba_nada(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            r = self._ejecutar(tmp, self._sitio(tmp, {"p1": SHA_P}), gh_rc=1)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertNotIn("AL_DIA", r.stdout)
            self.assertFalse((tmp / "resumen.md").exists())


def _git(cwd: Path, env: dict, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout


class P40RegistroPendiente(unittest.TestCase):
    """M-A6-11: si la persistencia del registro sale con 48, el paso deja `registro_pendiente=true`, el aviso y la línea del resumen."""

    @classmethod
    def setUpClass(cls):
        cls.paso = paso(cargar(P40), "publicar", PASO_PERSISTIR)

    def _repositorio(self, tmp: Path, env: dict, rechaza: bool) -> Path:
        origen = tmp / "origen.git"
        _git(tmp, env, "init", "-q", "--bare", str(origen))
        _git(origen, env, "symbolic-ref", "HEAD", "refs/heads/main")
        trabajo = tmp / "trabajo"
        trabajo.mkdir()
        _git(trabajo, env, "init", "-q")
        _git(trabajo, env, "symbolic-ref", "HEAD", "refs/heads/main")
        for carpeta in ("datos/resultados", "datos/abiertos", "motor/datos/composicion"):
            (trabajo / carpeta).mkdir(parents=True)
            (trabajo / carpeta / ".gitkeep").write_text("", encoding="utf-8")
        (trabajo / "registro.json").write_text('{"products": []}', encoding="utf-8")
        _git(trabajo, env, "add", "-A")
        _git(trabajo, env, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
        _git(trabajo, env, "remote", "add", "origin", str(origen))
        _git(trabajo, env, "push", "-q", "origin", "main")
        if rechaza:  # el origen rechaza todo push posterior (carrera perdida, rama protegida…)
            gancho = origen / "hooks" / "pre-receive"
            gancho.write_text("#!/bin/sh\necho 'rechazado por la prueba' >&2\nexit 1\n", encoding="utf-8")
            gancho.chmod(0o755)
        return trabajo

    def _ejecutar(self, rechaza: bool, desplegado: str = "success"):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        tmp = Path(t.name)
        env = entorno(tmp, GITHUB_REF_NAME="main", GITHUB_RUN_ID="123", PUBLICATION_REGISTRY="registro.json")
        trabajo = self._repositorio(tmp, env, rechaza)
        candidato = tmp / "candidato.json"
        candidato.write_text(f'{{"products": [{{"id": "p1", "sha256": "{SHA_P}"}}]}}', encoding="utf-8")
        script = self.paso["run"]
        for viejo, nuevo in (("${{ steps.deployment.outcome }}", desplegado), ("/tmp/publicaciones_visor.candidate.json", str(candidato)),
                             ("sleep $((attempt * 2))", "sleep 0")):  # los únicos retoques: el marcador de GitHub, la ruta fija y la espera
            self.assertEqual(script.count(viejo), 1, viejo)
            script = script.replace(viejo, nuevo)
        r = correr(script, trabajo, env)
        salidas = (tmp / "salidas.txt").read_text(encoding="utf-8") if (tmp / "salidas.txt").exists() else ""
        resumen = (tmp / "resumen.md").read_text(encoding="utf-8") if (tmp / "resumen.md").exists() else ""
        ultimo = _git(tmp / "origen.git", env, "log", "-1", "--format=%s", "main").strip()
        return r, salidas, resumen, ultimo

    def test_el_paso_declara_su_id_y_las_salidas_del_job_no_cambian(self):
        wf = cargar(P40)
        self.assertEqual(self.paso["id"], "persistir")
        self.assertEqual(wf["jobs"]["publicar"]["outputs"]["registro_persistido"], "${{ steps.persistir.outcome }}")
        self.assertNotIn("registro_pendiente", wf["jobs"]["publicar"]["outputs"])  # es una salida del PASO, no del job

    def test_push_rechazado_tres_veces_sale_con_48_y_deja_el_pendiente(self):
        r, salidas, resumen, _ = self._ejecutar(rechaza=True)
        self.assertEqual(r.returncode, 48, r.stdout + r.stderr)
        self.assertIn("::error::P40_REGISTRO_PENDIENTE:", r.stdout)
        self.assertIn("P40_REGISTRO_RETRASADO (46)", r.stdout)
        self.assertEqual(salidas.splitlines(), ["registro_pendiente=true"])
        self.assertIn("REGISTRO PENDIENTE: Pages desplegó el run 123", resumen)
        self.assertIn("(salida 48); R2 no se actualiza (`subir_r2` no corre).", resumen)

    def test_con_el_push_aceptado_sale_con_0_y_sin_pendiente(self):
        r, salidas, resumen, ultimo = self._ejecutar(rechaza=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((salidas, resumen), ("", ""))
        self.assertEqual(ultimo, "chore: registrar activos persistentes del visor")

    def test_sin_despliegue_exacto_sale_con_49_y_no_toca_el_registro(self):
        r, salidas, _, ultimo = self._ejecutar(rechaza=False, desplegado="failure")
        self.assertEqual(r.returncode, 49, r.stdout + r.stderr)
        self.assertEqual((salidas, ultimo), ("", "base"))


class P40HuellaDelSeccionado(unittest.TestCase):
    """M-A1-09: la huella del ZIP del seccionado se lee de `motor/inputs/MANIFEST.sha256`; si no casa, la capa se omite (nunca falla el paso)."""

    @classmethod
    def setUpClass(cls):
        # Se busca por su contenido (no por el nombre del paso). `guion` y no `run`: `run` es un método de TestCase.
        cls.guion = next(s["run"] for s in pasos(cargar(P40), "publicar") if "seccionado_2025.zip.part00" in str(s.get("run")))
        linea = next(l for l in cls.guion.splitlines() if "seccionado_2025.zip.part00" in l).strip()
        corte = linea.index("&& python -m pip install")
        cls.condicion = linea[len("if "):corte]

    def test_ya_no_lleva_la_huella_escrita_y_la_lee_del_manifiesto(self):
        texto = P40.read_text(encoding="utf-8")
        manifiesto = (ROOT / "motor" / "inputs" / "MANIFEST.sha256").read_text(encoding="utf-8")
        real = re.search(r"(?m)^([0-9a-f]{64})  inputs/seccionado_2025\.zip$", manifiesto)
        self.assertIsNotNone(real, "el manifiesto único declara el seccionado")
        self.assertNotIn(real.group(1), texto)  # la huella solo vive en el manifiesto
        self.assertIn("motor/inputs/MANIFEST.sha256", self.guion)
        self.assertEqual(len(re.findall(r"\b[0-9a-f]{64}\b", self.guion)), 0)

    def test_la_clave_del_manifiesto_va_marcada_para_la_mudanza(self):
        """`inputs/seccionado_2025.zip` es la clave del manifiesto (relativa a motor/), no una ruta del repositorio: sin la marca `mudanza:vieja`, `test_mudanza` la tomaría por ruta vieja."""
        lineas = [l for l in self.guion.splitlines() if "inputs/seccionado_2025" in l]
        self.assertEqual(len(lineas), 1)
        self.assertIn("mudanza:vieja", lineas[0])

    def _ejecutar(self, manifiesto: str | None, partes: bool = True) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            carpeta = tmp / "motor" / "inputs" / "partes"
            carpeta.mkdir(parents=True)
            contenido = {"seccionado_2025.zip.part00": b"parte-0|", "seccionado_2025.zip.part01": b"parte-1|", "seccionado_2025.zip.part02": b"parte-2"}
            import hashlib
            for nombre, datos in contenido.items():
                if partes:
                    (carpeta / nombre).write_bytes(datos)
            (carpeta / "MANIFEST_PARTES.sha256").write_text("".join(f"{hashlib.sha256(d).hexdigest()}  {n}\n" for n, d in contenido.items()), encoding="utf-8")
            if manifiesto is not None:
                (tmp / "motor" / "inputs" / "MANIFEST.sha256").write_text(manifiesto, encoding="utf-8")
            condicion = self.condicion.replace("/tmp/seccionado_2025.zip", str(tmp / "seccionado_2025.zip"))
            self.assertEqual(condicion.count(str(tmp)), 2)  # la escritura del ZIP y el destino del `sed`
            return correr(f"if {condicion}; then echo SECCIONADO_GENERADO; else echo SECCIONADO_OMITIDO; fi", tmp, entorno(tmp))

    def test_huella_del_manifiesto_que_casa_genera_la_capa(self):
        r = self._ejecutar(f"{SHA_PARTES}  inputs/seccionado_2025.zip\n{'1' * 64}  inputs/65034.csv.zip\n")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "SECCIONADO_GENERADO"), r.stderr)

    def test_huella_distinta_omite_la_capa_sin_fallar(self):
        r = self._ejecutar(f"{SHA_PARTES[:-1]}0  inputs/seccionado_2025.zip\n")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "SECCIONADO_OMITIDO"), r.stderr)

    def test_manifiesto_sin_la_linea_omite_la_capa_sin_fallar(self):
        r = self._ejecutar(f"{'1' * 64}  inputs/65034.csv.zip\n")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "SECCIONADO_OMITIDO"), r.stderr)

    def test_linea_con_otro_nombre_o_sin_manifiesto_omite_la_capa_sin_fallar(self):
        for manifiesto in (f"{SHA_PARTES}  inputs/otro.zip\n", f"{SHA_PARTES} inputs/seccionado_2025.zip\n", None):
            r = self._ejecutar(manifiesto)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "SECCIONADO_OMITIDO"), (manifiesto, r.stderr))

    def test_partes_ausentes_omiten_la_capa(self):
        r = self._ejecutar(f"{SHA_PARTES}  inputs/seccionado_2025.zip\n", partes=False)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "SECCIONADO_OMITIDO"), r.stderr)


# ----------------------------------------------------------------------------------------------------------------------------- «deshacer»
class DeshacerDevuelveLasCopiasLegacy(unittest.TestCase):
    """Lo único que cambia entre la versión anterior (copia legacy) y la actual es lo de esta consolidación, y los «deshacer» de las pruebas de equivalencia lo revierten."""

    def test_p10_1_4_0_deshecho_es_la_1_3_1(self):
        antes = cargar(LEGACY / "p10-fuentes_v1.3.1_20261219.yml")
        actual = cargar(P10)
        self.assertNotEqual(actual, antes)
        self.assertEqual(_p10_1_4_0.deshacer(actual), antes)

    def test_p40_1_16_0_deshecho_es_la_1_15_3(self):
        antes = cargar(LEGACY / "p40-publicacion_v1.15.3_20261219.yml")
        actual = cargar(P40)
        self.assertNotEqual(actual, antes)
        self.assertEqual(_p40_1_16_0.deshacer(actual), antes)

    def test_las_cabeceras_dicen_lo_que_hacen(self):
        for ruta, version, anterior, codigos in ((P10, "1.4.0", "p10-fuentes_v1.3.1_20261219.yml", ("M-A1-07", "M-A7-05")),
                                                 (P40, "1.16.0", "p40-publicacion_v1.15.3_20261219.yml", ("M-A6-11", "M-A7-05", "M-A1-09"))):
            cabecera = "\n".join(l for l in ruta.read_text(encoding="utf-8").splitlines()[:40] if l.startswith("#"))
            self.assertIn(f"# VERSIÓN: {version}\n", cabecera + "\n", ruta.name)
            self.assertEqual(len(re.findall(r"(?m)^# VERSIÓN:", cabecera)), 1)
            self.assertIn(f"archivo/legacy/workflows/{anterior}", cabecera)
            for codigo in codigos:
                self.assertIn(codigo, cabecera.split("# ANTERIOR (1.")[0], (ruta.name, codigo))

    def test_los_deshacer_son_idempotentes_y_no_tocan_lo_que_no_es_suyo(self):
        for modulo, ruta in ((_p10_1_4_0, P10), (_p40_1_16_0, P40)):
            una = modulo.deshacer(cargar(ruta))
            self.assertEqual(modulo.deshacer(una), una)
        antiguo = cargar(LEGACY / "p40-publicacion_v1.13.0_20261204.yml")
        self.assertEqual(_p40_1_16_0.deshacer(antiguo), antiguo)  # una copia anterior sin el cambio queda igual
        self.assertEqual(_p10_1_4_0.deshacer({"jobs": None}), {"jobs": None})

    def test_el_env_que_ya_existia_no_se_toca(self):
        """El último paso de P12 ya llevaba `ALLOW_SOURCE_GAP_SUCCESS` en su `env` antes de esta consolidación: el «deshacer» lo deja."""
        wf = _p10_1_4_0.deshacer(cargar(P10))
        s = paso(wf, "p12_resultado", "Exigir registro cuando la persistencia es obligatoria")
        self.assertEqual(s["env"]["ALLOW_SOURCE_GAP_SUCCESS"], "${{ inputs.allow_source_gap_success }}")
        self.assertIn('"$ALLOW_SOURCE_GAP_SUCCESS"', s["run"])

    def test_control_negativo_un_cambio_ajeno_no_se_deshace_y_se_ve(self):
        """Si alguien cambia el `env` de un paso o el texto de la guardia, el «deshacer» no lo enmascara: la copia legacy deja de coincidir."""
        wf = cargar(P10)
        paso(wf, "p12_electorales", "Aplicar decisión electoral")["env"]["ALLOW_SOURCE_GAP_SUCCESS"] = "${{ inputs.otra }}"
        self.assertNotEqual(_p10_1_4_0.deshacer(wf), cargar(LEGACY / "p10-fuentes_v1.3.1_20261219.yml"))
        wf = cargar(P40)
        paso(wf, "publicar", PASO_PERSISTIR)["run"] = paso(wf, "publicar", PASO_PERSISTIR)["run"].replace("registro_pendiente=true", "registro_pendiente=false")
        self.assertNotEqual(_p40_1_16_0.deshacer(wf), cargar(LEGACY / "p40-publicacion_v1.15.3_20261219.yml"))
        wf = cargar(P40)
        paso(wf, "publicar", "Validar sitio candidato completo")["env"] = {"INCLUDE_CONGRESO_ANALYTICAL_PREVIEW": "otro"}
        self.assertNotEqual(_p40_1_16_0.deshacer(wf), cargar(LEGACY / "p40-publicacion_v1.15.3_20261219.yml"))
        self.assertIsNot(copy.deepcopy(wf), wf)


if __name__ == "__main__":
    unittest.main()
