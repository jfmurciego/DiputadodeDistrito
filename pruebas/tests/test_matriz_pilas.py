#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: pruebas de la matriz de pilas de M01→M05 y de la comprobación de la pila instalada (M-A3-06)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: La pila del lock está admitida y una pila rechazada se rechaza con un mensaje que dice qué hacer
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: sin red y sin ejecutar el motor (la matriz real es una medición local, ver el registro de la PR): (1) `operacion/requirements.lock`
  está entre las pilas admitidas de `motor/configuracion/pilas_admitidas.json` (si cambia el lock sin medir la pila nueva, falla); (2) una pila
  rechazada del registro se rechaza con la causa y la orden que lo arregla; una pila desconocida es «no probada» y dice en qué difiere;
  (3) la comparación IGUAL / DISTINTO / FALLA / SIN_DATO y su tabla con valores escritos a mano; (4) huellas de contenido y canonización de
  informes con sha256 calculados fuera del código; (5) el diagnóstico de `ddd_unit_id` sobre un GeoJSON mínimo: pyogrio 0.11 y 0.12 omiten
  la columna y pyogrio 0.13 (GDAL 3.12) la lee como hora (los 53 ids de Álava quedan en 1), que es lo que hace abortar a M05; el prefijo de provincia
  decide (01-23 se lee como hora, 42 queda como texto en todas las pilas).
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A3-03, M-A3-06) halló que M05 solo corre en la pila congelada y que nadie compara pilas; sin esta prueba el
  lock podría subir de versión sin que nadie midiera la pila nueva.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOTOR = ROOT / "motor"
if str(MOTOR / "herramientas") not in sys.path:
    sys.path.insert(0, str(MOTOR / "herramientas"))

import matriz_pilas as mp  # noqa: E402

PAQUETES_DEL_LOCK = ("pandas", "PyYAML", "geopandas", "shapely", "numpy", "pyproj", "pyogrio")
# Pila de la medición de la auditoría (a3_motor.md, tabla 2.3, corrida gc1): pandas 3.0.5 / geopandas 1.1.4 / shapely 2.1.2 con pyogrio 0.13.0 (GDAL 3.12.4).
PILA_PANDAS3 = {"python": "3.11", "pandas": "3.0.5", "PyYAML": "6.0.2", "geopandas": "1.1.4", "shapely": "2.1.2", "numpy": "2.4.6",
                "pyproj": "3.7.2", "pyogrio": "0.13.0", "gdal": "3.12.4", "geos": "3.13.1"}

VERS_LOCK = {"python": "3.11", "pandas": "2.3.2", "PyYAML": "6.0.2", "geopandas": "1.1.1", "shapely": "2.1.1", "numpy": "2.4.6",
             "pyproj": "3.7.2", "pyogrio": "0.11.1", "gdal": "3.10.3", "geos": "3.13.1"}
VERS_MALA = {**VERS_LOCK, "pandas": "3.0.5", "geopandas": "1.1.4", "shapely": "2.1.2", "pyogrio": "0.13.0", "gdal": "3.12.4"}
MODULOS_OK = {m: "REF" for m in ("M01", "M02", "M03", "M04", "M05")}
REGISTRO_SINTETICO = {
    "esquema": "ddd.pilas-admitidas/1.0", "referencia": "lock",
    "pilas": [
        {"id": "lock", "estado": "admitida", "versiones": VERS_LOCK, "resultado": {"t1": MODULOS_OK}},
        {"id": "mala", "estado": "rechazada", "versiones": VERS_MALA,
         "causa": "M05 aborta con «una unidad territorial llega partida entre distritos».",
         "resultado": {"t1": {"M01": "IGUAL", "M02": "IGUAL", "M03": "IGUAL", "M04": "IGUAL", "M05": "FALLA"}}},
    ],
}


