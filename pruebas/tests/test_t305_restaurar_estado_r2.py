#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-305: la P50 restaura el estado M08/M06 desde R2 si Actions ya no lo tiene (R2 simulado)."""
from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import restaurar_estado_r2 as r2  # noqa: E402

RUN = "43204696160"
ENV = {"R2_BUCKET": "cubo", "R2_ACCOUNT_ID": "cta"}


def _paquete() -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("estado/aut01_m08_distritos_resultados.geojson.zip", b"geo")
        z.writestr("estado/production_status.json", "{}")
        z.writestr("estado/../../escapa.txt", "x")
        z.writestr("MANIFEST_MINIMO.json", "{}")
    return b.getvalue()


class RestaurarR2(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.datos = _paquete()
        self.man = self.tmp / "archivo_r2.json"
        self._man(hashlib.sha256(self.datos).hexdigest())

    def _man(self, sha, estado="M08"):
        clave = f"aut01/{RUN}/ddd-minimo-{RUN}-{estado}.zip"
        self.man.write_text(json.dumps({"artefactos": {clave: {
            "run_id": RUN, "artefacto": f"ddd-minimo-{RUN}-{estado}", "sha256": sha}}}), encoding="utf-8")
        self.clave = clave

    def _cp(self, origen, destino, extra=None):
        assert origen == f"s3://cubo/{self.clave}"
        Path(destino).write_bytes(self.datos)

    def _run(self, **kw):
        with mock.patch.dict("os.environ", ENV):
            return r2.restaurar(RUN, self.tmp / "root", manifiesto=self.man, cp=self._cp, **kw)

    def test_solo_en_r2_se_restaura(self):
        self.assertEqual(self._run(), 0)
        base = self.tmp / "root" / f"ddd-state-{RUN}-M08"
        self.assertEqual((base / "aut01_m08_distritos_resultados.geojson.zip").read_bytes(), b"geo")
        self.assertTrue((base / "production_status.json").is_file())
        self.assertFalse((self.tmp / "escapa.txt").exists())

    def test_sha256_alterado_se_rechaza(self):
        self.datos = self.datos + b"x"
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            rc = self._run()
        self.assertEqual(rc, 53)
        self.assertIn("RESTAURAR_R2_SHA256", err.getvalue())
        self.assertFalse((self.tmp / "root" / f"ddd-state-{RUN}-M08").exists())

    def test_entrada_sin_sha256_se_rechaza_antes_de_bajar_nada(self):
        # M-A8-01 (mutante M6 de la auditoría 18-12-2026): sin sha256 declarado no hay nada que verificar. Falla cerrado (53),
        # con su propio código, sin llamar a R2 y sin extraer; ni la clave ausente, ni nula, ni vacía, ni en blanco valen.
        clave = f"aut01/{RUN}/ddd-minimo-{RUN}-M08.zip"
        base = {"run_id": RUN, "artefacto": f"ddd-minimo-{RUN}-M08"}
        for nombre, entrada in (("ausente", dict(base)), ("nulo", {**base, "sha256": None}), ("vacío", {**base, "sha256": ""}),
                                ("en blanco", {**base, "sha256": "  "})):
            with self.subTest(nombre):
                self.man.write_text(json.dumps({"artefactos": {clave: entrada}}), encoding="utf-8")
                llamadas = []
                with mock.patch.dict("os.environ", ENV), mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                    rc = r2.restaurar(RUN, self.tmp / "root", manifiesto=self.man, cp=lambda *a, **k: llamadas.append(a))
                self.assertEqual(rc, 53)
                self.assertIn("RESTAURAR_R2_SHA_AUSENTE", err.getvalue())
                self.assertNotIn("RESTAURAR_R2_SHA256", err.getvalue())
                self.assertEqual(llamadas, [])
                self.assertFalse((self.tmp / "root").exists())

    def test_sin_sha256_no_cae_al_m06_ni_pide_credenciales(self):
        # una entrada M08 rota no se sustituye por el M06 (como con un sha256 distinto) y se detecta aunque falten credenciales
        clave = f"aut01/{RUN}/ddd-minimo-{RUN}-M08.zip"
        self.man.write_text(json.dumps({"artefactos": {
            clave: {"run_id": RUN, "artefacto": f"ddd-minimo-{RUN}-M08"},
            f"aut01/{RUN}/ddd-minimo-{RUN}-M06.zip": {"run_id": RUN, "artefacto": f"ddd-minimo-{RUN}-M06",
                                                      "sha256": hashlib.sha256(self.datos).hexdigest()}}}), encoding="utf-8")
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            rc = r2.restaurar(RUN, self.tmp / "root", manifiesto=self.man, cp=self._cp)
        self.assertEqual(rc, 53)
        self.assertIn("RESTAURAR_R2_SHA_AUSENTE", err.getvalue())
        self.assertNotIn("SIN_CREDENCIALES", err.getvalue())
        self.assertFalse((self.tmp / "root").exists())

    def test_sin_el_en_ninguno_falla_con_mensaje(self):
        self.man.write_text(json.dumps({"artefactos": {}}), encoding="utf-8")
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            rc = self._run()
        self.assertEqual(rc, 3)
        for t in ("RESTAURAR_R2_AUSENTE", RUN, f"ddd-minimo-{RUN}-M08", f"ddd-minimo-{RUN}-M06"):
            self.assertIn(t, err.getvalue())

    def test_cae_al_m06_si_no_hay_m08(self):
        self._man(hashlib.sha256(self.datos).hexdigest(), "M06")
        self.assertEqual(self._run(), 0)
        self.assertTrue((self.tmp / "root" / f"ddd-state-{RUN}-M06").is_dir())

    def test_sin_credenciales_error_claro(self):
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            rc = r2.restaurar(RUN, self.tmp / "root", manifiesto=self.man, cp=self._cp)
        self.assertEqual(rc, 3)
        self.assertIn("RESTAURAR_R2_SIN_CREDENCIALES", err.getvalue())

    def test_workflow_orden_y_secretos_solo_en_el_paso(self):
        wf = (ROOT / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8")
        self.assertLess(wf.index("gh run download \"$run\" \"${pats[@]}\""), wf.index("--pattern 'ddd-*'"))
        self.assertLess(wf.index("--pattern 'ddd-*'"), wf.index("python motor/herramientas/restaurar_estado_r2.py"))
        job_env = wf.split("\n    env:\n", 1)[1].split("\n    steps:", 1)[0]
        self.assertNotIn("R2_", job_env)
        self.assertIn("secrets.R2_ACCESS_KEY_ID", wf)


if __name__ == "__main__":
    unittest.main()
