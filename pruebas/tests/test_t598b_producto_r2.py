# -*- coding: utf-8 -*-
"""T-598b (D-256): identidad canónica del producto territorial y su viaje por R2.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS: 1.0.2 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t598b_producto_r2_v1.0.1_20261207.py
ANTERIOR (1.0.1): archivo/legacy/tests/test_t598b_producto_r2_v1.0.0_20261202.py (fichero nuevo)
CAMBIOS: 1.0.1 (T-739): `conservar` copia con `s3api copy-object` (una parte) y los metadatos explícitos, y el error nombra el campo que difiere (identidad / ContentLength); la CLI simulada pierde el metadato por encima de 8 MB y hay tres ensayos nuevos. 1.0.0: fichero nuevo.
MOTIVO: criterio de aceptación de D-256: «un test falla si cambia un fichero y no cambia la identidad». La identidad es el sha256
del índice canónico («<sha256>  <ruta>\\n» por fichero, ordenado); no depende de la compresión. `motor/herramientas/producto_r2.py` se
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
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from herramientas import producto_r2 as pr  # noqa: E402

HERR = ROOT / "motor/herramientas" / "producto_r2.py"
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
    if os.environ.get("FALLA_TAR") and dst.startswith("s3://") and dst.endswith(".tar.gz"):
        sys.stderr.write("An error occurred (500) when calling the PutObject operation\n"); sys.exit(1)
    if src.startswith("s3://"):
        ks = src.split("/", 3)[3]
        if not local(ks).exists(): sys.stderr.write("An error occurred (404) when calling: Not Found\n"); sys.exit(1)
    if dst.startswith("s3://"):
        k = dst.split("/", 3)[3]; p = local(k); p.parent.mkdir(parents=True, exist_ok=True)
        if src.startswith("s3://"):
            shutil.copyfile(local(ks), p)
            m = Path(str(local(ks)) + ".meta")
            # T-739: la CLI copia en multiparte por encima de 8 MB y R2 no devuelve en esa copia el metadato (hipótesis del fallo de aut03)
            if m.exists() and p.stat().st_size <= 8 * 1024 * 1024: shutil.copyfile(m, str(p) + ".meta")
        else:
            shutil.copyfile(src, p)
            m = meta_de(a)
            if m is not None: Path(str(p) + ".meta").write_text(json.dumps(m))
    else:
        shutil.copyfile(local(ks), dst)
elif a[:2] == ["s3api", "copy-object"]:  # una sola parte (T-739)
    ks = a[a.index("--copy-source") + 1].split("/", 1)[1]; k = a[a.index("--key") + 1]; p = local(k)
    if not local(ks).exists(): sys.stderr.write("An error occurred (404) when calling the CopyObject operation: Not Found\n"); sys.exit(254)
    p.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(local(ks), p)
    if os.environ.get("COPY_TRUNCA"): p.write_bytes(p.read_bytes()[:-1])
    d = a[a.index("--metadata-directive") + 1] if "--metadata-directive" in a else "COPY"
    m = Path(str(local(ks)) + ".meta")
    if os.environ.get("COPY_SIN_META"): pass
    elif d == "REPLACE": Path(str(p) + ".meta").write_text(a[a.index("--metadata") + 1])
    elif m.exists(): shutil.copyfile(m, str(p) + ".meta")
elif a[:2] == ["s3api", "list-objects-v2"]:
    pre = a[a.index("--prefix") + 1]
    import datetime as dt
    qs = sorted(q for q in b.rglob("*") if q.is_file() and not q.name.endswith(".meta") and str(q.relative_to(b)).startswith(pre))
    if "[Key,LastModified]" in a[a.index("--query") + 1]:
        print(json.dumps([[str(q.relative_to(b)), dt.datetime.fromtimestamp(q.stat().st_mtime, dt.timezone.utc).isoformat()] for q in qs] or None))
    else:
        print(json.dumps([str(q.relative_to(b)) for q in qs] or None))
    gancho = os.environ.get("GANCHO_TRAS_LISTAR")  # «otro escritor» mueve el puntero justo después de listar
    if gancho:
        destino, contenido, meta = gancho.split("|", 2)
        Path(destino).write_text(contenido); Path(destino + ".meta").write_text(meta)
elif a[:2] == ["s3", "rm"]:
    k = a[2].split("/", 3)[3]
    for x in (local(k), Path(str(local(k)) + ".meta")):
        if x.exists(): x.unlink()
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

    def test_no_reescribe_la_misma_identidad(self):
        self.run_("subir", "--nombre", "n", "--dir", str(self.d))
        k = self.bucket / "ci-productos/territorial/123/n.tar.gz"
        os.utime(k, (1, 1))
        p = self.run_("subir", "--nombre", "n", "--dir", str(self.d))
        self.assertIn("ya estaba", p.stdout)
        self.assertEqual(k.stat().st_mtime, 1)

    def test_fijo_inmutable_con_puntero(self):
        self.assertEqual(self.run_("subir", "--fijo", "f", "--dir", str(self.d)).returncode, 0)
        puntero = json.loads((self.bucket / "ci-productos/fijos/f.json").read_text())
        self.assertEqual(puntero, {"identidad": IDENTIDAD_LITERAL, "clave": f"ci-productos/fijos/f/{IDENTIDAD_LITERAL}.tar.gz"})
        (self.d / "b" / "c.txt").write_bytes(b"otro\n")
        self.run_("subir", "--fijo", "f", "--dir", str(self.d))
        self.assertTrue((self.bucket / f"ci-productos/fijos/f/{IDENTIDAD_LITERAL}.tar.gz").exists())  # la anterior no se toca
        q = self.run_("bajar", "--fijo", "f", "--destino", str(self.tmp / "dest"))
        self.assertEqual(q.returncode, 0, q.stderr)
        self.assertEqual((self.tmp / "dest" / "b" / "c.txt").read_bytes(), b"otro\n")
        self.assertEqual(self.run_("bajar", "--fijo", "nada", "--destino", str(self.tmp / "x")).returncode, 44)

    def _envejecer(self, carpeta):
        for x in carpeta.iterdir():
            os.utime(x, (time.time() - 7200, time.time() - 7200))

    def test_fijo_poda_y_deja_dos(self):
        idents = []
        for i in range(4):
            (self.d / "b" / "c.txt").write_bytes(f"v{i}\n".encode())
            if (self.bucket / "ci-productos/fijos/f").exists():
                self._envejecer(self.bucket / "ci-productos/fijos/f")
            self.assertEqual(self.run_("subir", "--fijo", "f", "--dir", str(self.d)).returncode, 0)
            idents.append(pr.identidad(self.d))
        quedan = sorted(x.name for x in (self.bucket / "ci-productos/fijos/f").iterdir() if x.name.endswith(".tar.gz"))
        self.assertEqual(quedan, sorted(f"{i}.tar.gz" for i in idents[-2:]))
        self.assertEqual(len([x for x in (self.bucket / "ci-productos/fijos/f").iterdir() if x.name.endswith(".indice")]), 2)
        q = self.run_("bajar", "--fijo", "f", "--destino", str(self.tmp / "dest"))
        self.assertEqual(q.returncode, 0, q.stderr)
        self.assertEqual((self.tmp / "dest" / "b" / "c.txt").read_bytes(), b"v3\n")
        # la misma identidad otra vez: no poda la anterior
        self.run_("subir", "--fijo", "f", "--dir", str(self.d))
        self.assertEqual(len([x for x in (self.bucket / "ci-productos/fijos/f").iterdir() if x.name.endswith(".tar.gz")]), 2)

    def test_fijo_no_poda_lo_reciente(self):
        for i in range(3):
            (self.d / "b" / "c.txt").write_bytes(f"r{i}\n".encode())
            self.run_("subir", "--fijo", "g", "--dir", str(self.d))
        self.assertEqual(len([x for x in (self.bucket / "ci-productos/fijos/g").iterdir() if x.name.endswith(".tar.gz")]), 3)

    def test_fijo_concurrente_conserva_el_destino_del_otro(self):
        """Otro escritor mueve el puntero a su copia (vieja) justo después de nuestra lista: no se borra."""
        idents = []
        for i in range(3):
            (self.d / "b" / "c.txt").write_bytes(f"c{i}\n".encode())
            self.run_("subir", "--fijo", "h", "--dir", str(self.d))
            idents.append(pr.identidad(self.d))
        carpeta = self.bucket / "ci-productos/fijos/h"
        self._envejecer(carpeta)
        otro = idents[0]  # la más vieja: la que el «otro» acaba de dejar como vigente
        puntero = self.bucket / "ci-productos/fijos/h.json"
        self.env["GANCHO_TRAS_LISTAR"] = "|".join([str(puntero), json.dumps({"identidad": otro, "clave": f"ci-productos/fijos/h/{otro}.tar.gz"}),
                                                  json.dumps({"identidad": otro})])
        (self.d / "b" / "c.txt").write_bytes(b"c3\n")
        self.assertEqual(self.run_("subir", "--fijo", "h", "--dir", str(self.d)).returncode, 0)
        self.assertTrue((carpeta / f"{otro}.tar.gz").exists(), "se borró el destino del puntero del otro escritor")
        del self.env["GANCHO_TRAS_LISTAR"]
        q = self.run_("bajar", "--fijo", "h", "--destino", str(self.tmp / "dh"))
        self.assertEqual(q.returncode, 0, q.stderr)

    def test_fallo_borra_solo_lo_suyo(self):
        otro = self.tmp / "otro"
        otro.mkdir()
        (otro / "a").write_text("a")
        self.run_("subir", "--nombre", "otro", "--dir", str(otro))
        self.env["FALLA_TAR"] = "1"
        self.run_("subir", "--nombre", "n", "--dir", str(self.d))
        self.assertTrue((self.bucket / "ci-productos/territorial/123/otro.tar.gz").exists())
        self.assertFalse((self.bucket / "ci-productos/territorial/123/n.tar.gz.indice").exists())

    def test_meta_en_la_ficha(self):
        self.run_("subir", "--nombre", "ddd-decision-123", "--dir", str(self.d), "--meta", "territorio=nac43")
        p = self.run_("existe", "--ficha", "--nombre", "ddd-decision-123")
        self.assertEqual(json.loads(p.stdout)["metadatos"]["territorio"], "nac43")

    def test_subida_a_medias_no_deja_nada(self):
        self.env["FALLA_TAR"] = "1"
        p = self.run_("subir", "--nombre", "n", "--dir", str(self.d))
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual([x for x in self.bucket.rglob("*") if x.is_file()], [])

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

    # T-739 (aut03, run 47528751282): un estado de más de 8 MB se copia en multiparte y la copia perdía `identidad`.
    def _estado_grande(self, mb=9):
        grande = self.tmp / "grande"
        grande.mkdir()
        (grande / "estado.bin").write_bytes(os.urandom(mb * 1024 * 1024))  # incompresible: el tar.gz supera 8 MB
        self.run_("subir", "--nombre", "ddd-state-123-M06-ns", "--dir", str(grande), "--meta", "territorio=aut03")
        aud = self.tmp / "aud"
        aud.mkdir()
        (aud / "a.json").write_text("{}")
        self.run_("subir", "--nombre", "ddd-audit-123-ns", "--dir", str(aud))
        self.assertGreater((self.bucket / "ci-productos/territorial/123/ddd-state-123-M06-ns.tar.gz").stat().st_size, 8 * 1024 * 1024)
        return pr.identidad(grande)

    def _conservar(self, **extra):
        env, self.env = self.env, dict(self.env, **extra)
        try:
            return self.run_("conservar", "--estado", "ddd-state-123-M06-ns", "--auditoria", "ddd-audit-123-ns", "--territorio", "aut03")
        finally:
            self.env = env

    def test_conservar_un_estado_de_mas_de_8_mb_conserva_la_identidad(self):
        ident = self._estado_grande()
        p = self._conservar()
        self.assertEqual(p.returncode, 0, p.stderr)
        dest = self.bucket / f"arc-p/m06/ddd-state-123-M06-ns_{ident[:12]}.tar.gz"
        self.assertEqual(json.loads(Path(str(dest) + ".meta").read_text())["identidad"], ident)
        self.assertEqual(json.loads(Path(str(dest) + ".meta").read_text())["territorio"], "aut03")  # los metadatos extra viajan
        self.assertTrue(Path(str(dest) + ".indice").exists())

    def test_conservar_sin_identidad_en_la_copia_nombra_el_campo(self):  # control negativo
        self._estado_grande()
        p = self._conservar(COPY_SIN_META="1")
        self.assertEqual(p.returncode, 45, p.stderr)
        self.assertIn("CONSERVAR_COPIA_DISTINTA", p.stderr)
        self.assertIn("identidad", p.stderr)
        self.assertNotIn("ContentLength", p.stderr)

    def test_conservar_con_tamano_distinto_nombra_el_campo(self):  # control negativo
        self._estado_grande()
        p = self._conservar(COPY_TRUNCA="1")
        self.assertEqual(p.returncode, 45, p.stderr)
        self.assertIn("CONSERVAR_COPIA_DISTINTA", p.stderr)
        self.assertIn("ContentLength", p.stderr)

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



PUERTA = "_reutilizable-puerta-validacion"  # nombre lógico de la puerta; desde T-655 es la acción compuesta `puerta-validacion`
ACCION_PUERTA = WF.parent / "actions/puerta-validacion/action.yml"


def _ruta(nombre):
    return ACCION_PUERTA if nombre == PUERTA else WF / f"{nombre}.yml"


def _doc(nombre):
    import yaml
    doc = yaml.safe_load(_ruta(nombre).read_text(encoding="utf-8"))
    if nombre == PUERTA:  # forma de workflow (un job `validar`) para quien recorre los pasos
        return {"jobs": {"validar": {"steps": doc["runs"]["steps"]}}}
    return doc


def _pasos(doc):
    for jn, job in (doc.get("jobs") or {}).items():
        for paso in job.get("steps") or []:
            yield jn, job, paso


class WorkflowsSinArtefactos(unittest.TestCase):
    """D-256: cero upload-artifact (y download-artifact) en la regeneración; el producto va a R2 desde el paso que lo genera."""

    def test_ningun_paso_de_artefactos_en_la_cadena(self):
        for w in CADENA:  # sin excepciones (Planificador, 02-12): tampoco el espejo ni las imágenes de P10
            usos = [(jn, p.get("name")) for jn, _, p in _pasos(_doc(w))
                    if str(p.get("uses", "")).startswith(("actions/upload-artifact", "actions/download-artifact"))]
            self.assertEqual(usos, [], w)

    def test_gobernanza_cero_upload_artifact_en_p10_p20_p30_y_cadena(self):
        """Criterio del propietario: ningún paso de la regeneración guarda en GitHub (texto del fichero, no solo los pasos)."""
        for w in ("p10-fuentes", "p20-distritos", "p30-resultados-electorales", "p00-cadena"):
            texto = (WF / f"{w}.yml").read_text(encoding="utf-8")
            usos = [l for l in texto.splitlines() if "uses:" in l and "upload-artifact" in l and not l.lstrip().startswith("#")]
            self.assertEqual(usos, [], w)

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
                self.assertRegex(str(env["AWS_ACCESS_KEY_ID"]), r"secrets\.R2_ACCESS_KEY_ID|inputs\.r2_access_key_id")  # T-655: la acción lo recibe por entrada
        self.assertGreater(n, 40)

    def test_las_salidas_de_digest_son_la_identidad(self):
        texto = "".join(_ruta(w).read_text(encoding="utf-8") for w in CADENA)
        self.assertFalse("outputs.artifact-digest" in texto, "aún se lee el digest de un upload-artifact")
        self.assertIn("steps.upload.outputs.identidad", (WF / "p10-fuentes.yml").read_text(encoding="utf-8"))
        self.assertIn("steps.upload_product.outputs.identidad", (WF / "p30-resultados-electorales.yml").read_text(encoding="utf-8"))

    def test_conservar_no_lee_actions(self):
        job = _doc("p00-cadena")["jobs"]["conservar"]
        runs = " ".join(str(p.get("run", "")) for p in job["steps"])
        self.assertIn("producto_r2.py conservar", runs)
        self.assertNotIn("almacen_m06_r2 conservar", runs)
        self.assertNotIn("GH_TOKEN", str([p.get("env") for p in job["steps"]]))

    def test_lecturas_sin_run_van_primero_a_r2(self):
        texto = (WF / "p10-fuentes.yml").read_text(encoding="utf-8")
        for fijo in ("ddd-eleccionesdb-snapshot", "imagenes-distritos-ultimo"):
            self.assertIn(f"producto_r2.py bajar --fijo {fijo}", texto)
        self.assertIn("producto_r2.py subir --fijo imagenes-distritos-ultimo", texto)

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
        script = str(paso["run"]).replace("motor/herramientas/producto_r2.py", str(HERR))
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

    def _llamadores_de_la_puerta(self):
        """(workflow, job, ¿pasa las claves de R2?) de cada job que llama a la puerta, leídos de los YAML reales."""
        out = []
        for w in ("p70-archivo", "p00-cadena"):
            for jn, job in _doc(w)["jobs"].items():
                for paso in job.get("steps") or []:  # T-655: la puerta es una acción compuesta usada desde un paso
                    if paso.get("uses") == "./.github/actions/puerta-validacion":
                        out.append((w, jn, "secrets.R2_ACCESS_KEY_ID" in str((paso.get("with") or {}).get("r2_access_key_id"))))
        return out

    def _evidencia_desde(self, claves: bool, falla_r2: bool = False):
        trabajo = self.tmp / f"w-{claves}-{falla_r2}-{len(list(self.tmp.iterdir()))}"
        (trabajo / ".ddd-gate").mkdir(parents=True)
        (trabajo / ".ddd-gate" / "puerta.json").write_text('{"decision":"VALIDADO"}')
        subida = self._paso("_reutilizable-puerta-validacion", "validar", "Conservar evidencia de la puerta")
        extra = {"PRODUCTO": "ddd-puerta-electoral_product-123", "PRODUCTO_RUTA": ".ddd-gate/puerta.json"}
        if not claves:  # un secreto que el llamador no pasa llega vacío al paso
            extra.update(AWS_ACCESS_KEY_ID="", AWS_SECRET_ACCESS_KEY="")
        if falla_r2:
            extra["FALLA_TAR"] = "1"
        return self._ejecutar(subida, extra, trabajo)

    def test_p70_pasa_las_claves_a_la_puerta_y_sin_ellas_la_puerta_sigue(self):
        """Revisión de #1205: P70 (validar_m08) pasa las claves de R2 (la puerta baja el M08 y la auditoría de R2); sin claves (una
        PR desde un fork, un repositorio sin secretos) la evidencia no se conserva, con aviso, y el paso no falla (registrar depende de
        ese job). La cadena también las pasa."""
        llamadores = self._llamadores_de_la_puerta()
        self.assertEqual([x for x in llamadores if x[0] == "p70-archivo"], [("p70-archivo", "validar_m08", True)])
        self.assertIn("validar_m08", _doc("p70-archivo")["jobs"]["registrar"]["needs"])
        cadena = [x for x in llamadores if x[0] == "p00-cadena"]
        self.assertEqual(len(cadena), 4)
        self.assertTrue(all(c for _, _, c in cadena), cadena)
        clave = self.bucket / "ci-productos/territorial/123/ddd-puerta-electoral_product-123.tar.gz"
        for claves in (True, False):
            with self.subTest(claves=claves):
                for f in [f for f in self.bucket.rglob("*") if f.is_file()]:
                    f.unlink()
                r = self._evidencia_desde(claves)
                self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
                self.assertEqual(clave.exists(), claves)
                self.assertEqual("PUERTA_EVIDENCIA_SIN_R2" in r.stdout, not claves)

    def test_con_claves_un_fallo_de_r2_no_se_traga(self):
        r = self._evidencia_desde(True, falla_r2=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("PUERTA_EVIDENCIA_SIN_R2", r.stdout)

    def test_sin_claves_y_sin_evidencia_falla_como_antes(self):
        subida = self._paso("_reutilizable-puerta-validacion", "validar", "Conservar evidencia de la puerta")
        r = self._ejecutar(subida, {"PRODUCTO": "p", "PRODUCTO_RUTA": "no/existe.json", "AWS_ACCESS_KEY_ID": "",
                                    "AWS_SECRET_ACCESS_KEY": ""}, self.tmp)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("PUERTA_SIN_EVIDENCIA", r.stdout)

    def test_la_subida_falla_sin_fichero(self):
        subida = self._paso("_reutilizable-puerta-validacion", "validar", "Conservar evidencia de la puerta")
        r = self._ejecutar(subida, {"PRODUCTO": "p", "PRODUCTO_RUTA": "no/existe.json"}, self.tmp)
        self.assertEqual(r.returncode, 1, r.stderr)


def _bloque(texto: str, desde: str, hasta: str) -> str:
    i = texto.index(desde)
    j = texto.index(hasta, i) + len(hasta)
    return texto[i:j]


STUB_PY = r"""#!PYTHON
import json, os, sys
a = sys.argv[1:]
if not (a and a[0].endswith("producto_r2.py")):
    os.execv(sys.executable, [sys.executable, *a])