def _lock_independiente() -> dict[str, str]:
    """Las versiones del lock leídas con una expresión regular propia (no con `leer_lock`)."""
    texto = (ROOT / "operacion/requirements.lock").read_text(encoding="utf-8")
    return dict(re.findall(r"(?m)^([A-Za-z0-9_.-]+)==([0-9][0-9A-Za-z.]*)\s*$", texto))


def _ok(huellas: dict) -> dict:
    return {"estado_ejecucion": "OK", "huellas": huellas}


def _salida_de(argv: list[str]) -> tuple[int, str]:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        codigo = mp.main(argv)
    return codigo, buffer.getvalue()


class PilaDelLockYRegistro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registro = mp.cargar_registro()

    def test_el_lock_esta_entre_las_pilas_admitidas(self):
        lock = _lock_independiente()
        self.assertEqual(sorted(lock), sorted(PAQUETES_DEL_LOCK), "operacion/requirements.lock ya no fija exactamente estos paquetes: revisa la matriz")
        coinciden = [p for p in self.registro["pilas"] if p["estado"] == "admitida" and all(p["versiones"][k] == lock[k] for k in PAQUETES_DEL_LOCK)]
        self.assertTrue(coinciden, (
            "operacion/requirements.lock no figura entre las pilas admitidas de motor/configuracion/pilas_admitidas.json: mide la pila nueva con "
            "`python motor/herramientas/matriz_pilas.py matriz --pila lock=… --pila nueva=…` y anota el resultado antes de subir el lock"))
        self.assertEqual(coinciden[0]["id"], self.registro["referencia"], "la pila del lock debe ser la referencia de la matriz")
        veredicto = mp.clasificar_pila(coinciden[0]["versiones"], self.registro)
        self.assertEqual((veredicto["estado"], veredicto["pila"]), ("admitida", coinciden[0]["id"]))

    def test_una_pila_rechazada_se_rechaza_con_mensaje_accionable(self):
        veredicto = mp.clasificar_pila(PILA_PANDAS3, self.registro)
        self.assertEqual(veredicto["estado"], "rechazada", "la pila de la auditoría (pandas 3.0.5, pyogrio 0.13.0) debe seguir rechazada hasta que se arregle M05")
        mensaje = veredicto["mensaje"]
        self.assertIn("pila rechazada", mensaje)
        self.assertIn("M05", mensaje)  # qué módulo falla
        self.assertIn("unidad territorial llega partida entre distritos", mensaje)  # el síntoma literal de M05
        self.assertIn("pyogrio 0.13.0", mensaje)  # la causa: la frontera es la versión de pyogrio, no pandas 3
        self.assertIn("no es pandas 3", mensaje)
        self.assertIn("python -m pip install -r operacion/requirements.lock", mensaje)  # qué hacer

    def test_cada_pila_del_registro_se_clasifica_como_si_misma(self):
        for pila in self.registro["pilas"]:
            with self.subTest(pila=pila["id"]):
                veredicto = mp.clasificar_pila(pila["versiones"], self.registro)
                self.assertEqual(veredicto["pila"], pila["id"])
                self.assertEqual(veredicto["estado"], pila["estado"])

    def test_el_resultado_medido_es_coherente_con_el_estado(self):
        for pila in self.registro["pilas"]:
            celdas = [c for por_m in pila["resultado"].values() for c in por_m.values()]
            with self.subTest(pila=pila["id"]):
                self.assertTrue(set(celdas) <= set(mp.ESTADOS_CELDA), set(celdas))
                self.assertEqual(len(celdas), 5 * len(pila["resultado"]), "cada territorio medido declara M01…M05")
                if pila["estado"] == "admitida":
                    self.assertTrue(set(celdas) <= {"REF", "IGUAL"}, "una pila admitida solo puede tener módulos REF o IGUAL")
                else:
                    self.assertTrue({"FALLA", "DISTINTO"} & set(celdas), "una pila rechazada debe tener al menos un módulo que falla o difiere")

    def test_comprobar_da_los_codigos_de_salida_0_1_y_2(self):
        lock = next(p for p in self.registro["pilas"] if p["id"] == self.registro["referencia"])["versiones"]
        codigo, salida = _salida_de(["comprobar", "--versiones-json", json.dumps(lock)])
        self.assertEqual(codigo, 0)
        self.assertTrue(salida.startswith("pila admitida"), salida)
        codigo, salida = _salida_de(["comprobar", "--versiones-json", json.dumps(PILA_PANDAS3)])
        self.assertEqual(codigo, 1)
        self.assertTrue(salida.startswith("pila rechazada"), salida)
        codigo, salida = _salida_de(["comprobar", "--versiones-json", json.dumps({**lock, "numpy": "2.5.0"})])
        self.assertEqual(codigo, 2)
        self.assertIn("numpy 2.5.0 (lock 2.4.6)", salida)

    def test_requisitos_imprime_las_versiones_del_lock(self):
        codigo, salida = _salida_de(["requisitos", self.registro["referencia"]])
        self.assertEqual(codigo, 0)
        esperado = {f"{k}=={v}" for k, v in _lock_independiente().items()}
        self.assertEqual(set(salida.split()), esperado)


