"""T-430 paso 3a (D-193/D-194): vista de pruebas de la web por rama en R2 y su limpieza (P90 `pruebas_web` y `limpiar_pruebas`)."""
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from herramientas import pruebas_web_r2 as p

RAIZ = Path(__file__).resolve().parents[1]
WF = RAIZ / ".github/workflows/p90-automatico.yml"


class Hecho:
    def __init__(self, stdout="", rc=0):
        self.stdout, self.returncode, self.stderr = stdout, rc, ""


class PruebasWeb(unittest.TestCase):
    def setUp(self):
        os.environ.setdefault("R2_ACCOUNT_ID", "cuenta")

    def test_rama_a_carpeta_sin_colisiones(self):
        import re
        c = p.rama_a_carpeta("T442/Portada_Ligera")
        self.assertTrue(c.startswith("t442-portada-ligera-"), c)
        parecidas = ["feature/a", "feature_a", "Feature-A", "x" * 70 + "1", "x" * 70 + "2", "ñ", "///"]
        carpetas = [p.rama_a_carpeta(r) for r in parecidas]
        self.assertEqual(len(set(carpetas)), len(parecidas), carpetas)
        for x in carpetas:
            self.assertRegex(x, r"^[a-z0-9-]{1,60}$")
        self.assertEqual(p.rama_a_carpeta("feature/a"), p.rama_a_carpeta("feature/a"))  # estable
        with self.assertRaises(p.PruebasError):
            p.rama_a_carpeta("  ")

    def test_montar_acepta_el_visor_en_web_visor_y_en_visor(self):
        """T-750a: el script de `main` monta el árbol de la PR con la mudanza (`web/visor/`) y con el árbol anterior (`web/visor/`)."""
        for base, base_v2 in (("web/visor", "visor"), ("web/visor", "web/visor"), ("visor", "visor")):
            with tempfile.TemporaryDirectory() as d:
                raiz = Path(d) / "repo"
                v4 = raiz / base / "v4"
                v4.mkdir(parents=True)
                (v4 / "index.html").write_text("<html><head></head></html>", encoding="utf-8")
                (v4 / "NO_PUBLICAR.txt").write_text("interno.html\n", encoding="utf-8")
                (v4 / "interno.html").write_text("<html><head></head></html>", encoding="utf-8")
                for sub in ("vendor", "galeria"):
                    (raiz / base_v2 / "v2" / sub).mkdir(parents=True)
                    (raiz / base_v2 / "v2" / sub / "x.js").write_text("1", encoding="utf-8")
                destino = Path(d) / "m"
                self.assertGreaterEqual(p.montar(destino, raiz=raiz), 1, (base, base_v2))
                self.assertIn(p.NOINDEX, (destino / "index.html").read_text(encoding="utf-8"), base)
                self.assertFalse((destino / "interno.html").exists(), base)
                self.assertTrue((destino / "v2/vendor/x.js").is_file(), base)

    def test_montar_con_ambas_disposiciones_gana_web_visor(self):
        """T-750a: si conviven `web/visor/v4` y `web/visor/v4` (con contenido distinto), se monta el de `web/visor`."""
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d) / "repo"
            for base, marca in (("web/visor", "NUEVO"), ("visor", "VIEJO")):
                v4 = raiz / base / "v4"
                v4.mkdir(parents=True)
                (v4 / "index.html").write_text(f"<html><head></head><body>{marca}</body></html>", encoding="utf-8")
                (v4 / "NO_PUBLICAR.txt").write_text("", encoding="utf-8")
            for sub in ("vendor", "galeria"):
                (raiz / "visor" / "v2" / sub).mkdir(parents=True)
                (raiz / "visor" / "v2" / sub / "x.js").write_text("1", encoding="utf-8")
            destino = Path(d) / "m"
            p.montar(destino, raiz=raiz)
            html = (destino / "index.html").read_text(encoding="utf-8")
            self.assertIn("NUEVO", html)
            self.assertNotIn("VIEJO", html)

    def test_montar_sin_v4_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d) / "repo"
            (raiz / "web" / "visor").mkdir(parents=True)
            with self.assertRaises(FileNotFoundError):
                p.montar(Path(d) / "m", raiz=raiz)
            self.assertFalse((Path(d) / "m").exists())

    def test_montar_v2_con_ambas_disposiciones_gana_visor_v2(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d) / "repo"
            v4 = raiz / "web/visor/v4"
            v4.mkdir(parents=True)
            (v4 / "index.html").write_text("<html><head></head></html>", encoding="utf-8")
            (v4 / "NO_PUBLICAR.txt").write_text("", encoding="utf-8")
            for base, marca in (("visor/v2", "RAIZ"), ("web/visor/v2", "WEB")):
                for sub in ("vendor", "galeria"):
                    (raiz / base / sub).mkdir(parents=True)
                    (raiz / base / sub / "x.js").write_text(marca, encoding="utf-8")
            p.montar(Path(d) / "m", raiz=raiz)
            self.assertEqual((Path(d) / "m/v2/vendor/x.js").read_text(encoding="utf-8"), "RAIZ")

    def test_montar_v4_real_sin_buscadores_ni_paginas_internas(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "m"
            n = p.montar(dst, datos_actual="https://datos.diputadodedistrito.es/web/actual/actual.json")
            self.assertGreaterEqual(n, 3)
            for h in dst.rglob("*.html"):
                self.assertIn(p.NOINDEX, h.read_text(encoding="utf-8"), h)
            self.assertFalse((dst / "auditoria-registro.html").exists())  # en NO_PUBLICAR.txt
            self.assertTrue((dst / "v2/vendor/maplibre-gl/5.7.0/maplibre-gl.js").is_file())  # Explorar lo pide con ../v2/
            self.assertEqual(json.loads((dst / "mapa/datos.json").read_text())["actual"], "https://datos.diputadodedistrito.es/web/actual/actual.json")
            self.assertNotIn(p.NOINDEX, (RAIZ / "web/visor/v4/index.html").read_text(encoding="utf-8"))  # el repositorio no cambia
            with self.assertRaises(p.PruebasError):
                p.montar(dst, datos_actual="http://otra/actual.json")

    def test_arbol_real_del_visor_sube_datos_json_con_direccion(self):  # T-533; vive aquí porque lee web/visor/v4 y este test corre en el job web
        from herramientas import publicar_sitio_r2 as s
        with tempfile.TemporaryDirectory() as d:
            plan = s.plan(RAIZ / "web/visor" / "v4", "", Path(d))
            self.assertTrue(json.loads(plan["mapa/datos.json"][1].read_text())["actual"].startswith("https://"))

    def test_subir_solo_en_su_carpeta(self):
        llamadas = []
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "index.html").write_text("<head>")
            c = p.subir(Path(d), "pruebas", "T430/x", lambda a, **_: llamadas.append(a) or Hecho())
        self.assertEqual(c, p.rama_a_carpeta("T430/x"))
        self.assertEqual(llamadas[0][2:5], ["sync", d, f"s3://pruebas/{c}/"])
        self.assertIn("--delete", llamadas[0])

    def test_limpiar_borra_solo_ramas_cerradas_con_tope(self):
        ab, ce = p.rama_a_carpeta("Abierta/1"), p.rama_a_carpeta("cerrada/2")
        ls = f"                           PRE {ab}/\n                           PRE {ce}/\n2026-11-23 00:00:00  10 suelto.txt\n"
        llamadas = []

        def ej(a, **_):
            llamadas.append(a)
            return Hecho(ls if a[2] == "ls" else "")
        self.assertEqual(p.limpiar("pruebas", ["Abierta/1", "ñ"], ej), [ce])  # una rama rara no rompe la limpieza
        self.assertEqual([a[2:5] for a in llamadas if a[2] == "rm"], [["rm", f"s3://pruebas/{ce}/", "--recursive"]])
        muchas = "".join(f"  PRE r{i}/\n" for i in range(p.TOPE_LIMPIEZA + 1))
        llamadas.clear()
        with self.assertRaises(p.PruebasError):
            p.limpiar("pruebas", [], lambda a, **_: llamadas.append(a) or Hecho(muchas))
        self.assertFalse(any(a[2] == "rm" for a in llamadas))
        with self.assertRaises(p.PruebasError):
            p.limpiar("pruebas", [], lambda a, **_: Hecho("  PRE Rara_X/\n"))

    def test_ls_sin_only_show_errors_y_el_resto_si(self):  # T-556: `aws s3 ls` falla con «Unknown options: --only-show-errors»
        llamadas = []

        def ej(a, **_):
            llamadas.append(a)
            return Hecho("")
        p.carpetas("pruebas", ej)
        p.limpiar("pruebas", [], ej)
        self.assertTrue(llamadas and all(a[2] == "ls" for a in llamadas))
        for a in llamadas:
            self.assertNotIn("--only-show-errors", a)
        llamadas.clear()
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "index.html").write_text("<head>")
            p.subir(Path(d), "pruebas", "T556/x", ej)
        self.assertIn("--only-show-errors", llamadas[0])

    def test_bucket_ajeno_rechazado(self):
        from unittest import mock
        with mock.patch.dict(os.environ, {"R2_SITIO_BUCKET": "sitio"}):
            self.assertEqual(p.main(["limpiar", "--abiertas", "", "--bucket", "sitio"]), 1)
        self.assertEqual(p.main(["limpiar", "--abiertas", "", "--bucket", ""]), 0)


