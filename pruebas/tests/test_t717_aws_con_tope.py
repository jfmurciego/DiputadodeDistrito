"""PROYECTO: Diputado de Distrito
PRUEBA: T-717, toda llamada `aws` de la cadena lleva tope y el cierre de campaña se puede repetir.
VERSIÓN: 1.0.1
FECHA: 2026-12-04
ANTERIOR: archivo/legacy/tests/test_t717_aws_con_tope_v1.0.0_20261204.py
CAMBIOS: test_mata_tambien_a_los_nietos espera hasta 5 s (sondeo 0,05 s) a que el nieto muera tras el killpg (T-725).
MOTIVO: P00 del lote 2 (run 47096278205): «Cierre en main» agotó sus 30 min con un `aws s3` de R2 colgado y no registró los 13 sanos.
QUÉ HACE: (1) un `aws` falso que se cuelga de verdad (proceso `sleep`): con el envoltorio falla cerrado con AWS_TIMEOUT en segundos
  (antes esperaba para siempre); (2) reintentos acotados con espera y sus códigos; (3) un ensayo del cierre sobre git real y un
  almacén R2 falso que se cuelga al escribir el objeto «cierre» (push hecho, objeto sin escribir = el caso del lote 2): el
  cierre falla cerrado y repetirlo, también sobre un run ya terminado, no duplica commit ni pierde nada (la ruta de
  recuperación: re-ejecutar el cierre del mismo run); (4) auditoría de que ninguna llamada de la cadena usa `aws` sin el envoltorio.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT))
from herramientas import aws_r2  # noqa: E402
import campana_estado as ce  # noqa: E402
import campana_registro as cr  # noqa: E402
from tests.test_t379_3b_campana_registro import BaseCierre, SHA, git  # noqa: E402


class P:
    def __init__(self, rc=0, out=b"", err=b""):
        self.returncode, self.stdout, self.stderr = rc, out, err


class AwsColgadoDeVerdad(unittest.TestCase):
    """Un ejecutable `aws` que no responde: el proceso real se mata al agotar el tope (T-717 criterio 4)."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        bin_ = Path(self._td.name)
        (bin_ / "aws").write_text("#!/bin/sh\nexec sleep 120\n", encoding="utf-8")
        (bin_ / "aws").chmod(0o755)
        self._env = dict(os.environ)
        os.environ["PATH"] = f"{bin_}{os.pathsep}{os.environ['PATH']}"
        os.environ["DDD_AWS_TOPE_S"] = "1"

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        self._td.cleanup()

    def test_falla_cerrada_con_su_motivo_en_segundos(self):
        t0 = time.monotonic()
        with self.assertRaises(aws_r2.AwsFallo) as cm:
            aws_r2.ejecutar(["s3", "cp", "s3://b/k", "-"], "https://c.r2.cloudflarestorage.com", capture_output=True,
                            dormir=lambda s: None, esperas=(1.0,))
        self.assertLess(time.monotonic() - t0, 20)
        self.assertEqual(cm.exception.codigo, "AWS_TIMEOUT")
        self.assertIn("s3 cp", str(cm.exception))
        self.assertIn("2 intento", str(cm.exception))

    def test_el_almacen_de_campana_lo_convierte_en_error_de_estado(self):
        alm = ce.AlmacenR2("b", "c", dormir=lambda s: None)
        with unittest.mock.patch.object(aws_r2, "ESPERAS_S", ()):
            with self.assertRaises(ce.EstadoError) as cm:
                alm.listar("campanas/1/")
        self.assertIn("CAMPANA_R2_AWS_TIMEOUT", str(cm.exception))

    def test_cli_para_los_yaml_sale_124(self):
        env = dict(os.environ, R2_ACCOUNT_ID="c", DDD_AWS_ESPERAS_S="0,0")  # sin dormir de verdad
        r = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/aws_r2.py"), "s3api", "list-objects-v2", "--bucket", "b"],
                           env=env, capture_output=True, text=True, timeout=120)
        # tres intentos de 1 s, sin esperas: el tope total es acotado, nunca el del job
        self.assertEqual(r.returncode, 124)
        self.assertIn("AWS_TIMEOUT", r.stderr)


