#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests del lector único de geodatos `ddd_core.lector_geodatos` y de su uso en M02, M03 y M06 (M-A8-18)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Línea de registro del lector usado y comprobación cruzada
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: (1) con pyogrio forzado a fallar, `leer_geodatos` abre el fichero con geopandas y deja UNA línea de registro con el lector y el motivo del
  salto; (2) un buffer en memoria llega entero al segundo lector aunque el primero lo haya consumido; (3) con la comprobación cruzada (parámetro o
  variable de entorno `DDD_LECTOR_GEODATOS_CRUZADO`) falla si los dos lectores devuelven columnas, tipos, CRS, filas, índice, `attrs`, valores (o la
  clase de un valor ausente: `None` frente a `NaN`) o geometrías distintos, o si uno no abre el origen; apagada por defecto (el segundo lector no se llama); (4) la lectura devuelve lo mismo que la cascada antigua
  (`_gpd_read_file` de M02/M03/M06 hasta 7.5.2/7.7.0/7.2.6, copiada aquí) sobre un GeoJSON escrito a mano; (5) M02, M03 y M06 ya no llevan su copia
  y su `load_geojson_any` deja la línea de registro; (6) `lector_geodatos.py` no entra en la huella de M05.
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A8-11, M-A8-18) halló `_gpd_read_file` copiada en M02, M03 y M06 con `except Exception: pass`: un lector que
  caía no dejaba rastro. Los valores esperados son literales deducidos a mano del GeoJSON de tres cajas de 1 m (filas, tipos, CRS, áreas) y las
  líneas de registro escritas a mano; ninguno se recalcula con el código bajo prueba. La igualdad de las salidas de M01-M06 con los lectores antiguo y
  nuevo (Soria y Baleares) se midió fuera de la suite y consta en el registro de la PR; aquí la cubre el ejemplo de Soria
  (`test_ejemplo_soria_m01_m03`, huellas de contenido del README).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import geopandas as gpd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))

from ddd_core import lector_geodatos as LG  # noqa: E402

# Tres cajas de 1 m de lado en EPSG:25830 (contiguas en x). Columnas: texto, entero, decimal. Valores escritos a mano.
GEOJSON = {
    "type": "FeatureCollection",
    "name": "cajas",
    "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::25830"}},
    "features": [
        {"type": "Feature", "properties": {"CUSEC_KEY": "0100100001", "POP": 10, "DENS": 1.5},
         "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}},
        {"type": "Feature", "properties": {"CUSEC_KEY": "0100100002", "POP": 20, "DENS": 2.5},
         "geometry": {"type": "Polygon", "coordinates": [[[1, 0], [2, 0], [2, 1], [1, 1], [1, 0]]]}},
        {"type": "Feature", "properties": {"CUSEC_KEY": "0100100003", "POP": 30, "DENS": 3.5},
         "geometry": {"type": "Polygon", "coordinates": [[[2, 0], [3, 0], [3, 1], [2, 1], [2, 0]]]}},
    ],
}
TEXTO = json.dumps(GEOJSON)
COLUMNAS = ["CUSEC_KEY", "POP", "DENS", "geometry"]


def _lector_antiguo(path_or_buf, layer=None):
    """Copia literal de `_gpd_read_file` de M02/M03/M06 (hasta M02 7.5.2, M03 7.7.0, M06 7.2.6): la cascada que sustituye `leer_geodatos`."""
    try:
        import pyogrio
        return pyogrio.read_dataframe(path_or_buf, layer=layer)
    except Exception:
        pass
    try:
        return gpd.read_file(path_or_buf, layer=layer, engine="pyogrio")
    except Exception:
        return gpd.read_file(path_or_buf, layer=layer)


