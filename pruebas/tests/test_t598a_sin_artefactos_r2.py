# -*- coding: utf-8 -*-
"""T-598a (D-233, D-242): P40, P50, P70 y P80 no suben ni bajan artefactos de Actions; su producto va a R2 con sha256.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2 · FECHA: 2026-12-02 · ESTADO: candidato
ANTERIOR: archivo/legacy/tests/test_t598a_sin_artefactos_r2_v1.0.1_20261202.py
ANTERIOR (1.0.0): archivo/legacy/tests/test_t598a_sin_artefactos_r2_v1.0.0_20261201.py
CAMBIOS 1.0.2 (T-678b): la exclusión de los pasos `informe-zenodo` se limita a P50 y a los jobs `zenodo` y `registrar_doi`; en otro workflow o job un paso así sigue bajo los controles.
CAMBIOS: 1.0.1 (T-678): los dos pasos R2 de P50 1.5.0 (`informe-zenodo`: lo sube `zenodo`, lo baja `registrar_doi`) son posteriores a T-598a y no tienen paso de artefacto «de antes»: `pasos_r2` los deja fuera y un test aparte comprueba sus credenciales.
CAMBIOS 1.0.0: fichero nuevo.
MOTIVO: falla si alguno de los cuatro workflows vuelve a usar `upload-artifact` (P50 y P80, tampoco `download-artifact`: sus traspasos entre
jobs van por R2), si un paso de R2 usa otras credenciales que las del repositorio, si las pone en el job en vez de en el paso, o si la
herramienta `producto_ci_r2.py` deja de verificar el sha256. La herramienta se prueba con una CLI `aws` simulada (un directorio hace de
bucket); los pasos reales se ejecutan bajo `bash -eo pipefail` (rc 0 y fallo).
"""
from __future__ import annotations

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
WF = ROOT / ".github" / "workflows"
HERR = ROOT / "motor/herramientas" / "producto_ci_r2.py"
CUATRO = ("p40-publicacion", "p50-publicacion-academica", "p70-archivo", "p80-verificacion-motor")
SIN_DESCARGA = ("p50-publicacion-academica", "p80-verificacion-motor")
ENV_R2 = {
    "AWS_ACCESS_KEY_ID": "${{ secrets.R2_ACCESS_KEY_ID }}",
    "AWS_SECRET_ACCESS_KEY": "${{ secrets.R2_SECRET_ACCESS_KEY }}",
    "AWS_DEFAULT_REGION": "auto",
    "R2_ACCOUNT_ID": "${{ vars.R2_ACCOUNT_ID }}",
    "R2_BUCKET": "${{ vars.R2_BUCKET }}",
}

# `aws` simulada: un directorio ($FAKE_BUCKET) hace de bucket; guarda los metadatos aparte.
FAKE_AWS = r'''#!/usr/bin/env python3
import json, os, sys, shutil
from pathlib import Path
b = Path(os.environ["FAKE_BUCKET"]); a = sys.argv[1:]
def local(k): return b / k
if a[:2] == ["s3", "cp"]:
    src, dst = a[2], a[3]
    meta = next((x.split("=", 1)[1] for x in a if x.startswith("sha256=")), None)
    if dst.startswith("s3://"):
        k = dst.split("/", 3)[3]; p = local(k); p.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, p)
        if meta: Path(str(p) + ".meta").write_text(meta)
    else:
        k = src.split("/", 3)[3]
        if not local(k).exists(): sys.stderr.write("An error occurred (404) when calling: Not Found\n"); sys.exit(1)
        shutil.copyfile(local(k), dst)
elif a[:2] == ["s3api", "head-object"]:
    k = a[a.index("--key") + 1]; p = local(k)
    if not p.exists(): sys.exit(254)
    m = Path(str(p) + ".meta")
    print(json.dumps({"ContentLength": p.stat().st_size, "Metadata": {"sha256": m.read_text()} if m.exists() else {}}))
elif a[:2] == ["s3api", "list-objects-v2"]:
    pre = a[a.index("--prefix") + 1]
    ks = sorted(str(p.relative_to(b)) for p in b.rglob("*") if p.is_file() and str(p.relative_to(b)).startswith(pre))
    print(json.dumps(ks or None))
else:
    sys.exit(3)
'''


def pasos_r2(doc):
    for jn, job in (doc.get("jobs") or {}).items():
        for p in job.get("steps") or []:
            run = str(p.get("run", ""))
            if "producto_ci_r2.py" not in run:
                continue
            if doc.get("name") == "P50 Publicación académica" and jn in ("zenodo", "registrar_doi") and "--nombre informe-zenodo" in run:
                continue  # T-678: posteriores a T-598a; los comprueba su test aparte
            yield jn, job, p