class JobsP90(unittest.TestCase):
    def setUp(self):
        self.wf = yaml.safe_load(WF.read_text(encoding="utf-8"))

    def test_condiciones_permisos_y_secretos(self):
        j = self.wf["jobs"]
        co = j["pruebas_web"]["steps"][1]
        self.assertEqual((co["with"]["ref"], co["with"]["path"], co["with"]["persist-credentials"]), ("main", "_main", False))
        self.assertEqual(j["pruebas_web"]["if"], "${{ github.event_name == 'pull_request' && contains(fromJSON('[\"opened\",\"synchronize\",\"reopened\"]'), github.event.action) && github.event.pull_request.head.repo.full_name == github.repository }}")  # T-596
        self.assertEqual(j["limpiar_pruebas"]["if"], "${{ github.event_name == 'push' }}")
        for n in ("pruebas_web", "limpiar_pruebas"):
            self.assertEqual(j[n]["permissions"], {"contents": "read", "pull-requests": "read"})
            self.assertIs(j[n]["steps"][0]["with"]["persist-credentials"], False)
            env = j[n]["steps"][-1]["env"]
            self.assertEqual(env["AWS_ACCESS_KEY_ID"], "${{ secrets.R2_PRUEBAS_ACCESS_KEY_ID }}")
            self.assertNotIn(n, j["pruebas"].get("needs", []))  # no condiciona el check `pruebas`

    def _correr(self, job, gh_salida, pr=""):
        bloque = self.wf["jobs"][job]["steps"][-1]["run"]
        with tempfile.TemporaryDirectory() as d:
            b = Path(d)
            reg = b / "llamadas.txt"
            for nombre, cuerpo in (("gh", f'printf "%s\\n" {gh_salida}'), ("python3", f'echo "$@" >> "{reg}"')):
                f = b / nombre
                f.write_text("#!/bin/bash\n" + cuerpo + "\n")
                f.chmod(f.stat().st_mode | stat.S_IEXEC)
            env = {**os.environ, "PATH": f"{b}:{os.environ['PATH']}", "R2_PRUEBAS_BUCKET": "pruebas", "PR": "1", "RAMA": "t430/x",
                   "GITHUB_REPOSITORY": "o/r"}
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", bloque], env=env, capture_output=True, text=True)
            return r.returncode, (reg.read_text() if reg.exists() else ""), r.stdout

    def test_bloques_bajo_pipefail(self):
        rc, llamadas, _ = self._correr("pruebas_web", "README.md web/visor/v4/index.html")
        self.assertEqual(rc, 0)
        self.assertIn("_main/motor/herramientas/pruebas_web_r2.py montar --raiz . --destino /tmp/pruebas-web", llamadas)  # script de main
        self.assertIn("_main/motor/herramientas/pruebas_web_r2.py subir --origen /tmp/pruebas-web --rama t430/x", llamadas)
        rc, llamadas, salida = self._correr("pruebas_web", "README.md motor/herramientas/x.py")
        self.assertEqual((rc, llamadas), (0, ""))
        self.assertIn("no toca web/visor/v4/", salida)
        rc, llamadas, _ = self._correr("limpiar_pruebas", "rama-a rama-b")
        self.assertEqual(rc, 0)
        self.assertIn("limpiar --abiertas rama-a,rama-b", llamadas)


if __name__ == "__main__":
    unittest.main()
