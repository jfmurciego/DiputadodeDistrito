#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del verificador de blobs del registro del visor (M-A6-10)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `verificar_blobs_registro.py` pide `git/blobs/<sha>` de cada producto del registro y lo compara con el registro, sin escribir: detecta un blob ausente
  (404) o alterado (sha1 de git o sha256 distintos), no da por bueno lo que no pudo comprobar (cuota, 5xx, red) y valida el registro sin red. API de GitHub simulada.
VALORES ESPERADOS: los ids de git salen de `git hash-object` («hello world\\n» = 3b18e512…, «hola\\n» = 5c1b1494…, vacío = e69de29b…) y los sha256 de `sha256sum`;
  la forma de la respuesta (`sha`, `size`, `encoding`, `content` en base64 con saltos de línea) es la de la API REST de blobs de git.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import verificar_blobs_registro as vb  # noqa: E402

REPO = "propietario-ficticio/repositorio-ficticio"
GIT_HELLO, SHA_HELLO = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad", "a948904f2f0f479b8f8197694b30184b0d2ed1c1cd2a1ec0fb85d299a192a447"  # «hello world\n»
GIT_HOLA, SHA_HOLA = "5c1b14949828006ed75a3e8858957f86a2f7e2eb", "133ee989293f92736301280c6f14c89d521200c17dcdcecca30cd20705332d44"    # «hola\n»
GIT_VACIO, SHA_VACIO = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"   # vacío
RE_URL = re.compile(rf"^https://api\.github\.com/repos/{REPO}/git/blobs/([0-9a-f]{{40}})$")


def producto(i: str, blob: str, sha: str, repo: str = REPO) -> dict:
    return {"id": i, "asset_type": "territorial_product", "kind": "canonical_m06", "repository": repo, "blob_sha": blob, "sha256": sha,
            "immutable_location": f"github-git-blob://{repo}/{blob}"}


REGISTRO_OK = [producto("m06-nac01-1", GIT_HELLO, SHA_HELLO), producto("m08-nac01-1", GIT_HOLA, SHA_HOLA), producto("m06-nac02-1", GIT_VACIO, SHA_VACIO)]


class ApiFalsa:
    """La API de blobs de git de GitHub: `servidos[sha]` = contenido que entrega (puede no ser el que dice el sha); `forzados[sha]` = estados previos."""

    def __init__(self, servidos: dict[str, bytes], forzados: dict[str, list] | None = None):
        self.servidos, self.forzados, self.llamadas = dict(servidos), {k: list(v) for k, v in (forzados or {}).items()}, []

    def __call__(self, url, cabeceras):
        self.llamadas.append((url, dict(cabeceras)))
        sha = RE_URL.match(url).group(1)
        if self.forzados.get(sha):
            e = self.forzados[sha].pop(0)
            if isinstance(e, Exception):
                raise e
            if e != 200:
                return e, json.dumps({"message": "x"}).encode()
        if sha not in self.servidos:
            return 404, json.dumps({"message": "Not Found"}).encode()
        c = self.servidos[sha]
        return 200, json.dumps({"sha": sha, "size": len(c), "encoding": "base64", "content": base64.encodebytes(c).decode("ascii")}).encode()


BUENOS = {GIT_HELLO: b"hello world\n", GIT_HOLA: b"hola\n", GIT_VACIO: b""}


class Base(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.td, ignore_errors=True))
        self.informe = self.td / "informe.json"
        p = mock.patch.dict(os.environ, {"GH_TOKEN": "ghp_TOKEN_FICTICIO"})
        p.start()
        self.addCleanup(p.stop)

    def registro(self, productos) -> Path:
        ruta = self.td / "registro.json"
        ruta.write_text(json.dumps({"schema": "ddd.viewer-publication-registry/2.0", "products": productos, "ensembles": []}), encoding="utf-8")
        return ruta

    def correr(self, api, productos=REGISTRO_OK, extra=()):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = vb.main(["--registro", str(self.registro(productos)), "--informe", str(self.informe), *extra], http_get=api, dormir=lambda s: None)
        informe = json.loads(self.informe.read_text(encoding="utf-8")) if self.informe.exists() else None
        return rc, out.getvalue() + err.getvalue(), informe