def usa_artefactos(doc, prefijo):
    return [(jn, p.get("name", p["uses"])) for jn, job in (doc.get("jobs") or {}).items()
            for p in job.get("steps") or [] if str(p.get("uses", "")).startswith(prefijo)]


class SinArtefactosDeActions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.textos = {n: (WF / f"{n}.yml").read_text(encoding="utf-8") for n in CUATRO}
        cls.docs = {n: yaml.safe_load(t) for n, t in cls.textos.items()}

    def test_ninguno_sube_artefactos(self):
        for n in CUATRO:
            self.assertEqual([], usa_artefactos(self.docs[n], "actions/upload-artifact"), n)
            self.assertNotIn("upload-artifact", self.textos[n], n)  # ni en comentarios: no vuelve sin que lo vea el test

    def test_p50_y_p80_tampoco_bajan_artefactos(self):
        for n in SIN_DESCARGA:
            self.assertEqual([], usa_artefactos(self.docs[n], "actions/download-artifact"), n)

    def test_control_negativo_detecta_una_subida(self):
        d = yaml.safe_load(self.textos["p80-verificacion-motor"])
        d["jobs"]["bateria"]["steps"].append({"uses": "actions/upload-artifact@" + "0" * 40, "with": {"name": "x"}})
        self.assertEqual([("bateria", "actions/upload-artifact@" + "0" * 40)], usa_artefactos(d, "actions/upload-artifact"))

    def test_pasos_de_r2_con_las_credenciales_del_repositorio_en_el_paso(self):
        total = 0
        for n in CUATRO:
            for jn, job, p in pasos_r2(self.docs[n]):
                total += 1
                etiqueta = f"{n}:{jn}:{p.get('name')}"
                extra = {"MATRIZ": "${{ needs.plan.outputs.matriz }}"} if p.get("name") == "Recibir las competiciones desde R2" else {}
                self.assertEqual({**ENV_R2, **extra}, p.get("env"), etiqueta)  # solo repositorio: sin entornos ni secretos nuevos, sin respaldo cruzado
                self.assertEqual("bash", p.get("shell"), etiqueta)
                self.assertIn(f"--flujo {n.split('-')[0]} ", p["run"], etiqueta)
        self.assertEqual(14, total)  # P40 1 · P50 4 · P70 5 · P80 4: se fija para que no desaparezca ninguno

    def test_cada_traspaso_se_baja_de_lo_que_otro_job_sube(self):
        p50, p80 = self.docs["p50-publicacion-academica"], self.docs["p80-verificacion-motor"]
        subidos = {n: [p["run"] for _, _, p in pasos_r2(d) if " subir " in p["run"]] for n, d in (("p50", p50), ("p80", p80))}
        for nombre in ("plan", "lote-prueba"):
            self.assertTrue(any(f"--nombre {nombre} " in r for r in subidos["p50"]), nombre)
        self.assertTrue(any('--nombre "competicion/$T"' in r for r in subidos["p80"]))
        bajan = [p["run"] for _, _, p in pasos_r2(p80) if " bajar " in p["run"]]
        self.assertEqual(1, len(bajan))
        self.assertIn("bajar --flujo p80 --carpeta competicion --destino .", bajan[0])
        self.assertIn("--minimo \"$(jq '.include | length' <<<\"$MATRIZ\")\"", bajan[0])  # el lote completo, no el que haya

    def test_deshacer_cubre_todos_los_pasos_de_r2_y_solo_ellos(self):
        from tests import _t598a  # el cargador de los tests de equivalencia oculta estos pasos: aquí se comprueba que no esconde otros
        for n in CUATRO:
            reales = {(jn, p["name"]) for jn, _, p in pasos_r2(self.docs[n])}
            self.assertEqual({(k[1], k[2]) for k in _t598a.ANTES if k[0] == n}, reales, n)
            antes = _t598a.deshacer(n, self.docs[n])
            self.assertEqual([], list(pasos_r2(antes)), n)
            self.assertTrue(usa_artefactos(antes, "actions/upload-artifact"), n)

    def test_pasos_de_r2_del_registro_del_doi_t678(self):
        pasos = [(jn, p) for jn, job in self.docs["p50-publicacion-academica"]["jobs"].items() for p in job.get("steps") or []
                 if "informe-zenodo" in str(p.get("run", ""))]
        self.assertEqual(["registrar_doi", "zenodo"], sorted(jn for jn, _ in pasos))
        for jn, p in pasos:
            self.assertEqual(ENV_R2, p.get("env"), jn)  # solo credenciales del repositorio, como el resto
            self.assertEqual("bash", p.get("shell"), jn)

    def test_el_paso_de_la_poda_apunta_a_r2(self):
        run = next(p["run"] for _, _, p in pasos_r2(self.docs["p70-archivo"]) if "poda-r2-informe" in p["run"])
        self.assertIn("motor/orchestracion/archivo_r2.json", run)
        self.assertIn("PODA_SIN_REGISTRAR", self.textos["p70-archivo"])
        self.assertNotIn("del artefacto poda-r2-informe", self.textos["p70-archivo"])

    def test_cabeceras_versionadas_con_copia_en_legacy(self):
        for n in CUATRO:
            m = re.search(r"^# ANTERIOR: (archivo/legacy/workflows/\S+)$", self.textos[n], re.M)
            self.assertTrue(m, n)
            self.assertIn("T-598a", self.textos[n])