n = a[a.index("--nombre") + 1] if "--nombre" in a else ""
with open(os.environ["LLAMADAS"], "a") as f:
    f.write(" ".join(a) + "\n")
codes = json.loads(os.environ["CODIGOS"])
rc = next((v for k, v in codes.items() if k in n), 44)
if rc == 0 and "existe" in a and "--ficha" in a:
    t = os.environ.get("TERRITORIO_FICHA")
    print(json.dumps({"metadatos": {"territorio": t} if t else {}}))
sys.exit(rc)
"""


class CierreSinSilencios(unittest.TestCase):
    """Revisión del Coordinador (#1205): solo 44 es «no está»; 45, sin claves o R2 caído paran (P20 `traer`, descarga de P40)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        b = self.tmp / "bin"
        b.mkdir()
        respaldo = (f"#!/bin/sh\ncase \"$1\" in *p40_respaldo_r2.py) echo \"respaldo $*\" >> \"$LLAMADAS\"\n"
                    "  echo \"::error::P40_PRODUCTO_CADUCADO: t: sin mínimo\"; exit ${RESPALDO_RC:-44};; esac\n"
                    f"exec {sys.executable} \"$@\"\n")  # T-733: el respaldo del mínimo M06 (rc configurable)
        for nombre, cuerpo in (("python3", STUB_PY.replace("PYTHON", sys.executable)), ("python", respaldo),
                               ("gh", "#!/bin/sh\necho gh \"$@\" >> \"$LLAMADAS\"\nexit ${GH_RC:-0}\n")):
            f = b / nombre
            f.write_text(cuerpo)
            f.chmod(0o755)
        self.llamadas = self.tmp / "llamadas"
        self.llamadas.write_text("")
        self.env = dict(os.environ, PATH=f"{b}:{os.environ['PATH']}", LLAMADAS=str(self.llamadas))

    def _bash(self, script, codigos, **extra):
        env = dict(self.env, CODIGOS=json.dumps(codigos), **extra)
        return subprocess.run(["bash", "-eo", "pipefail", "-c", script], env=env, cwd=self.tmp, capture_output=True, text=True)

    def _traer(self):
        run = next(p["run"] for j in _doc("p20-distritos")["jobs"].values() for p in j.get("steps") or []
                   if "traer() {" in str(p.get("run", "")))
        return _bloque(run, "traer() {", "\n}")

    def test_traer_solo_44_es_no_esta(self):
        funcion = self._traer()
        for rc, esperado in ((0, 0), (44, 44), (45, 45), (2, 2), (1, 1)):
            with self.subTest(rc=rc):
                r = self._bash(funcion + '\nartifacts=\'{"artifacts":[]}\'\nr=0; traer 7 ddd-state-7-M04 d || r=$?\necho "rc=$r"', {"ddd-state": rc})
                if rc in (0, 44):
                    self.assertEqual(r.returncode, 0, r.stderr)
                    self.assertIn(f"rc={esperado}", r.stdout)
                else:  # para el paso, no devuelve al bucle
                    self.assertEqual(r.returncode, esperado, r.stdout + r.stderr)
                    self.assertNotIn("rc=", r.stdout)
                    self.assertIn("CHECKPOINT_R2_NO_UTILIZABLE", r.stdout + r.stderr)

    def _ajena(self):
        run = next(p["run"] for j in _doc("p20-distritos")["jobs"].values() for p in j.get("steps") or []
                   if "ajena() {" in str(p.get("run", "")))
        return _bloque(run, "ajena() {", "\n}")

    def test_decision_de_otro_territorio_se_salta_sin_bajarla(self):
        f = self._traer() + "\n" + self._ajena()
        guion = f + '\nTERRITORY_ID=nac43\nif ajena 7 ddd-decision-7; then echo salta; else echo baja; fi'
        r = self._bash(guion, {"ddd-decision": 0})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("baja", r.stdout)  # sin metadato: no se puede descartar
        env_otro = dict(self.env, TERRITORIO_FICHA="nac08", CODIGOS=json.dumps({"ddd-decision": 0}))
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", guion], env=env_otro, cwd=ROOT, capture_output=True, text=True)
        self.assertIn("salta", r.stdout)
        self.assertNotIn(" bajar ", self.llamadas.read_text())
        env_propio = dict(env_otro, TERRITORIO_FICHA="nac43")
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", guion], env=env_propio, cwd=ROOT, capture_output=True, text=True)
        self.assertIn("baja", r.stdout)

    def test_ajena_compara_ids_canonicos(self):
        """Un id viejo o alias del MISMO territorio no es «ajeno»; el de otro territorio sí (ddd_core.territorio_ids.resolver_id)."""
        from ddd_core import territorio_ids as ti
        guion = self._ajena() + '\nif ajena 7 ddd-decision-7; then echo salta; else echo baja; fi'
        for meta, actual, esperado in ((ti.id_legacy("nac43"), "nac43", "baja"), ("nac43", ti.id_legacy("nac43"), "baja"),
                                       (ti.id_legacy("nac08"), "nac43", "salta"), ("nac08", "nac43", "salta")):
            with self.subTest(meta=meta, actual=actual):
                env = dict(self.env, TERRITORIO_FICHA=meta, TERRITORY_ID=actual, CODIGOS=json.dumps({"ddd-decision": 0}))
                r = subprocess.run(["bash", "-eo", "pipefail", "-c", guion], env=env, cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(esperado, r.stdout)

    def test_el_resolutor_de_p20_da_el_id_canonico(self):
        """El `territory_id` que P20 compara sale de la tabla maestra: para cada id viejo de la tabla, resolver_id da el canónico."""
        from ddd_core import territorio_ids as ti
        canonicos = ti.ids_nuevos()
        # Invariante, sin cifra de la tabla viva (regla T-728): hay ids de los dos ámbitos y todos son canónicos.
        self.assertTrue(any(c.startswith("nac") for c in canonicos) and any(c.startswith("aut") for c in canonicos))
        for canon in canonicos:
            with self.subTest(id=canon):
                self.assertRegex(canon, r"^(nac|aut)\d{2}$")
                self.assertEqual(ti.resolver_id(canon), canon)
                self.assertEqual(ti.resolver_id(ti.id_legacy(canon)), canon)

    def test_ajena_para_si_no_puede_normalizar(self):
        guion = self._ajena() + '\nif ajena 7 ddd-decision-7; then echo salta; else echo baja; fi\necho sigue'
        for meta, actual in (("territorio_que_no_existe", "nac43"), ("nac08", "tampoco_existe")):
            with self.subTest(meta=meta, actual=actual):
                env = dict(self.env, TERRITORIO_FICHA=meta, TERRITORY_ID=actual, CODIGOS=json.dumps({"ddd-decision": 0}))
                r = subprocess.run(["bash", "-eo", "pipefail", "-c", guion], env=env, cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("CHECKPOINT_TERRITORIO_NO_RESOLUBLE", r.stdout)
                self.assertNotIn("sigue", r.stdout)
        # sin ddd_core importable (otro directorio): también para
        env = dict(self.env, TERRITORIO_FICHA="nac08", TERRITORY_ID="nac43", CODIGOS=json.dumps({"ddd-decision": 0}))
        env.pop("PYTHONPATH", None)  # T-754: con PYTHONPATH=<raíz>/motor ddd_core se importaría desde cualquier directorio
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", guion], env=env, cwd=self.tmp, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_decision_propia_corrupta_para(self):
        f = self._traer() + "\n" + self._ajena()
        guion = f + '\nTERRITORY_ID=nac43\nartifacts=\'{"artifacts":[]}\'\najena 7 ddd-decision-7 || traer 7 ddd-decision-7 d || true\necho sigue'
        env = dict(self.env, TERRITORIO_FICHA="nac43", CODIGOS=json.dumps({"ddd-decision": 0}))
        # existe dice que está (0) y es nuestra; bajar da 45: el stub responde por nombre, así que se simula con un 45 en la bajada
        env["CODIGOS"] = json.dumps({"ddd-decision": 45})
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", guion], env=env, cwd=self.tmp, capture_output=True, text=True)
        self.assertEqual(r.returncode, 45, r.stdout + r.stderr)
        self.assertNotIn("sigue", r.stdout)

    def test_r2_caido_al_mirar_la_decision_para(self):
        guion = self._ajena() + '\nTERRITORY_ID=nac43\najena 7 ddd-decision-7 || true\necho sigue'
        r = self._bash(guion, {"ddd-decision": 1})
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("sigue", r.stdout)

    def _p40(self, codigos, **extra):
        run = next(p["run"] for j in _doc("p40-publicacion")["jobs"].values() for p in j.get("steps") or []
                   if "descargar_run.sh <<'SH'" in str(p.get("run", "")))
        bloque = _bloque(run, "desde_r2() {", '"$m06 en R2 no utilizable (rc $rc_m06) para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1\n  fi')
        man = self.tmp / "man.json"
        man.write_text(json.dumps({"phases": [{"artifact": "ddd-state-9-M06-ns", "artifact_digest": "sha256:" + "b" * 64}]}))
        (self.tmp / ".ddd-publication" / "descargas").mkdir(parents=True, exist_ok=True)
        pre = f'run=9; ns=ns; k=9-ns; root=r; man={man}; pats=(--pattern x)\n'
        r = self._bash(pre + bloque, codigos, **extra)
        fallo = self.tmp / ".ddd-publication" / "descargas" / "9-ns.fallo"
        return r, (fallo.read_text() if fallo.exists() else ""), self.llamadas.read_text()

    def test_p40_todo_en_r2_con_la_identidad_del_manifiesto(self):
        r, fallo, llamadas = self._p40({"ddd-state-9-M06": 0, "ddd-audit-9-ns": 0, "ddd-decision": 0, "ddd-audit-electoral": 0, "M08": 0})
        self.assertEqual(r.returncode, 0, r.stderr + fallo)
        self.assertIn("--identidad sha256:" + "b" * 64, llamadas)
        self.assertNotIn("gh run download", llamadas)

    def test_p40_sin_parte_electoral(self):
        r, fallo, _ = self._p40({"ddd-state-9-M06": 0, "ddd-audit-9-ns": 0, "ddd-decision": 0})
        self.assertEqual(r.returncode, 0, r.stderr + fallo)

    def test_p40_identidad_distinta_o_r2_caido_falla_sin_actions(self):
        for codigos in ({"ddd-state-9-M06": 45}, {"ddd-state-9-M06": 1}, {"ddd-state-9-M06": 0, "ddd-audit-9-ns": 45},
                        {"ddd-state-9-M06": 0, "ddd-decision": 44}):
            with self.subTest(codigos=codigos):
                self.llamadas.write_text("")
                r, fallo, llamadas = self._p40(codigos)
                self.assertEqual(r.returncode, 1)
                self.assertTrue(fallo)
                self.assertNotIn("gh run download", llamadas)

    def test_p40_producto_ausente_dice_rehacer_con_p00(self):
        """Planificador (04-12): lo de más de 14 días no se recupera (regla de R2), se rehace con la P00; el motivo lo dice."""
        linea = "producto de más de 14 días: rehacer con P00"
        for codigos, extra in (({"ddd-state-9-M06": 0, "ddd-audit-9-ns": 44}, {}),  # M06 (o su copia conservada) sin auditoría
                               ({"ddd-state-9-M06": 0, "ddd-audit-9-ns": 0, "ddd-decision": 44}, {}),
                               ({}, {"GH_RC": "1"})):  # nada en R2, Actions tampoco y sin mínimo M06 (T-733, rc 44)
            with self.subTest(codigos=codigos, extra=extra):
                r, fallo, _ = self._p40(codigos, **extra)
                self.assertEqual(r.returncode, 1)
                self.assertIn(linea, fallo)
        for codigos, extra in (({"ddd-state-9-M06": 0, "ddd-audit-9-ns": 45}, {}), ({"ddd-state-9-M06": 0, "ddd-audit-9-ns": 1}, {}),
                               ({"ddd-state-9-M06": 45}, {}), ({"ddd-state-9-M06": 44, "ddd-decision": 1}, {}),
                               ({}, {"GH_RC": "1", "RESPALDO_RC": "75"})):  # control negativo: no es «no está» (75: el artefacto vive)
            with self.subTest(negativo=codigos, extra=extra):
                r, fallo, _ = self._p40(codigos, **extra)
                self.assertEqual(r.returncode, 1)
                self.assertNotIn(linea, fallo)
        r, fallo, llamadas = self._p40({}, GH_RC="1")  # T-733 primero: el mínimo M06 de R2; su motivo y la línea, en una sola línea
        self.assertIn("respaldo", llamadas)
        self.assertEqual(fallo.strip(), f"P40_PRODUCTO_CADUCADO: t: sin mínimo; {linea}")

    def test_p40_campana_anterior_baja_de_actions(self):
        r, fallo, llamadas = self._p40({})
        self.assertEqual(r.returncode, 0, r.stderr + fallo)
        self.assertIn("gh run download 9", llamadas)

    def test_p40_r2_caido_al_comprobar_falla(self):
        r, fallo, llamadas = self._p40({"ddd-state-9-M06": 44, "ddd-decision": 1})
        self.assertEqual(r.returncode, 1)
        self.assertIn("R2 no responde", fallo)
        self.assertNotIn("gh run download", llamadas)

    def test_p40_campana_incoherente_falla(self):
        r, fallo, llamadas = self._p40({"ddd-decision": 0})
        self.assertEqual(r.returncode, 1)
        self.assertIn("incoherente", fallo)
        self.assertNotIn("gh run download", llamadas)


class PuenteConLaCopiaConservada(R2Simulado):
    """Revisión del Coordinador (#1205): el par y localizar_artefacto_durable encuentran la copia de `conservar`."""

    def _conservado(self):
        self.run_("subir", "--nombre", "ddd-state-123-M06-ns", "--dir", str(self.d))
        aud = self.tmp / "aud"
        aud.mkdir()
        (aud / "production_status.json").write_text('{"decision":"PASS"}')
        self.run_("subir", "--nombre", "ddd-audit-123-ns", "--dir", str(aud))
        self.assertEqual(self.run_("conservar", "--estado", "ddd-state-123-M06-ns", "--auditoria", "ddd-audit-123-ns").returncode, 0)
        shutil.rmtree(self.bucket / "ci-productos")
        return pr.identidad(aud)

    def test_existe_con_identidad_mira_la_copia(self):
        self._conservado()
        self.assertEqual(self.run_("existe", "--nombre", "ddd-state-123-M06-ns").returncode, 44)
        p = self.run_("existe", "--ficha", "--nombre", "ddd-state-123-M06-ns", "--identidad", IDENTIDAD_LITERAL)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["id"], int(IDENTIDAD_LITERAL[:13], 16))
        self.assertEqual(self.run_("existe", "--nombre", "ddd-state-123-M06-ns", "--identidad", "c" * 64).returncode, 44)

    def test_localizar_lee_la_copia_y_su_auditoria(self):
        ident_aud = self._conservado()
        loc = ROOT / "motor/herramientas" / "localizar_artefacto_durable.py"
        p = subprocess.run([sys.executable, str(loc), "--repo", "o/r", "--run-id", "123", "--name", "ddd-state-123-M06-ns",
                            "--sha256", IDENTIDAD_LITERAL, "--out-dir", str(self.tmp / "e"), "--extract"],
                           env=self.env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["source"], "producto-conservado")
        self.assertEqual((self.tmp / "e" / "b" / "c.txt").read_bytes(), b"hola\n")
        q = subprocess.run([sys.executable, str(loc), "--repo", "o/r", "--run-id", "123", "--name", "ddd-audit-123-ns",
                            "--estado-sha256", IDENTIDAD_LITERAL, "--estado-nombre", "ddd-state-123-M06-ns",
                            "--out-dir", str(self.tmp / "a"), "--extract"], env=self.env, capture_output=True, text=True)
        self.assertEqual(q.returncode, 0, q.stderr)
        self.assertEqual(json.loads(q.stdout)["artifact_sha256"], ident_aud)

    def test_localizar_identidad_distinta_para_con_45(self):
        self._conservado()
        k = next((self.bucket / "arc-p" / "m06").glob("ddd-state-*.tar.gz.indice"))
        k.write_text(k.read_text().replace("b/c.txt", "b/x.txt"))
        p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas" / "localizar_artefacto_durable.py"), "--repo", "o/r",
                            "--run-id", "123", "--name", "ddd-state-123-M06-ns", "--sha256", IDENTIDAD_LITERAL,
                            "--out-dir", str(self.tmp / "e"), "--extract"], env=self.env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 45, p.stderr)