class ClasificarConRegistroSintetico(unittest.TestCase):
    def test_admitida_rechazada_y_no_probada(self):
        v = mp.clasificar_pila(VERS_LOCK, REGISTRO_SINTETICO)
        self.assertEqual((v["estado"], v["pila"]), ("admitida", "lock"))
        self.assertTrue(v["mensaje"].startswith("pila admitida (lock): python 3.11, pandas 2.3.2"), v["mensaje"])
        v = mp.clasificar_pila(VERS_MALA, REGISTRO_SINTETICO)
        self.assertEqual((v["estado"], v["pila"]), ("rechazada", "mala"))
        self.assertEqual(v["mensaje"], (
            "pila rechazada (mala): M05 aborta con «una unidad territorial llega partida entre distritos». Qué hacer: crea un entorno limpio e "
            "instala las versiones de operacion/requirements.lock (python -m pip install -r operacion/requirements.lock); no ejecutes M05 con esta pila."))
        v = mp.clasificar_pila({**VERS_LOCK, "numpy": "2.5.0"}, REGISTRO_SINTETICO)
        self.assertEqual((v["estado"], v["pila"]), ("no probada", None))
        self.assertIn("Difiere de la pila del lock en: numpy 2.5.0 (lock 2.4.6).", v["mensaje"])
        self.assertIn("matriz_pilas.py matriz", v["mensaje"])

    def test_un_paquete_ausente_o_otro_gdal_no_es_la_pila_admitida(self):
        for cambio, texto in (({"pyogrio": None, "gdal": None}, "pyogrio None (lock 0.11.1); gdal None (lock 3.10.3)"),
                              ({"gdal": "3.11.4"}, "gdal 3.11.4 (lock 3.10.3)"), ({"python": "3.12"}, "python 3.12 (lock 3.11)")):
            with self.subTest(cambio=cambio):
                v = mp.clasificar_pila({**VERS_LOCK, **cambio}, REGISTRO_SINTETICO)
                self.assertEqual(v["estado"], "no probada")
                self.assertIn(texto, v["mensaje"])

    def test_registro_mal_formado_dice_que_corregir(self):
        bueno = json.loads(json.dumps(REGISTRO_SINTETICO))
        casos = []
        sin_causa = json.loads(json.dumps(bueno)); del sin_causa["pilas"][1]["causa"]
        casos.append((sin_causa, "la pila rechazada mala necesita `causa`"))
        estado = json.loads(json.dumps(bueno)); estado["pilas"][0]["estado"] = "quizá"
        casos.append((estado, "tiene estado 'quizá'"))
        repetido = json.loads(json.dumps(bueno)); repetido["pilas"][1]["id"] = "lock"
        casos.append((repetido, "cada pila lleva un `id` único"))
        referencia = json.loads(json.dumps(bueno)); referencia["referencia"] = "otra"
        casos.append((referencia, "`referencia` debe ser el id de una pila"))
        incompleta = json.loads(json.dumps(bueno)); del incompleta["pilas"][0]["versiones"]["gdal"]
        casos.append((incompleta, "no declara ['gdal']"))
        vacia = {"esquema": "x", "pilas": []}
        casos.append((vacia, "`pilas` debe ser una lista no vacía"))
        with tempfile.TemporaryDirectory() as tmp:
            for i, (registro, texto) in enumerate(casos):
                ruta = Path(tmp) / f"r{i}.json"
                ruta.write_text(json.dumps(registro), encoding="utf-8")
                with self.subTest(esperado=texto):
                    with self.assertRaises(mp.ErrorPilas) as cm:
                        mp.cargar_registro(ruta)
                    self.assertIn(texto, str(cm.exception))