def _cargar(nombre: str, fichero: str):
    spec = importlib.util.spec_from_file_location(nombre, ROOT / "motor" / "modulos" / fichero)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="ddd_lector_")
        self.addCleanup(self._tmp.cleanup)
        self.carpeta = Path(self._tmp.name)
        self.geojson = self.carpeta / "cajas.geojson"
        self.geojson.write_text(TEXTO, encoding="utf-8")
        self.zip_geojson = self.carpeta / "cajas.geojson.zip"
        with zipfile.ZipFile(self.zip_geojson, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("cajas.geojson", TEXTO)
        self.lineas: list = []

    def leer(self, origen, **kw):
        return LG.leer_geodatos(origen, registro=self.lineas.append, **kw)

    def assertLecturaEsperada(self, frame):
        """Lo que dice el GeoJSON de arriba, escrito a mano: 3 filas, columnas y orden, enteros y decimales, EPSG:25830, cajas de 1 m²."""
        self.assertEqual(list(frame.columns), COLUMNAS)
        self.assertEqual(len(frame), 3)
        self.assertEqual(frame["CUSEC_KEY"].tolist(), ["0100100001", "0100100002", "0100100003"])
        self.assertEqual(frame["POP"].dtype.kind, "i")  # entero (GDAL lee los enteros de un GeoJSON que caben en 32 bits como int32)
        self.assertEqual(frame["POP"].tolist(), [10, 20, 30])
        self.assertEqual(str(frame["DENS"].dtype), "float64")
        self.assertEqual(frame["DENS"].tolist(), [1.5, 2.5, 3.5])
        self.assertEqual(frame.crs.to_epsg(), 25830)
        self.assertEqual([float(a) for a in frame.geometry.area], [1.0, 1.0, 1.0])


class LineaDeRegistro(_Base):
    def test_pyogrio_abre_el_fichero_y_lo_dice(self):
        frame = self.leer(str(self.geojson))
        self.assertLecturaEsperada(frame)
        self.assertEqual(self.lineas, ["[lector_geodatos] cajas.geojson: leído con pyogrio (filas=3)"])

    def test_pyogrio_forzado_a_fallar_deja_el_lector_y_el_motivo(self):
        """Aceptación de M-A8-18: el primer lector falla y el registro lo cuenta; el fichero se abre con geopandas."""
        with mock.patch.object(LG, "_leer_con_pyogrio", side_effect=RuntimeError("GDAL no puede abrir el origen")):
            frame = self.leer(str(self.geojson))
        self.assertLecturaEsperada(frame)
        self.assertEqual(self.lineas, [
            "[lector_geodatos] cajas.geojson: leído con geopandas (filas=3); "
            "pyogrio no pudo abrirlo: RuntimeError: GDAL no puede abrir el origen"])

    def test_sin_registro_explicito_la_linea_sale_por_la_salida_de_errores(self):
        salida, errores = io.StringIO(), io.StringIO()
        with mock.patch.object(LG, "_leer_con_pyogrio", side_effect=ValueError("sin driver")), \
                contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
            LG.leer_geodatos(str(self.geojson))
        self.assertEqual(salida.getvalue(), "")
        self.assertEqual(errores.getvalue(),
                         "[lector_geodatos] cajas.geojson: leído con geopandas (filas=3); pyogrio no pudo abrirlo: ValueError: sin driver\n")

    def test_si_los_dos_lectores_fallan_se_registra_y_se_relanza_el_ultimo(self):
        with mock.patch.object(LG, "_leer_con_pyogrio", side_effect=RuntimeError("uno")), \
                mock.patch.object(LG, "_leer_con_geopandas", side_effect=OSError("dos")):
            with self.assertRaises(OSError) as ctx:
                self.leer(str(self.geojson))
        self.assertEqual(str(ctx.exception), "dos")
        self.assertIsInstance(ctx.exception.__context__, RuntimeError)
        self.assertEqual(self.lineas, ["[lector_geodatos] cajas.geojson: ningún lector pudo abrirlo; pyogrio: RuntimeError: uno; geopandas: OSError: dos"])

    def test_un_fichero_que_no_es_geodato_falla_con_los_dos_lectores_reales(self):
        malo = self.carpeta / "malo.geojson"
        malo.write_text("esto no es un GeoJSON", encoding="utf-8")
        with self.assertRaises(Exception):
            self.leer(str(malo))
        self.assertEqual(len(self.lineas), 1)
        self.assertTrue(self.lineas[0].startswith("[lector_geodatos] malo.geojson: ningún lector pudo abrirlo; pyogrio: "), self.lineas[0])

    def test_el_buffer_en_memoria_llega_entero_al_segundo_lector(self):
        """El primer lector consume el buffer y falla; antes el segundo lo encontraba agotado."""
        def consume_y_falla(origen, capa):
            origen.read()
            raise RuntimeError("falla tras leer")
        buffer = io.BytesIO(TEXTO.encode("utf-8"))
        with mock.patch.object(LG, "_leer_con_pyogrio", side_effect=consume_y_falla):
            frame = self.leer(buffer, etiqueta="cajas.geojson.zip!cajas.geojson")
        self.assertLecturaEsperada(frame)
        self.assertEqual(self.lineas, [
            "[lector_geodatos] cajas.geojson.zip!cajas.geojson: leído con geopandas (filas=3); pyogrio no pudo abrirlo: RuntimeError: falla tras leer"])

    def test_sin_etiqueta_un_buffer_se_llama_memoria_y_bytes_tambien_vale(self):
        self.assertLecturaEsperada(self.leer(io.BytesIO(TEXTO.encode("utf-8"))))
        self.assertLecturaEsperada(self.leer(TEXTO.encode("utf-8")))
        self.assertEqual(self.lineas, ["[lector_geodatos] <memoria>: leído con pyogrio (filas=3)"] * 2)


class MismaLecturaQueAntes(_Base):
    def _iguales(self, antiguo, nuevo):
        self.assertEqual(list(antiguo.columns), list(nuevo.columns))
        self.assertEqual([str(d) for d in antiguo.dtypes], [str(d) for d in nuevo.dtypes])
        self.assertEqual(antiguo.crs, nuevo.crs)
        self.assertEqual(antiguo.geometry.to_wkt().tolist(), nuevo.geometry.to_wkt().tolist())
        self.assertTrue(antiguo.drop(columns="geometry").equals(nuevo.drop(columns="geometry")))

    def test_ruta_y_buffer_dan_lo_mismo_que_la_cascada_antigua(self):
        self._iguales(_lector_antiguo(str(self.geojson)), self.leer(str(self.geojson)))
        self._iguales(_lector_antiguo(io.BytesIO(TEXTO.encode("utf-8"))), self.leer(io.BytesIO(TEXTO.encode("utf-8"))))

    def test_la_lectura_por_geopandas_tambien_es_la_misma(self):
        with mock.patch.object(LG, "_leer_con_pyogrio", side_effect=RuntimeError("forzado")):
            self._iguales(_lector_antiguo(str(self.geojson)), self.leer(str(self.geojson)))


class ComprobacionCruzada(_Base):
    def _segundo_lector(self, modificar):
        """Parchea el segundo lector: lee de verdad con geopandas y le aplica `modificar` (una divergencia fabricada)."""
        real = LG._leer_con_geopandas

        def lector(origen, capa):
            return modificar(real(origen, capa))
        return mock.patch.object(LG, "_leer_con_geopandas", side_effect=lector)

    def _exige_discordancia(self, modificar, *esperados):
        with self._segundo_lector(modificar):
            with self.assertRaises(LG.LectoresDiscordantesError) as ctx:
                self.leer(str(self.geojson), comprobar_cruzado=True)
        self.assertEqual(len(self.lineas), 1)
        self.assertIn("comprobación cruzada FALLIDA", self.lineas[0])
        for esperado in esperados:
            self.assertIn(esperado, str(ctx.exception))
            self.assertIn(esperado, self.lineas[0])

    def test_los_dos_lectores_reales_coinciden(self):
        frame = self.leer(str(self.geojson), comprobar_cruzado=True)
        self.assertLecturaEsperada(frame)
        self.assertEqual(self.lineas, [
            "[lector_geodatos] cajas.geojson: leído con pyogrio y comprobado con geopandas (filas=3, columnas=4): "
            "mismo esquema, mismos valores y mismas geometrías"])

    def test_tipo_de_columna_distinto(self):
        self._exige_discordancia(lambda g: g.astype({"POP": "float64"}), "tipo distinto en la columna 'POP': pyogrio=int", "geopandas=float64")

    def test_columnas_distintas(self):
        self._exige_discordancia(lambda g: g.rename(columns={"DENS": "DENSIDAD"}),
                                 "columnas distintas: pyogrio=['CUSEC_KEY', 'POP', 'DENS', 'geometry'] "
                                 "geopandas=['CUSEC_KEY', 'POP', 'DENSIDAD', 'geometry']")

    def test_crs_distinto(self):
        self._exige_discordancia(lambda g: g.set_crs(4326, allow_override=True), "CRS distinto")

    def test_numero_de_filas_distinto(self):
        self._exige_discordancia(lambda g: g.iloc[:2], "número de filas distinto: pyogrio=3 geopandas=2")

    def test_valores_distintos_con_el_mismo_esquema(self):
        def cambia(g):
            g = g.copy()
            g.loc[1, "POP"] = 21
            return g
        self._exige_discordancia(cambia, "valores distintos en la columna 'POP'")

    def test_geometria_distinta_aunque_el_esquema_sea_igual(self):
        def desplaza(g):
            g = g.copy()
            g["geometry"] = g.geometry.translate(0.5, 0.0)
            return g
        self._exige_discordancia(desplaza, "geometrías distintas en 3 de 3 filas (la primera, la fila 0)")

    def test_una_sola_geometria_distinta_se_cuenta(self):
        def cambia_la_ultima(g):
            g = g.copy()
            geoms = g.geometry.tolist()
            geoms[2] = geoms[2].buffer(0.001)
            g["geometry"] = gpd.GeoSeries(geoms, index=g.index, crs=g.crs)
            return g
        self._exige_discordancia(cambia_la_ultima, "geometrías distintas en 1 de 3 filas (la primera, la fila 2)")

    def test_indice_distinto_aunque_los_valores_sean_los_mismos(self):
        # `reset_index(drop=True)` en la comparación de valores lo ocultaba: un lector que numera las filas con otra base (p. ej. con el FID) difiere
        self._exige_discordancia(lambda g: g.set_index(g.index + 10), "índice distinto: pyogrio=RangeIndex(0..2, 3) geopandas=RangeIndex(10..12, 3)")

    def test_attrs_distintos(self):
        def con_attrs(g):
            g = g.copy()
            g.attrs["origen"] = "otro lector"
            return g
        self._exige_discordancia(con_attrs, "attrs distintos: pyogrio={} geopandas={'origen': 'otro lector'}")

    def test_ausente_none_frente_a_nan_aunque_los_valores_sean_iguales(self):
        """`Series.equals` da por iguales `None` y `NaN`; para quien lee después (`is None`, JSON, un `==`) no lo son."""
        import numpy as np
        nulo = json.loads(TEXTO)
        nulo["features"][1]["properties"]["CUSEC_KEY"] = None
        (self.carpeta / "nulo.geojson").write_text(json.dumps(nulo), encoding="utf-8")

        def nan_en_vez_de_none(g):
            g = g.copy()
            g["CUSEC_KEY"] = g["CUSEC_KEY"].where(g["CUSEC_KEY"].notna(), np.nan)
            return g
        # control: sin mutar, los dos lectores coinciden también con un nulo
        self.assertEqual(LG.comparar_lecturas(LG._leer_con_pyogrio(str(self.carpeta / "nulo.geojson"), None),
                                              LG._leer_con_geopandas(str(self.carpeta / "nulo.geojson"), None)), [])
        with self._segundo_lector(nan_en_vez_de_none):
            with self.assertRaises(LG.LectoresDiscordantesError) as ctx:
                self.leer(str(self.carpeta / "nulo.geojson"), comprobar_cruzado=True)
        self.assertIn("valores ausentes de otra clase en la columna 'CUSEC_KEY': pyogrio={'NoneType': 1} geopandas={'float': 1}", str(ctx.exception))

    def test_un_lector_que_no_abre_el_origen_es_una_discrepancia(self):
        with mock.patch.object(LG, "_leer_con_pyogrio", side_effect=RuntimeError("sin pyogrio")):
            with self.assertRaises(LG.LectoresDiscordantesError) as ctx:
                self.leer(str(self.geojson), comprobar_cruzado=True)
        self.assertEqual(str(ctx.exception), "cajas.geojson: comprobación cruzada: pyogrio no pudo abrir cajas.geojson y el otro lector sí: "
                                             "RuntimeError: sin pyogrio")
        self.assertIsInstance(ctx.exception.__cause__, RuntimeError)

    def test_si_ninguno_abre_el_origen_se_relanza_el_error_del_lector(self):
        with mock.patch.object(LG, "_leer_con_pyogrio", side_effect=RuntimeError("uno")), \
                mock.patch.object(LG, "_leer_con_geopandas", side_effect=OSError("dos")):
            with self.assertRaises(OSError):
                self.leer(str(self.geojson), comprobar_cruzado=True)
        self.assertEqual(self.lineas, ["[lector_geodatos] cajas.geojson: ningún lector pudo abrirlo; pyogrio: RuntimeError: uno; geopandas: OSError: dos"])

    def test_apagada_por_defecto_el_segundo_lector_no_se_llama(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(LG.VARIABLE_COMPROBACION_CRUZADA, None)
            with mock.patch.object(LG, "_leer_con_geopandas") as segundo:
                self.assertLecturaEsperada(self.leer(str(self.geojson)))
        segundo.assert_not_called()

    def test_la_variable_de_entorno_la_activa_y_el_parametro_manda(self):
        real = LG._leer_con_geopandas
        for valor in ("1", "true", "SI", "sí", "yes", "on"):
            with mock.patch.dict(os.environ, {LG.VARIABLE_COMPROBACION_CRUZADA: valor}), \
                    mock.patch.object(LG, "_leer_con_geopandas", side_effect=real) as segundo:
                self.leer(str(self.geojson))
                self.assertEqual(segundo.call_count, 1, valor)
        for valor in ("", "0", "no", "false", "quizá"):
            with mock.patch.dict(os.environ, {LG.VARIABLE_COMPROBACION_CRUZADA: valor}), \
                    mock.patch.object(LG, "_leer_con_geopandas", side_effect=real) as segundo:
                self.leer(str(self.geojson))
                self.assertEqual(segundo.call_count, 0, valor)
        with mock.patch.dict(os.environ, {LG.VARIABLE_COMPROBACION_CRUZADA: "1"}), \
                mock.patch.object(LG, "_leer_con_geopandas", side_effect=real) as segundo:
            self.leer(str(self.geojson), comprobar_cruzado=False)
            self.assertEqual(segundo.call_count, 0)
        with mock.patch.dict(os.environ, {LG.VARIABLE_COMPROBACION_CRUZADA: "0"}), \
                mock.patch.object(LG, "_leer_con_geopandas", side_effect=real) as segundo:
            self.leer(str(self.geojson), comprobar_cruzado=True)
            self.assertEqual(segundo.call_count, 1)

    def test_con_la_variable_activa_una_divergencia_para_la_ejecucion(self):
        with mock.patch.dict(os.environ, {LG.VARIABLE_COMPROBACION_CRUZADA: "1"}), \
                self._segundo_lector(lambda g: g.astype({"POP": "float64"})):
            with self.assertRaises(LG.LectoresDiscordantesError):
                self.leer(str(self.geojson))

    def test_resultado_nunca_espacial_se_compara_sin_geometria(self):
        """`comparar_lecturas` con dos tablas sin geometría (un DataFrame corriente) no falla por falta de CRS ni de columna de geometría."""
        import pandas as pd
        a = pd.DataFrame({"x": [1, 2]})
        self.assertEqual(LG.comparar_lecturas(a, a.copy()), [])
        self.assertEqual(LG.comparar_lecturas(a, pd.DataFrame({"x": [1, 3]})), ["valores distintos en la columna 'x'"])


class ModulosM02M03M06(_Base):
    @classmethod
    def setUpClass(cls):
        cls.m02 = _cargar("ddd_m02_lector", "02_construir_adyacencias.py")
        cls.m03 = _cargar("ddd_m03_lector", "03_construir_grafo.py")
        cls.m06 = _cargar("ddd_m06_lector", "06_consolidar_distritos.py")

    def test_ninguno_conserva_su_copia_y_los_tres_usan_el_lector_unico(self):
        for modulo in (self.m02, self.m03, self.m06):
            self.assertFalse(hasattr(modulo, "_gpd_read_file"), modulo.__name__)
            self.assertIs(modulo.leer_geodatos, LG.leer_geodatos, modulo.__name__)

    def test_ni_el_texto_de_los_tres_define_otra_vez_la_cascada(self):
        for fichero in ("02_construir_adyacencias.py", "03_construir_grafo.py", "06_consolidar_distritos.py"):
            texto = (ROOT / "motor" / "modulos" / fichero).read_text(encoding="utf-8")
            codigo = "\n".join(linea for linea in texto.splitlines() if not linea.lstrip().startswith("#"))
            self.assertNotIn("def _gpd_read_file", codigo, fichero)
            self.assertNotIn("pyogrio.read_dataframe", codigo, fichero)
            self.assertIn("from ddd_core.lector_geodatos import leer_geodatos", codigo, fichero)

    def test_load_geojson_any_de_cada_modulo_lee_y_deja_la_linea(self):
        for modulo in (self.m02, self.m03, self.m06):
            with self.subTest(modulo=modulo.__name__):
                errores = io.StringIO()
                with contextlib.redirect_stderr(errores):
                    plano = modulo.load_geojson_any(str(self.geojson))
                    comprimido = modulo.load_geojson_any(str(self.zip_geojson))
                self.assertLecturaEsperada(plano)
                self.assertLecturaEsperada(comprimido)
                self.assertEqual(errores.getvalue(),
                                 "[lector_geodatos] cajas.geojson: leído con pyogrio (filas=3)\n"
                                 "[lector_geodatos] cajas.geojson.zip!cajas.geojson: leído con pyogrio (filas=3)\n")

    def test_con_pyogrio_caido_cada_modulo_lee_por_geopandas_y_lo_cuenta(self):
        for modulo in (self.m02, self.m03, self.m06):
            with self.subTest(modulo=modulo.__name__):
                errores = io.StringIO()
                with mock.patch.object(LG, "_leer_con_pyogrio", side_effect=RuntimeError("caído")), contextlib.redirect_stderr(errores):
                    comprimido = modulo.load_geojson_any(str(self.zip_geojson))
                self.assertLecturaEsperada(comprimido)
                self.assertEqual(errores.getvalue(),
                                 "[lector_geodatos] cajas.geojson.zip!cajas.geojson: leído con geopandas (filas=3); "
                                 "pyogrio no pudo abrirlo: RuntimeError: caído\n")

    def test_la_version_de_cabecera_es_la_que_declara_cada_modulo_en_su_salida(self):
        """M03 y M06 escriben su versión en el informe: debe ser la de la cabecera (no se queda en la anterior al subirla)."""
        for fichero, patron in (("02_construir_adyacencias.py", "OK v{v} edges="), ("03_construir_grafo.py", '"version":"{v}"'),
                                ("06_consolidar_distritos.py", '"version": "{v}"')):
            texto = (ROOT / "motor" / "modulos" / fichero).read_text(encoding="utf-8")
            version = next(linea.split(":", 1)[1].strip() for linea in texto.splitlines() if linea.startswith("VERSIÓN:"))
            self.assertIn(patron.format(v=version), texto, fichero)


class FueraDeLaHuellaDeM05(unittest.TestCase):
    def test_el_lector_no_entra_en_el_cierre_de_importaciones_de_m05(self):
        """Tocar `ddd_core/lector_geodatos.py` no invalida los M05/M06 previos: ningún fichero del motor M05 lo importa."""
        from herramientas.huella_checkpoint_m05 import ENGINE_FILES
        self.assertNotIn("ddd_core/lector_geodatos.py", ENGINE_FILES)


if __name__ == "__main__":
    unittest.main()