class Veredicto(Base):
    def test_ids_de_git_de_los_vectores_conocidos(self):
        self.assertEqual([vb.sha1_git(b"hello world\n"), vb.sha1_git(b"hola\n"), vb.sha1_git(b"")], [GIT_HELLO, GIT_HOLA, GIT_VACIO])

    def test_todos_los_blobs_correctos_sale_0(self):
        api = ApiFalsa(BUENOS)
        rc, out, r = self.correr(api)
        self.assertEqual((rc, r["ok"], r["comprobados"], r["ausentes"], r["alterados"]), (0, 3, 3, [], []))
        self.assertEqual(len(api.llamadas), 3)

    def test_blob_ausente_sale_1(self):
        rc, out, r = self.correr(ApiFalsa({k: v for k, v in BUENOS.items() if k != GIT_HOLA}))
        self.assertEqual((rc, [f["id"] for f in r["ausentes"]], r["ok"]), (1, ["m08-nac01-1"], 2))
        self.assertIn(f"::error::BLOB_AUSENTE m08-nac01-1: {REPO} no tiene el blob {GIT_HOLA}", out)

    def test_contenido_alterado_sale_1(self):
        servidos = {**BUENOS, GIT_HELLO: b"hello w0rld\n"}  # un byte distinto bajo el mismo blob_sha
        rc, out, r = self.correr(ApiFalsa(servidos))
        self.assertEqual((rc, [f["id"] for f in r["alterados"]]), (1, ["m06-nac01-1"]))
        self.assertIn("sha1 de git d6f4940198e6ed3380aea35a6609e3ebdf955e91 != blob_sha", r["alterados"][0]["motivo"])
        self.assertIn("::error::BLOB_ALTERADO m06-nac01-1", out)

    def test_sha256_del_registro_equivocado_con_el_blob_intacto_sale_1(self):
        productos = [producto("m06-nac01-1", GIT_HELLO, SHA_HOLA)]  # el blob es el bueno; el registro anota el sha256 de otro contenido
        rc, _, r = self.correr(ApiFalsa(BUENOS), productos)
        self.assertEqual(rc, 1)
        self.assertIn(f"sha256 {SHA_HELLO} != registro {SHA_HOLA}", r["alterados"][0]["motivo"])
        self.assertNotIn("sha1 de git", r["alterados"][0]["motivo"])

    def test_el_id_de_git_se_comprueba_aunque_el_sha256_coincida(self):
        productos = [producto("m06-nac01-1", GIT_HOLA, SHA_HELLO)]  # sha256 de «hello world», blob_sha de «hola»
        rc, _, r = self.correr(ApiFalsa({GIT_HOLA: b"hello world\n"}), productos)
        self.assertEqual(rc, 1)
        self.assertIn(f"sha1 de git {GIT_HELLO} != blob_sha", r["alterados"][0]["motivo"])

    def test_respuesta_sin_contenido_en_base64_es_alterada(self):
        malo = lambda url, cab: (200, json.dumps({"sha": GIT_HOLA, "encoding": "none"}).encode())  # noqa: E731
        rc, _, r = self.correr(malo, [producto("m08-nac01-1", GIT_HOLA, SHA_HOLA)])
        self.assertEqual((rc, len(r["alterados"])), (1, 1))

    def test_cuota_o_permisos_no_son_ni_correcto_ni_alterado(self):
        for estado in (403, 401):
            with self.subTest(estado=estado):
                api = ApiFalsa(BUENOS, forzados={GIT_HOLA: [estado]})
                rc, out, r = self.correr(api)
                self.assertEqual((rc, r["ok"], r["alterados"], r["ausentes"], [f["id"] for f in r["no_verificados"]]), (3, 2, [], [], ["m08-nac01-1"]))
                self.assertIn(f"::error::BLOB_SIN_COMPROBAR m08-nac01-1: HTTP {estado}", out)
                self.assertEqual([u for u, _ in api.llamadas].count(vb.url_blob(REPO, GIT_HOLA)), 1)  # no se insiste ante 401/403

    def test_un_5xx_pasajero_se_reintenta_y_uno_persistente_no_se_da_por_bueno(self):
        api = ApiFalsa(BUENOS, forzados={GIT_HOLA: [503, 502, 200]})
        rc, _, r = self.correr(api)
        self.assertEqual((rc, r["ok"], len(api.llamadas)), (0, 3, 5))
        rc, _, r = self.correr(ApiFalsa(BUENOS, forzados={GIT_HOLA: [503] * 9}))
        self.assertEqual((rc, [f["motivo"] for f in r["no_verificados"]]), (3, ["HTTP 503"]))

    def test_un_corte_de_red_no_es_un_blob_ausente(self):
        rc, _, r = self.correr(ApiFalsa(BUENOS, forzados={GIT_HOLA: [vb.ErrorRed("reset")] * 9}))
        self.assertEqual((rc, r["ausentes"], [f["motivo"] for f in r["no_verificados"]]), (3, [], ["red: reset"]))

    def test_una_lectura_a_medias_del_cliente_por_defecto_es_corte_de_red(self):
        import http.client

        class Cortada:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                raise http.client.IncompleteRead(b"par")

        out = io.StringIO()
        with mock.patch.object(urllib.request, "urlopen", lambda req, timeout=None: Cortada()), redirect_stdout(out):
            rc = vb.main(["--registro", str(self.registro([REGISTRO_OK[1]]))], dormir=lambda s: None)
        self.assertEqual(rc, 3)
        self.assertIn("BLOB_SIN_COMPROBAR m08-nac01-1: red: IncompleteRead", out.getvalue())

    def test_lo_alterado_manda_sobre_lo_no_comprobado(self):
        api = ApiFalsa({**BUENOS, GIT_HELLO: b"hello w0rld\n"}, forzados={GIT_HOLA: [403]})
        rc, _, r = self.correr(api)
        self.assertEqual((rc, len(r["alterados"]), len(r["no_verificados"])), (1, 1, 1))

    def test_limite_comprueba_solo_los_primeros(self):
        api = ApiFalsa(BUENOS)
        rc, _, r = self.correr(api, extra=["--limite", "1"])
        self.assertEqual((rc, r["comprobados"], r["productos"], len(api.llamadas)), (0, 1, 3, 1))


