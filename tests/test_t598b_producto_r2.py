# -*- coding: utf-8 -*-
"""T-598b (D-256): identidad canónica del producto territorial y su viaje por R2.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: criterio de aceptación de D-256: «un test falla si cambia un fichero y no cambia la identidad». La identidad es el sha256
del índice canónico («<sha256>  <ruta>\\n» por fichero, ordenado); no depende de la compresión. `herramientas/producto_r2.py` se
prueba con una CLI `aws` simulada (un directorio hace de bucket).
"""
from __future__ import annotations

import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from herramientas import producto_r2 as pr  # noqa: E402

HERR = ROOT / "herramientas" / "producto_r2.py"
# Literal calculado a mano con sha256sum (no con la herramienta): «.oculto» vacío y «b/c.txt» = «hola\n».
IDENTIDAD_LITERAL = "2e7e12cdd69eda63cef30b4bd3c5a442d143c1c42e23d5d2fe0c2cfd678533d5"

FAKE_AWS = r'''#!/usr/bin/env python3
import json, os, sys, shutil
from pathlib import Path
b = Path(os.environ["FAKE_BUCKET"]); a = sys.argv[1:]
def local(k): return b / k
def meta_de(args):
    if "--metadata" in args:
        return dict(x.split("=", 1) for x in args[args.index("--metadata") + 1].split(","))
    return None
if a[:2] == ["s3", "cp"]:
    src, dst = a[2], a[3]
    if src.startswith("s3://"):
        ks = src.split("/", 3)[3]
        if not local(ks).exists(): sys.stderr.write("An error occurred (404) when calling: Not Found\n"); sys.exit(1)
    if dst.startswith("s3://"):
        k = dst.split("/", 3)[3]; p = local(k); p.parent.mkdir(parents=True, exist_ok=True)
        if src.startswith("s3://"):
            shutil.copyfile(local(ks), p)
            m = Path(str(local(ks)) + ".meta")
            if m.exists(): shutil.copyfile(m, str(p) + ".meta")
        else:
            shutil.copyfile(src, p)
            m = meta_de(a)
            if m is not None: Path(str(p) + ".meta").write_text(json.dumps(m))
    else:
        shutil.copyfile(local(ks), dst)
elif a[:2] == ["s3api", "head-object"]:
    k = a[a.index("--key") + 1]; p = local(k)
    if not p.exists(): sys.stderr.write("An error occurred (404) when calling the HeadObject operation: Not Found\n"); sys.exit(254)
    m = Path(str(p) + ".meta")
    print(json.dumps({"ContentLength": p.stat().st_size, "Metadata": json.loads(m.read_text()) if m.exists() else {}}))
else:
    sys.exit(3)
'''


def arbol(d: Path) -> Path:
    (d / "b").mkdir(parents=True)
    (d / "b" / "c.txt").write_bytes(b"hola\n")
    (d / ".oculto").write_bytes(b"")
    return d


class Identidad(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.d = arbol(self.tmp / "p")

    def test_valor_literal(self):
        self.assertEqual(pr.identidad(self.d), IDENTIDAD_LITERAL)

    def test_dos_veces_la_misma(self):
        self.assertEqual(pr.identidad(self.d), pr.identidad(self.d))

    def test_cambiar_un_byte_cambia_la_identidad(self):
        antes = pr.identidad(self.d)
        (self.d / "b" / "c.txt").write_bytes(b"hola!\n")
        self.assertNotEqual(pr.identidad(self.d), antes)

    def test_renombrar_anadir_o_quitar_cambia_la_identidad(self):
        antes = pr.identidad(self.d)
        (self.d / "b" / "c.txt").rename(self.d / "b" / "d.txt")
        renombrado = pr.identidad(self.d)
        self.assertNotEqual(renombrado, antes)
        (self.d / "vacio").write_bytes(b"")
        self.assertNotEqual(pr.identidad(self.d), renombrado)
        (self.d / "vacio").unlink()
        self.assertEqual(pr.identidad(self.d), renombrado)

    def test_no_depende_de_la_compresion_ni_de_la_fecha(self):
        antes = pr.identidad(self.d)
        for nivel in (1, 9):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=nivel) as t:
                for r in reversed(pr.ficheros(self.d)):
                    t.add(self.d / r, arcname=r)
            x = self.tmp / f"x{nivel}"
            buf.seek(0)
            with tarfile.open(fileobj=buf, mode="r:gz") as t:
                t.extractall(x)
            self.assertEqual(pr.identidad(x), antes)
        os.utime(self.d / "b" / "c.txt", (0, 0))
        self.assertEqual(pr.identidad(self.d), antes)

    def test_rutas_dentro_de_una_base(self):
        (self.d / "fuera.txt").write_bytes(b"x")
        self.assertEqual(pr.ficheros(self.d, ["b", ".oculto"]), [".oculto", "b/c.txt"])

    def test_enlace_simbolico_rechazado(self):
        (self.d / "enlace").symlink_to(self.d / ".oculto")
        with self.assertRaises(pr.ProductoError):
            pr.identidad(self.d)


