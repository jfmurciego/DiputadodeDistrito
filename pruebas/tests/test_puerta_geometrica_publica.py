#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de la puerta geométrica de la publicación (M-A6-01, auditoría 17-12-2026)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `validar_geojson_publico` falla ante cuatro mutaciones sintéticas (auto-intersección en lazo, hueco en la numeración de ids,
  coordenada fuera de rango, `expected_districts` = 0), pasa un GeoJSON válido y avisa (sin fallar) de un solape pequeño; `paquete_datos_abiertos.validar`
  la llama sobre cada GeoJSON del paquete y `publicar_doble_vuelta` la usa solo como aviso. Los valores esperados son literales
  (1° de arco ≈ 111,19 km; la numeración 1..3 de nac01 es la de datos/abiertos/INDEX.json), no recalculados con el código probado.
"""
import contextlib
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import paquete_datos_abiertos as pq  # noqa: E402
import publicar_doble_vuelta as pdv  # noqa: E402
import validar_geojson_publico as vgp  # noqa: E402

HERRAMIENTA = ROOT / "motor/herramientas/validar_geojson_publico.py"
LAZO = [[0.0, 0.0], [1.0, 1.0], [1.0, 0.0], [0.0, 1.0], [0.0, 0.0]]  # corbata: los lados 1 y 3 se cruzan en (0,5; 0,5)


def cuadrado(i, x0=None, id_=None, prop="distrito"):
    x = float(i) if x0 is None else x0
    return {"type": "Feature", "properties": {prop: i if id_ is None else id_},
            "geometry": {"type": "Polygon", "coordinates": [[[x, 0.0], [x + 1, 0.0], [x + 1, 1.0], [x, 1.0], [x, 0.0]]]}}


def coleccion(*features):
    return json.dumps({"type": "FeatureCollection", "features": list(features)}).encode()


def con_geometria(i, coordenadas, tipo="Polygon"):
    return {"type": "Feature", "properties": {"distrito": i}, "geometry": {"type": tipo, "coordinates": coordenadas}}


VALIDO = coleccion(cuadrado(1), cuadrado(2), cuadrado(3))  # tres cuadrados vecinos: comparten lado, no solapan


class Mutaciones(unittest.TestCase):
    """Cuatro mutaciones que deben FALLAR, el caso válido y el solape pequeño."""

    def test_valido_pasa(self):
        r = vgp.validar_geojson(VALIDO, 3, exigir_shapely=True)
        self.assertTrue(r["ok"], r["errores"])
        self.assertEqual((r["errores"], r["invalidos"], r["distritos"], r["esperados"]), ([], [], 3, 3))
        self.assertEqual(r["solapes"]["pares"], 0)
        self.assertIsNotNone(r["shapely"])

    def test_autointersecion_en_lazo_falla(self):
        r = vgp.validar_geojson(coleccion(cuadrado(1), con_geometria(2, [LAZO]), cuadrado(3)), 3)
        self.assertFalse(r["ok"])
        self.assertEqual([x["distrito"] for x in r["invalidos"]], ["d2"])
        self.assertTrue(r["invalidos"][0]["motivo"].startswith("Self-intersection"), r["invalidos"])
        self.assertTrue(any("geometría no válida" in e for e in r["errores"]), r["errores"])

    def test_hueco_en_la_numeracion_falla(self):
        r = vgp.validar_geojson(coleccion(cuadrado(1), cuadrado(2), cuadrado(3, id_=4)), 3)
        self.assertFalse(r["ok"])
        self.assertIn("distritos del GeoJSON [1, 2, 4] distintos de 1..3", r["errores"])
        self.assertEqual(r["ids"], {"repetidos": [], "faltan": [3], "sobran": [4]})

    def test_coordenada_fuera_de_rango_falla(self):
        for malo in ([0.0, 95.0], [200.0, 0.5], [3_100_000.0, 2_000_000.0]):  # latitud, longitud y metros EPSG:3035 en un GeoJSON CRS84
            with self.subTest(coordenada=malo):
                sucio = cuadrado(2)
                sucio["geometry"]["coordinates"][0][1] = malo
                r = vgp.validar_geojson(coleccion(cuadrado(1), sucio, cuadrado(3)), 3)
                self.assertFalse(r["ok"])
                self.assertTrue(any("fuera de rango WGS84" in e for e in r["errores"]), r["errores"])

    def test_expected_districts_cero_o_ausente_falla(self):
        for k in (0, None, -3, True, "3", 3.0):
            with self.subTest(expected_districts=k):
                r = vgp.validar_geojson(VALIDO, k)
                self.assertFalse(r["ok"])
                self.assertTrue(any("expected_districts es obligatorio" in e for e in r["errores"]), r["errores"])

    def test_solape_pequeno_avisa_y_no_falla(self):
        eps = 1e-10  # grados: ≈ 1,24 m² entre dos cuadrados de 1° de lado
        r = vgp.validar_geojson(coleccion(cuadrado(1, x0=0.0), cuadrado(2, x0=1.0 - eps)), 2)  # [0,1] y [1-eps,2-eps]
        self.assertTrue(r["ok"], r["errores"])
        self.assertEqual(r["solapes"]["pares"], 1)
        esperado = eps * (111.19e3) ** 2 * math.cos(math.radians(0.5))  # 1° de arco ≈ 111,19 km; el solape se centra en lat 0,5°
        self.assertAlmostEqual(r["solapes"]["area_m2"], esperado, delta=0.02)
        self.assertTrue(any(a.startswith("solape menor entre distritos: 1 par,") for a in r["avisos"]), r["avisos"])

    def test_solape_grande_falla(self):
        r = vgp.validar_geojson(coleccion(cuadrado(1, x0=0.0), cuadrado(2, x0=0.9999)), 2)  # franja de 1e-4° ≈ 1,2e6 m²
        self.assertFalse(r["ok"])
        self.assertTrue(any("solape entre distritos por encima del tope" in e for e in r["errores"]), r["errores"])
        self.assertEqual(r["solapes"]["pares"], 1)

    def test_un_hueco_entre_distritos_solo_avisa(self):
        # rejilla 3x3 sin el cuadrado central: 8 distritos y un hueco de 1°² dentro de la unión
        celdas = [(x, y) for y in range(3) for x in range(3) if (x, y) != (1, 1)]
        fs = []
        for n, (x, y) in enumerate(celdas, 1):
            f = cuadrado(n, x0=float(x))
            f["geometry"]["coordinates"] = [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]]
            fs.append(f)
        r = vgp.validar_geojson(coleccion(*fs), 8)
        self.assertTrue(r["ok"], r["errores"])
        self.assertEqual(r["huecos"]["n"], 1)
        self.assertTrue(any("1 hueco entre distritos" in a for a in r["avisos"]), r["avisos"])

    def test_coordenada_no_finita_falla(self):
        crudo = VALIDO.replace(b"[1.0, 1.0]", b"[NaN, 1.0]", 1)
        self.assertIn(b"NaN", crudo)
        r = vgp.validar_geojson(crudo, 3)
        self.assertFalse(r["ok"])
        self.assertTrue(any("no finitas" in e for e in r["errores"]), r["errores"])

    def test_geometrias_vacias_o_de_otro_tipo_fallan(self):
        for g in (con_geometria(2, []), con_geometria(2, [[0.5, 0.5]], "Point"), con_geometria(2, [[[0, 0], [1, 0], [0, 0]]]),
                  con_geometria(2, [[[0, 0], [1, 0], [1, 1], [0, 1]]])):  # vacía, punto, anillo corto, anillo sin cerrar
            with self.subTest(geometria=g["geometry"]):
                r = vgp.validar_geojson(coleccion(cuadrado(1), g, cuadrado(3)), 3)
                self.assertFalse(r["ok"])
                self.assertTrue(any("problemas de estructura" in e for e in r["errores"]), r["errores"])

    def test_json_roto_coleccion_vacia_y_otro_tipo_fallan(self):
        for datos in (b"{no es json", b"[]", coleccion(), json.dumps({"type": "Feature"}).encode()):
            with self.subTest(datos=datos[:20]):
                r = vgp.validar_geojson(datos, 3)
                self.assertFalse(r["ok"])
                self.assertTrue(r["errores"])

    def test_ids_repetidos_o_ausentes_fallan(self):
        sin_id = cuadrado(3)
        sin_id["properties"] = {}
        for fs in ((cuadrado(1), cuadrado(2, id_=1), cuadrado(3)), (cuadrado(1), cuadrado(2), sin_id), (cuadrado(0), cuadrado(1), cuadrado(2))):
            with self.subTest(ids=[f["properties"] for f in fs]):
                r = vgp.validar_geojson(coleccion(*fs), 3)
                self.assertFalse(r["ok"])

    def test_numero_de_distritos_distinto_de_k_falla(self):
        r = vgp.validar_geojson(VALIDO, 4)
        self.assertFalse(r["ok"])
        self.assertIn("número de distritos 3 distinto de expected_districts 4", r["errores"])

    def test_sin_shapely_se_degrada_y_se_puede_exigir(self):
        with mock.patch.object(vgp, "_cargar_shapely", return_value=None):
            r = vgp.validar_geojson(VALIDO, 3, exigir_shapely=False)
            self.assertTrue(r["ok"], r["errores"])
            self.assertTrue(any(a.startswith("shapely no está instalado") for a in r["avisos"]), r["avisos"])
            self.assertFalse(vgp.validar_geojson(VALIDO, 3, exigir_shapely=True)["ok"])
            # sin shapely siguen funcionando las comprobaciones que no lo necesitan
            self.assertFalse(vgp.validar_geojson(coleccion(cuadrado(1), cuadrado(2, id_=5)), 2)["ok"])
            self.assertFalse(vgp.validar_geojson(VALIDO, 0)["ok"])
            with mock.patch.dict("os.environ", {vgp.ENV_EXIGIR: "1"}):
                self.assertFalse(vgp.validar_geojson(VALIDO, 3)["ok"])  # la variable de entorno equivale a --exigir-shapely

    def test_una_excepcion_interna_no_deja_pasar(self):
        with mock.patch.object(vgp, "_solapes", side_effect=RuntimeError("boom")):
            r = vgp.validar_geojson(VALIDO, 3)
        self.assertFalse(r["ok"])
        self.assertTrue(any("validación interrumpida: RuntimeError: boom" in e for e in r["errores"]), r["errores"])


class Ejecutable(unittest.TestCase):
    """Como script (salida JSON y rc) y sobre un paquete con INDEX.json."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def escribir(self, nombre, datos):
        f = self.tmp / nombre
        f.write_bytes(datos)
        return f

    def script(self, *args):
        p = subprocess.run([sys.executable, "-I", str(HERRAMIENTA), *map(str, args)], capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr

    def test_script_ok_y_ko_con_rc_claros(self):
        rc, out, _ = self.script(self.escribir("ok.geojson", VALIDO), "--esperados", 3)
        self.assertEqual(rc, 0)
        j = json.loads(out)
        self.assertTrue(j["ok"])
        self.assertEqual((j["herramienta"], j["version"], j["distritos"]), ("validar_geojson_publico", "1.0.0", 3))
        malo = self.escribir("lazo.geojson", coleccion(cuadrado(1), con_geometria(2, [LAZO]), cuadrado(3)))
        rc, out, err = self.script(malo, "--esperados", 3)
        self.assertEqual(rc, 1)
        self.assertFalse(json.loads(out)["ok"])
        self.assertIn("::error::", err)
        rc, out, _ = self.script(self.tmp / "ok.geojson", "--esperados", 0)
        self.assertEqual(rc, 1)  # K = 0 falla (antes pasaba)
        rc, out, _ = self.script(self.tmp / "ok.geojson")
        self.assertEqual(rc, 1)  # K ausente falla
        rc, out, _ = self.script(self.tmp / "no_existe.geojson", "--esperados", 3)
        self.assertEqual(rc, 1)
        rc, _, _ = self.script()
        self.assertEqual(rc, 2)  # argumentos incorrectos

    def test_main_como_funcion(self):
        f = self.escribir("ok.geojson", VALIDO)
        with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(vgp.main([str(f), "--esperados", "3", "--exigir-shapely"]), 0)
        self.assertTrue(json.loads(o.getvalue())["ok"])
        # propiedad y base de id configurables (la doble vuelta usa `district_id` 1..K; el M06 interno, `district_id` 0..K-1)
        g = self.escribir("dv.geojson", coleccion(*[cuadrado(i, id_=i - 1, prop="district_id") for i in (1, 2, 3)]))
        with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(vgp.main([str(g), "--esperados", "3", "--propiedad-id", "district_id", "--base-id", "0"]), 0)
            self.assertEqual(vgp.main([str(g), "--esperados", "3", "--propiedad-id", "district_id"]), 1)

    def test_paquete_con_index(self):
        (self.tmp / "nac01").mkdir()
        (self.tmp / "nac01" / "distritos.geojson").write_bytes(VALIDO)
        (self.tmp / "nac02").mkdir()
        (self.tmp / "nac02" / "distritos.geojson").write_bytes(coleccion(cuadrado(1), con_geometria(2, [LAZO])))
        idx = {"territorios": {"nac01": {"n_distritos": 3, "geojson": {"ruta": "nac01/distritos.geojson"}},
                               "nac02": {"n_distritos": 2, "geojson": {"ruta": "nac02/distritos.geojson"}},
                               "nac03": {"geojson": {"ruta": "nac03/distritos.geojson"}}}}  # sin fichero: lo señala validar(), no la puerta
        (self.tmp / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        r = vgp.validar_paquete(self.tmp)
        self.assertFalse(r["ok"])
        self.assertEqual((r["ficheros"], r["distritos"], r["invalidos"]), (2, 5, 1))
        self.assertTrue(r["resultados"]["nac01"]["ok"])
        self.assertFalse(r["resultados"]["nac02"]["ok"])
        idx["territorios"]["nac01"].pop("n_distritos")  # K ausente en INDEX.json
        (self.tmp / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        self.assertTrue(any("expected_districts es obligatorio" in e for e in vgp.validar_paquete(self.tmp)["resultados"]["nac01"]["errores"]))


class LlamadaDesdeValidar(unittest.TestCase):
    """`paquete_datos_abiertos.validar` pasa cada GeoJSON del paquete por la puerta; el contrato de salida sigue igual."""

    def paquete(self, geojson: bytes, n_distritos=None):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        real = ROOT / "datos/abiertos"
        (tmp / "nac01").mkdir()
        (tmp / "nac01" / "distritos.geojson").write_bytes(geojson)
        shutil.copyfile(real / "nac01" / "resultados.csv", tmp / "nac01" / "resultados.csv")
        idx = json.loads((real / "INDEX.json").read_text(encoding="utf-8"))
        idx["territorios"] = {"nac01": idx["territorios"]["nac01"]}
        self.assertEqual(idx["territorios"]["nac01"]["n_distritos"], 3)  # literal oficial de INDEX.json: nac01 (Álava) tiene 3 distritos
        if n_distritos is not None:
            idx["territorios"]["nac01"]["n_distritos"] = n_distritos
        idx["territorios"]["nac01"]["geojson"]["sha256"] = pq.sha(geojson)
        (tmp / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        shutil.copyfile(real / "index.html", tmp / "index.html")
        pq.empaquetar(tmp)
        return tmp

    def test_paquete_valido_pasa_e_informa(self):
        tmp = self.paquete(VALIDO)
        informe = {}
        self.assertEqual(pq.validar(tmp, exigir_geometria=True, informe=informe), [])
        g = informe["geometria"]
        self.assertEqual((g["ok"], g["ficheros"], g["distritos"], g["invalidos"]), (True, 1, 3, 0))
        self.assertEqual(pq.validar(tmp), [])  # la firma antigua `validar(raiz)` sigue valiendo

    def test_validar_rechaza_el_lazo(self):
        tmp = self.paquete(coleccion(cuadrado(1), con_geometria(2, [LAZO]), cuadrado(3)))
        err = pq.validar(tmp)
        self.assertEqual(len(err), 1, err)  # solo la geometría: sha256, ids y votos del paquete cuadran
        self.assertTrue(err[0].startswith("nac01: 1 distritos con geometría no válida: d2: Self-intersection"), err)

    def test_validar_rechaza_k_cero_y_ids_rotos(self):
        err = pq.validar(self.paquete(coleccion(), n_distritos=0))
        self.assertTrue(any("expected_districts es obligatorio" in e for e in err), err)
        err = pq.validar(self.paquete(coleccion(cuadrado(1), cuadrado(2), cuadrado(3, id_=4))))
        self.assertEqual(sum("distintos de 1..3" in e for e in err), 1, err)  # el aviso de ids no se duplica

    def test_main_validar_imprime_el_resumen_y_sale_con_rc(self):
        tmp = self.paquete(VALIDO)
        with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(pq.main(["validar", str(tmp)]), 0)
        self.assertIn("puerta geométrica: 1 GeoJSON, 3 distritos, 0 inválidos, 0 pares solapados", o.getvalue())
        self.assertTrue(o.getvalue().rstrip().endswith("paquete válido"))
        malo = self.paquete(coleccion(cuadrado(1), con_geometria(2, [LAZO]), cuadrado(3)))
        with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e:
            self.assertEqual(pq.main(["validar", str(malo)]), 1)
        self.assertIn("1 errores", o.getvalue())
        self.assertIn("::error::nac01: 1 distritos con geometría no válida", e.getvalue())

    def test_sin_shapely_validar_avisa_y_con_exigir_falla(self):
        tmp = self.paquete(VALIDO)
        with mock.patch.object(vgp, "_cargar_shapely", return_value=None):
            self.assertEqual(pq.validar(tmp), [])
            with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e:
                self.assertEqual(pq.main(["validar", str(tmp)]), 0)
            self.assertEqual(e.getvalue().count("shapely no está instalado"), 1)  # una sola vez, no una por territorio
            self.assertIn("sin shapely solo se comprueban estructura, rango, ids y K", o.getvalue())  # el resumen no presume de lo que no ha medido
            self.assertEqual(sum("shapely no está instalado" in x for x in pq.validar(tmp, exigir_geometria=True)), 1)  # un error, no uno por territorio
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(pq.main(["validar", str(tmp), "--exigir-geometria"]), 1)


class DobleVueltaSoloAviso(unittest.TestCase):
    """`publicar_doble_vuelta` informa de la geometría simplificada y NO bloquea."""

    def test_geometria_simplificada_rota_avisa_sin_lanzar(self):
        # dos distritos que se solapan 1e-4°; Douglas-Peucker (0,0005°) los deja como están
        publico = coleccion(cuadrado(1, x0=0.0), cuadrado(2, x0=0.9999))
        geo = pdv.procesar_geometria("nac99", publico, {1, 2})
        res = pdv._puerta_geometrica(geo, 2)
        self.assertFalse(res["ok"])
        self.assertTrue(any("solape entre distritos por encima del tope" in e for e in res["errores"]), res["errores"])
        with contextlib.redirect_stderr(io.StringIO()) as e, contextlib.redirect_stdout(io.StringIO()) as o:
            pdv._avisar_geometria({"nac99": res})
        self.assertIn("::warning::[doble_vuelta] nac99: geometría simplificada: solape entre distritos", e.getvalue())
        self.assertIn("1 de 1 territorios con problemas", e.getvalue())
        self.assertEqual(o.getvalue(), "")  # la salida estándar de `publicar` no cambia

    def test_geometria_correcta_no_avisa(self):
        geo = pdv.procesar_geometria("nac99", VALIDO, {1, 2, 3})
        res = pdv._puerta_geometrica(geo, 3)
        self.assertTrue(res["ok"], res["errores"])
        with contextlib.redirect_stderr(io.StringIO()) as e:
            pdv._avisar_geometria({"nac99": res})
        self.assertNotIn("::warning::", e.getvalue())

    def test_un_fallo_de_la_puerta_es_un_aviso_no_una_excepcion(self):
        with mock.patch.object(vgp, "validar_geojson", side_effect=RuntimeError("boom")):
            res = pdv._puerta_geometrica(b"{}", 3)
        self.assertTrue(res["ok"])
        self.assertIn("puerta geométrica no ejecutada (RuntimeError: boom)", res["avisos"][0])
        with contextlib.redirect_stderr(io.StringIO()) as e:
            pdv._avisar_geometria({"nac99": res})
        self.assertIn("::warning::[doble_vuelta] puerta geométrica no ejecutada", e.getvalue())

    def test_la_puerta_no_se_puede_endurecer_por_entorno(self):
        with mock.patch.object(vgp, "_cargar_shapely", return_value=None), mock.patch.dict("os.environ", {vgp.ENV_EXIGIR: "1"}):
            res = pdv._puerta_geometrica(pdv.procesar_geometria("nac99", VALIDO, {1, 2, 3}), 3)
        self.assertTrue(res["ok"], res["errores"])  # sin shapely y con la variable puesta, la doble vuelta solo avisa


if __name__ == "__main__":
    unittest.main()
