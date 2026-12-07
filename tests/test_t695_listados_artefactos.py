"""T-695: los listados de artefactos de motor/herramientas/ buscan por ?name= y fallan cerrado con más de 100 artefactos en el run."""
from __future__ import annotations

import io
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock
from urllib.parse import parse_qs, urlparse

from herramientas import archivo_origen as ao
from herramientas import localizar_artefacto_durable as lad
from herramientas import verificar_bytes_paquete as vbp

REPO, RUN = "o/r", 46961719612
NAME = f"ddd-state-{RUN}-M08"
SHA = "a" * 64


def _run_con_119_artefactos(extra=()):
    """119 artefactos de relleno primero (el run 46961719612 ya tenía 119); el buscado cae en la página 2."""
    arts = [{"id": i, "name": f"ddd-relleno-{i}", "expired": False, "digest": "sha256:" + "0" * 64} for i in range(1, 120)]
    arts.append({"id": 9001, "name": NAME, "expired": False, "digest": f"sha256:{SHA}"})
    arts.extend(extra)
    return arts


def _servir(url: str, arts):
    """Imita GET actions/runs/<run>/artifacts: filtra por name y pagina de 100 en 100 (page=1 por defecto)."""
    q = parse_qs(urlparse(url).query)
    lote = [a for a in arts if "name" not in q or a["name"] == q["name"][0]]
    per, page = int(q.get("per_page", ["30"])[0]), int(q.get("page", ["1"])[0])
    per = min(per, 100)
    return {"total_count": len(lote), "artifacts": lote[(page - 1) * per: page * per]}


class LocalizarMasDeCien(unittest.TestCase):
    def test_artefacto_en_pagina_2_se_localiza(self):
        api = lambda p: _servir(p, _run_con_119_artefactos())  # noqa: E731
        loc = lad._locate(REPO, RUN, NAME, SHA, api=api)
        self.assertEqual("actions", loc["source"])
        self.assertEqual(9001, loc["artifact_id"])

    def test_duplicado_vivo_falla_con_44(self):
        dup = {"id": 9002, "name": NAME, "expired": False, "digest": f"sha256:{SHA}"}
        api = lambda p: _servir(p, _run_con_119_artefactos([dup]))  # noqa: E731
        with self.assertRaises(lad.LocationError) as ctx:
            lad._locate(REPO, RUN, NAME, SHA, api=api)
        self.assertEqual(lad.EXIT_NOT_FOUND, ctx.exception.code)


class VerificarBytesMasDeCien(unittest.TestCase):
    def _gh(self, arts):
        return lambda args: __import__("json").dumps(_servir(args[1], arts)).encode()

    def test_artefacto_en_pagina_2(self):
        with mock.patch.object(vbp, "_gh", self._gh(_run_con_119_artefactos())):
            self.assertEqual(9001, vbp._artefacto(REPO, str(RUN), NAME)["id"])

    def test_ausente_y_ambiguo_fallan_cerrado(self):
        with mock.patch.object(vbp, "_gh", self._gh(_run_con_119_artefactos())):
            with self.assertRaises(vbp.Fallo) as ctx:
                vbp._artefacto(REPO, str(RUN), "ddd-no-existe")
        self.assertEqual(vbp.EXIT_MISSING, ctx.exception.codigo)
        dup = {"id": 9002, "name": NAME, "expired": False}
        with mock.patch.object(vbp, "_gh", self._gh(_run_con_119_artefactos([dup]))):
            with self.assertRaises(vbp.Fallo) as ctx:
                vbp._artefacto(REPO, str(RUN), NAME)
        self.assertEqual(vbp.EXIT_OTHER, ctx.exception.codigo)


class ArchivoOrigenMasDeCien(unittest.TestCase):
    ENV = {"GITHUB_REPOSITORY": REPO, "GITHUB_TOKEN": "t", "R2_BUCKET": "b", "R2_ACCOUNT_ID": "c",
           "AWS_ACCESS_KEY_ID": "k", "AWS_SECRET_ACCESS_KEY": "s"}

    def _correr(self, arts, nombre=NAME):
        args = mock.Mock(run_id=str(RUN), artefacto=nombre, territorio="t", root_dir="/nonexistent", extra=[],
                         sustituye_m06_run="")
        salida = io.StringIO()
        with mock.patch.dict(os.environ, self.ENV), \
                mock.patch.object(ao.ar, "_gh_json", lambda url, token: _servir(url, arts)), \
                mock.patch.object(ao.ar, "r2_cliente", side_effect=RuntimeError("LLEGO_A_R2")), \
                redirect_stdout(salida):
            rc = ao.cmd_r2(args)
        return rc, salida.getvalue()

    def test_artefacto_en_pagina_2_llega_a_r2(self):
        rc, out = self._correr(_run_con_119_artefactos())
        self.assertEqual(1, rc)
        self.assertIn("LLEGO_A_R2", out)

    def test_ausente_falla_con_codigo(self):
        rc, out = self._correr(_run_con_119_artefactos(), nombre="ddd-no-existe")
        self.assertEqual(1, rc)
        self.assertIn("ARCHIVO_R2_ARTEFACTO_AUSENTE", out)

    def test_ambiguo_falla_con_codigo(self):
        dup = {"id": 9002, "name": NAME, "expired": False}
        rc, out = self._correr(_run_con_119_artefactos([dup]))
        self.assertEqual(1, rc)
        self.assertIn("ARCHIVO_R2_ARTEFACTO_AMBIGUO", out)


if __name__ == "__main__":
    unittest.main()
