#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-749: `restaurar_estado_r2.buscar` acepta el paquete de campaña `-campaign-<run>-<intento>--<ranura>--<territorio>`."""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motor/herramientas"))
import restaurar_estado_r2 as r2  # noqa: E402

RUN = "47542153579"


def _man(*nombres: tuple[str, str, str]) -> dict:
    return {"artefactos": {f"k/{i}.zip": {"run_id": RUN, "artefacto": n, "territorio": t} for i, (n, t, _) in enumerate(nombres)}}


class BuscarCampana(unittest.TestCase):
    def test_exacto(self):
        m = _man((f"ddd-minimo-{RUN}-M08", "nac01", ""))
        self.assertEqual(r2.buscar(RUN, "M08", m)[0], "k/0.zip")

    def test_campana_con_territorio(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""))
        self.assertEqual(r2.buscar(RUN, "M08", m, "aut03")[0], "k/0.zip")

    def test_campana_sin_territorio_no_se_acepta(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m))

    def test_territorio_distinto(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut01"))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut0"))  # sufijo parcial

    def test_entrada_con_otro_territorio_declarado(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut01", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut03"))

    def test_ambiguo_falla_cerrado(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""),
                 (f"ddd-minimo-{RUN}-M08-campaign-{RUN}-2--01--aut03", "aut03", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut03"))

    def test_otro_estado_y_otro_run(self):
        m = _man((f"ddd-minimo-{RUN}-M06-campaign-{RUN}-1--01--aut03", "aut03", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut03"))
        self.assertIsNone(r2.buscar("1", "M06", m, "aut03"))

    def test_exacto_gana_a_campana(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""), (f"ddd-minimo-{RUN}-M08", "aut03", ""))
        self.assertEqual(r2.buscar(RUN, "M08", m, "aut03")[0], "k/1.zip")

    def test_entrada_sin_campo_territorio(self):
        m = {"artefactos": {"k/0.zip": {"run_id": RUN, "artefacto": f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03"}}}
        self.assertEqual(r2.buscar(RUN, "M08", m, "aut03")[0], "k/0.zip")
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut01"))


class RestaurarCampana(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("estado/production_status.json", "{}")
        self.datos = b.getvalue()
        self.clave = f"autonomicas/x/{RUN}/ddd-minimo-{RUN}-M08.zip"
        self.man = self.tmp / "archivo_r2.json"
        self.man.write_text(json.dumps({"artefactos": {self.clave: {
            "run_id": RUN, "artefacto": f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "territorio": "aut03",
            "sha256": hashlib.sha256(self.datos).hexdigest()}}}), encoding="utf-8")

    def _cp(self, origen, destino, extra=None):
        Path(destino).write_bytes(self.datos)

    def _restaurar(self, **kw):
        with mock.patch.dict("os.environ", {"R2_BUCKET": "c", "R2_ACCOUNT_ID": "a"}), mock.patch("sys.stderr", new_callable=io.StringIO):
            return r2.restaurar(RUN, self.tmp / "root", ("M08",), self.man, self._cp, **kw)

    def test_restaurar_propaga_territorio(self):
        self.assertEqual(self._restaurar(territorio="aut03"), 0)
        self.assertTrue((self.tmp / "root" / f"ddd-state-{RUN}-M08" / "production_status.json").is_file())

    def test_restaurar_sin_territorio_o_con_otro_no_halla(self):
        self.assertEqual(self._restaurar(), 3)
        self.assertEqual(self._restaurar(territorio="aut01"), 3)

    def test_cli_territorio(self):
        with mock.patch.object(r2, "restaurar", return_value=0) as rest:
            r2.main([RUN, str(self.tmp / "cli"), "--estados", "M08", "--territorio", "aut03"])
            r2.main([RUN, str(self.tmp / "cli")])
        self.assertEqual([c.kwargs["territorio"] for c in rest.call_args_list], ["aut03", None])


if __name__ == "__main__":
    unittest.main()