class R2Simulado(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        binp = self.tmp / "bin"
        binp.mkdir()
        aws = binp / "aws"
        aws.write_text(FAKE_AWS, encoding="utf-8")
        aws.chmod(aws.stat().st_mode | stat.S_IEXEC)
        self.bucket = self.tmp / "bucket"
        self.bucket.mkdir()
        self.salida = self.tmp / "out"
        self.env = dict(os.environ, PATH=f"{binp}:{os.environ['PATH']}", FAKE_BUCKET=str(self.bucket), AWS_ACCESS_KEY_ID="k",
                        AWS_SECRET_ACCESS_KEY="s", R2_ACCOUNT_ID="a", R2_BUCKET="b", GITHUB_RUN_ID="123",
                        GITHUB_OUTPUT=str(self.salida))
        self.env.pop("GITHUB_STEP_SUMMARY", None)
        self.d = arbol(self.tmp / "p")

    def run_(self, *a, cwd=None):
        return subprocess.run([sys.executable, str(HERR), *a], env=self.env, cwd=cwd or self.tmp, capture_output=True, text=True)

    def salidas(self):
        return dict(l.split("=", 1) for l in self.salida.read_text().splitlines() if "=" in l)

    def test_subir_y_bajar(self):
        p = self.run_("subir", "--nombre", "ddd-state-123-M06-ns", "--dir", str(self.d))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(f"identidad={IDENTIDAD_LITERAL}", p.stdout)
        k = self.bucket / "ci-productos/territorial/123/ddd-state-123-M06-ns.tar.gz"
        self.assertTrue(k.exists())
        self.assertEqual(json.loads(Path(str(k) + ".meta").read_text())["identidad"], IDENTIDAD_LITERAL)
        q = self.run_("bajar", "--nombre", "ddd-state-123-M06-ns", "--destino", str(self.tmp / "dest"), "--identidad", f"sha256:{IDENTIDAD_LITERAL}")
        self.assertEqual(q.returncode, 0, q.stderr)
        self.assertEqual((self.tmp / "dest" / "b" / "c.txt").read_bytes(), b"hola\n")
        self.assertEqual(self.salidas()["origen"], "r2")

    def test_base_con_rutas(self):
        (self.d / "fuera.txt").write_bytes(b"x")
        p = self.run_("subir", "--nombre", "n", "--base", str(self.d), "b", ".oculto", "no-existe")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(IDENTIDAD_LITERAL, p.stdout)

    def test_vacio(self):
        self.assertEqual(self.run_("subir", "--nombre", "n", "--dir", str(self.tmp / "nada")).returncode, 1)
        self.assertEqual(self.run_("subir", "--nombre", "n", "--dir", str(self.tmp / "nada"), "--si-vacio", "aviso").returncode, 0)

    def test_identidad_esperada_distinta(self):
        self.run_("subir", "--nombre", "n", "--dir", str(self.d))
        q = self.run_("bajar", "--nombre", "n", "--destino", str(self.tmp / "dest"), "--identidad", "0" * 64)
        self.assertEqual(q.returncode, 45, q.stderr)
        self.assertFalse((self.tmp / "dest").exists())

    def test_tar_alterado(self):
        self.run_("subir", "--nombre", "n", "--dir", str(self.d))
        (self.d / "b" / "c.txt").write_bytes(b"otro\n")
        k = self.bucket / "ci-productos/territorial/123/n.tar.gz"
        with tarfile.open(k, "w:gz") as t:
            for r in pr.ficheros(self.d):
                t.add(self.d / r, arcname=r)
        q = self.run_("bajar", "--nombre", "n", "--destino", str(self.tmp / "dest"))
        self.assertEqual(q.returncode, 45, q.stderr)
        self.assertFalse((self.tmp / "dest").exists())

    def test_indice_alterado(self):
        self.run_("subir", "--nombre", "n", "--dir", str(self.d))
        i = self.bucket / "ci-productos/territorial/123/n.tar.gz.indice"
        i.write_text(i.read_text().replace("b/c.txt", "b/z.txt"))
        self.assertEqual(self.run_("bajar", "--nombre", "n", "--destino", str(self.tmp / "dest")).returncode, 45)

    def test_ausente(self):
        q = self.run_("bajar", "--nombre", "n", "--destino", str(self.tmp / "dest"))
        self.assertEqual(q.returncode, 44, q.stderr)
        self.assertEqual(self.run_("existe", "--nombre", "n").returncode, 44)

    def test_conservar_y_leer_la_copia(self):
        self.run_("subir", "--nombre", "ddd-state-123-M06-ns", "--dir", str(self.d))
        aud = self.tmp / "aud"
        (aud).mkdir()
        (aud / "a.json").write_text("{}")
        self.run_("subir", "--nombre", "ddd-audit-123-ns", "--dir", str(aud))
        p = self.run_("conservar", "--estado", "ddd-state-123-M06-ns", "--auditoria", "ddd-audit-123-ns", "--territorio", "nac43")
        self.assertEqual(p.returncode, 0, p.stderr)
        man = json.loads((self.bucket / f"arc-p/m06/ddd-state-123-M06-ns_{IDENTIDAD_LITERAL[:12]}.json").read_text())
        self.assertEqual(man["estado"]["identidad"], IDENTIDAD_LITERAL)
        self.assertEqual(man["auditoria"]["identidad"], pr.identidad(aud))
        shutil.rmtree(self.bucket / "ci-productos")
        q = self.run_("bajar", "--nombre", "ddd-state-123-M06-ns", "--destino", str(self.tmp / "dest"), "--identidad", IDENTIDAD_LITERAL)
        self.assertEqual(q.returncode, 0, q.stderr)
        self.assertEqual(self.salidas()["origen"], "conservado")

    def test_conservar_sin_producto(self):
        self.assertEqual(self.run_("conservar", "--estado", "e", "--auditoria", "a").returncode, 44)

    def test_sin_claves(self):
        env = {k: v for k, v in self.env.items() if k != "R2_BUCKET"}
        p = subprocess.run([sys.executable, str(HERR), "subir", "--nombre", "n", "--dir", str(self.d)], env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("PRODUCTO_SIN_CLAVES_R2", p.stderr)

    def test_identidad_en_seco(self):
        p = self.run_("identidad", str(self.d))
        self.assertEqual(p.stdout.strip(), IDENTIDAD_LITERAL)


WF = ROOT / ".github" / "workflows"
CADENA = ("p00-cadena", "p10-fuentes", "p20-distritos", "p30-resultados-electorales", "_reutilizable-puerta-validacion")
ENV_R2 = ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET")
# Fuera de la regeneración (botón de P10, nunca en campaña): el espejo de una fuente oficial y la hoja de contactos de imágenes
# siguen dejando su diagnóstico en Actions para que el propietario lo baje a mano; sus pasos con secretos están acotados (T-449, T-462).
FUERA = {("p10-fuentes", "p13_espejo"), ("p10-fuentes", "p14_imagenes")}


def _doc(nombre):
    import yaml
    return yaml.safe_load((WF / f"{nombre}.yml").read_text(encoding="utf-8"))


def _pasos(doc):
    for jn, job in (doc.get("jobs") or {}).items():
        for paso in job.get("steps") or []:
            yield jn, job, paso


class WorkflowsSinArtefactos(unittest.TestCase):
    """D-256: cero upload-artifact (y download-artifact) en la regeneración; el producto va a R2 desde el paso que lo genera."""

    def test_ningun_paso_de_artefactos_en_la_cadena(self):
        for w in CADENA:
            usos = [(jn, p.get("name")) for jn, _, p in _pasos(_doc(w)) if (w, jn) not in FUERA
                    and str(p.get("uses", "")).startswith(("actions/upload-artifact", "actions/download-artifact"))]
            self.assertEqual(usos, [], w)
        for w, jn in FUERA:  # ningún job de la cadena de P00 los alcanza
            self.assertIn("!inputs.campana", _doc(w)["jobs"][jn]["if"])

    def test_cada_paso_de_r2_lleva_sus_credenciales_en_el_paso(self):
        n = 0
        for w in CADENA + ("p40-publicacion",):
            for jn, job, p in _pasos(_doc(w)):
                if "producto_r2.py" not in str(p.get("run", "")):
                    continue
                n += 1
                env = {**(job.get("env") or {}), **(p.get("env") or {})}
                faltan = [k for k in ENV_R2 if k not in env]
                self.assertEqual(faltan, [], f"{w}/{jn}/{p.get('name') or p.get('id')}")
                self.assertIn("secrets.R2_ACCESS_KEY_ID", str(env["AWS_ACCESS_KEY_ID"]))
        self.assertGreater(n, 40)

    def test_las_salidas_de_digest_son_la_identidad(self):
        texto = "".join((WF / f"{w}.yml").read_text(encoding="utf-8") for w in CADENA)
        self.assertFalse("outputs.artifact-digest" in texto, "aún se lee el digest de un upload-artifact")
        self.assertIn("steps.upload.outputs.identidad", (WF / "p10-fuentes.yml").read_text(encoding="utf-8"))
        self.assertIn("steps.upload_product.outputs.identidad", (WF / "p30-resultados-electorales.yml").read_text(encoding="utf-8"))

    def test_conservar_no_lee_actions(self):
        job = _doc("p00-cadena")["jobs"]["conservar"]
        runs = " ".join(str(p.get("run", "")) for p in job["steps"])
        self.assertIn("producto_r2.py conservar", runs)
        self.assertNotIn("almacen_m06_r2 conservar", runs)
        self.assertNotIn("GH_TOKEN", str([p.get("env") for p in job["steps"]]))

    def test_control_negativo_detecta_un_upload(self):
        doc = _doc("p20-distritos")
        doc["jobs"]["m06"] = {"steps": [{"uses": "actions/upload-artifact@x", "with": {"name": "n", "path": "p"}}]}
        usos = [jn for jn, _, p in _pasos(doc) if str(p.get("uses", "")).startswith("actions/upload-artifact")]
        self.assertEqual(usos, ["m06"])


class PasosRealesBajoPipefail(R2Simulado):
    """Los bloques `run` reales de una subida y una bajada, bajo `bash -eo pipefail` con la CLI aws simulada."""

    def _paso(self, w, job, nombre):
        return next(p for p in _doc(w)["jobs"][job]["steps"] if p.get("name") == nombre)

    def _ejecutar(self, paso, extra_env, cwd):
        env = dict(self.env)
        for k, v in (paso.get("env") or {}).items():
            if "${{" not in str(v):
                env[k] = str(v)
        env.update(extra_env)
        script = str(paso["run"]).replace("herramientas/producto_r2.py", str(HERR))
        return subprocess.run(["bash", "-eo", "pipefail", "-c", script], env=env, cwd=cwd, capture_output=True, text=True)

    def test_subir_la_evidencia_de_la_puerta_y_bajarla_en_p30(self):
        trabajo = self.tmp / "w"
        (trabajo / ".ddd-gate").mkdir(parents=True)
        (trabajo / ".ddd-gate" / "puerta.json").write_text('{"decision":"VALIDADO"}')
        subida = self._paso("_reutilizable-puerta-validacion", "validar", "Conservar evidencia de la puerta")
        r = self._ejecutar(subida, {"PRODUCTO": "ddd-puerta-electoral_source-123-ns", "PRODUCTO_RUTA": ".ddd-gate/puerta.json"}, trabajo)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.bucket / "ci-productos/territorial/123/ddd-puerta-electoral_source-123-ns.tar.gz").exists())
        bajada = self._paso("p00-cadena", "cerrar_p20", "Recuperar evidencia de optimización efectiva (como `manifestar` de la 00)")
        r = self._ejecutar(bajada, {"PRODUCTO": "ddd-puerta-electoral_source-123-ns", "RUN_PRODUCTO": "123",
                                    "PRODUCTO_DESTINO": ".x"}, trabajo)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((trabajo / ".x" / "puerta.json").read_text())["decision"], "VALIDADO")

    def test_la_bajada_falla_si_no_esta(self):
        bajada = self._paso("p00-cadena", "cerrar_p20", "Recuperar evidencia de optimización efectiva (como `manifestar` de la 00)")
        r = self._ejecutar(bajada, {"PRODUCTO": "no-existe", "RUN_PRODUCTO": "123", "PRODUCTO_DESTINO": ".x"}, self.tmp)
        self.assertEqual(r.returncode, 44, r.stderr)

    def test_la_subida_falla_sin_fichero(self):
        subida = self._paso("_reutilizable-puerta-validacion", "validar", "Conservar evidencia de la puerta")
        r = self._ejecutar(subida, {"PRODUCTO": "p", "PRODUCTO_RUTA": "no/existe.json"}, self.tmp)
        self.assertEqual(r.returncode, 1, r.stderr)


if __name__ == "__main__":
    unittest.main()
