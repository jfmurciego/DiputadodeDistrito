#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: P75 trata cada comunidad por separado (T-682, D-266/D-270)
VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: con una comunidad que no cuadra (aut02, cuadre.ok=false) y otra que sí (aut01), la buena sale publicable, la mala apartada con su motivo
  y el run no falla entero; sin ningún publicable, o con un fallo de infraestructura, el run sale rojo.
"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "herramientas"))
sys.path.insert(0, str(ROOT / "tests"))
import p75_doble_vuelta_r2 as p75  # noqa: E402
import test_t427_p75_aut as t427  # noqa: E402


def aut02_cuadre_roto(td: Path, ok: bool = False):
    """aut02 con votos y composición propios del run 2002, pero con cuadre.ok = false (el caso de Melilla en #1233)."""
    comp = t427.COMP
    (td / "datos/composicion/runs/aut02_2002.csv").write_bytes(comp.encode())
    mr = td / "datos/composicion/MANIFEST_RUNS.json"
    j = json.loads(mr.read_text(encoding="utf-8"))
    j["ficheros"]["runs/aut02_2002.csv"] = {"territorio": "aut02", "run_id": "2002", "sha256_csv": t427.sha(comp.encode())}
    mr.write_text(json.dumps(j), encoding="utf-8")
    c = td / "datos/resultados/doble_vuelta_autonomicas/aut02/202602"
    c.mkdir(parents=True)
    (c / "aut02_partidos.csv").write_text(t427.VOTOS, encoding="utf-8")
    (c / "MANIFEST.json").write_text(json.dumps({"territorio": "aut02", "run_m08": "2002", "composicion_ruta": "datos/composicion/runs/aut02_2002.csv",
                                                 "fuentes": {"composicion": t427.sha(comp.encode())},
                                                 "cuadre": {"ok": ok, "aproximado_en_distrito": False, "nivel": "seccion"}}), encoding="utf-8")


