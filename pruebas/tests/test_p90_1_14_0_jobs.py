#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test de gobernanza P90 1.14.0 — jobs nuevos `mutacion`, `pesos` y `tableros_cola`, cableado de `DDD_ESTADO_VIVO` y `DDD_TABLEROS_VIVOS`,
  filtro y paso del esquema de contratos y paso del árbol de fuentes en `.github/workflows/p90-automatico.yml`
VERSIÓN: 1.0.0
FECHA: 2026-12-19
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la 1.14.0 reúne cinco propuestas de workflow (M-A8-02, M-A8-16, M-A9GOB-10, M-A2-16, M-A7-03, M-A1-09) y ningún workflow se puede ejecutar antes de fusionarlo. Se
  vigila lo que lo haría peligroso o inútil: que los jobs nuevos solo corran programados, informen sin bloquear (`pruebas` no los espera), no ganen permisos ni secretos y
  lleven timeout; que `DDD_ESTADO_VIVO` solo se exporte en la nocturna y en `estado_vivo` y que ese job incluya TODOS los módulos `*_vivo` (si un módulo nuevo no se cablea,
  nadie lo ejecuta); que `DDD_TABLEROS_VIVOS` solo lo exporte el job semanal; y los bloques de shell nuevos, ejecutados de verdad bajo `bash -eo pipefail` con `docker`, `gh` y
  `tiempos_ci.py` simulados (lección 11-12: un bloque de shell nuevo sin su ejecución bajo pipefail muere en silencio). No cambia ningún criterio del motor.
  El workflow real se lee SIN deshacer nada; la capa `pruebas/tests/_p90_1140.py` (que deshace la 1.14.0 para las comparaciones con copias congeladas) se prueba al final.
  La sexta pieza (20-12) es el paso «un fichero versionado que cambia sube su VERSIÓN» del guardián: se vigila que solo corra en `pull_request`, que reciba los SHA por `env` y no por
  interpolación en el shell, que falle de verdad (sin `continue-on-error`, y dentro del `guardian` que alimenta a `pruebas`), y su bloque `run:` REAL se ejecuta bajo `bash -eo pipefail` contra un
  origen de Git sintético (sin subir la VERSIÓN falla; subiéndola, con una exención escrita en el registro o sin tocar ficheros versionados pasa; sin base alcanzable no pasa en verde).
  Tras la revisión independiente: (1) el paso «Tableros vivos» de `tableros_cola` lleva `continue-on-error` (y solo él, nunca el job): el rojo de un tablero no debe dejar el run del lunes
  en failure, que `campana_estado.hechos_campana` (módulo real) leería como CI no verde y bloquearía campañas; el paso avisa con `::warning::` y en el resumen; (2) la cola vacía avisa;
  (3) los pasos que usan `gh` reciben `GH_TOKEN` y el `docker run` de `mutacion` pasa el resumen al contenedor (`-e GITHUB_STEP_SUMMARY`): los bloques se ejecutan con el entorno REAL del
  paso (`env:` del YAML) y herramientas simuladas que fallan sin él, como `gh` y `mutacion_nocturna.py`.
