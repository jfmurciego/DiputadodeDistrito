#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: T-582 (diseño T-535): publicar con comprobación y vuelta atrás (P40 1.9.0, publicar_doble_vuelta 1.4.0, version_sitio 1.0.0)
VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: criterios de aceptación del diseño (§5). (1) Caso del 26-11 con R2 simulado (informe en `mapas/` con el sha256 fijado y en
  `interno/` con otro): `promover --comprobar` sale ≠ 0 con INFORME_SHA256_DISTINTO y no escribe nada; el paso va antes de
  `upload-pages-artifact` y `deploy-pages`. (2) `comprobar-publico` contra un servidor local: 0 si coincide, ≠ 0 con PUBLICO_DISTINTO si no,
  y la línea «version.json público = …» en los dos casos. (3) Vuelta atrás byte a byte: dos sitios A y B empaquetados como `artifact.tar`;
  «recuperar» A da la lista de sha256 de A, fichero a fichero; con un fichero alterado sale ≠ 0; en modo `volver` no corre ningún paso de
  construcción ni `persistir`. Además: la retención está en un solo sitio (14 días, D-232) y cada bloque `run:` nuevo se ejecuta con
  `bash -eo pipefail` (rc 0 y fallo) con `python3` y `git` simulados.
"""
import hashlib
import http.server
import io
import json
import os
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
sys.path.insert(0, str(ROOT))
import publicar_doble_vuelta as pdv  # noqa: E402
import version_sitio as vs  # noqa: E402
from tests.test_t419_publicar_doble_vuelta import Montaje, zips_buenos  # noqa: E402
from tests.test_t443_promover_mapas import INF_NAC, R2  # noqa: E402

WF = ROOT / ".github" / "workflows" / "p40-publicacion.yml"
HERR = ROOT / "herramientas" / "version_sitio.py"
VOLVER = "needs.resolver.outputs.modo != 'volver'"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def wf():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def paso(job, nombre):
    return next(p for p in wf()["jobs"][job]["steps"] if p.get("name") == nombre)


class PromoverComprobar(unittest.TestCase):
    """Criterio 1: el caso del 26-11 para antes de desplegar y sin escribir nada."""

    def setUp(self):
        p = mock.patch.object(pdv, "ESPERADOS", 2)
        p.start()
        self.addCleanup(p.stop)
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.m = Montaje(Path(self.td.name), zips_buenos())
        self.r2 = R2(self.m.objetos)

    def caso_26_11(self):
        # mapas/ trae el informe con el sha256 fijado; la clave fijada de interno/ trae otro informe
        self.r2.objetos[INF_NAC] = self.m.informe
        self.r2.meta[INF_NAC] = {"sha256": self.m.pin["informe_sha256"], "run": "77-1"}
        self.r2.objetos[self.m.pin["informe_clave"]] = self.m.informe.replace(b'"77-1"', b'"77-2"')

    def cli(self):
        falso = mock.MagicMock()
        falso.r2_cabecera.return_value = self.r2.cab
        falso.r2_cliente.side_effect = AssertionError("--comprobar no debe abrir el cliente de escritura")
        out = io.StringIO()
        with mock.patch.object(pdv, "ROOT", self.m.td), mock.patch.object(pdv.fuente_r2, "_cp", self.r2.cp), \
                mock.patch.dict(sys.modules, {"archivar_artefactos_r2": falso}), \
                mock.patch.dict(os.environ, {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "c"}), mock.patch("sys.stdout", out):
            rc = pdv.main(["promover", "--comprobar"])
        return rc, out.getvalue()

    def test_caso_26_11_sale_distinto_de_cero_sin_escribir(self):
        self.caso_26_11()
        antes = dict(self.r2.objetos)
        rc, out = self.cli()
        self.assertNotEqual(rc, 0)
        self.assertIn("INFORME_SHA256_DISTINTO", out)
        self.assertEqual(self.r2.escrituras, [])
        self.assertEqual(self.r2.objetos, antes)

    def test_todo_bien_sale_cero_sin_escribir(self):
        rc, out = self.cli()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.r2.escrituras, [])
        self.assertIn('"comprobado": true', out)

    def test_sin_comprobar_sigue_promoviendo(self):
        pdv.promover(self.m.td, self.r2.cp, self.r2.cab, self.r2.subir, "b", fecha="2026-11-30")
        self.assertIn(INF_NAC, self.r2.escrituras)

    def test_paso_antes_de_lo_publico(self):
        pasos = wf()["jobs"]["publicar"]["steps"]
        i = next(n for n, p in enumerate(pasos) if p.get("name") == "Comprobar la promoción antes de desplegar (T-535)")
        sube = next(n for n, p in enumerate(pasos) if str(p.get("uses", "")).startswith("actions/upload-pages-artifact"))
        despliega = next(n for n, p in enumerate(pasos) if str(p.get("uses", "")).startswith("actions/deploy-pages"))
        self.assertLess(i, sube)
        self.assertLess(i, despliega)
        self.assertIn("publicar_doble_vuelta.py promover --comprobar", pasos[i]["run"])
        promover = paso("publicar", "Promover la doble vuelta a mapas/ (T-443)")
        # se comprueba siempre que después se vaya a promover
        self.assertEqual(pasos[i]["if"], promover["if"].replace("steps.deployment.outcome == 'success' && ", ""))
        self.assertEqual(set(pasos[i]["env"]), set(promover["env"]))


class Servidor:
    def __init__(self, raiz: Path):
        manejador = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(raiz), **k)  # noqa: E731
        http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), manejador)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/"

    def cerrar(self):
        self.srv.shutdown()
        self.srv.server_close()


class ComprobarPublico(unittest.TestCase):
    """Criterio 2: lo público es lo publicado."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        raiz = Path(self.td.name)
        (raiz / "version.json").write_text(json.dumps({"run": "500", "intento": "2"}), encoding="utf-8")
        self.s = Servidor(raiz)
        self.addCleanup(self.s.cerrar)

    def cli(self, esperado):
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
        return subprocess.run([sys.executable, str(HERR), "comprobar-publico", "--url", self.s.url, "--esperado", esperado,
                               "--tope", "0", "--espera-base", "0"], capture_output=True, text=True, env=env, timeout=60)

    def test_coincide(self):
        r = self.cli("500.2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("version.json público = 500.2 (esperado 500.2)", r.stdout)

    def test_no_coincide(self):
        r = self.cli("501.1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("PUBLICO_DISTINTO", r.stdout)
        self.assertIn("version.json público = 500.2 (esperado 501.1)", r.stdout)

    def test_espera_creciente_hasta_que_llega(self):
        vistos = iter(['{"run":"9","intento":"1"}', '{"run":"9","intento":"1"}', '{"run":"10","intento":"1"}'])
        esperas = []
        ok = vs.comprobar_publico("u/", "10.1", tope=600, espera_base=5, obtener=lambda u: next(vistos), dormir=esperas.append)
        self.assertTrue(ok)
        self.assertEqual(esperas, [0.0, 5])


def sitio(raiz: Path, contenido: dict) -> Path:
    for r, b in contenido.items():
        (raiz / r).parent.mkdir(parents=True, exist_ok=True)
        (raiz / r).write_bytes(b)
    return raiz


def tar_de_pages(sitio_dir: Path, destino: Path) -> Path:
    # como `upload-pages-artifact`: tar -cf artifact.tar -C <sitio> .
    with tarfile.open(destino, "w") as t:
        t.add(str(sitio_dir), arcname=".")
    return destino


class VueltaAtras(unittest.TestCase):
    """Criterio 3: recuperar es byte a byte y sin reconstruir."""

    A = {"index.html": b"<html>A</html>", "datos/x.json": b'{"a":1}', "mapa/explorar.js": b"var a=1;"}
    B = {"index.html": b"<html>B</html>", "datos/x.json": b'{"b":2}', "nuevo.txt": b"solo en B"}

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.t = Path(self.td.name)
        self.va = vs.escribir(sitio(self.t / "A", self.A), "100", "1", "c" * 40, "2026-11-30T00:00:00Z")
        self.vb = vs.escribir(sitio(self.t / "B", self.B), "200", "1", "d" * 40, "2026-11-30T00:00:00Z")
        self.tar_a = tar_de_pages(self.t / "A", self.t / "a.tar")
        self.tar_b = tar_de_pages(self.t / "B", self.t / "b.tar")

    def test_lista_y_huella_independientes(self):
        esperado = "".join(f"{r} {sha(b)}\n" for r, b in sorted(self.A.items()))
        self.assertEqual((self.t / "A" / "_sitio/ficheros.sha256").read_text(encoding="utf-8"), esperado)
        self.assertEqual(self.va["sitio_sha256"], sha(esperado.encode()))
        self.assertNotEqual(self.va["sitio_sha256"], self.vb["sitio_sha256"])

    def test_recuperar_a_da_a_fichero_a_fichero(self):
        destino = self.t / "web"
        sitio(destino, self.B)  # el destino tenía B: se sustituye entero
        v = vs.recuperar(self.tar_a, destino, esperado_run="100")
        self.assertEqual(v["run"], "100")
        reales = {p.relative_to(destino).as_posix(): p.read_bytes() for p in destino.rglob("*") if p.is_file()}
        self.assertEqual({k: v for k, v in reales.items() if k not in ("version.json", "_sitio/ficheros.sha256")}, self.A)
        self.assertEqual(vs.lista(destino), (self.t / "A" / "_sitio/ficheros.sha256").read_text(encoding="utf-8"))

    def test_fichero_alterado_sale_distinto_de_cero(self):
        (self.t / "A" / "datos/x.json").write_bytes(b'{"a":2}')
        tar = tar_de_pages(self.t / "A", self.t / "alterado.tar")
        r = subprocess.run([sys.executable, str(HERR), "recuperar", "--tar", str(tar), "--destino", str(self.t / "web")],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("SITIO_ALTERADO", r.stdout)
        self.assertIn("datos/x.json", r.stdout)

    def test_fichero_de_mas_o_de_otro_run(self):
        (self.t / "A" / "extra.txt").write_bytes(b"x")
        with self.assertRaisesRegex(vs.ErrorSitio, "SITIO_ALTERADO"):
            vs.recuperar(tar_de_pages(self.t / "A", self.t / "extra.tar"), self.t / "web")
        with self.assertRaisesRegex(vs.ErrorSitio, "SITIO_DE_OTRO_RUN"):
            vs.recuperar(self.tar_b, self.t / "web", esperado_run="100")

    def test_sitio_sin_huella(self):
        sitio(self.t / "viejo", self.A)
        with self.assertRaisesRegex(vs.ErrorSitio, "SITIO_SIN_HUELLA"):
            vs.recuperar(tar_de_pages(self.t / "viejo", self.t / "viejo.tar"), self.t / "web")

    def test_tar_inseguro(self):
        malo = self.t / "malo.tar"
        with tarfile.open(malo, "w") as t:
            i = tarfile.TarInfo("../fuera.txt")
            i.size = 1
            t.addfile(i, io.BytesIO(b"x"))
        with self.assertRaisesRegex(vs.ErrorSitio, "TAR_INSEGURO"):
            vs.recuperar(malo, self.t / "web")
        self.assertFalse((self.t / "fuera.txt").exists())


class Anterior(unittest.TestCase):
    """«Volver a la anterior» elige el último run anterior a la versión pública, desde main, desplegado y con artefacto vivo."""

    def api(self, publico='{"run":"300","intento":"1"}', artefactos=None, jobs=None):
        artefactos = artefactos if artefactos is not None else {
            1: [
                {"id": 1, "name": "github-pages-1", "expired": False, "workflow_run": {"id": 310, "head_branch": "main"}},
                {"id": 2, "name": "github-pages-1", "expired": False, "workflow_run": {"id": 290, "head_branch": "main"}},
                {"id": 3, "name": "github-pages-1", "expired": False, "workflow_run": {"id": 285, "head_branch": "rama"}},
                {"id": 4, "name": "github-pages-1", "expired": True, "workflow_run": {"id": 280, "head_branch": "main"}},
                {"id": 5, "name": "github-pages-1", "expired": False, "workflow_run": {"id": 250, "head_branch": "main"}, "expires_at": "2026-12-14"},
            ]}
        jobs = jobs if jobs is not None else {
            (290, 1): [{"name": "P40 / Desplegar página seleccionada", "conclusion": "failure"}],
            (250, 1): [{"name": "Resolver qué se publica", "conclusion": "success"},
                       {"name": "Desplegar página seleccionada", "conclusion": "success"}],
        }

        def obtener(url, token=""):
            if url.endswith("/pages"):
                return b'{"html_url": "https://web.example/"}'
            if "version.json" in url:
                if publico is None:
                    raise OSError("404")
                return publico.encode()
            if "/actions/artifacts?" in url:
                i = int(url.split("name=github-pages-")[1].split("&")[0])
                pagina = int(url.split("page=")[-1])
                return json.dumps({"artifacts": artefactos.get(i, []) if pagina == 1 else []}).encode()
            if "/jobs" in url:
                partes = url.split("/runs/")[1].split("/")
                return json.dumps({"jobs": jobs.get((int(partes[0]), int(partes[2])), [])}).encode()
            raise AssertionError(url)
        return obtener

    def test_elige_el_ultimo_valido(self):
        a = vs.anterior("o/r", obtener=self.api())
        self.assertEqual((a["publico"], a["run_anterior"], a["intento"], a["artefacto"]), ("300.1", "250", "1", "github-pages-1"))

    def test_sin_candidato(self):
        with self.assertRaisesRegex(vs.ErrorSitio, "SIN_VERSION_ANTERIOR"):
            vs.anterior("o/r", obtener=self.api(jobs={}))

    def test_sin_version_publica(self):
        with self.assertRaisesRegex(vs.ErrorSitio, "VERSION_PUBLICA_AUSENTE"):
            vs.anterior("o/r", obtener=self.api(publico=None))


class Workflow(unittest.TestCase):
    """P40 1.9.0: modo `volver`, retención en un solo sitio y orden de los pasos."""

    @classmethod
    def setUpClass(cls):
        cls.texto = WF.read_text(encoding="utf-8")
        cls.d = yaml.safe_load(cls.texto)

    def test_opcion_sin_parametros_tecnicos(self):
        on = self.d.get("on") or self.d.get(True)
        self.assertIn("Volver a la anterior", on["workflow_dispatch"]["inputs"]["que_publicar"]["options"])
        self.assertEqual(set(on["workflow_dispatch"]["inputs"]), {"que_publicar", "territorios", "simular"})

    def test_en_volver_no_se_construye_ni_se_persiste(self):
        construir = ("materializar_registro", "preparar_visor", "preparar_portada", "publicar_doble_vuelta.py --sitio",
                     "registro_publicaciones_visor.py", "git push", "publicar_doble_vuelta.py promover")
        pasos = self.d["jobs"]["publicar"]["steps"]
        vistos = 0
        for p in pasos:
            texto = str(p.get("run", ""))
            if any(c in texto for c in construir) or p.get("id") == "persistir":
                vistos += 1
                cond = str(p.get("if", ""))
                # o la condición de volver o una que exige run de producción (vacío en volver: `preparar` no lo resuelve)
                self.assertTrue(VOLVER in cond or "needs.preparar.outputs.production_run_id != ''" in cond, p.get("name"))
        self.assertGreaterEqual(vistos, 8)
        for p in self.d["jobs"]["preparar"]["steps"]:
            if not str(p.get("uses", "")).startswith("actions/checkout"):
                self.assertIn(VOLVER, str(p.get("if", "")), p)

    def test_volver_recupera_y_despliega_lo_mismo(self):
        nombres = [p.get("name") for p in self.d["jobs"]["publicar"]["steps"]]
        rec = nombres.index("Recuperar el sitio anterior (T-535)")
        self.assertLess(nombres.index("Recibir el sitio anterior (T-535)"), rec)
        sube = next(n for n, p in enumerate(self.d["jobs"]["publicar"]["steps"]) if str(p.get("uses", "")).startswith("actions/upload-pages-artifact"))
        self.assertLess(rec, sube)
        self.assertLess(nombres.index("Huella del sitio (T-535)"), sube)
        publico = nombres.index("Comprobar lo público (T-535)")
        self.assertLess(nombres.index("Promover la doble vuelta a mapas/ (T-443)"), publico)
        self.assertLess(publico, nombres.index("Registrar evidencia"))
        recibir = paso("publicar", "Recibir el sitio anterior (T-535)")
        self.assertEqual(recibir["with"]["run-id"], "${{ needs.resolver.outputs.run_anterior }}")
        self.assertIn("actions", self.d["permissions"])

    def test_retencion_en_un_solo_sitio(self):
        import re
        self.assertEqual(len(re.findall(r"RETENCION_PAGES_DIAS:\s*\d+", self.texto)), 1)
        self.assertEqual(self.d["jobs"]["publicar"]["env"]["RETENCION_PAGES_DIAS"], 14)
        sube = next(p for p in self.d["jobs"]["publicar"]["steps"] if str(p.get("uses", "")).startswith("actions/upload-pages-artifact"))
        self.assertEqual(sube["with"]["retention-days"], "${{ env.RETENCION_PAGES_DIAS }}")

    def test_r2_en_volver_sube_el_sitio_restaurado(self):
        s = self.d["jobs"]["subir_r2"]
        self.assertIn("needs.resolver.outputs.modo == 'volver' && needs.publicar.outputs.desplegado == 'success'", s["if"])
        web = next(p for p in s["steps"] if p.get("id") == "web_r2")
        self.assertEqual(web["env"]["P40_RUN_SITIO"], "${{ needs.resolver.outputs.run_anterior || github.run_id }}")


STUB_PY = """#!/usr/bin/env bash
echo "$*" >> "$STUB_LOG"
if [[ "$1" == "-c" ]]; then exec "$REAL_PY" "$@"; fi
case "$2" in
  leer) echo "123.1";;
  anterior) echo '{"publico":"300.1","url":"u","run_anterior":"250","intento":"1","artefacto":"github-pages-1","caduca":"2026-12-14"}';;
esac
exit "${STUB_RC:-0}"
"""


class BloquesBash(unittest.TestCase):
    """Cada `run:` nuevo o cambiado, bajo `bash -eo pipefail` (como `shell: bash`), con `python3` y `git` simulados: rc 0 y fallo."""

    BLOQUES = [("resolver", "Resolver la versión anterior (T-535)"), ("publicar", "Comprobar la promoción antes de desplegar (T-535)"),
               ("publicar", "Huella del sitio (T-535)"), ("publicar", "Recuperar el sitio anterior (T-535)"),
               ("publicar", "Comprobar lo público (T-535)"), ("subir_r2", "Web en R2 (T-430)")]

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.t = Path(self.td.name)
        bin_ = self.t / "bin"
        bin_.mkdir()
        for n, c in (("python3", STUB_PY), ("git", "#!/usr/bin/env bash\necho deadbeef\n")):
            (bin_ / n).write_text(c, encoding="utf-8")
            (bin_ / n).chmod((bin_ / n).stat().st_mode | stat.S_IEXEC)
        self.env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "REAL_PY": sys.executable, "STUB_LOG": str(self.t / "log"),
                    "GITHUB_OUTPUT": str(self.t / "out"), "GITHUB_STEP_SUMMARY": str(self.t / "sum"), "RUNNER_TEMP": str(self.t),
                    "GITHUB_REF_NAME": "main", "GITHUB_REPOSITORY": "o/r", "GITHUB_RUN_ID": "400", "GITHUB_RUN_ATTEMPT": "1",
                    "TERRITORIOS": "", "SIMULAR": "true", "RUN_ANTERIOR": "250", "PAGE_URL": "https://web.example/", "P40_RUN_SITIO": "250"}
        self.d = wf()

    def correr(self, job, nombre, **env):
        p = next(x for x in self.d["jobs"][job]["steps"] if x.get("name") == nombre)
        self.assertNotIn("${{", p["run"], f"{nombre}: el bloque no debe interpolar expresiones")
        return subprocess.run(["bash", "-eo", "pipefail", "-c", p["run"]], cwd=self.t, env={**self.env, **env}, capture_output=True, text=True)

    def test_rc_cero_y_fallo(self):
        for job, nombre in self.BLOQUES:
            with self.subTest(nombre=nombre):
                r = self.correr(job, nombre, STUB_RC="0")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                r = self.correr(job, nombre, STUB_RC="1")
                self.assertNotEqual(r.returncode, 0, nombre)

    def test_resolver_volver_escribe_salidas(self):
        r = self.correr("resolver", "Resolver la versión anterior (T-535)")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = (self.t / "out").read_text(encoding="utf-8")
        self.assertIn("modo=volver\nrun_anterior=250\nartefacto_anterior=github-pages-1\n", out)
        self.assertIn("el sitio del run 250", (self.t / "sum").read_text(encoding="utf-8"))

    def test_resolver_volver_rechaza_territorios_y_ramas(self):
        self.assertNotEqual(self.correr("resolver", "Resolver la versión anterior (T-535)", TERRITORIOS="nac01").returncode, 0)
        self.assertNotEqual(self.correr("resolver", "Resolver la versión anterior (T-535)", GITHUB_REF_NAME="rama").returncode, 0)

    def test_web_r2_pasa_el_run_del_sitio(self):
        self.correr("subir_r2", "Web en R2 (T-430)")
        self.assertIn("--p40-run 250", (self.t / "log").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
