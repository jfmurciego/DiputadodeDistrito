"""T-724c: `espejo-guiones-so.yml` (1.0.0) pasa a ser dos jobs de P90 (PAUT). Ensayo con los comandos REALES del YAML: se extrae el `run` del paso
«Decidir qué puertas por rutas corresponden», se ejecuta con `bash -eo pipefail` sobre un git real y se comprueba la salida `espejo_so` para los
mismos casos en que el `paths:` del workflow retirado lo disparaba (solo pull_request). Valores esperados: literales, no recalculados con el código."""
import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github/workflows"
P90 = WF / "p90-automatico.yml"
FIJA = ROOT / "pruebas/tests/fixtures/t724c/espejo-guiones-so_v1.0.0.yml"  # copia congelada de la 1.0.0 retirada
SHA256_FIJA = "f022d814c627b01a208b3934c2fd37f80bd3d0124ce316fd1c5a6a6797fc635f"

# Las seis rutas del `paths:` del workflow retirado (con `**` = cero o más directorios) y una ruta cualquiera de cada tipo.
DISPARAN = [
    "archivo/docs/ESTUDIOS/T683_ESPEJO_INE/espejo_mac.sh",
    "archivo/docs/ESTUDIOS/T691_ESPEJO_CENSO2011/espejo_windows.ps1",
    "archivo/docs/ESTUDIOS/espejo_mac.sh",
    "motor/herramientas/espejo_unico.py",
    "pruebas/tests/test_t683e_guiones_so.py",
    "pruebas/tests/test_t711_espejo_unico.py",
    ".github/workflows/p90-automatico.yml",  # el retirado se vigilaba a sí mismo
]
NO_DISPARAN = ["motor/herramientas/otra_cosa.py", "pruebas/tests/test_t712_otra.py", "archivo/docs/ESTUDIOS/T683_ESPEJO_INE/LEEME.md", "datos/otro.csv"]


def cargar():
    return yaml.safe_load(P90.read_text(encoding="utf-8"))


def paso_decidir(doc):
    pasos = [s for s in doc["jobs"]["cambios"]["steps"] if s.get("id") == "f"]
    assert len(pasos) == 1
    return pasos[0]


def correr(paso, evento, ficheros, actor="alguien"):
    """Ejecuta el `run` real sobre un git temporal: un commit base y otro que toca `ficheros`. Devuelve las salidas."""
    with tempfile.TemporaryDirectory() as d:
        git = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True, text=True).stdout.strip()
        git("init", "-q")
        git("config", "user.email", "t@example.org")
        git("config", "user.name", "t")
        (Path(d) / "base.txt").write_text("x", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "base")
        base = git("rev-parse", "HEAD")
        for f in ficheros:
            p = Path(d) / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("cambio", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "cambio")
        sha = git("rev-parse", "HEAD")
        salida = Path(d) / "salida.txt"
        env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_OUTPUT",)}
        env.update({k: str(v) for k, v in paso["env"].items()})
        env.update({"BASE": base, "EVENTO": evento, "ACTOR": actor, "GITHUB_SHA": sha, "GITHUB_OUTPUT": str(salida)})
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], cwd=d, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        return dict(l.split("=", 1) for l in salida.read_text(encoding="utf-8").splitlines() if "=" in l)


def ensayar_ruta(ruta, evento):
    return correr(paso_decidir(cargar()), evento, [ruta])["espejo_so"]


class Disparo(unittest.TestCase):
    def test_pull_request_con_cada_ruta_del_espejo_lanza_los_jobs(self):
        for ruta in DISPARAN:
            with self.subTest(ruta=ruta):
                self.assertEqual(ensayar_ruta(ruta, "pull_request"), "true")

    def test_pull_request_sin_rutas_del_espejo_no_los_lanza(self):
        for ruta in NO_DISPARAN:
            with self.subTest(ruta=ruta):
                self.assertEqual(ensayar_ruta(ruta, "pull_request"), "false")

    def test_push_y_otros_eventos_nunca_los_lanzan(self):
        for evento in ("push", "schedule", "workflow_run"):
            with self.subTest(evento=evento):
                self.assertEqual(ensayar_ruta("motor/herramientas/espejo_unico.py", evento), "false")

    def test_sin_base_comparable_en_pr_corren(self):
        paso = paso_decidir(cargar())
        # BASE vacía: el script cae a `files=todo` y marca todas las puertas, también esta
        with tempfile.TemporaryDirectory() as d:
            salida = Path(d) / "o.txt"
            env = {**os.environ, **{k: str(v) for k, v in paso["env"].items()},
                   "BASE": "", "EVENTO": "pull_request", "ACTOR": "x", "GITHUB_SHA": "0" * 40, "GITHUB_OUTPUT": str(salida)}
            subprocess.run(["git", "-C", d, "init", "-q"], check=True)
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], cwd=d, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("espejo_so=true", salida.read_text(encoding="utf-8").splitlines())


class Estructura(unittest.TestCase):
    def test_el_workflow_ya_no_esta_en_la_lista_de_actions(self):
        self.assertFalse((WF / "espejo-guiones-so.yml").exists())

    def test_jobs_atados_a_la_salida_y_fuera_de_los_obligatorios(self):
        doc = cargar()
        for j, so in (("espejo_macos", "macos-latest"), ("espejo_windows", "windows-latest")):
            job = doc["jobs"][j]
            self.assertEqual(job["needs"], "cambios")
            self.assertEqual(job["if"], "${{ needs.cambios.outputs.espejo_so == 'true' }}")
            self.assertEqual(job["runs-on"], so)
            self.assertEqual(job["permissions"], {"contents": "read"})
            self.assertEqual(job["timeout-minutes"], 20)
        for j in ("pruebas", "veredicto"):
            necesita = doc["jobs"][j].get("needs", [])
            necesita = [necesita] if isinstance(necesita, str) else necesita
            self.assertFalse({"espejo_macos", "espejo_windows"} & set(necesita), j)

    def test_los_pasos_son_los_de_la_1_0_0_retirada(self):
        self.assertEqual(hashlib.sha256(FIJA.read_bytes()).hexdigest(), SHA256_FIJA)
        viejo = yaml.safe_load(FIJA.read_text(encoding="utf-8"))["jobs"]
        nuevo = cargar()["jobs"]

        def normal(job):
            out = []
            for s in job["steps"]:
                s = dict(s)
                w = dict(s.get("with") or {})
                w.pop("persist-credentials", None)  # único añadido: no guardar el token
                s.pop("with", None)
                if w:
                    s["with"] = w
                out.append(s)
            return out
        for v, n in (("macos", "espejo_macos"), ("windows", "espejo_windows")):
            self.assertEqual(normal(nuevo[n]), normal(viejo[v]), n)
            self.assertEqual(nuevo[n]["runs-on"], viejo[v]["runs-on"])


if __name__ == "__main__":
    unittest.main()