"""
import copy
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
sys.path.insert(0, str(ROOT / "motor" / "herramientas"))
import repartir_tests as rt  # noqa: E402

WF = ROOT / ".github" / "workflows" / "p90-automatico.yml"
TESTS = ROOT / "pruebas" / "tests"
BASH = shutil.which("bash")
GIT = shutil.which("git")
GUARDIA_VERSION = ROOT / "motor" / "herramientas" / "comprobar_version_cambiada.py"
GREP = shutil.which("grep")
NOCTURNA = "github.event_name == 'schedule' && github.event.schedule == '23 2 * * *'"
SEMANAL = "github.event_name == 'schedule' && github.event.schedule == '17 5 * * 1'"
EXPRESION_VIVO = "${{ github.event_name == 'schedule' && '1' || '' }}"
TOKEN_FALSO = "token-ficticio"  # lo que vale `${{ github.token }}` en los bloques ejecutados aquí
SKIP_VIVO = re.compile(r"skip" + r"Unless\(os\.environ\.get\(\"DDD_ESTADO_VIVO\"\) == \"1\"")  # sin escribir el literal completo: lo contaría el guardián de skips


def cargar(texto=None):
    return yaml.safe_load(WF.read_text(encoding="utf-8") if texto is None else texto)


def paso(job, trozo):
    """El paso del job cuyo nombre contiene `trozo`."""
    hallados = [p for p in job["steps"] if trozo in p.get("name", "")]
    assert len(hallados) == 1, f"sin un único paso «{trozo}»: {[p.get('name') for p in job['steps']]}"
    return hallados[0]


def modulos_vivos(carpeta=TESTS):
    """Módulos de prueba protegidos con DDD_ESTADO_VIVO (se llaman `test_<tema>_vivo`), como `tests.<módulo>`."""
    return sorted(f"tests.{p.stem}" for p in carpeta.glob("test_*_vivo.py") if SKIP_VIVO.search(p.read_text(encoding="utf-8")))


def sin_cubrir(vivos, modulos_job):
    """Los módulos vivos que el job no ejecuta."""
    return sorted(set(vivos) - set(modulos_job.split()))


def valor_de_la_expresion(texto, evento):
    """Valor de `${{ github.event_name == '<x>' && '1' || '' }}` para un evento (evaluador mínimo de esa única forma)."""
    m = re.fullmatch(r"\$\{\{ github\.event_name == '(\w+)' && '1' \|\| '' \}\}", texto)
    assert m, f"expresión inesperada: {texto}"
    return "1" if m.group(1) == evento else ""


def entorno_del_paso(p):
    """El `env:` del paso tal como lo exporta el runner: `${{ github.token }}` vale `TOKEN_FALSO`; otra expresión sin evaluar es un error de la prueba."""
    salida = {}
    for nombre, valor in (p.get("env") or {}).items():
        valor = TOKEN_FALSO if valor == "${{ github.token }}" else str(valor)
        assert "${{" not in valor, f"expresión sin evaluar en env.{nombre}: {valor}"
        salida[nombre] = valor
    return salida


def conclusion_del_run_si_falla(job, paso_que_falla):
    """Conclusión del RUN (la que lee `hechos_campana`) si solo falla `paso_que_falla`: con `continue-on-error` en el paso (outcome failure, conclusion success) o en el job el run no queda en failure."""
    return "success" if (paso_que_falla.get("continue-on-error") is True or job.get("continue-on-error") is True) else "failure"


class JobsNuevosEstaticos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = WF.read_text(encoding="utf-8")
        cls.doc = cargar(cls.texto)
        cls.jobs = cls.doc["jobs"]

    def test_mutacion_y_pesos_solo_en_la_nocturna_tras_suite_en_verde(self):
        for nombre in ("mutacion", "pesos"):
            with self.subTest(job=nombre):
                job = self.jobs[nombre]
                self.assertEqual(job["needs"], "suite")
                self.assertEqual(job["if"], "${{ " + NOCTURNA + " && needs.suite.result == 'success' }}")
                self.assertIs(job["continue-on-error"], True, "informa, no bloquea")
                self.assertEqual(job["runs-on"], "ubuntu-24.04")

    def test_tableros_cola_solo_el_lunes_y_continue_on_error_solo_en_el_paso_de_tableros(self):
        job = self.jobs["tableros_cola"]
        self.assertEqual(job["if"], "${{ " + SEMANAL + " }}")
        self.assertEqual(self.jobs["metricas"]["if"], job["if"], "mismo cron del lunes que `metricas` (la propuesta no añade horarios)")
        self.assertNotIn("continue-on-error", job, "nunca a nivel de job: taparía también un fallo del checkout o de la cola")
        con_continue = [p for p in job["steps"] if "continue-on-error" in p]
        self.assertEqual(con_continue, [paso(job, "Tableros vivos")], "solo el paso de los tableros lo lleva")
        self.assertIs(con_continue[0]["continue-on-error"], True)
        self.assertNotIn("needs", job)
        self.assertEqual([c["cron"] for c in (self.doc.get("on") or self.doc.get(True))["schedule"]], ["23 2 * * *", "17 5 * * 1"], "ningún horario nuevo")

    def test_el_continue_on_error_del_paso_de_tableros_lleva_su_porque_en_un_comentario(self):
        job = re.search(r"(?ms)^  tableros_cola:\n(.*?)(?=^  [\w-]+:\n)", self.texto)
        self.assertTrue(job, "no se encuentra el texto del job tableros_cola")
        lineas = job.group(1).splitlines()
        i = [n for n, l in enumerate(lineas) if l.strip() == "continue-on-error: true"]
        self.assertEqual(len(i), 1)
        comentario = []
        for l in reversed(lineas[:i[0]]):
            if not l.lstrip().startswith("#"):
                break
            comentario.append(l)
        comentario = "\n".join(reversed(comentario))
        for clave in ("SOLO en este paso", "hechos_campana", "CI_NO_VERDE", "::warning::"):
            self.assertIn(clave, comentario, f"el comentario del paso no explica «{clave}»")

    def test_el_rojo_de_un_tablero_no_tumba_el_ci_de_las_campanas(self):
        """Con el módulo REAL `campana_estado.hechos_campana`: el run programado del lunes lleva el head_sha de main y un failure suyo pone `ci_verde=False` (CI_NO_VERDE)."""
        import campana_estado as ce
        sha = "a" * 40
        ci_main = {"estado": "verde", "run": 1, "sha": sha, "motivo": "x"}

        def ci_verde(conclusion):
            runs = [{"id": 9, "head_sha": sha, "status": "completed", "conclusion": conclusion, "event": "schedule"}]
            return ce.hechos_campana(runs, sha, True, {}, ci_main)["campana"]["ci_verde"]

        job = self.jobs["tableros_cola"]
        self.assertIs(ci_verde(conclusion_del_run_si_falla(job, paso(job, "Tableros vivos"))), True, "el rojo de un tablero no puede bloquear campañas")
        self.assertIs(ci_verde("failure"), False, "control negativo: un run del lunes en failure sí daría ci_verde=False")
        self.assertEqual(conclusion_del_run_si_falla(job, {"name": "otro paso"}), "failure", "el modelo distingue un paso sin continue-on-error (control negativo)")
        for p in job["steps"]:
            if p is not paso(job, "Tableros vivos"):
                with self.subTest(paso=p.get("name") or p.get("uses")):
                    self.assertEqual(conclusion_del_run_si_falla(job, p), "failure", "un fallo del checkout o de la cola sí tiene que verse")

    def test_los_pasos_que_usan_gh_reciben_el_token_del_run(self):
        # `gh` en Actions sale con rc 4 si el paso no exporta GH_TOKEN; `tiempos_ci.py` llama a `gh api`.
        for nombre, trozo in (("pesos", "Re-medir pesos"), ("tableros_cola", "PR de la cola del plan")):
            with self.subTest(job=nombre):
                self.assertEqual(paso(self.jobs[nombre], trozo).get("env"), {"GH_TOKEN": "${{ github.token }}"})

    def test_mutacion_pasa_el_resumen_al_contenedor_y_monta_el_fichero(self):
        # `mutacion_nocturna.py` solo escribe el resumen si recibe GITHUB_STEP_SUMMARY, y solo llega al runner si ese fichero está montado.
        run = paso(self.jobs["mutacion"], "Mutación con suelo")["run"]
        self.assertIn("-e GITHUB_STEP_SUMMARY=/resumen.md", run)
        self.assertIn('-v "${RUNNER_TEMP}/resumen.md:/resumen.md"', run)

    def test_ningun_job_nuevo_entra_en_pruebas_ni_en_otro_job(self):
        for nombre in ("mutacion", "pesos", "tableros_cola"):
            with self.subTest(job=nombre):
                self.assertNotIn(nombre, self.jobs["pruebas"]["needs"])
                for otro, job in self.jobs.items():
                    necesita = job.get("needs") or []
                    necesita = [necesita] if isinstance(necesita, str) else necesita
                    self.assertNotIn(nombre, necesita, f"{otro} espera a {nombre}")

    def test_permisos_minimos_timeout_sin_secretos_ni_entorno(self):
        esperados = {"mutacion": ({"contents": "read"}, 30), "pesos": ({"actions": "read", "contents": "read"}, 10),
                     "tableros_cola": ({"contents": "read", "pull-requests": "read"}, 5)}
        for nombre, (permisos, minutos) in esperados.items():
            with self.subTest(job=nombre):
                job = self.jobs[nombre]
                self.assertEqual(job["permissions"], permisos)
                self.assertEqual(job["timeout-minutes"], minutos)
                self.assertNotIn("environment", job)
                self.assertNotIn("secrets.", yaml.safe_dump(job), "ningún secreto nuevo")
                self.assertNotIn("concurrency", job)

    def test_checkout_fijado_por_sha_y_sin_credenciales_persistentes(self):
        for nombre in ("mutacion", "pesos", "tableros_cola"):
            with self.subTest(job=nombre):
                checkout = [p for p in self.jobs[nombre]["steps"] if "actions/checkout" in p.get("uses", "")]
                self.assertEqual(len(checkout), 1)
                self.assertRegex(checkout[0]["uses"], r"^actions/checkout@[0-9a-f]{40}( #.*)?$")
                self.assertIs(checkout[0]["with"]["persist-credentials"], False)

    def test_mutacion_monta_el_arbol_solo_lectura_y_corre_el_runner_del_repositorio(self):
        run = paso(self.jobs["mutacion"], "Mutación con suelo")["run"]
        self.assertIn('-v "${GITHUB_WORKSPACE}:/work:ro"', run)
        self.assertIn("/work/motor/herramientas/mutacion_nocturna.py --raiz /work --trabajadores 2", run)
        self.assertTrue((ROOT / "motor" / "herramientas" / "mutacion_nocturna.py").is_file())
        self.assertTrue((ROOT / "pruebas" / "mutacion" / "umbral.json").is_file())
        self.assertIn("docker build", paso(self.jobs["mutacion"], "Construir entorno")["run"])

    def test_pesos_no_escribe_en_el_repositorio(self):
        run = paso(self.jobs["pesos"], "Re-medir pesos")["run"]
        self.assertIn('--salida "${RUNNER_TEMP}/tiempos_ci.json"', run)
        self.assertIn("--actualizar", run)
        for prohibido in ("git ", "push", "commit", "gh pr", "gh api -X"):
            self.assertNotIn(prohibido, run)
        self.assertEqual(self.jobs["pesos"]["permissions"].get("contents"), "read")
        self.assertTrue((ROOT / "motor" / "herramientas" / "tiempos_ci.py").is_file())

    def test_cada_bloque_run_de_los_jobs_nuevos_pasa_bash_n(self):
        self.assertTrue(BASH, "bash es necesario para `bash -n`")
        for nombre in ("mutacion", "pesos", "tableros_cola"):
            for p in self.jobs[nombre]["steps"]:
                if "run" in p:
                    with self.subTest(job=nombre, paso=p.get("name")):
                        r = subprocess.run([BASH, "-n"], input=p["run"], text=True, capture_output=True)
                        self.assertEqual(r.returncode, 0, r.stderr)

    def test_los_tres_jobs_estan_en_el_conjunto_de_jobs(self):
        self.assertLessEqual({"mutacion", "pesos", "tableros_cola"}, set(self.jobs))


class EstadoVivoCableado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = WF.read_text(encoding="utf-8")
        cls.doc = cargar(cls.texto)
        cls.jobs = cls.doc["jobs"]

    def test_la_variable_solo_donde_se_vigila_el_estado_vivo(self):
        donde = sorted(nombre for nombre, job in self.jobs.items() if "DDD_ESTADO_VIVO" in yaml.safe_dump(job))
        self.assertEqual(donde, ["estado_vivo", "suite"])
        suite = next(p for p in self.jobs["suite"]["steps"] if "repartir_tests.py" in p.get("run", "") and "--grupo " in p.get("run", ""))
        self.assertIn("-e DDD_ESTADO_VIVO=" + EXPRESION_VIVO, suite["run"])
        self.assertEqual(suite["run"].count("DDD_ESTADO_VIVO"), 1)
        ev = paso(self.jobs["estado_vivo"], "Probar el estado vivo")
        self.assertEqual(ev["env"]["DDD_ESTADO_VIVO"], "1")
        sin_comentarios = "\n".join(l for l in self.texto.splitlines() if not l.lstrip().startswith("#"))
        self.assertEqual(sin_comentarios.count("DDD_ESTADO_VIVO"), 2, "una en el docker run de la suite y una en el paso de estado_vivo")

    def test_en_pr_y_en_push_la_suite_no_exporta_la_variable(self):
        self.assertEqual(valor_de_la_expresion(EXPRESION_VIVO, "schedule"), "1")
        for evento in ("pull_request", "push", "workflow_run", "repository_dispatch"):
            self.assertEqual(valor_de_la_expresion(EXPRESION_VIVO, evento), "", evento)
        malo = EXPRESION_VIVO.replace("'schedule'", "'pull_request'")
        self.assertEqual(valor_de_la_expresion(malo, "pull_request"), "1", "el evaluador distingue la expresión mala (control negativo)")

    def test_la_suite_que_recibe_la_variable_solo_corre_en_la_nocturna(self):
        # `suite` espera a `cambios`, y `cambios` solo admite el cron de la nocturna entre los programados: el del lunes la deja saltada.
        self.assertIn("github.event.schedule == '23 2 * * *'", self.jobs["cambios"]["if"])
        self.assertNotIn("17 5 * * 1", self.jobs["cambios"]["if"])
        self.assertEqual(self.jobs["suite"]["needs"], "cambios")

    def test_estado_vivo_ejecuta_todos_los_modulos_vivo(self):
        vivos = modulos_vivos()
        self.assertTrue(vivos, "no hay módulos *_vivo: el cableado no tendría qué cubrir")
        self.assertEqual(sin_cubrir(vivos, self.jobs["estado_vivo"]["env"]["MODULOS"]), [], "módulo *_vivo sin cablear en el job estado_vivo")

    def test_control_negativo_un_modulo_vivo_sin_cablear_se_detecta(self):
        vivos = modulos_vivos()
        modulos = self.jobs["estado_vivo"]["env"]["MODULOS"].replace(vivos[0], "")
        self.assertEqual(sin_cubrir(vivos, modulos), [vivos[0]])
        with tempfile.TemporaryDirectory() as tmp:
            nuevo = Path(tmp) / "test_nuevo_vivo.py"
            nuevo.write_text("import os, unittest\n@unittest.skip" + 'Unless(os.environ.get("DDD_ESTADO_VIVO") == "1", "x")\nclass A(unittest.TestCase): pass\n', encoding="utf-8")
            (Path(tmp) / "test_otro.py").write_text("x = 1\n", encoding="utf-8")
            self.assertEqual(modulos_vivos(Path(tmp)), ["tests.test_nuevo_vivo"])

    def test_la_suite_nocturna_descubre_todos_los_modulos_vivo(self):
        descubiertos = {Path(f).stem for f in rt.ficheros_descubiertos(TESTS)}
        for modulo in modulos_vivos():
            self.assertIn(modulo.split(".", 1)[1], descubiertos, f"{modulo} no entra en la suite que corre la nocturna con DDD_ESTADO_VIVO=1")
        self.assertEqual(sorted(set(modulos_vivos()) & {"tests." + Path(n).stem for n in rt.EXCLUIDOS_DESCUBRIMIENTO}), [])


class ContratosYGuardian(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = cargar()
        cls.jobs = cls.doc["jobs"]
        run = paso(cls.jobs["cambios"], "Decidir qué puertas")["run"]
        m = re.search(r"(?m)^\s*contratos='([^']+)'$", run)
        assert m, "no se encuentra el filtro `contratos` del job cambios"
        cls.filtro = m.group(1)

    def coincide(self, ruta):
        r = subprocess.run([GREP, "-qE", self.filtro], input=ruta + "\n", text=True, capture_output=True)
        self.assertIn(r.returncode, (0, 1), r.stderr)
        return r.returncode == 0

    def test_el_filtro_admite_el_esquema_su_validador_y_su_test(self):
        for ruta in ("motor/configuracion/esquemas/contrato_territorio.schema.json", "motor/herramientas/validar_esquema_json.py",
                     "pruebas/tests/test_esquema_contrato_territorio.py"):
            with self.subTest(ruta=ruta):
                self.assertTrue(self.coincide(ruta))
                self.assertTrue((ROOT / ruta).is_file(), "el filtro nombra un fichero que no existe")

    def test_el_filtro_conserva_lo_de_antes_y_no_se_ensancha(self):
        for ruta in ("motor/ddd_core/config.py", "motor/ddd_core/territory_contract.py", "motor/herramientas/validar_contrato_territorial.py",
                     "datos/esquemas/territory-production-contract.schema.json", "motor/configuracion/catalogo_territorios_espana_2025.yaml",
                     "motor/inputs/MANIFEST.sha256", "pruebas/tests/test_territory_contract_admission.py",
                     "motor/territorios/nac22/config/nac22_2025.yaml"):
            with self.subTest(ruta=ruta):
                self.assertTrue(self.coincide(ruta))
        for ruta in ("motor/configuracion/esquemas/contrato_electoral.schema.json", "motor/herramientas/validar_esquema_json.pyc",
                     "pruebas/tests/test_esquema_contrato_territorio.py.bak", "motor/herramientas/otra_cosa.py", "motor/configuracion/esquemas/country_pack.schema.json"):
            with self.subTest(ruta=ruta):
                self.assertFalse(self.coincide(ruta))

    def test_el_job_contratos_valida_el_esquema_tras_instalar_yaml(self):
        nombres = [p.get("name") for p in self.jobs["contratos"]["steps"]]
        i = nombres.index("Validar los contratos contra el esquema formal (M-A2-16)")
        self.assertGreater(i, nombres.index("Instalar parser YAML"))
        self.assertLess(i, nombres.index("Emitir validaciones contractuales sin cálculo territorial"))
        self.assertEqual(self.jobs["contratos"]["steps"][i]["run"], "python motor/herramientas/validar_esquema_json.py --todos")
        self.assertEqual(self.jobs["contratos"]["permissions"], {"contents": "read"})

    def test_el_guardian_ejecuta_el_arbol_de_fuentes_en_checkout(self):
        p = paso(self.jobs["guardian"], "un único origen de las fuentes")
        self.assertEqual(p["run"], "python -m unittest tests.test_national_ine_original_parts tests.test_arbol_fuentes_unico_origen -v")
        self.assertTrue((TESTS / "test_arbol_fuentes_unico_origen.py").is_file())


class GuardiaDeVersion(unittest.TestCase):
    """Hallazgo del 20-12: la regla «cada cambio de un fichero versionado sube su VERSIÓN» solo la vigilaba `GovernanceHeaders`, y para 17 ficheros fijos."""

    NOMBRE = "un fichero versionado que cambia sube su VERSIÓN"
    FETCH = 'git fetch --no-tags --depth=1000 origin "$BASE_SHA" "$HEAD_SHA"'
    ORDEN = 'python motor/herramientas/comprobar_version_cambiada.py --base "$BASE_SHA" --head "$HEAD_SHA" --modo exigir'

    @classmethod
    def setUpClass(cls):
        cls.doc = cargar()
        cls.job = cls.doc["jobs"]["guardian"]
        cls.paso = paso(cls.job, cls.NOMBRE)

    def test_solo_en_pull_request_y_con_los_sha_del_evento_por_env(self):
        self.assertEqual(self.paso["if"], "${{ github.event_name == 'pull_request' }}")
        self.assertEqual(self.paso["env"], {"BASE_SHA": "${{ github.event.pull_request.base.sha }}", "HEAD_SHA": "${{ github.event.pull_request.head.sha }}"})
        self.assertNotIn("${{", self.paso["run"], "nada del evento se interpola en el shell: solo llega por `env`")

    def test_trae_los_sha_y_exige_sin_dejar_pasar_un_fallo(self):
        ordenes = [linea.strip() for linea in self.paso["run"].splitlines() if linea.strip() and not linea.strip().startswith("#")]
        self.assertEqual(ordenes, [self.FETCH, self.ORDEN])
        self.assertNotIn("continue-on-error", self.paso)
        self.assertNotIn("continue-on-error", self.job)
        self.assertNotIn("shell", self.paso, "sin `shell:` propio se ejecuta con `bash -e` del runner; no se cambia")

    def test_va_despues_de_los_coautores_y_de_la_mudanza_y_su_fallo_tumba_pruebas(self):
        nombres = [x["name"] for x in self.job["steps"]]
        i = next(k for k, n in enumerate(nombres) if self.NOMBRE in n)
        self.assertGreater(i, next(k for k, n in enumerate(nombres) if "Co-authored-by" in n))
        self.assertGreater(i, next(k for k, n in enumerate(nombres) if "mudanza del motor" in n))
        self.assertEqual(sum(self.NOMBRE in n for n in nombres), 1)
        self.assertIn("guardian", self.doc["jobs"]["pruebas"]["needs"])
        self.assertEqual(self.job["permissions"], {"contents": "read"})

    def test_el_script_existe_y_acepta_las_opciones_que_el_paso_le_pasa(self):
        self.assertTrue(GUARDIA_VERSION.is_file())
        r = subprocess.run([sys.executable, str(GUARDIA_VERSION), "--help"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        for opcion in ("--base", "--head", "--modo", "exigir"):
            self.assertIn(opcion, r.stdout)

    def test_el_bloque_pasa_bash_n(self):
        r = subprocess.run([BASH, "-n", "-c", self.paso["run"]], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


def _git(cwd, *args):
    r = subprocess.run([GIT, "-c", "user.name=prueba", "-c", "user.email=prueba@example.invalid", "-c", "commit.gpgsign=false", *args],
                       cwd=cwd, text=True, encoding="utf-8", capture_output=True)
    assert r.returncode == 0, f"git {' '.join(args)}: {r.stderr}"
    return r.stdout.strip()


class GuardiaDeVersionEjecutada(unittest.TestCase):
    """El bloque `run:` REAL del paso, bajo `bash -eo pipefail`, con un clon de profundidad 1 (como `actions/checkout`) de un origen de Git sintético."""

    CABECERA = '"""Fichero versionado de prueba.\n\nVERSIÓN: {v}\n"""\n'

    @classmethod
    def setUpClass(cls):
        assert BASH and GIT, "bash y git son necesarios (T-707: sin saltos silenciosos)"
        cls.paso = paso(cargar()["jobs"]["guardian"], GuardiaDeVersion.NOMBRE)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.origen = Path(cls.tmp.name) / "origen"
        cls.origen.mkdir()
        herramientas = cls.origen / "motor" / "herramientas"
        herramientas.mkdir(parents=True)
        shutil.copy(GUARDIA_VERSION, herramientas / "comprobar_version_cambiada.py")
        (herramientas / "x.py").write_text(cls.CABECERA.format(v="1.0.0") + "A = 1\n", encoding="utf-8")
        (cls.origen / "datos").mkdir()
        (cls.origen / "datos" / "d.json").write_text("{}\n", encoding="utf-8")
        _git(cls.origen, "init", "-q", "-b", "main")
        _git(cls.origen, "add", "-A")
        _git(cls.origen, "commit", "-q", "-m", "base")
        cls.base = _git(cls.origen, "rev-parse", "HEAD")
        cls.ramas = {}
        exencion = "## 2026-12-20 — Auditoría — prueba\n\n- Sin subir VERSIÓN: motor/herramientas/x.py — cambio de un comentario sin efecto en el código\n"
        casos = {
            "sin_subir": {"motor/herramientas/x.py": cls.CABECERA.format(v="1.0.0") + "A = 2\n"},
            "sube": {"motor/herramientas/x.py": cls.CABECERA.format(v="1.1.0") + "A = 2\n"},
            "exenta": {"motor/herramientas/x.py": cls.CABECERA.format(v="1.0.0") + "A = 2\n", "documentacion/registro/2026-12-20_prueba.md": exencion},
            "solo_datos": {"datos/d.json": '{"a": 1}\n'},
        }
        for nombre, ficheros in casos.items():
            _git(cls.origen, "checkout", "-q", "-b", nombre, cls.base)
            for ruta, texto in ficheros.items():
                (cls.origen / ruta).parent.mkdir(parents=True, exist_ok=True)
                (cls.origen / ruta).write_text(texto, encoding="utf-8")
            _git(cls.origen, "add", "-A")
            _git(cls.origen, "commit", "-q", "-m", nombre)
            cls.ramas[nombre] = _git(cls.origen, "rev-parse", "HEAD")
        _git(cls.origen, "checkout", "-q", "main")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def correr(self, rama, base=None):
        """Ejecuta el `run:` del paso con BASE_SHA y HEAD_SHA como los da GitHub; devuelve el proceso."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "bin").mkdir()
            (tmp / "bin" / "python").symlink_to(sys.executable)  # el runner tiene `python`; la imagen de la suite puede no tenerlo
            _git(tmp, "clone", "-q", "--depth=1", f"file://{self.origen}", "checkout")
            entorno = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            entorno.update({"PATH": f"{tmp / 'bin'}:{os.environ['PATH']}", "PYTHONIOENCODING": "utf-8",
                            "BASE_SHA": base or self.base, "HEAD_SHA": self.ramas[rama]})
            self.assertEqual(set(self.paso["env"]), {"BASE_SHA", "HEAD_SHA"})
            return subprocess.run([BASH, "-eo", "pipefail", "-c", self.paso["run"]], cwd=tmp / "checkout", env=entorno,
                                  text=True, encoding="utf-8", capture_output=True)

    def test_sin_subir_la_version_falla_y_nombra_el_fichero(self):
        r = self.correr("sin_subir")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("::error file=motor/herramientas/x.py::", r.stdout)

    def test_subiendola_pasa(self):
        r = self.correr("sube")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("::error", r.stdout)

    def test_con_la_exencion_escrita_en_el_registro_de_la_pr_pasa(self):
        r = self.correr("exenta")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("::error", r.stdout)

    def test_una_pr_que_no_toca_ficheros_versionados_pasa(self):
        r = self.correr("solo_datos")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_sin_base_alcanzable_no_pasa_en_verde(self):
        r = self.correr("sube", base="0" * 40)
        self.assertNotEqual(r.returncode, 0, "una base que no se puede traer no puede dar el paso por bueno")