class CompararPilas(unittest.TestCase):
    M01 = {"geojson": "a", "informe": "b"}
    M02 = {"aristas": "c"}
    M03 = {"grafo": "d", "informe": "e"}
    M04 = {"geojson": "f", "informe": "g"}
    M05 = {"geojson": "h", "informe": "i"}

    def _resultados(self):
        base = {"M01": _ok(self.M01), "M02": _ok(self.M02), "M03": _ok(self.M03), "M04": _ok(self.M04), "M05": _ok(self.M05)}
        return {
            "lock": {"t1": base},
            "otra": {"t1": {**base, "M03": _ok({"grafo": "d", "informe": "X"}),
                            "M05": {"estado_ejecucion": "FALLA", "causa": "rc=1: M05: una unidad territorial llega partida entre distritos"}}},
            "rota": {"t1": {**base, "M02": {"estado_ejecucion": "FALLA", "causa": "rc=1: boom"},
                            "M03": {"estado_ejecucion": "NO_EJECUTADO"}, "M04": {"estado_ejecucion": "NO_EJECUTADO"},
                            "M05": {"estado_ejecucion": "NO_EJECUTADO"}}},
        }

    def test_estados_por_modulo(self):
        c = mp.comparar(self._resultados(), "lock")
        estados = {p: [c[p]["t1"][m]["estado"] for m in mp.MODULOS] for p in c}
        self.assertEqual(estados["lock"], ["REF"] * 5)
        self.assertEqual(estados["otra"], ["IGUAL", "IGUAL", "DISTINTO", "IGUAL", "FALLA"])
        self.assertEqual(estados["rota"], ["IGUAL", "FALLA", "SIN_DATO", "SIN_DATO", "SIN_DATO"])
        self.assertEqual(c["otra"]["t1"]["M03"]["causa"], "difiere: informe")
        self.assertEqual(c["rota"]["t1"]["M03"]["causa"], "no se ejecutó: falló un módulo anterior")

    def test_si_la_referencia_falla_no_hay_con_que_comparar(self):
        r = self._resultados()
        r["lock"]["t1"]["M04"] = {"estado_ejecucion": "FALLA", "causa": "rc=1: x"}
        c = mp.comparar(r, "lock")
        self.assertEqual(c["lock"]["t1"]["M04"]["estado"], "FALLA")
        self.assertEqual(c["otra"]["t1"]["M04"]["estado"], "SIN_DATO")
        self.assertEqual(c["otra"]["t1"]["M04"]["causa"], "la pila de referencia no produjo este módulo")

    def test_tabla_markdown(self):
        c = mp.comparar(self._resultados(), "lock")
        esperado = "\n".join([
            "| Territorio | Pila | M01 | M02 | M03 | M04 | M05 |",
            "|---|---|---|---|---|---|---|",
            "| t1 | lock (referencia) | REF | REF | REF | REF | REF |",
            "| t1 | otra | IGUAL | IGUAL | DISTINTO | IGUAL | FALLA |",
            "| t1 | rota | IGUAL | FALLA | SIN_DATO | SIN_DATO | SIN_DATO |",
            "",
            "- t1 · otra · M03: difiere: informe",
            "- t1 · otra · M05: rc=1: M05: una unidad territorial llega partida entre distritos",
            "- t1 · rota · M02: rc=1: boom",
        ])
        self.assertEqual(mp.tabla_markdown(c, ["lock", "otra", "rota"], ["t1"], "lock"), esperado)

    def test_contraste_con_el_registro(self):
        medido = {"lock": {"t1": {m: {"estado": "REF", "causa": ""} for m in mp.MODULOS}},
                  "mala": {"t1": {**{m: {"estado": "IGUAL", "causa": ""} for m in mp.MODULOS[:4]}, "M05": {"estado": "FALLA", "causa": "x"}}}}
        versiones = {"lock": VERS_LOCK, "mala": VERS_MALA}
        self.assertEqual(mp.contrastar_con_registro(medido, versiones, REGISTRO_SINTETICO, "lock"), ([], []))
        medido["mala"]["t1"]["M05"]["estado"] = "IGUAL"  # la pila rechazada dejó de fallar: el registro ya no dice la verdad
        discrepancias, no_registradas = mp.contrastar_con_registro(medido, versiones, REGISTRO_SINTETICO, "lock")
        self.assertEqual(discrepancias, ["t1 · mala (mala) · M05: el registro dice FALLA, la medición IGUAL"])
        self.assertEqual(no_registradas, [])
        medido["otra"] = medido["lock"]
        versiones["otra"] = {**VERS_LOCK, "numpy": "2.5.0"}
        _, no_registradas = mp.contrastar_con_registro(medido, versiones, REGISTRO_SINTETICO, "lock")
        self.assertEqual(len(no_registradas), 1)
        self.assertTrue(no_registradas[0].startswith("otra: pila no probada"), no_registradas)