class Reintentos(unittest.TestCase):
    EP = "https://c.r2.cloudflarestorage.com"

    def test_argv_lleva_los_timeouts_de_la_cli_y_el_tope(self):
        vistos = []

        def run(cmd, **kw):
            vistos.append((cmd, kw))
            return P(0)
        aws_r2.ejecutar(["s3api", "head-object", "--bucket", "b"], self.EP, run=run)
        cmd, kw = vistos[0]
        self.assertEqual(cmd[-4:], ["--cli-connect-timeout", "20", "--cli-read-timeout", "60"])
        self.assertEqual(kw["timeout"], aws_r2.TOPE_S)  # pequeño: 120 s
        aws_r2.ejecutar(["s3", "cp", "a", "b"], self.EP, run=run)
        self.assertEqual(vistos[1][1]["timeout"], aws_r2.TOPE_TRANSFERENCIA_S)

    def test_un_tiempo_agotado_se_repite_con_espera_y_luego_funciona(self):
        n, esperas = [0], []

        def run(cmd, **kw):
            n[0] += 1
            if n[0] < 3:
                raise subprocess.TimeoutExpired(cmd, kw["timeout"])
            return P(0, b"ok")
        p = aws_r2.ejecutar(["s3", "ls"], self.EP, run=run, dormir=esperas.append)
        self.assertEqual((p.stdout, n[0], esperas), (b"ok", 3, [5.0, 15.0]))

    def test_read_timeout_de_la_cli_agota_y_falla_cerrado_como_aws_red(self):
        def run(cmd, **kw):
            return P(255, b"", b"Read timeout on endpoint URL: https://x")
        with self.assertRaises(aws_r2.AwsFallo) as cm:
            aws_r2.ejecutar(["s3", "ls"], self.EP, run=run, dormir=lambda s: None)
        self.assertEqual(cm.exception.codigo, "AWS_RED")

    def test_un_fallo_normal_se_devuelve_sin_reintentar(self):
        n = [0]

        def run(cmd, **kw):
            n[0] += 1
            return P(1, b"", b"An error occurred (403) when calling the GetObject operation: Forbidden")
        p = aws_r2.ejecutar(["s3", "cp", "a", "-"], self.EP, run=run, dormir=lambda s: self.fail("no debe esperar"))
        self.assertEqual((p.returncode, n[0]), (1, 1))

    def test_sin_la_cli_falla_cerrado(self):
        def run(cmd, **kw):
            raise FileNotFoundError("aws")
        with self.assertRaises(aws_r2.AwsFallo) as cm:
            aws_r2.ejecutar(["s3", "ls"], self.EP, run=run)
        self.assertEqual(cm.exception.codigo, "AWS_SIN_CLI")


