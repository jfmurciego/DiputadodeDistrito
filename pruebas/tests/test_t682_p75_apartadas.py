#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: P75 trata cada comunidad por separado (T-682, D-266/D-270)
VERSIÓN: 1.1.1 · FECHA: 2026-12-02 · ESTADO: candidato
CAMBIOS: 1.1.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t682_p75_apartadas_v1.0.0_20261202.py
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "pruebas/tests"))
import p75_doble_vuelta_r2 as p75  # noqa: E402
import test_t427_p75_aut as t427  # noqa: E402


def aut02_cuadre_roto(td: Path, ok: bool = False):
    """aut02 con votos y composición propios del run 2002, pero con cuadre.ok = false (el caso de Melilla en #1233)."""
    comp = t427.COMP
    (td / "motor/datos/composicion/runs/aut02_2002.csv").write_bytes(comp.encode())
    mr = td / "motor/datos/composicion/MANIFEST_RUNS.json"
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
        def votos_rotos(td):  # los votos de aut01 con un distrito no numérico: lectura de SUS datos
            aut02_cuadre_roto(td)
            f = td / "datos/resultados/doble_vuelta_autonomicas/aut01/202605/aut01_partidos.csv"
            f.write_text(f.read_text(encoding="utf-8").replace("\n0,PP", "\nx,PP", 1), encoding="utf-8")
        _, f = self.correr(votos_rotos)
        self.assertEqual((f["aut01"]["estado"], f["aut01"]["clase"]), ("DATOS_ILEGIBLES", "apartada"))
        self.assertIn("CSV de votos", f["aut01"]["motivo"])
        self.assertEqual(f["aut02"]["clase"], "apartada")  # la otra sigue su camino (también apartada por su cuadre)

    def test_valueerror_de_r2_no_es_datos_ilegibles(self):
        _, f = self._con_fallo(ValueError("archivo_r2.json sin clave"))
        self.assertEqual(f["aut01"]["clase"], "publicable")
        self.assertEqual((f["aut02"]["clase"], f["aut02"]["estado"][:17]), ("fallo", "ERROR: ValueError"))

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
        self.assertEqual(len([k for k in subidas if k.endswith("doble-vuelta.zip")]), 1)  # solo aut01; aut02 (apartada) no sube nada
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

    def test_informe_fusionado_deja_rastro_de_la_regresion(self):
        entradas = {"bloques": {"sha256": "1"}, "alias": {"sha256": "2"}}
        previo = {"eleccion": "autonomicas", "entradas": entradas, "run_p75": "7-1", "territorios": [
            {"territorio": "aut01", "estado": "OK", "run": "3001", "run_p75": "7-1", "clave_r2": "k", "sha256_salida": "h"}]}
        nuevo = lambda ent: {"eleccion": "autonomicas", "entradas": ent, "run_p75": "8-1", "territorios": [
            {"territorio": "aut01", "estado": "CUADRE_NO_OK", "run": "3001", "run_p75": "8-1", "motivo": "cuadre"}]}
        # T-682b: aunque el ZIP anterior siga en R2, gana la apartada (no publicable), con `antes_ok`; nunca una fila OK con `apartada_en`
        out = p75.fusionar_informe(previo, nuevo(entradas), lambda k: "h")
        f = out["territorios"][0]
        self.assertEqual((f["estado"], f["antes_ok"], f["motivo"]), ("CUADRE_NO_OK", "7-1", "cuadre"))
        self.assertNotIn("apartada_en", f)
        self.assertNotIn("clave_r2", f)
        self.assertEqual((out["ok"], out["apartadas"], out["publicables"]), (0, 1, 0))
        # el ZIP ya no está: igual
        out = p75.fusionar_informe(previo, nuevo(entradas), lambda k: None)
        self.assertEqual((out["territorios"][0]["estado"], out["territorios"][0]["antes_ok"]), ("CUADRE_NO_OK", "7-1"))
        # cambian bloques o alias: el informe empieza de nuevo y el rastro sigue
        out = p75.fusionar_informe(previo, nuevo({"bloques": {"sha256": "9"}, "alias": {"sha256": "2"}}), lambda k: "h")
        self.assertEqual((out["territorios"][0]["estado"], out["territorios"][0]["antes_ok"]), ("CUADRE_NO_OK", "7-1"))