class HuellasDeContenido(unittest.TestCase):
    def test_canonizar_informe_ordena_claves_quita_lo_volatil_y_sustituye_la_raiz(self):
        entrada = '{"b": 1, "elapsed_s": 3.2, "a": {"generated_at": "hoy", "ruta": "/tmp/x/y.json"}}'
        canon = mp.canonizar_informe(entrada, "/tmp/x")
        self.assertEqual(canon, b'{"a":{"ruta":"<RAIZ>/y.json"},"b":1}')
        self.assertEqual(mp.sha256_bytes(canon), "1eb7062be2d4f857a6d56a030a596f24f075018c58bbb1ea31e6f699f49e854a")  # sha256sum del literal
        self.assertEqual(mp.canonizar_informe('{"b": 1, "a": 2}'), b'{"a":2,"b":1}')

    def test_huellas_de_un_modulo_con_ficheros_sinteticos(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            with zipfile.ZipFile(cache / "t_2025_m01_secciones_poblacion.geojson.zip", "w") as z:
                z.writestr("cualquier_nombre.geojson", '{"type":"FeatureCollection","features":[]}')
            (cache / "t_2025_m01_informe.json").write_text('{"b": 1, "a": 2}', encoding="utf-8")
            (cache / "t_2025_m02_adyacencias.jsonl").write_bytes(f'{{"u":"{tmp}/y"}}\n'.encode("utf-8"))
            self.assertEqual(mp.huellas_modulo(cache, "t", "M01", tmp), {
                "geojson": "ed778c73ea51338d6576fb5992b189f2b94d9f3d5e199f46c1af520d6b0b3e6c",  # sha256sum del contenido, no del ZIP
                "informe": "d3626ac30a87e6f7a6428233b3c68299976865fa5508e4267c5415c76af7a772"})
            self.assertEqual(mp.huellas_modulo(cache, "t", "M02", tmp), {"aristas": "8870273b0a9c759642faf68763f6c9f6c6066a4ca592faf4c97c9f1743d37df4"})
            with self.assertRaises(mp.ErrorPilas) as cm:
                mp.huellas_modulo(cache, "t", "M03", tmp)
            self.assertIn("M03 terminó sin escribir t_2025_m03_grafo.json", str(cm.exception))

    def test_el_zip_se_compara_por_contenido_no_por_fecha(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / "t_2025_m01_informe.json").write_text("{}", encoding="utf-8")
            sumas = []
            for fecha in ((2020, 1, 1, 0, 0, 0), (2026, 12, 18, 9, 30, 0)):
                with zipfile.ZipFile(cache / "t_2025_m01_secciones_poblacion.geojson.zip", "w") as z:
                    z.writestr(zipfile.ZipInfo("x.geojson", date_time=fecha), '{"type":"FeatureCollection","features":[]}')
                sumas.append(mp.huellas_modulo(cache, "t", "M01", tmp)["geojson"])
            self.assertEqual(sumas[0], sumas[1])


class DiagnosticoDeUnitId(unittest.TestCase):
    def test_veredictos_con_valores_escritos_a_mano(self):
        omite = {"filas": 240, "ids_json": 53, "ejemplo_json": "01:01001:M", "ogr": {"lee": True, "columna": False}}
        colapsa = {"filas": 240, "ids_json": 53, "ejemplo_json": "01:01001:M",
                   "ogr": {"lee": True, "columna": True, "dtype": "object", "tipo_valor": "time", "ids_tras_str": 1}}
        fiel = {**colapsa, "ogr": {**colapsa["ogr"], "tipo_valor": "str", "ids_tras_str": 53}}
        no_lee = {"filas": 0, "ids_json": 0, "ogr": {"lee": False, "error": "ImportError: no hay geopandas"}}
        self.assertTrue(mp.veredicto_unit_id(omite).startswith("OGR_OMITE_COLUMNA"))
        self.assertTrue(mp.veredicto_unit_id(fiel).startswith("OGR_FIEL"))
        self.assertTrue(mp.veredicto_unit_id(no_lee).startswith("OGR_NO_LEE"))
        self.assertIn("ImportError: no hay geopandas", mp.veredicto_unit_id(no_lee))
        v = mp.veredicto_unit_id(colapsa)
        self.assertTrue(v.startswith("OGR_COLAPSA_IDS"), v)
        self.assertIn("53 ids distintos", v)
        self.assertIn("quedan en 1", v)
        self.assertIn("como time", v)

    @staticmethod
    def diagnostico_de_un_geojson_minimo(prefijo: str) -> dict:
        """Tres secciones y dos unidades («PP:PP001:M» repetida) de la provincia `prefijo`, leídas con la pila instalada."""
        def punto(x, seccion, unidad):
            return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [x, 0.0]},
                    "properties": {"CUSEC_KEY": seccion, "ddd_unit_id": unidad, "district_id": 1}}
        u1, u2 = f"{prefijo}:{prefijo}001:M", f"{prefijo}:{prefijo}002:M"
        coleccion = {"type": "FeatureCollection", "features": [punto(0.0, f"{prefijo}00101001", u1), punto(1.0, f"{prefijo}00201001", u2),
                                                               punto(2.0, f"{prefijo}00101002", u1)]}
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "m04.zip"
            with zipfile.ZipFile(ruta, "w") as z:
                z.writestr("m04.geojson", json.dumps(coleccion))
            with contextlib.redirect_stderr(io.StringIO()):  # pyogrio avisa «Skipping field ddd_unit_id» por stderr
                return mp.diagnostico_en_este_interprete(str(ruta))

    def test_un_prefijo_de_provincia_mayor_que_23_se_lee_como_texto_en_cualquier_pila(self):
        """El prefijo decide, no K: «42:…» (Soria) no parece una hora y OGR lo conserva; «01:…» sí (el diagnóstico de abajo)."""
        d = self.diagnostico_de_un_geojson_minimo("42")
        if not d["ogr"].get("lee", False):  # entorno sin geopandas: no hay lectura que comparar
            self.assertTrue(mp.veredicto_unit_id(d).startswith("OGR_NO_LEE"))
            return
        self.assertEqual((d["filas"], d["ids_json"], d["ejemplo_json"]), (3, 2, "42:42001:M"))
        self.assertEqual(d["ogr"].get("tipo_valor"), "str")
        self.assertEqual(d["ogr"]["ids_tras_str"], 2)
        self.assertTrue(mp.veredicto_unit_id(d).startswith("OGR_FIEL"), mp.veredicto_unit_id(d))

    def test_geojson_minimo_con_los_ids_de_m04(self):
        """Reproduce la causa sin ejecutar el motor: tres secciones, dos unidades («01:01001:M» repetida), con la pila instalada."""
        d = self.diagnostico_de_un_geojson_minimo("01")
        self.assertEqual((d["filas"], d["ids_json"], d["ejemplo_json"]), (3, 2, "01:01001:M"))
        codigo = mp.veredicto_unit_id(d).split(":")[0]
        self.assertIn(codigo, {"OGR_OMITE_COLUMNA", "OGR_COLAPSA_IDS", "OGR_FIEL", "OGR_NO_LEE"})
        registro = mp.cargar_registro()
        pila = mp.clasificar_pila(mp.versiones_instaladas(), registro)["pila"]
        if codigo != "OGR_NO_LEE" and pila == registro["referencia"]:  # en la pila del lock (CI) pyogrio 0.11 omite la columna y M05 lee el JSON
            self.assertEqual(codigo, "OGR_OMITE_COLUMNA")
        if codigo != "OGR_NO_LEE" and pila is not None and pila != registro["referencia"]:
            esperado = next(p for p in registro["pilas"] if p["id"] == pila)
            self.assertEqual(codigo == "OGR_COLAPSA_IDS", esperado["estado"] == "rechazada", "el registro y la lectura de pyogrio no cuentan lo mismo")