class Apartadas(unittest.TestCase):
    def correr(self, ajuste, pedidos="aut01,aut02"):
        paq = t427.paquete()
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as w, mock.patch.dict(os.environ, {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"}):
            r = t427.montar(Path(t), paq)
            ajuste(r)
            inf = p75.ejecutar(r, pedidos, "", Path(w), t427.cp_de(paq))
            return inf, {f["territorio"]: f for f in inf["territorios"]}

    def test_la_que_cuadra_sale_y_la_que_no_queda_apartada(self):
        inf, f = self.correr(aut02_cuadre_roto)
        self.assertEqual((f["aut01"]["estado"], f["aut01"]["clase"]), ("OK", "publicable"))
        self.assertEqual((f["aut02"]["estado"], f["aut02"]["clase"]), ("CUADRE_NO_OK", "apartada"))
        self.assertIn("cuadre", f["aut02"]["motivo"])
        self.assertIsNone(f["aut02"]["sha256_salida"])  # sin paquete: no hay nada que subir ni publicar
        self.assertEqual((inf["publicables"], inf["apartadas"]), (1, 1))
        self.assertEqual("\n".join(p75.lineas_para_log(inf, "x", "k")).count("P75_APARTADA territorio=aut02"), 1)

    def _con_fallo(self, exc):
        orig = p75.procesar_aut

        def roto(root, aut, run, trabajo, cp=None):
            if aut == "aut02":
                raise exc
            return orig(root, aut, run, trabajo, cp)
        with mock.patch.object(p75, "procesar_aut", roto):
            return self.correr(aut02_cuadre_roto)

    def test_datos_ilegibles_de_una_comunidad_se_apartan(self):
        _, f = self._con_fallo(ValueError("votos ilegibles"))
        self.assertEqual(f["aut01"]["clase"], "publicable")
        self.assertEqual((f["aut02"]["estado"], f["aut02"]["clase"]), ("DATOS_ILEGIBLES", "apartada"))
        self.assertIn("votos ilegibles", f["aut02"]["motivo"])

    def test_fallo_de_red_o_r2_es_fallo_y_no_corta_el_bucle(self):
        _, f = self._con_fallo(OSError("red caída"))
        self.assertEqual(f["aut01"]["clase"], "publicable")
        self.assertEqual((f["aut02"]["clase"], f["aut02"]["estado"][:12]), ("fallo", "ERROR: OSErr"))

    # ---- main de extremo a extremo, con R2 simulado
    def _main(self, subir_falla=False, previo=None, ajuste=aut02_cuadre_roto, pedidos="aut01,aut02"):
        paq = t427.paquete()
        orig = p75.procesar_aut
        subidas, almacen = [], {}

        def subir(k, ruta, h, run=None, *a, **kw):
            if subir_falla and k.endswith("doble-vuelta.zip"):
                raise OSError("R2 no responde")
            subidas.append(k)
            almacen[k] = h

        def cab(k):  # el informe previo, si lo hay, ya está en R2
            return {} if previo is not None and k.endswith("informe-doble-vuelta.json") else None

        def cp(origen, destino, extra=None):
            Path(destino).write_text(json.dumps(previo), encoding="utf-8") if previo is not None and str(origen).endswith("informe-doble-vuelta.json") \
                else Path(destino).write_bytes(paq)
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as w, mock.patch.dict(os.environ, {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"}), \
                mock.patch.object(p75, "ROOT", t427.montar(Path(t), paq)), mock.patch.object(p75.ar, "r2_cliente", lambda b, c: (almacen.get, subir)), \
                mock.patch.object(p75.ar, "r2_cabecera", lambda b, c: cab), mock.patch.object(p75, "r2_existe", lambda b, c: (lambda k: False)), \
                mock.patch.object(p75.fuente_r2, "_cp", cp), \
                mock.patch.object(p75, "procesar_aut", lambda root, aut, run, trabajo, cp_=None: orig(root, aut, run, trabajo, cp)):
            ajuste(Path(t))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = p75.main(["--territorios", pedidos])
            return rc, buf.getvalue(), subidas

    def test_main_apartada_no_llega_a_subir_y_run_verde(self):
        rc, out, subidas = self._main()
        self.assertEqual(rc, 0)
        self.assertTrue(any("aut01" in k or "andalucia" in k for k in subidas if k.endswith("doble-vuelta.zip")), subidas)
        self.assertEqual([k for k in subidas if k.endswith("doble-vuelta.zip")].__len__(), 1)  # solo aut01; aut02 (apartada) no sube nada
        self.assertFalse(any("aragon" in k for k in subidas), subidas)
        self.assertIn("P75_RESUMEN publicables=1 apartadas=1 fallos=0", out)
        self.assertIn("::warning title=P75_APARTADA_CUADRE_NO_OK::aut02", out)

    def test_main_fallo_de_subida_da_salida_distinta_de_cero(self):
        rc, out, _ = self._main(subir_falla=True)
        self.assertEqual(rc, 1)
        self.assertIn("ERROR_SUBIDA", out)
        self.assertIn("fallos=1", out)

    def test_main_regresion_es_error(self):
        previo = {"schema": "ddd.p75-informe/1.0", "eleccion": "autonomicas", "entradas": None,
                  "territorios": [{"territorio": "aut02", "estado": "OK"}]}
        # mismas entradas: se calculan igual que las del run para que la fusión no empiece de nuevo (no afecta a la regresión)
        rc, out, _ = self._main(previo=previo)
        self.assertEqual(rc, 1)
        self.assertIn("::error title=P75_APARTADA_CUADRE_NO_OK::aut02", out)
        self.assertIn("REGRESIÓN", out)
        self.assertEqual([f["territorio"] for f in p75.regresiones(previo, [{"territorio": "aut02", "estado": "CUADRE_NO_OK"}, {"territorio": "aut03", "estado": "CUADRE_NO_OK"}])], ["aut02"])

    def test_veredicto_de_salida(self):
        _, f = self.correr(aut02_cuadre_roto)
        filas = list(f.values())
        self.assertEqual(p75.veredicto(filas), (0, "P75_RESUMEN publicables=1 apartadas=1 fallos=0"))  # verde con aviso
        self.assertEqual(p75.veredicto([f["aut02"]]), (1, "P75_RESUMEN publicables=0 apartadas=1 fallos=0"))  # nada que publicar: rojo
        roto = dict(f["aut01"], estado="SHA_DISTINTO")
        self.assertEqual(p75.veredicto([roto, f["aut02"]])[0], 1)  # fallo de infraestructura: rojo, no apartada
        self.assertEqual(p75.veredicto([f["aut01"]])[0], 0)

if __name__ == "__main__":
    unittest.main()