class ProductoCiR2(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "bin").mkdir()
        fake = self.tmp / "bin" / "aws"
        fake.write_text(FAKE_AWS, encoding="utf-8")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        (self.tmp / "bucket").mkdir()
        self.env = dict(os.environ, PATH=f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}", FAKE_BUCKET=str(self.tmp / "bucket"),
                        AWS_ACCESS_KEY_ID="k", AWS_SECRET_ACCESS_KEY="s", R2_ACCOUNT_ID="cuenta", R2_BUCKET="cubo",
                        GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="1")
        self.env.pop("GITHUB_STEP_SUMMARY", None)
        self.origen = self.tmp / "origen"
        (self.origen / "bateria" / "entradas").mkdir(parents=True)
        (self.origen / "bateria" / "entradas" / "A.json").write_text('{"a": 1}', encoding="utf-8")
        (self.origen / ".oculta").mkdir()
        (self.origen / ".oculta" / "x.txt").write_text("oculto", encoding="utf-8")

    def correr(self, *args, cwd=None, env=None):
        return subprocess.run([sys.executable, str(HERR), *args], cwd=cwd or self.origen, env=env or self.env, capture_output=True, text=True)

    def test_sube_con_sha256_y_baja_verificado_incluidos_ocultos(self):
        r = self.correr("subir", "--flujo", "p80", "--nombre", "uno", "bateria/entradas/A.json", ".oculta")
        self.assertEqual(0, r.returncode, r.stderr)
        m = re.search(r"PRODUCTO_R2 clave=(\S+) sha256=([0-9a-f]{64}) bytes=(\d+) ficheros=2", r.stdout)
        self.assertTrue(m, r.stdout)
        self.assertEqual("ci-productos/p80/123/uno.tar.gz", m.group(1))
        sidecar = (self.tmp / "bucket" / f"{m.group(1)}.sha256").read_text()
        self.assertTrue(sidecar.startswith(m.group(2)))
        destino = self.tmp / "destino"
        r = self.correr("bajar", "--flujo", "p80", "--nombre", "uno", "--destino", str(destino), "--sha256", m.group(2))
        self.assertEqual(0, r.returncode, r.stderr)
        self.assertEqual("oculto", (destino / ".oculta" / "x.txt").read_text())

    def test_sha256_que_no_coincide_para_con_45(self):
        self.assertEqual(0, self.correr("subir", "--flujo", "p50", "--nombre", "plan", ".oculta").returncode)
        r = self.correr("bajar", "--flujo", "p50", "--nombre", "plan", "--destino", str(self.tmp / "d"), "--sha256", "0" * 64)
        self.assertEqual(45, r.returncode)
        self.assertFalse((self.tmp / "d").exists())
        # el objeto alterado en R2 tampoco pasa aunque nadie pida un sha concreto
        obj = self.tmp / "bucket" / "ci-productos" / "p50" / "123" / "plan.tar.gz"
        obj.write_bytes(obj.read_bytes() + b"x")
        r = self.correr("bajar", "--flujo", "p50", "--nombre", "plan", "--destino", str(self.tmp / "d"))
        self.assertEqual(45, r.returncode)

    def test_carpeta_de_una_matriz_baja_todos_y_exige_el_minimo(self):
        for t in ("nac42", "nac01"):
            self.assertEqual(0, self.correr("subir", "--flujo", "p80", "--nombre", f"competicion/{t}", "bateria").returncode)
        r = self.correr("bajar", "--flujo", "p80", "--carpeta", "competicion", "--destino", str(self.tmp / "m"), "--minimo", "2")
        self.assertEqual(0, r.returncode, r.stderr)
        self.assertEqual(2, r.stdout.count("PRODUCTO_R2_RECIBIDO"))
        self.assertEqual(1, self.correr("bajar", "--flujo", "p80", "--carpeta", "competicion", "--minimo", "3", "--destino", str(self.tmp / "m2")).returncode)

    def test_un_reintento_encuentra_lo_que_subio_el_intento_anterior(self):
        # «Re-run failed jobs»: el job que recibe corre en el intento 2 y lo subido en el 1 sigue valiendo (con el intento en la clave, no)
        e1, e2 = dict(self.env, GITHUB_RUN_ATTEMPT="1"), dict(self.env, GITHUB_RUN_ATTEMPT="2")
        self.assertEqual(0, self.correr("subir", "--flujo", "p50", "--nombre", "plan", ".oculta", env=e1).returncode)
        r = self.correr("bajar", "--flujo", "p50", "--nombre", "plan", "--destino", str(self.tmp / "p"), env=e2)
        self.assertEqual(0, r.returncode, r.stderr)
        self.assertEqual(0, self.correr("subir", "--flujo", "p80", "--nombre", "competicion/a", "bateria", env=e1).returncode)
        self.assertEqual(0, self.correr("subir", "--flujo", "p80", "--nombre", "competicion/b", "bateria", env=e2).returncode)
        r = self.correr("bajar", "--flujo", "p80", "--carpeta", "competicion", "--minimo", "2", "--destino", str(self.tmp / "m"), env=e2)
        self.assertEqual(0, r.returncode, r.stderr)
        self.assertEqual(2, r.stdout.count("PRODUCTO_R2_RECIBIDO"))

    def test_vacio_segun_modo(self):
        a = ("subir", "--flujo", "p70", "--nombre", "nada", "no_existe.json")
        self.assertEqual(0, self.correr(*a).returncode)
        self.assertIn("::warning::PRODUCTO_VACIO", self.correr(*a).stdout)
        self.assertEqual(0, self.correr(*a[:-1], "--si-vacio", "ignorar", a[-1]).returncode)
        self.assertEqual(1, self.correr(*a[:-1], "--si-vacio", "error", a[-1]).returncode)

    def test_sin_claves_de_r2_falla_con_mensaje(self):
        env = {k: v for k, v in self.env.items() if k != "R2_BUCKET"}
        r = self.correr("subir", "--flujo", "p40", "--nombre", "x", ".oculta", env=env)
        self.assertEqual(2, r.returncode)
        self.assertIn("PRODUCTO_SIN_CLAVES_R2", r.stderr)

    def test_rutas_y_nombres_peligrosos_se_rechazan(self):
        self.assertEqual(2, self.correr("subir", "--flujo", "p40", "--nombre", "../x", ".oculta").returncode)
        (self.tmp / "fuera.txt").write_text("fuera", encoding="utf-8")
        self.assertEqual(2, self.correr("subir", "--flujo", "p40", "--nombre", "x", "--base", str(self.origen), "../fuera.txt").returncode)

    def test_pasos_reales_bajo_bash_eo_pipefail(self):
        doc = yaml.safe_load((WF / "p80-verificacion-motor.yml").read_text(encoding="utf-8"))
        run = next(p["run"] for _, _, p in pasos_r2(doc) if "competicion/$T" in p["run"]).replace("motor/herramientas/producto_ci_r2.py", str(HERR))
        (self.origen / "bateria" / "competicion" / "nac42").mkdir(parents=True)
        (self.origen / "bateria" / "competicion" / "nac42" / "RESULTADO.json").write_text("{}", encoding="utf-8")
        (self.origen / "bateria" / "entradas" / "nac42").mkdir()
        (self.origen / "bateria" / "entradas" / "nac42" / "ENTRADAS.json").write_text("{}", encoding="utf-8")
        ok = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=self.origen, env=dict(self.env, T="nac42"), capture_output=True, text=True)
        self.assertEqual(0, ok.returncode, ok.stderr)
        self.assertIn("clave=ci-productos/p80/123/competicion/nac42.tar.gz", ok.stdout)
        self.assertIn("ficheros=2", ok.stdout)  # RESULTADO.json y ENTRADAS.json
        sin = {k: v for k, v in self.env.items() if k != "AWS_ACCESS_KEY_ID"} | {"T": "nac42", "AWS_ACCESS_KEY_ID": ""}
        mal = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=self.origen, env=sin, capture_output=True, text=True)
        self.assertNotEqual(0, mal.returncode)


if __name__ == "__main__":
    unittest.main()