class SoloLectura(Base):
    def test_solo_pide_urls_de_blobs_con_el_token_del_entorno_y_no_lo_filtra(self):
        api = ApiFalsa(BUENOS)
        rc, out, _ = self.correr(api)
        self.assertEqual(rc, 0)
        self.assertEqual({u for u, _ in api.llamadas}, {vb.url_blob(REPO, s) for s in BUENOS})
        self.assertTrue(all(RE_URL.match(u) for u, _ in api.llamadas))
        self.assertTrue(all(c["Authorization"] == "Bearer ghp_TOKEN_FICTICIO" for _, c in api.llamadas))
        self.assertNotIn("ghp_TOKEN_FICTICIO", out + self.informe.read_text(encoding="utf-8"))

    def test_el_cliente_por_defecto_hace_solo_get(self):
        vistas = []

        class Respuesta:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({"sha": GIT_HOLA, "size": 5, "encoding": "base64", "content": base64.encodebytes(b"hola\n").decode()}).encode()

        def urlopen(req, timeout=None):
            vistas.append((req.get_method(), req.full_url, req.data))
            return Respuesta()

        out = io.StringIO()
        with mock.patch.object(urllib.request, "urlopen", urlopen), redirect_stdout(out):
            rc = vb.main(["--registro", str(self.registro([REGISTRO_OK[1]]))], dormir=lambda s: None)
        self.assertEqual((rc, vistas), (0, [("GET", vb.url_blob(REPO, GIT_HOLA), None)]))

    def test_sin_token_sale_2_y_no_pide_nada(self):
        api = ApiFalsa(BUENOS)
        with mock.patch.dict(os.environ, {}, clear=True):
            rc, out, informe = self.correr(api)
        self.assertEqual((rc, api.llamadas, informe), (2, [], None))
        self.assertIn("BLOBS_SIN_TOKEN", out)


class RegistroLocal(Base):
    def test_simular_describe_sin_red_ni_token(self):
        def prohibida(url, cab):
            raise AssertionError("--simular no usa la red")

        out = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True), redirect_stdout(out):
            rc = vb.main(["--simular", "--registro", str(self.registro(REGISTRO_OK))], http_get=prohibida)
        t = out.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("con 3 productos y 3 blobs distintos", t)
        self.assertIn("Haría 3 peticiones GET", t)
        self.assertIn("territorial_product/canonical_m06 3", t)
        self.assertIn("0 incoherencias", t)

    def test_registro_incoherente_sale_1_en_simulacion_y_en_real(self):
        torcido = dict(REGISTRO_OK[0], immutable_location=f"github-git-blob://{REPO}/{GIT_HOLA}")
        repetido = producto("otro", GIT_HOLA, SHA_VACIO)
        for productos, texto in (([torcido], "immutable_location"), ([REGISTRO_OK[1], repetido], "2 sha256 distintos"),
                                 ([dict(REGISTRO_OK[0], blob_sha="zz")], "blob_sha no es un sha1")):
            with self.subTest(texto=texto):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(vb.main(["--simular", "--registro", str(self.registro(productos))]), 1)
                self.assertIn(texto, out.getvalue())
                rc, log, r = self.correr(ApiFalsa(BUENOS), productos)
                self.assertEqual(rc, 1)
                self.assertIn("BLOBS_REGISTRO_INCOHERENTE", log)

    def test_registro_ilegible_sale_2(self):
        ruta = self.td / "malo.json"
        ruta.write_text("{no es json", encoding="utf-8")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(vb.main(["--simular", "--registro", str(ruta)]), 2)
        self.assertIn("BLOBS_REGISTRO_ILEGIBLE", err.getvalue())

    def test_el_registro_vigente_es_coherente_y_la_simulacion_lo_cuenta(self):
        productos = json.loads((ROOT / vb.REGISTRO).read_text(encoding="utf-8"))["products"]
        self.assertEqual(vb.validar_registro(productos), [])
        out = io.StringIO()
        with redirect_stdout(out):
            rc = vb.main(["--simular"])
        self.assertEqual(rc, 0)
        self.assertIn(f"con {len(productos)} productos y {len({p['blob_sha'] for p in productos})} blobs distintos", out.getvalue())
        self.assertIn(f"Haría {len({p['blob_sha'] for p in productos})} peticiones GET", out.getvalue())


if __name__ == "__main__":
    unittest.main()
