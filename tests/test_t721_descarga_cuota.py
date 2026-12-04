"""T-721: toda descarga de la cadena pasa por herramientas/descargar_artefacto.py: cuota reintentada y respaldo en R2 con sha256.

Respuestas de `gh`, de la API y de R2 simuladas; sin red ni esperas reales. Cada caso con su control negativo.
"""
import hashlib
import io
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from herramientas import descargar_artefacto as d
from herramientas import localizar_artefacto_durable as loc

EGRESS = "error downloading x: HTTP 503: ServerBusy: Egress is over the account limit."
NOMBRE, RUN = "ddd-source-package-nac43-2025-7", "7"


def zip_bytes(contenido=b"hola"):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("a.txt", contenido)
    return b.getvalue()


ZIP = zip_bytes()
SHA = hashlib.sha256(ZIP).hexdigest()


class Guion:
    def __init__(self, *rc_err):
        self.r, self.llamadas = list(rc_err), []

    def __call__(self, cmd):
        self.llamadas.append(list(cmd))
        rc, err = self.r.pop(0)
        return subprocess.CompletedProcess(cmd, rc, "", err)


def api_con_digest(digest=SHA):
    return lambda ruta: {"artifacts": [{"name": NOMBRE, "expired": False, "digest": f"sha256:{digest}"}]}


