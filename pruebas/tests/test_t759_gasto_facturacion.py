"""T-759: gasto semanal real frente al tope de D-46, con datos sintéticos."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from unittest import mock
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "motor/herramientas"))
import gasto_facturacion as g  # noqa: E402


def item(dia, q, usd=0.0, prod="Actions", unit="Minutes", repo="DiputadodeDistrito"):
    return {"date": f"{dia}T00:00:00Z", "product": prod, "unitType": unit,
            "quantity": q, "netAmount": usd, "repositoryName": repo}


def salida(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a)
    return r, buf.getvalue()


class GastoFacturacion(unittest.TestCase):
    def test_semana_lunes_a_domingo(self):
        self.assertEqual(g.semana(date(2026, 12, 15)), (date(2026, 12, 14), date(2026, 12, 20)))

    def test_suma_solo_actions_de_la_semana(self):
        ini, fin = g.semana(date(2026, 12, 15))
        datos = {"usageItems": [item("2026-12-14", 6000, 1.5), item("2026-12-20", 4600, 2.0),
                                item("2026-12-13", 9999), item("2026-12-15", 50, prod="Packages"),
                                item("2026-12-16", 1, unit="GigabyteHours")]}
        r = g.calcular(datos, ini, fin)
        self.assertTrue(r["minutos"] == 10600 and r["usd_netos"] == 3.5)
        self.assertTrue(r["porcentaje"] == 70.7 and r["estado"] == "aviso")

    def test_estados_y_filtro_repo(self):
        ini, fin = g.semana(date(2026, 12, 15))
        self.assertEqual(g.calcular({"usageItems": [item("2026-12-15", 100)]}, ini, fin)["estado"], "ok")
        self.assertEqual(g.calcular({"usageItems": [item("2026-12-15", 15001)]}, ini, fin)["estado"], "tope")
        d = {"usageItems": [item("2026-12-15", 100, repo="otro")]}
        self.assertEqual(g.calcular(d, ini, fin, repo="jfmurciego/DiputadodeDistrito")["minutos"], 0)

    def test_main_json_y_errores(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "u.json"
            f.write_text(json.dumps({"usageItems": [item("2026-12-15", 12000)]}))
            r, out = salida(g.main, ["--json", str(f), "--fecha", "2026-12-15"])
            self.assertEqual(r, 1)
            self.assertIn('"porcentaje": 80.0', out)
            r, out = salida(g.main, ["--json", str(Path(td) / "no.json")])
            self.assertEqual(r, 2)
            self.assertIn("::error::", out)
            self.assertEqual(salida(g.main, [])[0], 2)

    def test_gh_403_mensaje_claro(self):
        class R:
            returncode, stdout, stderr = 1, "", "HTTP 403: Resource not accessible"
        with mock.patch.object(g.subprocess, "run", lambda *a, **k: R()):
            r, out = salida(g.main, ["--usuario", "x"])
        self.assertEqual(r, 2)
        self.assertIn("--json", out)


if __name__ == "__main__":
    unittest.main()