class ContratoDerivado(unittest.TestCase):
    def test_solo_cambian_la_raiz_y_las_entradas(self):
        real = {"io": {"project_root": {"path": "../../.."},
                       "input": {"seccionado": {"path": "inputs/seccionado_2025.zip", "container": "zip", "archive_member": "", "section_key_col": "CUSEC"},
                                 "population_cip": {"paths": ["inputs/65034.csv.zip"], "sep": ";", "container": "zip", "archive_member": "65034.csv",
                                                    "pop_col": "Total", "encoding": "utf-8-sig"}},
                       "cache": {"dir": "territorios/t/.cache/ddd/preparacion/{run_name}"}},
                "territory_contract": {"k_districts": 3}, "validation": {"population_floor_ratio": 0.85}}
        derivado = mp.contrato_derivado(real, "nac01")
        self.assertEqual(derivado["io"]["project_root"], {"path": ".."})
        self.assertEqual(derivado["io"]["input"]["seccionado"], {"path": "datos/seccionado_nac01_2025.zip", "container": "zip",
                                                                  "archive_member": "SECC_CE_20250101.shp", "section_key_col": "CUSEC"})
        self.assertEqual(derivado["io"]["input"]["population_cip"], {"paths": ["datos/poblacion_nac01_2025.csv"], "sep": "\t", "container": "file",
                                                                       "archive_member": "", "pop_col": "Total", "encoding": "utf-8-sig"})
        self.assertEqual(derivado["io"]["cache"], real["io"]["cache"])
        self.assertEqual((derivado["territory_contract"], derivado["validation"]), (real["territory_contract"], real["validation"]))
        self.assertEqual(real["io"]["project_root"], {"path": "../../.."}, "no modifica el contrato original")

    def test_rechaza_territorios_con_particiones_fisicas(self):
        real = {"io": {"input": {"seccionado": {}, "population_cip": {}}}, "validation": {"hard_partition_mode": "physical_components"}}
        with self.assertRaises(mp.ErrorPilas) as cm:
            mp.contrato_derivado(real, "nac35")
        self.assertIn("nac35 exige particiones físicas", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