class Cuota(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dst = Path(self.tmp.name) / "dst"
        self.dst.mkdir()
        self.addCleanup(self.tmp.cleanup)
        self.r2_llamadas = []

    def r2(self, contenido=ZIP, existe=True):
        def _get(clave, destino):
            self.r2_llamadas.append(clave)
            if not existe:
                raise loc.R2NoExiste(clave)
            Path(destino).write_bytes(contenido)
        return _get

    def respaldo(self, **kw):
        kw.setdefault("api", api_con_digest())
        kw.setdefault("r2_get", self.r2())
        kw.setdefault("indice", {})
        kw.setdefault("configurado", lambda: True)
        return lambda repo, run, nombre, z: d.respaldo_r2(repo, run, nombre, z, **kw)

    def bajar(self, guion, respaldo=None, **kw):
        dormidas = []
        r = d.descargar("o/r", RUN, NOMBRE, str(self.dst), runner=guion, dormir=dormidas.append,
                        reloj=kw.pop("reloj", lambda: 0.0), respaldo=respaldo, **kw)
        return r, dormidas

    # 1. cuota que se recupera al reintentar
    def test_cuota_se_recupera_al_reintentar_sin_tocar_r2(self):
        r, dormidas = self.bajar(Guion((1, EGRESS), (1, EGRESS), (0, "")), self.respaldo())
        self.assertEqual((r.rc, r.clase, r.intentos), (0, "ok", 3))
        self.assertEqual(dormidas, [30, 60])
        self.assertEqual(self.r2_llamadas, [])  # control negativo: R2 no se toca si Actions responde

    def test_esperas_y_presupuesto_quedan_bajo_el_timeout_del_job(self):
        self.assertLessEqual(sum(d.ESPERAS_S), d.PRESUPUESTO_S)
        self.assertLess(d.PRESUPUESTO_S + 480, 15 * 60)  # + una transferencia de aws_r2 (≤ 480 s) < job de 15 min
        # presupuesto agotado antes de la siguiente espera: no duerme y pasa al respaldo (control: con presupuesto, duerme)
        t = iter([0.0, 290.0, 290.0, 290.0])
        r, dormidas = self.bajar(Guion((1, EGRESS)), None, reloj=lambda: next(t))
        self.assertEqual((r.rc, dormidas), (75, []))
        r, dormidas = self.bajar(Guion((1, EGRESS), (0, "")), None)
        self.assertEqual((r.rc, dormidas), (0, [30]))

    # 2. cuota agotada con respaldo en R2
    def test_cuota_agotada_toma_r2_con_sha256_verificado_y_extrae(self):
        r, dormidas = self.bajar(Guion(*[(1, EGRESS)] * 4), self.respaldo())
        self.assertEqual((r.rc, r.clase), (0, "r2"))
        self.assertEqual(dormidas, [30, 60, 120])
        self.assertEqual((self.dst / "a.txt").read_bytes(), b"hola")
        self.assertEqual(self.r2_llamadas, [loc.clave_determinista(NOMBRE, SHA)])

    def test_clave_del_indice_se_prueba_antes_que_la_determinista(self):
        idx = {"arc-p/m06/otra.zip": {"run_id": RUN, "artifact_name": NOMBRE, "sha256": SHA}}
        r, _ = self.bajar(Guion(*[(1, EGRESS)] * 4), self.respaldo(indice=idx))
        self.assertEqual(r.rc, 0)
        self.assertEqual(self.r2_llamadas[0], "arc-p/m06/otra.zip")
        # control: una entrada del índice con otro sha256 no cuenta
        self.r2_llamadas.clear()
        idx2 = {"arc-p/m06/otra.zip": {"run_id": RUN, "artifact_name": NOMBRE, "sha256": "0" * 64}}
        self.bajar(Guion(*[(1, EGRESS)] * 4), self.respaldo(indice=idx2))
        self.assertNotIn("arc-p/m06/otra.zip", self.r2_llamadas)

    # 3. cuota agotada sin R2: falla cerrado
    def test_cuota_agotada_sin_copia_en_r2_falla_cerrado_con_causa(self):
        r, _ = self.bajar(Guion(*[(1, EGRESS)] * 4), self.respaldo(r2_get=self.r2(existe=False)))
        self.assertEqual((r.rc, r.clase), (75, "egress"))
        self.assertIn("ARTIFACT_EGRESS_QUOTA", r.mensaje)
        self.assertIn("SIN_COPIA_R2", r.mensaje)
        self.assertEqual(list(self.dst.iterdir()), [])

    def test_sin_r2_configurado_o_sin_digest_falla_cerrado(self):
        for kw, causa in (({"configurado": lambda: False}, "R2_NO_CONFIGURADO"),
                          ({"api": lambda ruta: {"artifacts": []}}, "SIN_DIGEST")):
            with self.subTest(causa=causa):
                r, _ = self.bajar(Guion(*[(1, EGRESS)] * 4), self.respaldo(**kw))
                self.assertEqual(r.rc, 75)
                self.assertIn(causa, r.mensaje)
        self.assertEqual(self.r2_llamadas, [])

    def test_sin_respaldo_solicitado_es_el_comportamiento_de_antes(self):
        r, _ = self.bajar(Guion(*[(1, EGRESS)] * 4), None)
        self.assertEqual((r.rc, r.clase), (75, "egress"))

    # 4. sha256 de R2 distinto: falla cerrado
    def test_sha256_de_r2_distinto_falla_cerrado_y_no_extrae(self):
        r, _ = self.bajar(Guion(*[(1, EGRESS)] * 4), self.respaldo(r2_get=self.r2(zip_bytes(b"alterado"))))
        self.assertEqual((r.rc, r.clase), (45, "r2_sha256"))
        self.assertIn("ARTIFACT_R2_SHA256_DISTINTO", r.mensaje)
        self.assertEqual(list(self.dst.iterdir()), [])
        # control: el mismo objeto con el sha256 correcto sí se acepta
        r, _ = self.bajar(Guion(*[(1, EGRESS)] * 4), self.respaldo(r2_get=self.r2(ZIP)))
        self.assertEqual(r.rc, 0)

    def test_error_de_r2_no_es_copia_ausente_ni_se_acepta(self):
        def roto(clave, destino):
            raise OSError("conexión reseteada")
        r, _ = self.bajar(Guion(*[(1, EGRESS)] * 4), self.respaldo(r2_get=roto))
        self.assertEqual(r.rc, 75)
        self.assertIn("R2_ERROR", r.mensaje)

    # el respaldo solo sirve para la cuota
    def test_caducado_u_otro_fallo_no_miran_r2(self):
        for err, rc in (("HTTP 404: Not Found", 44), ("HTTP 401: Bad credentials", 42)):
            with self.subTest(err=err):
                r, _ = self.bajar(Guion((1, err)), self.respaldo())
                self.assertEqual(r.rc, rc)
        self.assertEqual(self.r2_llamadas, [])

    def test_pattern_no_tiene_respaldo_de_r2(self):
        guion = Guion(*[(1, EGRESS)] * 4)
        r, _ = self.bajar(guion, self.respaldo(), patron=True)
        self.assertEqual(r.rc, 75)
        self.assertIn("--pattern", guion.llamadas[0])
        self.assertEqual(self.r2_llamadas, [])

    # zip por id (sustituye a `gh api …/zip`)
    def test_zip_por_id_cuota_agotada_respalda_en_r2(self):
        dest = Path(self.tmp.name) / "previo.zip"
        meta = lambda ruta: {"name": NOMBRE, "workflow_run": {"id": 7}} if ruta.endswith("/55") else api_con_digest()(ruta)
        def runner(cmd):
            return subprocess.CompletedProcess(cmd, 1, "", EGRESS)
        r = d.descargar_zip("o/r", "55", str(dest), runner=runner, dormir=lambda s: None, reloj=lambda: 0.0,
                            respaldo=self.respaldo(), api=meta)
        self.assertEqual((r.rc, r.clase), (0, "r2"))
        self.assertEqual(hashlib.sha256(dest.read_bytes()).hexdigest(), SHA)
        # control: sin respaldo, la cuota agotada es 75
        r = d.descargar_zip("o/r", "55", str(dest), runner=runner, dormir=lambda s: None, reloj=lambda: 0.0)
        self.assertEqual(r.rc, 75)


class CadenaUsaElEnvoltorio(unittest.TestCase):
    """Ninguna descarga de artefactos de la cadena queda fuera del envoltorio (`gh run download` ni `download-artifact` sueltos)."""
    RAIZ = Path(__file__).resolve().parents[1]
    CADENA = ("p00-cadena", "p10-fuentes", "p20-distritos", "p30-resultados-electorales", "p00-campana")

    def test_sin_gh_run_download_ni_download_artifact_ni_zip_directo(self):
        import re
        for nombre in self.CADENA:
            lineas = (self.RAIZ / ".github" / "workflows" / f"{nombre}.yml").read_text(encoding="utf-8").splitlines()
            for n, l in enumerate(lineas, 1):
                if l.lstrip().startswith("#"):
                    continue
                with self.subTest(f=nombre, n=n):
                    self.assertNotRegex(l, r"gh run download|actions/download-artifact@|actions/artifacts/[^ ]*/zip")


class EnsayoCadena(unittest.TestCase):
    """Ensayo con el `run:` REAL del paso de P20 «Recuperar paquete durable para M01» y un `gh` de prueba, para tantos territorios
    como tiene la cadena (provincias NAC de la notación): ninguna ruta de la cadena se estrena en real (regla 02-12)."""
    RAIZ = Path(__file__).resolve().parents[1]

    def _territorios(self):
        import csv
        filas = [l for l in (self.RAIZ / "configuracion" / "notacion_territorial.csv").read_text(encoding="utf-8").splitlines()
                 if not l.startswith("#")]
        return [r["codigo"].lower() for r in csv.DictReader(filas) if r["ambito"] == "NAC"]

    def _paso(self):
        import yaml
        d = yaml.safe_load((self.RAIZ / ".github" / "workflows" / "p20-distritos.yml").read_text(encoding="utf-8"))
        pasos = [s for j in d["jobs"].values() for s in j.get("steps") or [] if s.get("name") == "Recuperar paquete durable para M01"]
        self.assertTrue(pasos)
        return pasos[0]

    def _gh_falso(self, carpeta, fallos):
        gh = Path(carpeta) / "gh"
        gh.write_text("#!/bin/bash\n"
                      'n=$(cat "$GH_CONTADOR" 2>/dev/null || echo 0); n=$((n+1)); echo $n > "$GH_CONTADOR"\n'
                      '[[ "$1 $2" == "run download" ]] || { echo "gh inesperado: $*" >&2; exit 9; }\n'
                      f'if (( n <= {fallos} )); then echo "error downloading: HTTP 503: ServerBusy: Egress is over the account limit." >&2; exit 1; fi\n'
                      'while [[ $# -gt 0 ]]; do [[ "$1" == "--dir" ]] && d="$2"; shift; done\n'
                      'mkdir -p "$d" && echo ok > "$d/paquete.txt"\n', encoding="utf-8")
        gh.chmod(0o755)

    def _ejecutar(self, paso, territorio, fallos):
        import os
        with tempfile.TemporaryDirectory() as td:
            self._gh_falso(td, fallos)
            run = "123456"
            env = {k: str(v) for k, v in os.environ.items() if not k.startswith(("R2_", "AWS_"))}
            env.update({"PATH": f"{td}:{env['PATH']}", "GH_CONTADOR": f"{td}/n", "GITHUB_REPOSITORY": "o/r", "PYTHONPATH": str(self.RAIZ),
                        "DDD_DESCARGA_ESPERAS_S": "0,0,0", "ART_RUN_ID": run, "ART_NAME": f"ddd-source-package-{territorio}-2025-{run}",
                        "ART_DIR": f"{td}/destino"})
            p = subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], cwd=self.RAIZ, env=env, capture_output=True, text=True)
            return p, (Path(td) / "destino" / "paquete.txt").exists(), int((Path(td) / "n").read_text())

    def test_todos_los_territorios_recuperan_la_cuota_y_fallan_cerrado_sin_r2(self):
        paso = self._paso()
        territorios = self._territorios()
        self.assertGreaterEqual(len(territorios), 52)
        for t in territorios:
            with self.subTest(territorio=t):
                p, hay, n = self._ejecutar(paso, t, fallos=2)  # cuota que se recupera al tercer intento
                self.assertEqual((p.returncode, hay, n), (0, True, 3), p.stderr)
                p, hay, n = self._ejecutar(paso, t, fallos=99)  # cuota agotada, sin R2 configurado: falla cerrado con la causa
                self.assertEqual((p.returncode, hay, n), (75, False, 4))
                self.assertIn("ARTIFACT_EGRESS_QUOTA", p.stderr)
                self.assertIn("R2_NO_CONFIGURADO", p.stderr)

    def test_control_negativo_el_run_sin_envoltorio_no_pasa_el_ensayo(self):
        """Con `gh run download` suelto (como antes de T-721) el primer 503 de cuota ya mata el paso: el ensayo lo detecta."""
        paso = dict(self._paso(), run='gh run download "$ART_RUN_ID" --repo "$GITHUB_REPOSITORY" --name "$ART_NAME" --dir "$ART_DIR"')
        p, hay, n = self._ejecutar(paso, "nac43", fallos=2)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual((hay, n), (False, 1))