class PublicadorAcepta(unittest.TestCase):
    """El publicador salta la comunidad apartada (con aviso y su motivo) y publica solo las OK."""

    def correr(self, filas_extra, ok=True):
        import test_t427_publicar_aut as tp
        import publicar_doble_vuelta as pdv
        from test_t419_publicar_doble_vuelta import Montaje, zips_buenos
        base = [{"territorio": "aut01", "run": "3001", "estado": "OK", "eleccion": "2026-05", "sin_casar_pct": 0.0, "aproximado_en_distrito": False,
                 "nivel": "seccion", "sha256_salida": tp.sha(tp.ZA), "clave_r2": tp.CLAVE}] if ok else []
        with mock.patch.object(pdv, "ESPERADOS", 2), tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as d:
            m = Montaje(Path(t), zips_buenos())
            tp.con_aut(filas=base + filas_extra)(m)
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    ind = pdv.publicar(Path(t), Path(d), m.cp, "b", "2026-12-02", sitio=Path(t) / "sitio")
            except pdv.DobleVueltaError as exc:
                return None, str(exc), buf.getvalue(), set()
            return ind, "", buf.getvalue(), {str(p.relative_to(d)) for p in Path(d).rglob("*") if p.is_file()}

    def test_se_publica_la_ok_y_la_apartada_no(self):
        ap = {"territorio": "aut19", "run": "3019", "estado": "CUADRE_NO_OK", "motivo": "el cuadre de votos no es correcto"}
        ind, err, out, ficheros = self.correr([ap])
        self.assertEqual(err, "")
        self.assertIn("aut01/resultados_doble_vuelta.csv", ficheros)
        self.assertFalse(any(f.startswith("aut19/") for f in ficheros))
        self.assertEqual([(x["id"], x["estado"]) for x in ind["sin_doble_vuelta"]], [("aut19", "CUADRE_NO_OK")])
        self.assertIn("::warning title=DOBLE_VUELTA_APARTADA_CUADRE_NO_OK::aut19", out)

    def test_de_extremo_a_extremo_la_apartada_del_run_no_publica_el_zip_viejo(self):
        """T-682b: informe previo con la comunidad OK y su ZIP aún en R2; el run actual la aparta (DATOS_ILEGIBLES); tras fusionar, el publicador no la publica."""
        import test_t427_publicar_aut as tp
        import publicar_doble_vuelta as pdv
        from test_t419_publicar_doble_vuelta import Montaje, zips_buenos
        ok = lambda t, run_p75: {"territorio": t, "run": "3001", "estado": "OK", "eleccion": "2026-05", "sin_casar_pct": 0.0, "aproximado_en_distrito": False,
                                 "nivel": "seccion", "sha256_salida": tp.sha(tp.ZA), "clave_r2": tp.CLAVE, "run_p75": run_p75}
        entradas = {"bloques": {"sha256": "c" * 64}, "alias": {"sha256": "d" * 64}}
        previo = {"eleccion": "autonomicas", "entradas": entradas, "run_p75": "7-1", "territorios": [ok("aut01", "7-1"), ok("aut19", "7-1")]}
        nuevo = {"eleccion": "autonomicas", "entradas": entradas, "run_p75": "8-1", "territorios": [
            ok("aut01", "8-1"), {"territorio": "aut19", "run": "3001", "estado": "DATOS_ILEGIBLES", "run_p75": "8-1", "motivo": "MANIFEST ilegible"}]}
        out = p75.fusionar_informe(previo, nuevo, lambda k: tp.sha(tp.ZA))  # el ZIP viejo de aut19 sigue en R2 con su sha256
        f19 = next(f for f in out["territorios"] if f["territorio"] == "aut19")
        self.assertEqual((f19["estado"], f19["antes_ok"]), ("DATOS_ILEGIBLES", "7-1"))
        with mock.patch.object(pdv, "ESPERADOS", 2), tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as d:
            m = Montaje(Path(t), zips_buenos())
            tp.con_aut(filas=out["territorios"])(m)
            man = Path(t) / "datos/resultados/doble_vuelta_autonomicas"
            (man / "aut19/202605").mkdir(parents=True)  # con su MANIFEST válido, para que publicar el ZIP viejo no pudiera fallar por otra causa
            (man / "aut19/202605/MANIFEST.json").write_bytes((man / "aut01/202605/MANIFEST.json").read_bytes())
            buf = io.StringIO()
            with redirect_stdout(buf):
                ind = pdv.publicar(Path(t), Path(d), m.cp, "b", "2026-12-02", sitio=Path(t) / "sitio")
            ficheros = {str(p.relative_to(d)) for p in Path(d).rglob("*") if p.is_file()}
        self.assertIn("aut01/resultados_doble_vuelta.csv", ficheros)
        self.assertFalse(any(f.startswith("aut19/") for f in ficheros))
        self.assertEqual([(x["id"], x["estado"]) for x in ind["sin_doble_vuelta"]], [("aut19", "DATOS_ILEGIBLES")])
        self.assertIn("::warning title=DOBLE_VUELTA_APARTADA_DATOS_ILEGIBLES::aut19", buf.getvalue())

    def test_fila_ok_con_apartada_en_no_se_publica(self):
        """T-682b, defensa en profundidad: una fila OK (con ZIP) que lleve `apartada_en` se trata como apartada."""
        import test_t427_publicar_aut as tp
        ok19 = {"territorio": "aut19", "run": "3001", "estado": "OK", "eleccion": "2026-05", "sin_casar_pct": 0.0, "aproximado_en_distrito": False,
                "nivel": "seccion", "sha256_salida": tp.sha(tp.ZA), "clave_r2": tp.CLAVE,
                "apartada_en": {"run_p75": "8-1", "estado": "CUADRE_NO_OK", "motivo": "el cuadre de votos no es correcto"}}
        ind, err, out, ficheros = self.correr([ok19])
        self.assertEqual(err, "")
        self.assertIn("aut01/resultados_doble_vuelta.csv", ficheros)
        self.assertFalse(any(f.startswith("aut19/") for f in ficheros))
        self.assertEqual([(x["id"], x["estado"], x["motivo"]) for x in ind["sin_doble_vuelta"]],
                         [("aut19", "CUADRE_NO_OK", "el cuadre de votos no es correcto")])
        self.assertIn("DOBLE_VUELTA_APARTADA_CUADRE_NO_OK::aut19", out)
        # `apartada_en` ilegible o sin estado apartado: rechaza todo, no publica nada
        for a in ({"run_p75": "8-1"}, "x", {"estado": "OK", "motivo": "m"}, {"estado": "CUADRE_NO_OK"}):
            _, err, _, ficheros = self.correr([dict(ok19, apartada_en=a)])
            self.assertIn("INFORME_INCOMPLETO", err)
            self.assertEqual(ficheros, set())

    def test_apartada_sin_motivo_estado_desconocido_o_sin_ok_siguen_rechazando(self):
        for fila, ok, causa in (({"territorio": "aut19", "run": "1", "estado": "CUADRE_NO_OK"}, True, "INFORME_INCOMPLETO"),
                                ({"territorio": "aut19", "run": "1", "estado": "SHA_R2_DISTINTO", "motivo": "x"}, True, "INFORME_INCOMPLETO"),
                                ({"territorio": "aut19", "run": "1", "estado": "ERROR: OSError", "motivo": "x"}, True, "INFORME_INCOMPLETO"),
                                ({"territorio": "aut19", "run": "1", "estado": "CUADRE_NO_OK", "motivo": "x"}, False, "ningún aut OK")):
            _, err, _, ficheros = self.correr([fila], ok)
            self.assertIn(causa, err)
            self.assertEqual(ficheros, set())

if __name__ == "__main__":
    unittest.main()