class PresupuestoGrupoYCondicional(unittest.TestCase):
    """Revisión de #1319: presupuesto total por llamada, nietos muertos y put-object condicional sin reintento."""
    EP = "https://c.r2.cloudflarestorage.com"

    class Reloj:
        def __init__(self):
            self.t = 0.0

        def __call__(self):
            return self.t

        def dormir(self, s):
            self.t += s

    def _colgado(self, reloj, vistos):
        def run(cmd, timeout=None, **kw):
            vistos.append(timeout)
            reloj.t += timeout            # el intento consume todo su tope, como un aws colgado
            raise subprocess.TimeoutExpired(cmd, timeout)
        return run

    def test_un_cp_colgado_no_pasa_del_presupuesto_ni_se_repite(self):
        r, vistos = self.Reloj(), []
        with self.assertRaises(aws_r2.AwsFallo) as cm:
            aws_r2.ejecutar(["s3", "cp", "a", "s3://b/k"], self.EP, run=self._colgado(r, vistos), dormir=r.dormir, reloj=r)
        self.assertEqual(vistos, [aws_r2.TOPE_TRANSFERENCIA_S])         # un solo intento
        self.assertLessEqual(r.t, aws_r2.PRESUPUESTO_S)
        self.assertLess(aws_r2.PRESUPUESTO_S, 15 * 60)                   # cabe en los jobs de 15 min de la cadena

    def test_el_total_de_una_llamada_pequena_colgada_cabe_en_el_presupuesto(self):
        r, vistos = self.Reloj(), []
        with self.assertRaises(aws_r2.AwsFallo):
            aws_r2.ejecutar(["s3api", "head-object", "--bucket", "b"], self.EP, run=self._colgado(r, vistos), dormir=r.dormir, reloj=r)
        self.assertEqual(len(vistos), 3)
        self.assertLessEqual(r.t, aws_r2.PRESUPUESTO_S)

    def test_el_intento_se_recorta_al_presupuesto_restante(self):
        r, vistos = self.Reloj(), []
        os.environ["DDD_AWS_PRESUPUESTO_S"] = "100"
        try:
            with self.assertRaises(aws_r2.AwsFallo):
                aws_r2.ejecutar(["s3api", "head-object"], self.EP, run=self._colgado(r, vistos), dormir=r.dormir, reloj=r)
        finally:
            del os.environ["DDD_AWS_PRESUPUESTO_S"]
        self.assertLessEqual(r.t, 100)
        self.assertTrue(all(v <= 100 for v in vistos))

    def test_put_object_condicional_no_se_reintenta_tras_un_timeout(self):
        r, vistos = self.Reloj(), []
        for cond in (["--if-none-match", "*"], ["--if-match", '"abc"']):
            vistos.clear()
            with self.assertRaises(aws_r2.AwsFallo) as cm:
                aws_r2.ejecutar(["s3api", "put-object", "--bucket", "b", "--key", "k", *cond], self.EP,
                                run=self._colgado(r, vistos), dormir=lambda s: self.fail("no debe esperar"), reloj=r)
            self.assertEqual(len(vistos), 1)
            self.assertIn("escritura condicional", str(cm.exception))

    def test_mata_tambien_a_los_nietos(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "aws").write_text("#!/bin/sh\nsleep 120 &\necho $! > \"$0.pid\"\nwait\n", encoding="utf-8")   # lanza un hijo, anota su PID y espera
            (Path(td) / "aws").chmod(0o755)
            env = dict(os.environ, PATH=f"{td}{os.pathsep}{os.environ['PATH']}")
            t0 = time.monotonic()
            with unittest.mock.patch.dict(os.environ, {"DDD_AWS_TOPE_S": "1"}), self.assertRaises(aws_r2.AwsFallo):
                aws_r2.ejecutar(["s3", "ls"], self.EP, esperas=(), capture_output=True, env=env)
            self.assertLess(time.monotonic() - t0, 15)   # subprocess.run esperaba aquí a que el nieto soltara la tubería (120 s)
            pid = int((Path(td) / "aws.pid").read_text())
            # killpg(SIGKILL) es asíncrono: se sondea /proc hasta 5 s; sigue rojo si el nieto no muere (control negativo abajo)
            self.assertIn(self._estado_tras_espera(pid), ("muerto", "Z"), f"el nieto {pid} sigue vivo")

    @staticmethod
    def _estado_tras_espera(pid, plazo=5.0, paso=0.05):
        """Sin herramientas externas (la imagen de CI no trae pgrep): /proc; un zombi ya no corre."""
        limite = time.monotonic() + plazo
        while True:
            try:
                estado = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
            except FileNotFoundError:
                return "muerto"
            if estado == "Z" or time.monotonic() >= limite:
                return estado
            time.sleep(paso)

    def test_control_negativo_un_nieto_vivo_sigue_dando_rojo(self):
        """Un ejecutor sin killpg (subprocess.run normal) deja al nieto vivo: la espera acotada agota y devuelve su estado."""
        nieto = subprocess.Popen(["sleep", "30"])
        try:
            self.assertNotIn(self._estado_tras_espera(nieto.pid, plazo=0.3), ("muerto", "Z"))
        finally:
            nieto.kill()
            nieto.wait()


class R2Falso:
    """`run` de `aws` respaldado por un almacén local; se cuelga (TimeoutExpired, como un `aws` matado) en las claves dadas."""

    def __init__(self, alm, cuelga=()):
        self.alm, self.cuelga, self.llamadas = alm, list(cuelga), 0

    def __call__(self, cmd, input=None, capture_output=True, timeout=None, **_kw):
        self.llamadas += 1
        if cmd[1:3] == ["s3", "cp"]:
            src, dst = cmd[3], cmd[4]
            clave = (dst if src == "-" else src).split("/", 3)[-1]
            if any(clave.endswith(c) for c in self.cuelga):
                raise subprocess.TimeoutExpired(cmd, timeout)
            if src == "-":
                self.alm.escribir(clave, input)
                return P(0)
            datos = self.alm.leer(clave)
            return P(0, datos) if datos is not None else P(1, b"", b"An error occurred (404) when calling the HeadObject operation")
        if cmd[1:3] == ["s3api", "list-objects-v2"]:
            return P(0, json.dumps(self.alm.listar(cmd[cmd.index("--prefix") + 1])).encode())
        raise AssertionError(cmd)