class SnapshotEleccionesDB(unittest.TestCase):
    """Planificador (02-12), opción (a): R2 primero; si no, Actions validado y sembrado en R2; si no está en ninguno, 51."""

    def setUp(self):
        from tests import _t598b
        self._t = _t598b
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.r2 = _t598b.r2_simulado(self.tmp)
        self.fuente = self.tmp / "fuente"
        self.fuente.mkdir()
        sqlite = b"SQLite format 3\x00 prueba"
        import hashlib
        self.sha = hashlib.sha256(sqlite).hexdigest()
        (self.fuente / "ddd-eleccionesdb-snapshot.sqlite").write_bytes(sqlite)
        (self.fuente / "ddd-eleccionesdb-snapshot.json").write_text(json.dumps({"snapshot_sha256": self.sha, "retrieved_at": "2026-11-01T00:00:00Z"}))
        self.trabajo = self.tmp / "w"
        self.trabajo.mkdir()
        self.log = self.tmp / "gh.log"
        b = self.tmp / "bin-gh"
        b.mkdir()
        (b / "gh").write_text(f"""#!/bin/bash
echo "$*" >> {self.log}
if [[ "$*" == *"artifacts?name=ddd-eleccionesdb-snapshot"* ]]; then
  if [[ -n "${{HAY_ARTEFACTO:-}}" ]]; then echo '{{"artifacts":[{{"id":7,"expired":false,"created_at":"2026-11-27T00:00:00Z"}}]}}'; else echo '{{"artifacts":[]}}'; fi
else
  cat {self.tmp / "artefacto.zip"}
fi
""")
        (b / "gh").chmod(0o755)
        import zipfile
        with zipfile.ZipFile(self.tmp / "artefacto.zip", "w") as z:
            for f in self.fuente.iterdir():
                z.write(f, f.name)
        self.path = f"{b}:{self.r2['PATH_R2']}:{os.environ['PATH']}"

    def _paso(self, **extra):
        run = next(p["run"] for p in _doc("p10-fuentes")["jobs"]["p12_electorales"]["steps"]
                   if p.get("name") == "Recuperar snapshot EleccionesDB durable y verificar huella")
        env = dict(os.environ, **{k: v for k, v in self.r2.items() if k != "PATH_R2"}, PATH=self.path, PYTHONPATH=str(ROOT / "motor"),  # T-721: envoltorio
                   ELECCIONESDB_SNAPSHOT_SHA256=self.sha, GITHUB_REPOSITORY="o/r", GITHUB_OUTPUT=os.devnull)
        env.update(extra)
        return subprocess.run(["bash", "-eo", "pipefail", "-c", self._t.con_ruta_absoluta(run)], cwd=self.trabajo, env=env,
                              capture_output=True, text=True)

    def _en_r2(self):
        return (Path(self.r2["FAKE_BUCKET"]) / "ci-productos/fijos/ddd-eleccionesdb-snapshot.json").exists()

    def test_1_en_r2_no_mira_actions(self):
        e = {**os.environ, **self.r2, "PATH": f"{self.r2['PATH_R2']}:{os.environ['PATH']}", "GITHUB_OUTPUT": os.devnull}
        r = subprocess.run([sys.executable, str(HERR), "subir", "--fijo", "ddd-eleccionesdb-snapshot", "--dir", str(self.fuente)],
                           env=e, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self._paso()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(self.log.exists(), "no debe consultar Actions")
        self.assertTrue((self.trabajo / "snapshot" / "ddd-eleccionesdb-snapshot.sqlite").is_file())

    def test_2_de_actions_se_valida_y_se_siembra_en_r2(self):
        self.assertFalse(self._en_r2())
        r = self._paso(HAY_ARTEFACTO="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self._en_r2(), "debe sembrarse en R2")
        self.assertIn("artifacts?name=ddd-eleccionesdb-snapshot", self.log.read_text())
        # con otra huella esperada, no se siembra
        shutil.rmtree(Path(self.r2["FAKE_BUCKET"]) / "ci-productos")
        shutil.rmtree(self.trabajo / "snapshot")
        r = self._paso(HAY_ARTEFACTO="1", ELECCIONESDB_SNAPSHOT_SHA256="0" * 64)
        self.assertEqual(r.returncode, 52)
        self.assertFalse(self._en_r2())

    def test_4_en_r2_con_otra_huella_se_vuelve_a_sembrar(self):
        malo = self.tmp / "malo"
        shutil.copytree(self.fuente, malo)
        (malo / "ddd-eleccionesdb-snapshot.sqlite").write_bytes(b"otro")
        e = {**os.environ, **self.r2, "PATH": f"{self.r2['PATH_R2']}:{os.environ['PATH']}", "GITHUB_OUTPUT": os.devnull}
        subprocess.run([sys.executable, str(HERR), "subir", "--fijo", "ddd-eleccionesdb-snapshot", "--dir", str(malo)], env=e, check=True,
                       capture_output=True)
        r = self._paso(HAY_ARTEFACTO="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("se vuelve a sembrar", r.stdout)
        puntero = json.loads((Path(self.r2["FAKE_BUCKET"]) / "ci-productos/fijos/ddd-eleccionesdb-snapshot.json").read_text())
        self.assertEqual(puntero["identidad"], pr.identidad(self.fuente))

    def test_3_en_ninguno_sale_con_51(self):
        r = self._paso()
        self.assertEqual(r.returncode, 51, r.stdout + r.stderr)
        self.assertFalse(self._en_r2())


GH_FALSO = r"""#!PYTHON
# `gh` falso: Actions servido desde GH_ACTIONS/<run>/<nombre>.zip (solo lectura); cada llamada se anota en LLAMADAS.
import fnmatch, hashlib, json, os, sys, zipfile
from pathlib import Path
a = sys.argv[1:]
with open(os.environ["LLAMADAS"], "a") as f:
    f.write("gh " + " ".join(a) + "\n")
base = Path(os.environ["GH_ACTIONS"])
def fila(z):
    run, nombre = z.parent.name, z.stem
    return {"id": int(hashlib.sha256(f"{run}/{nombre}".encode()).hexdigest()[:8], 16) + 1, "name": nombre, "expired": False,
            "digest": "sha256:" + hashlib.sha256(z.read_bytes()).hexdigest(), "size_in_bytes": z.stat().st_size,
            "workflow_run": {"id": int(run)}}
if a[0] == "api":
    ruta = next(x for x in a[1:] if x.startswith("repos/"))
    partes, q = ruta.split("?")[0].split("/"), dict(kv.split("=", 1) for kv in ruta.split("?", 1)[1].split("&")) if "?" in ruta else {}
    if partes[3:5] == ["actions", "runs"] and len(partes) == 6:
        print(json.dumps({"id": int(partes[5]), "status": "completed", "head_sha": "a" * 40})); sys.exit(0)
    if partes[3:5] == ["actions", "runs"] and partes[6:7] == ["artifacts"]:
        fs = [fila(z) for z in sorted(base.glob(partes[5] + "/*.zip")) if "name" not in q or z.stem == q["name"]]
        d = {"total_count": len(fs), "artifacts": fs}
        print(json.dumps([d] if "--slurp" in a else d)); sys.exit(0)
    if partes[3:5] == ["actions", "artifacts"]:
        z = next((z for z in base.glob("*/*.zip") if fila(z)["id"] == int(partes[5])), None)
        if z is None:
            sys.stderr.write("HTTP 404: Not Found\n"); sys.exit(1)
        if partes[6:7] == ["zip"]:
            sys.stdout.buffer.write(z.read_bytes()); sys.exit(0)
        print(json.dumps(fila(z))); sys.exit(0)
if a[:2] == ["run", "download"]:
    if os.environ.get("GH_FALLA"):
        sys.stderr.write("HTTP 500: Internal Server Error\n"); sys.exit(1)
    run, d = a[2], Path(a[a.index("--dir") + 1])
    pats = [a[i + 1] for i, x in enumerate(a) if x == "--pattern"]
    if pats:
        zs = [(z, d / z.stem) for z in sorted(base.glob(run + "/*.zip")) if any(fnmatch.fnmatch(z.stem, p) for p in pats)]
    else:
        zs = [(z, d) for z in base.glob(run + "/" + a[a.index("--name") + 1] + ".zip")]
    if not zs:
        sys.stderr.write("no artifact matches any of the names or patterns provided\n"); sys.exit(1)
    for z, dd in zs:
        dd.mkdir(parents=True, exist_ok=True)
        zipfile.ZipFile(z).extractall(dd)
    sys.exit(0)
sys.stderr.write("gh falso: orden no prevista\n"); sys.exit(3)
"""

PYTHON_FALSO = r"""#!PYTHON
# `python` de los pasos de P70: resolutor, batería, composición y detector simulados (se anotan en LLAMADAS); lo demás, real.
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
def anota(t):
    with open(os.environ["LLAMADAS"], "a") as f:
        f.write(t + "\n")
def ficheros(d):
    return " ".join(sorted(str(x.relative_to(d)) for x in d.rglob("*") if x.is_file()))
if a[:1] == ["motor/herramientas/p70_resolver.py"]:
    print(os.environ["RUN_P10"]); sys.exit(0)
if a[:1] == ["motor/herramientas/bateria_motor.py"]:
    anota("bateria " + " ".join(a[1:]) + " | " + ficheros(Path(a[a.index("--paquete") + 1]))); sys.exit(0)
if a[:1] == ["motor/herramientas/composicion_m06.py"]:
    fs = ficheros(Path(a[a.index("--origen") + 1]))
    anota("composicion " + fs); print("no recuperados: -" if fs else "no recuperados: t1"); sys.exit(0)
if a[:2] == ["-m", "herramientas.detectar_producto_electoral_huerfano"]:
    out = Path(a[a.index("--output") + 1])
    out.write_text(json.dumps({"status": "CANDIDATES", "candidates": [{"run_id": int(os.environ["RUN_M08"])}]} if a[2] == "scan"
                              else {"status": "NO_RECOVERY", "reason": "prueba"}))
    sys.exit(0)
os.execv(sys.executable, [sys.executable, *a])
"""


class P70LeeDeR2(unittest.TestCase):
    """Revisión de #1205@c7b6072: los pasos reales de P70 (P71 paquete de fuentes, P72 inventario y acreditación, composición M06)
    leen de R2 con la identidad; un run anterior a T-598b, de Actions por el envoltorio de T-721, también sin claves de R2. Y la rama
    «completa» de P40 (un run que no es de campaña) baja por el envoltorio. CLI `aws` simulada, `gh` falso, sin red."""
    RUN = "777"
    SIN_CLAVES = {"AWS_ACCESS_KEY_ID": "", "AWS_SECRET_ACCESS_KEY": ""}
    _paso = PasosRealesBajoPipefail._paso
    _ejecutar = PasosRealesBajoPipefail._ejecutar

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        b = self.tmp / "bin"
        b.mkdir()
        for nombre, cuerpo in (("aws", FAKE_AWS), ("gh", GH_FALSO.replace("PYTHON", sys.executable, 1)),
                               ("python", PYTHON_FALSO.replace("PYTHON", sys.executable, 1)), ("python3", f'#!/bin/sh\nexec {sys.executable} "$@"\n')):
            (b / nombre).write_text(cuerpo, encoding="utf-8")
            (b / nombre).chmod(0o755)
        for d in ("bucket", "actions", "rt", "w"):
            (self.tmp / d).mkdir()
        self.bucket, self.actions, self.w = self.tmp / "bucket", self.tmp / "actions", self.tmp / "w"
        self.llamadas = self.tmp / "llamadas"
        self.llamadas.write_text("")
        self.salida = self.tmp / "out"
        self.env = dict(os.environ, PATH=f"{b}:{os.environ['PATH']}", FAKE_BUCKET=str(self.bucket), AWS_ACCESS_KEY_ID="k",
                        AWS_SECRET_ACCESS_KEY="s", R2_ACCOUNT_ID="a", R2_BUCKET="b", GITHUB_RUN_ID="1", GITHUB_OUTPUT=str(self.salida),
                        GH_ACTIONS=str(self.actions), LLAMADAS=str(self.llamadas), GITHUB_REPOSITORY="o/r", GH_TOKEN="x",
                        RUNNER_TEMP=str(self.tmp / "rt"), PYTHONPATH=str(ROOT / "motor"))
        self.env.pop("GITHUB_STEP_SUMMARY", None)

    def _producto(self, nombre, ficheros):
        d = self.tmp / "prod" / nombre
        for k, v in ficheros.items():
            (d / k).parent.mkdir(parents=True, exist_ok=True)
            (d / k).write_text(v)
        return d

    def _a_r2(self, run, nombre, d):
        env = dict(self.env, GITHUB_RUN_ID=str(run), GITHUB_OUTPUT=os.devnull)
        r = subprocess.run([sys.executable, str(HERR), "subir", "--nombre", nombre, "--dir", str(d)], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return pr.identidad(d)

    def _a_actions(self, run, nombre, d):
        import hashlib
        import zipfile
        z = self.actions / str(run) / f"{nombre}.zip"
        z.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z, "w") as zf:
            for f in sorted(d.rglob("*")):
                if f.is_file():
                    zf.write(f, f.relative_to(d).as_posix())
        return hashlib.sha256(z.read_bytes()).hexdigest()

    def _ll(self):
        return self.llamadas.read_text()

    # ---- P71: paquete de fuentes de un territorio
    def _p71(self, identidad_recibo, extra=None):
        nombre = f"ddd-source-package-aut99-2025-{self.RUN}"
        rec = self.w / "motor/territorios/aut99/evidencia/fuentes_territoriales/2025/abc" / self.RUN / "receipt.json"
        rec.parent.mkdir(parents=True, exist_ok=True)
        rec.write_text(json.dumps({"artifact_name": nombre, "artifact_sha256": identidad_recibo}))
        paso = self._paso("p70-archivo", "archivar_p10", "Paquete P10 de la fuente y archivado por package_sha256")
        return self._ejecutar(paso, {"TERRITORIOS": "aut99", "RUN_P10": self.RUN, **(extra or {})}, self.w)

    def test_p71_paquete_de_r2_con_la_identidad_del_recibo(self):
        d = self._producto("pkg", {"manifest.json": "{}", "datos/a.csv": "x"})
        r = self._p71(self._a_r2(self.RUN, f"ddd-source-package-aut99-2025-{self.RUN}", d))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"bateria archivar-p10 aut99 --paquete {self.tmp}/rt/paquete/ddd-source-package-aut99-2025-{self.RUN} --run {self.RUN}"
                      " --out bateria | datos/a.csv manifest.json", self._ll())
        self.assertNotIn("gh ", self._ll())

    def test_p71_run_anterior_sin_claves_de_actions_por_el_envoltorio(self):
        d = self._producto("pkg", {"manifest.json": "{}"})
        r = self._p71(self._a_actions(self.RUN, f"ddd-source-package-aut99-2025-{self.RUN}", d), self.SIN_CLAVES)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("/zip", self._ll())  # descargar_zip de T-721 (verificar_bytes_paquete), no `gh run download`
        self.assertNotIn("gh run download", self._ll())
        self.assertIn("| manifest.json", self._ll())

    def test_p71_identidad_distinta_o_ausente_para_sin_archivar(self):
        d = self._producto("pkg", {"manifest.json": "{}"})
        self._a_r2(self.RUN, f"ddd-source-package-aut99-2025-{self.RUN}", d)
        r = self._p71("0" * 64)
        self.assertEqual(r.returncode, 45, r.stdout + r.stderr)
        shutil.rmtree(self.bucket / "ci-productos")
        r = self._p71("0" * 64)
        self.assertEqual(r.returncode, 44, r.stdout + r.stderr)
        self.assertNotIn("bateria", self._ll())

    # ---- P72: inventario y acreditación del producto electoral
    def _electoral(self, destino):
        run = self.RUN
        prods = {f"ddd-state-{run}-M08": {"m08/x.txt": "m08"},
                 f"ddd-audit-electoral-{run}": {"production_status.json": "{}"},
                 f"ddd-electoral-application-report-{run}": {
                     "report.json": json.dumps({"status": "SUCCESS", "territory_id": "t1", "workflow_run_id": int(run)}),
                     "validacion_paquete_electoral.json": json.dumps({"decision": "READY_PACKAGE", "territory_id": "t1", "edition": "2025"})}}
        return {n: (self._a_r2 if destino == "r2" else self._a_actions)(run, n, self._producto(n, fs)) for n, fs in prods.items()}

    def _acreditar(self, ids, extra=None):
        paso = self._paso("p70-archivo", "acreditar", "Verificar run, SHA, artefactos y reporte de incorporación")
        fin = '[[ -n "$audit_status" ]] || { echo "::error::Falta production_status.json de la auditoría electoral"; exit 45; }'
        run = str(paso["run"])
        paso = {**paso, "run": run[: run.index(fin) + len(fin)] + "\necho ACREDITADO\n"}  # hasta la auditoría: lo que toca T-598b
        env = {"TERRITORY_ID": "t1", "EDITION": "2025", "SOURCE_RUN_ID": self.RUN, "ARTIFACT_NAME": f"ddd-state-{self.RUN}-M08",
               "EXPECTED_DIGEST": "sha256:" + ids[f"ddd-state-{self.RUN}-M08"], "SOURCE_COMMIT": "a" * 40, **(extra or {})}
        return self._ejecutar(paso, env, self.w)

    def test_p72_acreditar_run_posterior_desde_r2(self):
        r = self._acreditar(self._electoral("r2"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ACREDITADO", r.stdout)
        self.assertNotIn("/zip", self._ll())
        self.assertNotIn("gh run download", self._ll())
        for n in ("M08", "ddd-audit-electoral", "ddd-electoral-application-report"):  # cada producto por su nombre (T-695)
            self.assertIn(n, " ".join(l for l in self._ll().splitlines() if "artifacts?name=" in l))

    def test_p72_acreditar_run_anterior_sin_claves_por_el_envoltorio(self):
        r = self._acreditar(self._electoral("actions"), self.SIN_CLAVES)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("P72_SIN_R2", r.stdout)
        self.assertIn("/zip", self._ll())
        self.assertNotIn("gh run download", self._ll())

    def test_p72_acreditar_falla_cerrado(self):
        ids = self._electoral("r2")
        r = self._acreditar(ids, self.SIN_CLAVES)  # sin claves no se ve el run posterior: M08 ausente, como antes
        self.assertEqual(r.returncode, 43, r.stdout + r.stderr)
        r = self._acreditar({**ids, f"ddd-state-{self.RUN}-M08": "0" * 64})  # otra identidad del M08
        self.assertEqual(r.returncode, 43, r.stdout + r.stderr)
        self.assertNotIn("ACREDITADO", r.stdout)

    def _detectar(self, extra=None):
        paso = self._paso("p70-archivo", "resolver_producto", "Resolver y acreditar candidato huérfano")
        return self._ejecutar(paso, {"TERRITORY_ID": "t1", "EDITION": "2025", "RUN_M08": self.RUN, **(extra or {})}, self.w)

    def test_p72_detectar_ve_el_run_posterior_en_r2(self):
        from herramientas import detectar_producto_electoral_huerfano as det
        ids = self._electoral("r2")
        r = self._detectar()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        ev = self.w / ".ddd-orphan-recovery/evidence" / self.RUN
        for f in ("artifacts.initial.json", "artifacts.confirm.json"):
            inv = json.loads((ev / f).read_text())
            filas = det._complete_artifact_inventory(inv, label=f)  # ids enteros y únicos; total_count cuadra
            self.assertEqual(sorted(x["name"] for x in filas), sorted(ids))
            for n, ident in ids.items():
                self.assertEqual([det._digest(x["digest"]) for x in det._artifact_rows(inv, n)], [ident])
        self.assertTrue((ev / "audit/production_status.json").is_file())
        self.assertTrue((ev / "report/report.json").is_file())
        self.assertNotIn("/zip", self._ll())

    def test_p72_detectar_sin_claves(self):
        ids = self._electoral("actions")  # run anterior: Actions por el envoltorio
        r = self._detectar(self.SIN_CLAVES)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("P72_SIN_R2", r.stdout)
        ev = self.w / ".ddd-orphan-recovery/evidence" / self.RUN
        self.assertEqual(sorted(x["name"] for x in json.loads((ev / "artifacts.initial.json").read_text())["artifacts"]), sorted(ids))
        self.assertTrue((ev / "report/report.json").is_file())
        self.assertIn("/zip", self._ll())
        self.assertNotIn("gh run download", self._ll())

    # ---- P72: composición M06
    def _composicion(self, extra=None):
        run = str(self._paso("p70-archivo", "extraer_m06", "Extraer y registrar")["run"])
        bloque = _bloque(run, 'mkdir -p trabajo; salida=""', "\ndone")
        (self.w / "candidatos.txt").write_text(f"{self.RUN} t1\n")
        (self.w / "runs_unicos.txt").write_text(f"{self.RUN}\n")
        return self._ejecutar({"run": f'sel=t1\n{bloque}\necho "$salida"'}, extra or {}, self.w)

    def test_composicion_m06_de_r2_y_de_actions_sin_claves(self):
        m06 = self._producto("m06", {"t1_m06_distritos.geojson.zip": "z"})
        self._a_r2(self.RUN, f"ddd-state-{self.RUN}-M06", m06)
        r = self._composicion()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("composicion t1_m06_distritos.geojson.zip", self._ll())
        self.assertNotIn("gh ", self._ll())
        shutil.rmtree(self.bucket / "ci-productos")
        self._a_actions(self.RUN, f"ddd-state-{self.RUN}-M06", m06)
        self.llamadas.write_text("")
        r = self._composicion(self.SIN_CLAVES)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("composicion t1_m06_distritos.geojson.zip", self._ll())
        self.assertIn("/zip", self._ll())

    # ---- P40, rama «completa»
    def test_p40_completa_por_el_envoltorio(self):
        run = next(p["run"] for j in _doc("p40-publicacion")["jobs"].values() for p in j.get("steps") or []
                   if "descargar_run.sh <<'SH'" in str(p.get("run", "")))
        fn = _bloque(run, "bajar_patrones() {", "\n  (( hay ))\n}")
        self._a_actions(9, "ddd-audit-9", self._producto("a9", {"a.json": "{}"}))
        for llamada, extra, rc in (('--pattern "ddd-audit-9*" --pattern "ddd-decision-9*"', {}, 0),  # uno trae algo: vale
                                   ('--pattern "ddd-nada-*"', {}, 1),                                   # ninguno: falla
                                   ('--pattern "ddd-audit-9*"', {"GH_FALLA": "1"}, 42)):                # otro error: su código
            with self.subTest(llamada=llamada, extra=extra):
                self.llamadas.write_text("")
                r = self._ejecutar({"run": f'run=9; root=r\n{fn}\nrc=0; bajar_patrones {llamada} || rc=$?\necho "rc=$rc"'}, extra, self.w)
                self.assertIn(f"rc={rc}", r.stdout, r.stderr)
                self.assertTrue(all("--pattern" in l for l in self._ll().splitlines() if "run download" in l))
        self.assertTrue((self.w / "r" / "ddd-audit-9" / "a.json").is_file())
        self.assertEqual(run.count("gh run download"), 1 + run.count("(como `gh run download` con varios)"))  # solo la de campaña (T-733)


if __name__ == "__main__":
    unittest.main()