class TablerosVivos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = WF.read_text(encoding="utf-8")
        cls.jobs = cargar(cls.texto)["jobs"]

    def test_la_variable_solo_la_exporta_el_job_semanal(self):
        donde = sorted(nombre for nombre, job in self.jobs.items() if "DDD_TABLEROS_VIVOS" in yaml.safe_dump(job))
        self.assertEqual(donde, ["tableros_cola"])
        p = paso(self.jobs["tableros_cola"], "Tableros vivos")
        self.assertEqual(p["env"], {"DDD_TABLEROS_VIVOS": "1"})
        self.assertIn("python -m unittest tests.test_tableros_vivos -v", p["run"])

    def test_el_modulo_lee_esa_variable_y_la_clase_viva_no_corre_sin_ella(self):
        fuente = (TESTS / "test_tableros_vivos.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("DDD_TABLEROS_VIVOS") == "1"', fuente)
        self.assertIn("class EstadoVivo", fuente)


def _falso(directorio: Path, nombre: str, cuerpo: str):
    f = directorio / nombre
    f.write_text("#!/usr/bin/env bash\n" + cuerpo, encoding="utf-8")
    f.chmod(f.stat().st_mode | stat.S_IXUSR)


class EjecucionBajoPipefail(unittest.TestCase):
    """Los bloques `run:` nuevos ejecutados con `bash -eo pipefail` (como los pasos con `shell: bash`), con el `env:` REAL del paso y las herramientas simuladas."""

    @classmethod
    def setUpClass(cls):
        assert BASH, "bash es necesario: los pasos del workflow son de bash (T-707: sin saltos silenciosos)"
        cls.jobs = cargar()["jobs"]

    def ejecutar(self, p, falsos, ficheros=None, entorno_extra=None):
        """Ejecuta el `run:` del paso `p` (el dict del YAML) con el `env:` que ese paso declara. Quien prueba no hereda su GH_TOKEN: si al paso le falta, la herramienta simulada falla como `gh`."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "bin").mkdir()
            for nombre, cuerpo in falsos.items():
                _falso(tmp / "bin", nombre, cuerpo)
            for ruta, contenido in (ficheros or {}).items():
                (tmp / ruta).parent.mkdir(parents=True, exist_ok=True)
                (tmp / ruta).write_text(contenido, encoding="utf-8")
            resumen = tmp / "resumen_job.md"
            resumen.write_text("", encoding="utf-8")
            heredado = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
            entorno = {**heredado, "PATH": f"{tmp / 'bin'}:{os.environ['PATH']}", "RUNNER_TEMP": str(tmp / "temp"), "GITHUB_STEP_SUMMARY": str(resumen),
                       "GITHUB_WORKSPACE": str(tmp), "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ID": "4242", "GITHUB_REPOSITORY": "dueno/repo", "PYTHONIOENCODING": "utf-8",
                       **entorno_del_paso(p), **(entorno_extra or {})}
            (tmp / "temp").mkdir()
            r = subprocess.run([BASH, "-eo", "pipefail", "-c", p["run"]], cwd=tmp, env=entorno, text=True, encoding="utf-8", capture_output=True)
            return r, resumen.read_text(encoding="utf-8"), {str(f.relative_to(tmp)): f.read_text(encoding="utf-8") for f in tmp.rglob("*") if f.is_file() and "bin" not in f.relative_to(tmp).parts}

    # ---- mutacion ------------------------------------------------------------------------------------------------------------
    # El contenedor simulado se porta como `mutacion_nocturna.py`: escribe el resumen en la ruta de $GITHUB_STEP_SUMMARY y solo llega al runner si esa ruta es el fichero montado.
    DOCKER = ('echo "docker $*" >> "$FAKE_LOG"\n'
              'en_el_contenedor=""; host=""; previo=""\n'
              'for a in "$@"; do\n'
              '  case "$previo" in\n'
              '    -e) case "$a" in GITHUB_STEP_SUMMARY=*) en_el_contenedor="${a#GITHUB_STEP_SUMMARY=}";; esac;;\n'
              '    -v) case "$a" in *:/resumen.md) host="${a%%:/resumen.md}";; esac;;\n'
              '  esac\n'
              '  previo="$a"\n'
              'done\n'
              'echo "Mutación: 28 de 36 mutantes detectados (77,8 %)"\n'
              'if [[ "$en_el_contenedor" == /resumen.md && -n "$host" ]]; then echo "### Mutación nocturna" >> "$host"; fi\n'
              'exit "${FAKE_RC:-0}"\n')

    def test_mutacion_dentro_del_suelo_copia_el_resumen_y_sale_con_0(self):
        p = paso(self.jobs["mutacion"], "Mutación con suelo")
        r, resumen, ficheros = self.ejecutar(p, {"docker": self.DOCKER}, entorno_extra={"FAKE_LOG": "docker.log", "FAKE_RC": "0"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("### Mutación nocturna", resumen, "sin `-e GITHUB_STEP_SUMMARY=/resumen.md` el contenedor no escribe el resumen")
        self.assertIn("28 de 36 mutantes", ficheros["ci-mutacion.log"])
        orden = ficheros["docker.log"]
        for trozo in ("run --rm", "-e DDD_SKIP_LEGACY_CHECK=1", "-e GITHUB_STEP_SUMMARY=/resumen.md", ":/work:ro", ":/resumen.md", "--entrypoint python ddd-tests:" + "a" * 40,
                      "/work/motor/herramientas/mutacion_nocturna.py --raiz /work --trabajadores 2"):
            self.assertIn(trozo, orden)

    def test_mutacion_bajo_el_suelo_sale_con_el_rc_del_runner_pero_deja_el_resumen(self):
        p = paso(self.jobs["mutacion"], "Mutación con suelo")
        r, resumen, _ = self.ejecutar(p, {"docker": self.DOCKER}, entorno_extra={"FAKE_LOG": "docker.log", "FAKE_RC": "1"})
        self.assertEqual(r.returncode, 1, "el job queda en rojo (continue-on-error lo deja informativo) y no se pierde el resumen")
        self.assertIn("### Mutación nocturna", resumen)

    def test_mutacion_sin_poder_medir_propaga_el_rc_2(self):
        p = paso(self.jobs["mutacion"], "Mutación con suelo")
        r, _, _ = self.ejecutar(p, {"docker": self.DOCKER}, entorno_extra={"FAKE_LOG": "docker.log", "FAKE_RC": "2"})
        self.assertEqual(r.returncode, 2)

    # ---- pesos ---------------------------------------------------------------------------------------------------------------
    PYTHON3 = f'exec "{sys.executable}" "$@"\n'
    # La herramienta simulada llama a `gh api` como la real: sin GH_TOKEN en el entorno del paso `gh` sale con rc 4.
    TIEMPOS = ('import json, os, sys\n'
               'open("argv.json", "w").write(json.dumps(sys.argv[1:]))\n'
               f'if os.environ.get("GH_TOKEN") != "{TOKEN_FALSO}":\n'
               '    sys.stderr.write("gh: To use GitHub CLI in a GitHub Actions workflow, set the GH_TOKEN environment variable.\\n")\n'
               '    sys.exit(4)\n'
               'salida = sys.argv[sys.argv.index("--salida") + 1]\n'
               'print("123 módulos, 456 s en total →", salida)\n'
               'sys.exit(int(os.environ.get("FAKE_RC", "0")))\n')

    def test_pesos_deja_el_informe_en_el_resumen_y_solo_escribe_en_el_temporal(self):
        p = paso(self.jobs["pesos"], "Re-medir pesos")
        ficheros = {"pruebas/tests/tiempos_ci.json": '{"modulos": {}}\n', "motor/herramientas/tiempos_ci.py": self.TIEMPOS}
        r, resumen, hallados = self.ejecutar(p, {"python3": self.PYTHON3}, ficheros)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("## Pesos de la CI re-medidos con el log de este run", resumen)
        self.assertIn("123 módulos, 456 s en total", resumen)
        self.assertIn("--run 4242", resumen)
        argv = yaml.safe_load(hallados["argv.json"])
        self.assertEqual(argv[:5], ["--actualizar", "--run", "4242", "--repo", "dueno/repo"])
        self.assertTrue(argv[argv.index("--salida") + 1].endswith("/temp/tiempos_ci.json"), "solo escribe en RUNNER_TEMP")
        self.assertEqual(hallados["pruebas/tests/tiempos_ci.json"], '{"modulos": {}}\n', "el JSON versionado no se toca")
        self.assertIn("temp/tiempos_ci.json", hallados)

    def test_pesos_si_la_herramienta_falla_el_paso_falla_y_no_hay_resumen(self):
        p = paso(self.jobs["pesos"], "Re-medir pesos")
        ficheros = {"pruebas/tests/tiempos_ci.json": "{}\n", "motor/herramientas/tiempos_ci.py": self.TIEMPOS}
        r, resumen, _ = self.ejecutar(p, {"python3": self.PYTHON3}, ficheros, {"FAKE_RC": "1"})
        self.assertNotEqual(r.returncode, 0, "pipefail: el fallo de la herramienta no lo tapa `tee`")
        self.assertEqual(resumen, "")

    def test_pesos_sin_el_token_del_run_la_herramienta_falla_como_gh(self):
        # control negativo del mutante «quitar GH_TOKEN del paso»: el mismo bloque, sin el `env:` del paso, no llega al informe.
        p = paso(self.jobs["pesos"], "Re-medir pesos")
        sin_env = {k: v for k, v in p.items() if k != "env"}
        ficheros = {"pruebas/tests/tiempos_ci.json": "{}\n", "motor/herramientas/tiempos_ci.py": self.TIEMPOS}
        r, resumen, _ = self.ejecutar(sin_env, {"python3": self.PYTHON3}, ficheros)
        self.assertEqual(r.returncode, 4)
        self.assertEqual(resumen, "")

    # ---- tableros_cola -------------------------------------------------------------------------------------------------------
    PLAN = ("# Plan\n\n## Cola real (verificada)\n| Trabajo | Siguiente acción | ¿Frase? |\n|---|---|---|\n"
            "| arreglo A | bloquea las PR #1520 y #1523 | No |\n| tablero | generador (#1367) hechos | No |\n| arreglo B | PR #901 | No |\n\n"
            "## Propuestas sin asignar\nVer la #1999 fuera de la cola.\n")
    # `gh` simulado: sin GH_TOKEN falla con rc 4 como el real (el paso lo traduciría en «desconocido» para todas las PR).
    GH = ('echo "gh $*" >> "$FAKE_LOG"\n'
          f'[[ "${{GH_TOKEN:-}}" == "{TOKEN_FALSO}" ]] || {{ echo "gh: To use GitHub CLI in a GitHub Actions workflow, set the GH_TOKEN environment variable." >&2; exit 4; }}\n'
          'n="${2##*/}"\n'
          'for par in $FAKE_ESTADOS; do if [[ "${par%%=*}" == "$n" ]]; then [[ "${par#*=}" == ERR ]] && exit 1; echo "${par#*=}"; exit 0; fi; done\n'
          'echo open\n')
    AVISO_COLA_VACIA = "::warning::No encuentro ninguna PR en la «Cola real» de documentacion/PLAN.md"

    def cola(self, estados, plan=None):
        """`plan=None`: el plan de ejemplo; `plan=False`: sin fichero de plan (ruta cambiada)."""
        p = paso(self.jobs["tableros_cola"], "PR de la cola del plan")
        ficheros = {} if plan is False else {"documentacion/PLAN.md": self.PLAN if plan is None else plan}
        return self.ejecutar(p, {"gh": self.GH}, ficheros, {"FAKE_ESTADOS": estados, "FAKE_LOG": "gh.log"})

    def test_cola_avisa_de_las_pr_cerradas_y_de_las_que_no_se_pueden_consultar(self):
        r, resumen, ficheros = self.cola("1523=closed 901=ERR")
        self.assertEqual(r.returncode, 0, "solo avisa: no pone el job en rojo")
        self.assertIn("::warning::La cola del plan cita PR que ya no están abiertas: #901(desconocido) #1523(closed)", r.stdout)
        self.assertIn("No abiertas: #901(desconocido) #1523(closed)", resumen)
        self.assertIn("PR citadas: 901 1520 1523", resumen, "solo la sección «Cola real»; la fila «hechos» y la #1999 de fuera no cuentan")
        self.assertEqual(ficheros["gh.log"].count("gh api"), 3)
        self.assertNotIn("1367", ficheros["gh.log"])
        self.assertNotIn("1999", ficheros["gh.log"])
        self.assertNotIn(self.AVISO_COLA_VACIA, r.stdout, "con PR en la cola no hay aviso de cola vacía")

    def test_cola_con_todas_abiertas_no_avisa(self):
        r, resumen, _ = self.cola("1520=open 1523=open 901=open")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("::warning::", r.stdout, "con el token del paso `gh` responde; si no, las PR saldrían «desconocido»")
        self.assertIn("No abiertas: ninguna", resumen)

    def test_cola_sin_la_seccion_no_muere_por_el_grep_bajo_pipefail(self):
        r, resumen, ficheros = self.cola("", plan="# Plan\n\nsin cola\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(self.AVISO_COLA_VACIA, r.stdout, "una cola vacía no puede pasar por «No abiertas: ninguna» sin aviso")
        self.assertIn("No abiertas: ninguna", resumen)
        self.assertNotIn("gh.log", ficheros)

    def test_cola_con_el_titulo_o_la_ruta_del_plan_cambiados_avisa_y_sigue_con_rc_0(self):
        casos = (("título «## Cola real» cambiado", self.PLAN.replace("## Cola real", "## Cola de trabajo")),
                 ("sección sin ninguna PR", self.PLAN.replace("#1520", "").replace("#1523", "").replace("#901", "")),
                 ("ruta del plan cambiada (sin fichero)", False))
        for que, plan in casos:
            with self.subTest(que=que):
                r, resumen, ficheros = self.cola("", plan=plan)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn(self.AVISO_COLA_VACIA, r.stdout)
                self.assertIn("No abiertas: ninguna", resumen)
                self.assertNotIn("gh.log", ficheros)

    # ---- tableros_cola: paso «Tableros vivos» (con continue-on-error) ----------------------------------------------------------
    PYTHON = ('echo "python $* [DDD_TABLEROS_VIVOS=${DDD_TABLEROS_VIVOS:-}]" >> "$FAKE_LOG"\n'
              'if [[ -n "${FAKE_SALIDA:-}" ]]; then printf "%s\\n" "$FAKE_SALIDA" >&2; fi\n'
              'exit "${FAKE_RC:-0}"\n')
    CAE = "test_la_fecha_del_estado_esta_a_menos_de_7_dias_del_ultimo_cambio"

    def tableros(self, rc, salida=""):
        p = paso(self.jobs["tableros_cola"], "Tableros vivos")
        return self.ejecutar(p, {"python": self.PYTHON}, entorno_extra={"FAKE_LOG": "python.log", "FAKE_RC": str(rc), "FAKE_SALIDA": salida})

    def test_tableros_vivos_en_verde_no_avisa_ni_escribe_resumen(self):
        r, resumen, ficheros = self.tableros(0)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("::warning::", r.stdout)
        self.assertEqual(resumen, "")
        self.assertIn("python -m unittest tests.test_tableros_vivos -v [DDD_TABLEROS_VIVOS=1]", ficheros["python.log"], "con la variable del `env:` del paso")

    def test_tableros_vivos_en_rojo_falla_el_paso_con_su_rc_y_deja_aviso_con_los_tests_y_resumen(self):
        salida = (f"FAIL: {self.CAE} (tests.test_tableros_vivos.EstadoVivo.{self.CAE})\n"
                  "ERROR: test_otro (tests.test_tableros_vivos.EstadoVivo.test_otro)")
        r, resumen, _ = self.tableros(1, salida)
        self.assertEqual(r.returncode, 1, "el paso falla (con continue-on-error el job y el run siguen en success)")
        self.assertIn(f"::warning::Tableros vivos en rojo (rc=1; falla: {self.CAE} test_otro): corrige el Mapa de CLAUDE.md", r.stdout)
        self.assertIn("### Tableros vivos en rojo", resumen)
        self.assertIn(f"falla: {self.CAE} test_otro)", resumen)

    def test_tableros_vivos_sin_detalle_propaga_el_rc_aunque_el_grep_no_encuentre_nada(self):
        r, resumen, _ = self.tableros(2, "Traceback (most recent call last):\nImportError: algo")
        self.assertEqual(r.returncode, 2, "pipefail: el grep vacío no cambia el rc ni mata el paso antes del aviso")
        self.assertIn("::warning::Tableros vivos en rojo (rc=2; falla: sin detalle, mira el log del paso)", r.stdout)
        self.assertIn("### Tableros vivos en rojo", resumen)


class CapaDeshacer(unittest.TestCase):
    """`pruebas/tests/_p90_1140.py` deshace SOLO la 1.14.0 (las copias congeladas anteriores se comparan con ella)."""

    @classmethod
    def setUpClass(cls):
        from tests import _p90_1140
        cls.capa = _p90_1140
        cls.doc = cargar()

    def test_quita_los_tres_jobs_y_los_cinco_cableados_sin_tocar_el_original(self):
        original = copy.deepcopy(self.doc)
        sin = self.capa.deshacer(self.doc)
        self.assertEqual(self.doc, original, "no modifica su entrada")
        self.assertFalse({"mutacion", "pesos", "tableros_cola"} & set(sin["jobs"]))
        self.assertNotIn("DDD_ESTADO_VIVO", yaml.safe_dump(sin))
        self.assertNotIn("esquema_contrato_territorio", yaml.safe_dump(sin))
        self.assertNotIn("M-A2-16", yaml.safe_dump(sin))
        self.assertNotIn("test_arbol_fuentes_unico_origen", yaml.safe_dump(sin["jobs"]["guardian"]))
        self.assertNotIn("comprobar_version_cambiada", yaml.safe_dump(sin["jobs"]["guardian"]))

    def test_un_documento_sin_el_job_marcador_pasa_sin_cambios(self):
        sin = self.capa.deshacer(self.doc)
        self.assertIs(self.capa.deshacer(sin), sin)

    def test_un_documento_a_medias_falla_en_vez_de_compararse_mezclado(self):
        for quitar in (("jobs", "contratos", "steps"), ("jobs", "guardian", "steps")):
            mezclado = copy.deepcopy(self.doc)
            pasos = mezclado[quitar[0]][quitar[1]][quitar[2]]
            nombre = "Validar los contratos contra el esquema formal (M-A2-16)" if quitar[1] == "contratos" else "Verificar geometría original INE 2025 y un único origen de las fuentes en checkout (M-A1-09)"
            pasos[:] = [p for p in pasos if p.get("name") != nombre]
            with self.subTest(sin=quitar[1]), self.assertRaises(AssertionError):
                self.capa.deshacer(mezclado)
        mezclado = copy.deepcopy(self.doc)
        guardian = mezclado["jobs"]["guardian"]["steps"]
        guardian[:] = [p for p in guardian if GuardiaDeVersion.NOMBRE not in p.get("name", "")]
        with self.subTest(sin="el paso de la guardia de VERSIÓN"), self.assertRaises(AssertionError):
            self.capa.deshacer(mezclado)
        mezclado = copy.deepcopy(self.doc)
        mezclado["jobs"]["estado_vivo"]["env"]["MODULOS"] = "tests.test_x"
        with self.assertRaises(AssertionError):
            self.capa.deshacer(mezclado)


if __name__ == "__main__":
    unittest.main()