class CierreRepetible(BaseCierre):
    """El caso del lote 2: el cierre se cuelga con el commit ya en main y sin objeto «cierre». Repetirlo lo completa, y
    repetirlo otra vez sobre el run ya terminado no cambia nada."""

    def preparar(self):
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        self.registrar_en_ensayo("nac22", 10, {"datos/n.json": "{}\n"})
        self.sanar("aut11")
        self.sanar("nac22")

    def cerrar_con(self, r2: R2Falso):
        alm = ce.AlmacenR2("b", "c", run=r2, dormir=lambda s: None)
        w = self.tmp / f"cierre-r2-{len(list(self.tmp.iterdir()))}"
        git(self.tmp, "clone", "-q", f"file://{self.remoto}", str(w))
        return cr.cerrar(w, alm, "900", "refs/heads/main", "900", SHA, backoff=None, borrar_r2=lambda k: None)

    def test_colgado_al_escribir_el_objeto_cierre_y_repetido_dos_veces(self):
        self.preparar()
        antes = int(git(self.remoto, "rev-list", "--count", "main"))
        with unittest.mock.patch.object(aws_r2, "ESPERAS_S", ()):
            with self.assertRaises(ce.EstadoError) as cm:
                self.cerrar_con(R2Falso(self.alm, cuelga=("cierre.json",)))
        self.assertIn("CAMPANA_R2_AWS_TIMEOUT", str(cm.exception))        # falla cerrado, con motivo
        self.assertEqual(int(git(self.remoto, "rev-list", "--count", "main")), antes + 1)  # el commit sí llegó
        self.assertIsNone(self.alm.leer("campanas/900/cierre.json"))      # §6.5: sin objeto «cierre» todavía
        # 1.ª repetición: completa lo que faltaba sin segundo commit
        r = self.cerrar_con(R2Falso(self.alm))
        self.assertEqual((r["sanos"], r["commit"]), (["aut11", "nac22"], True))
        self.assertEqual(int(git(self.remoto, "rev-list", "--count", "main")), antes + 1)
        sha = git(self.remoto, "rev-parse", "main")
        self.assertEqual(r["sha"], sha)
        self.assertEqual(json.loads(self.alm.leer("campanas/900/cierre.json"))["sha"], sha)
        # 2.ª repetición sobre el run ya terminado: mismo sha, mismo objeto, ningún commit más
        r2 = self.cerrar_con(R2Falso(self.alm))
        self.assertEqual((r2["sha"], int(git(self.remoto, "rev-list", "--count", "main"))), (sha, antes + 1))
        self.assertEqual(json.loads(self.alm.leer("campanas/900/cierre.json"))["sha"], sha)
        ficheros = git(self.remoto, "show", "--name-only", "--format=", "main").split()
        for f in ("datos/a.json", "datos/n.json", "motor/territorios/aut11/evidencia/ejecuciones_completas/900.json",
                  "motor/territorios/nac22/evidencia/ejecuciones_completas/900.json"):
            self.assertIn(f, ficheros)  # no se pierde ningún sano

    def test_colgado_al_empezar_no_deja_commit(self):
        self.preparar()
        antes = git(self.remoto, "rev-parse", "main")
        with unittest.mock.patch.object(aws_r2, "ESPERAS_S", ()):
            with self.assertRaises(ce.EstadoError) as cm:
                self.cerrar_con(R2Falso(self.alm, cuelga=("semaforo.json",)))
        self.assertIn("AWS_TIMEOUT", str(cm.exception))
        self.assertEqual(git(self.remoto, "rev-parse", "main"), antes)


class AuditoriaDeLlamadas(unittest.TestCase):
    """Regla 2 (02-12): el mismo patrón se corrige en todas partes. Tabla de la PR en documentacion/registro; aquí, que no vuelva."""
    CADENA_PY = ["campana_estado", "espejo_fuente_oficial", "fuente_r2", "imagenes_distritos", "localizar_artefacto_durable",
                 "archivo_origen", "producto_ci_r2", "archivar_artefactos_r2"]
    CADENA_YAML = ["p00-campana", "p00-cadena", "p10-fuentes", "p20-distritos"]

    def test_ninguna_llamada_de_la_cadena_usa_aws_sin_el_envoltorio(self):
        for f in self.CADENA_PY:
            txt = (ROOT / "motor/herramientas" / f"{f}.py").read_text(encoding="utf-8")
            self.assertIn("aws_r2", txt, f)
            crudas = re.findall(r'subprocess\.run\(\s*\[\s*"aws"|\.run\(\s*\[\s*"aws"|\["aws", \*args', txt)
            self.assertEqual(crudas, [], f"{f}: llamada aws sin el envoltorio")

    def test_los_yaml_de_la_cadena_no_invocan_aws_directamente(self):
        for f in self.CADENA_YAML:
            for n, linea in enumerate((ROOT / ".github/workflows" / f"{f}.yml").read_text(encoding="utf-8").splitlines(), 1):
                sin = linea.strip()
                if sin.startswith("#"):
                    continue
                self.assertIsNone(re.search(r"(^|[\s(!])aws\s+s3", sin), f"{f}.yml:{n}: {sin[:100]}")


if __name__ == "__main__":
    unittest.main()
