#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: M01-M06 sobre un país sintético sin parentesco con España (inventario ejecutable de acoplamientos)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
FUNCIÓN: ejecutar la cadena M01→M06 y la validación de producción sobre «Cuadrícula», un país INVENTADO (3 regiones × 4 distritos
  administrativos × 20 celdas en rejilla, CRS proyectado, clave de unidad de 7 caracteres 1+2+4 con letras y cifras, columnas REGION,
  DISTRITO_ADM, CELDA_ID, HAB). Lo que el motor hace hoy sin tocar código se afirma con valores de verdad de la rejilla y con sha256
  dorados; lo que falla por acoplamiento a España queda como fallo esperado de `unittest` (decorador) con el fichero y la línea responsables y la
  tarea de la auditoría que lo cierra. Cuando una tarea se implemente, su fallo esperado pasa a «éxito inesperado» y la CI avisa:
  entonces se quita el decorador, se fija la huella y se borra el pin «hoy …» de la entrada (INVENTARIO).
ESTADO: vigente — M-A9GOB-17 (auditoría 18-12); no cambia ningún módulo ni criterio del motor.
CAMBIOS: fichero nuevo.
MOTIVO: M-A9GOB-17 (escala mundial): sin un segundo país ejecutable no se sabe qué está acoplado a España; cada fallo es una tarea.
ANTERIOR: ninguna (fichero nuevo)

DATOS: todo es inventado (ver pruebas/tests/fixtures/pais_sintetico/LEEME.md); ningún dato oficial, sin red.
CÓMO REGENERAR las huellas doradas (solo si cambia a propósito una salida de M01-M06 o el generador): con el entorno de pruebas,
  `python pruebas/tests/test_pais_sintetico_m01_m06.py --huellas` imprime los diccionarios a pegar en HUELLAS_*. Comparan el contenido
  descomprimido de los GeoJSON (los zip llevan fecha), nunca los informes con rutas absolutas.
SEGUNDO TEST RÁPIDO: la clase `AlcanceRapidoHoy` ejecuta solo lo que hoy funciona (M01 con la clave española adaptada, sin cadena) y
  prueba, sin cadena, lo que no (funciones de M01 y del resolutor de ids), en torno a un segundo.
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


G = _cargar("pais_sintetico_generador", ROOT / "pruebas/tests/fixtures/pais_sintetico/generador.py")
NOMBRES = ("preparar_base_territorial", "construir_adyacencias", "construir_grafo",
           "generar_semillas", "optimizar_distritos", "consolidar_distritos")
M01 = "motor/modulos/01_preparar_base_territorial.py"
PARAMS = {"nativa": "config/xx_cuadricula_2025.yaml", "clave_espanola": "config/xx_cuadricula_ce_2025.yaml"}
RUN = {"nativa": "xx_cuadricula_2025", "clave_espanola": "xx_cuadricula_ce_2025"}
K_POR_REGION = {"A": 3, "B": 4, "C": 3}  # Hamilton con K=10 sobre 82.921, 108.464 y 78.926 hab.: cuotas 3,07 · 4,01 · 2,92 → 3,4,3
POBLACION_TOTAL = 270311                   # suma de las 240 celdas del generador (literal de su ejecución con semilla 20261218)

# Huellas de las fuentes que escribe el generador (sha256 de los bytes). Mismos bytes en cada ejecución.
HUELLAS_FUENTES = {
    "nativa": {
        "config/xx_cuadricula_2025.yaml": "cef29e4f7adba5dd95baa4b0d03c023866c61ca9bcae1e3e94b09119a6880c38",
        "configuracion/catalogo_territorios_espana_2025.yaml": "0250be0617b939263d5322ac0cee306c765d1109a4b7e7799d58e0d5c553fafc",
        "inputs/MANIFEST.sha256": "cc88a88c1bb9598a5584751a9f0db384993cdc9d4d0554a42e05b8a416645868",
        "inputs/celdas_2025.geojson": "a8ebb1736264e9d6eac8a30bb1e87e203a5c3bec75806d73b10cc9e4acac79ee",
        "inputs/poblacion_2025.csv": "a1f726c9000d02b0540b08b601e00779dce521b842c6c2dbeccef72f51c2210d",
    },
    "clave_espanola": {
        "config/xx_cuadricula_ce_2025.yaml": "1b2ddd7b6d9a31139148a3bd9c8e23afef1e360e3fdc7565a3c25574d47f6074",
        "configuracion/catalogo_territorios_espana_2025.yaml": "f6448b167f7ba1ce71d64d89d2ffd0efd5fb56a9bc96ccc6c4316d2b799a25e6",
        "inputs/MANIFEST.sha256": "f29ba6f0fba98c17a6f787c0b7b45f4a7cf06f8d531cfef0f3e3363047c44624",
        "inputs/celdas_2025.geojson": "cefd0539cc5e97c048188b5ba0354d41d2b519dc6acae9ee9ec879fac272fa5d",
        "inputs/poblacion_2025.csv": "2a954f69907d0814f787cb7d4089046d2dd58c0a08d36d7534e806c1d002430c",
    },
}
# Huellas de las salidas de M01-M06 con la clave española adaptada (contenido, no zip) y de M02/M03 con la clave nativa.
HUELLAS_ADAPTADA = {
    "m01_geojson_interior": "f2f060c1882c5e426a2319e8a0a53451e57e5090c9c848ff0ce4006f554a2461",
    "m02_adyacencias": "3158798427992b0e9e38b267b4c345f9105359fc13d7d604aa83d3fb1a78f8e3",
    "m03_grafo": "9a4a1ad5e279fc50878b8a051d873d81f85a7788a42562851eb29c09013f242c",
    "m06_resumen": "d611281e6914dd0bc5b149fc3331352c4b2f18a367662c36b690674bbbf9bc36",
    "m06_composicion": "74e28923ce5451e5c47ff63fe0d7d6b429d8a46c727082df0cb1f100c3f28c4c",
    "m06_catalogo": "0276d4cc69a08c97a0d4d95ce34874e86346ba521fbbc79ccb1549c4d360ec28",
}
HUELLAS_NATIVA_M02_M03 = {
    "m02_adyacencias": "34e12b50dc86f9f79b991818e5ac3242f08a214382d357c451cc71859a40bf40",
    "m03_grafo": "27ad97a0c47635f4db9584f13ef52500485fbf6ac475550bd44a6e6ec7a440e2",
}

# Inventario: cada acoplamiento a España que este país hace visible. `ancla` es un fragmento del código responsable: la línea se busca
# en el momento (no se fija) para que el mensaje diga siempre dónde está hoy y para que un cambio ajeno que desplace líneas no rompa el test;
# si el fragmento desaparece (alguien cerró la tarea), `LineasDelInventario` avisa de que hay que actualizar esta tabla.
INVENTARIO = {
    "P17-01": dict(etapa="M01", tarea="M-A2-18", fichero=M01, ancla="def normalize_section_key",
                   causa="la clave de sección son 10 cifras fijas (`SECTION_KEY_LEN`, `\\d{10}`): «A01C001» no tiene clave y M01 aborta con SECTION_ID_INVALID (con `strict=False`, el comportamiento anterior a M01 7.4.0, se forzaba a 10 cifras y «A01C001» y «B01C001» colisionaban)"),
    "P17-02": dict(etapa="M01", tarea="M-A2-18", fichero=M01, ancla="scope &= normalized.str[:2].isin(province_codes)",
                   causa="la región es siempre `clave[:2]` y los códigos de región se rellenan a 2 con `zfill(2)` (otros puntos: `prov = [str(x).zfill(2)…]`, `…str[:2].isin(prov)`)"),
    "P17-03": dict(etapa="M03", tarea="M-A2-18", fichero="motor/modulos/03_construir_grafo.py",
                   ancla="gx[province_field]=gx[province_field].astype(str).str.zfill(2)",
                   causa="región y distrito se rellenan a 2 y 5 con `zfill`: el informe de auditoría de M03 llama «0A» a la región «A» y «00A01» al distrito «A01»"),
    "P17-04": dict(etapa="M04", tarea="M-A9GOB-19", fichero="motor/ddd_core/m04_formacion_global.py",
                   ancla="secs.append(Seccion(sid, pop[sid], str(r[provf]).zfill(2), mun))",
                   causa="la región de cada sección se rellena a 2 (`«A»→«0A»`) pero el reparto declarado (`province_districts`) llega sin rellenar a Deslinde: COMPONENTES_DECLARADO_FUERA y M04 aborta (otros `zfill(2)`: 04_generar_semillas.py, m04_seed_engine.py)"),
    "P17-05": dict(etapa="M06", tarea="M-A9GOB-19", fichero="motor/modulos/06_consolidar_distritos.py",
                   ancla="df[province_field] = df[province_field].astype(str).str.zfill(2)",
                   causa="la salida lleva «0A» donde la fuente dice «A» (y `validar_ejecucion` no encuentra la región declarada: «provincia A: distritos=0»)"),
    "P17-06": dict(etapa="admisión", tarea="M-A9GOB-07", fichero="motor/ddd_core/territory_contract.py",
                   ancla="catalogo_territorios_espana_2025.yaml",
                   causa="el catálogo que valida K y autorización se busca siempre en `configuracion/catalogo_territorios_espana_2025.yaml`"),
    "P17-07": dict(etapa="M01", tarea="M-A9GOB-19", fichero=M01, ancla='"CPRO IN ("',
                   causa="el filtro temprano del seccionado en zip usa el campo literal `CPRO`: con otro nombre cae al aviso «filtro temprano no disponible» y lee todo"),
    "P17-09": dict(etapa="admisión", tarea="M-A9GOB-07", fichero="motor/ddd_core/territory_contract.py",
                   ancla='M02_CRS_NO_METRICO: working_crs=',
                   causa="la admisión de M02 solo acepta una lista cerrada de CRS métricos de España (EPSG:3035, 25828-25831, 32628-32631): un país en otra zona UTM (aquí EPSG:32633) se rechaza aunque M01-M06 lo procesan"),
    "P17-08": dict(etapa="resolutor de ids", tarea="M-A9GOB-07", fichero="motor/ddd_core/territorio_ids.py",
                   ancla='raise IdTerritorioDesconocido(f"id de territorio desconocido: {s!r} (ni viejo',
                   causa="solo se resuelven los ids de la tabla maestra española (`nacNN`/`autNN`); un territorio de otro país no existe para `resolver_id`/`ambito`"),
}


def linea(fichero: str, ancla: str) -> int:
    for n, texto in enumerate((ROOT / fichero).read_text(encoding="utf-8").splitlines(), 1):
        if ancla in texto:
            return n
    raise AssertionError(f"{fichero}: ya no contiene {ancla!r}; actualiza INVENTARIO (¿se cerró la tarea?)")


def donde(clave: str) -> str:
    e = INVENTARIO[clave]
    return (f"FALLO CONOCIDO {clave} [{e['etapa']}] {e['causa']} -> {e['fichero']}:{linea(e['fichero'], e['ancla'])} "
            f"· lo cierra {e['tarea']}")


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _interior_geojson(zip_path: Path) -> bytes:
    with zipfile.ZipFile(zip_path) as z:
        nombre = next(n for n in z.namelist() if n.lower().endswith(".geojson"))
        return z.read(nombre)


class Etapa:
    def __init__(self, rc: int, salida: str):
        self.rc, self.salida = rc, salida


def _entorno() -> dict:
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = "0"
    return env


def correr(n: int, params: Path) -> Etapa:
    script = ROOT / "motor/modulos" / f"{n:02d}_{NOMBRES[n - 1]}.py"
    p = subprocess.run([sys.executable, str(script), "--params", str(params)], cwd=ROOT, env=_entorno(), text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return Etapa(p.returncode, p.stdout)


def validar(params: Path) -> Etapa:
    """`validar_ejecucion.py` escribe su informe en `ejecuciones/<run_id>` de la raíz: se limpia al terminar."""
    run_id = f"p17-sintetico-{uuid.uuid4().hex[:8]}"
    existia = (ROOT / "ejecuciones").exists()
    try:
        p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/validar_ejecucion.py"), "--params", str(params),
                            "--run-id", run_id], cwd=ROOT, env=_entorno(), text=True, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT)
    finally:
        shutil.rmtree(ROOT / "ejecuciones" / run_id, ignore_errors=True)
        if not existia:
            with contextlib.suppress(OSError):
                (ROOT / "ejecuciones").rmdir()
    return Etapa(p.returncode, p.stdout)


def preparar(destino: Path, variante: str) -> Path:
    G.escribir(destino, variante)
    return destino / PARAMS[variante]


def poner_m01_equivalente(destino: Path, variante: str) -> None:
    """Sustituye a M01 con el valor de verdad de la rejilla (solo para la variante que M01 no admite)."""
    salida = destino / "cache" / RUN[variante] / "m01_celdas_poblacion.geojson.zip"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_bytes(G.zip_m01_equivalente(variante))


def leer_csv(ruta: Path) -> list[dict]:
    with ruta.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def huellas_salidas(destino: Path, variante: str, etapas: str) -> dict:
    """sha256 del CONTENIDO determinista de las salidas (zip por su GeoJSON interior; sin informes con rutas)."""
    c = destino / "cache" / RUN[variante]
    out = {}
    if "1" in etapas:
        out["m01_geojson_interior"] = _sha(_interior_geojson(c / "m01_celdas_poblacion.geojson.zip"))
    if "2" in etapas:
        out["m02_adyacencias"] = _sha((c / "m02_adyacencias.jsonl").read_bytes())
    if "3" in etapas:
        out["m03_grafo"] = _sha((c / "m03_grafo.json").read_bytes())
    if "6" in etapas:
        for k, f in (("m06_resumen", "m06_resumen_distritos.csv"), ("m06_composicion", "m06_composicion_distritos.csv"),
                     ("m06_catalogo", "m06_catalogo_distritos.csv")):
            out[k] = _sha((c / f).read_bytes())
    return out


class _ConPais(unittest.TestCase):
    """Base: carpeta temporal por clase."""

    @classmethod
    def carpeta(cls) -> Path:
        td = tempfile.TemporaryDirectory(prefix="ddd_pais_sintetico_")
        cls.addClassCleanup(td.cleanup)
        return Path(td.name)


class GeneradorDeterminista(unittest.TestCase):
    def test_dos_ejecuciones_dan_los_mismos_bytes_y_los_de_las_huellas_fijas(self):
        for variante, esperado in HUELLAS_FUENTES.items():
            with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
                self.assertEqual(G.escribir(a, variante), G.escribir(b, variante), variante)
                self.assertEqual(G.escribir(a, variante), esperado, f"{variante}: cambió el generador (regenera HUELLAS_FUENTES)")

    def test_estructura_distinta_de_la_espanola(self):
        celdas = G.celdas()
        self.assertEqual(len(celdas), 240)
        self.assertEqual({c["REGION"] for c in celdas}, {"A", "B", "C"})
        self.assertEqual(len({c["DISTRITO_ADM"] for c in celdas}), 12)
        for d in {c["DISTRITO_ADM"] for c in celdas}:
            self.assertEqual(sum(c["DISTRITO_ADM"] == d for c in celdas), 20, d)
        claves = [c["CELDA_ID"] for c in celdas]
        self.assertEqual(len(set(claves)), 240)
        for k in claves:
            self.assertRegex(k, r"^[ABC]\d{2}C\d{3}$")           # 1 + 2 + 4 caracteres, letras y cifras
            self.assertEqual(len(k), 7)
            self.assertFalse(k.isdigit())
        self.assertEqual(G.poblacion_total(), POBLACION_TOTAL)
        self.assertEqual(G.poblacion_por_region(), {"A": 82921, "B": 108464, "C": 78926})
        self.assertEqual(G.hamilton(G.poblacion_por_region(), 10), K_POR_REGION)

    def test_la_rejilla_tiene_las_448_aristas_por_construccion(self):
        # 12 filas × 19 pares horizontales + 11 pares verticales × 20 columnas = 228 + 220
        self.assertEqual(len(G.aristas_esperadas()), 12 * 19 + 11 * 20)
        self.assertEqual(len(G.aristas_esperadas()), 448)

    def test_la_poblacion_trae_un_ano_que_hay_que_descartar(self):
        filas = G.csv_poblacion().decode("utf-8").splitlines()[1:]
        self.assertEqual(len(filas), 480)
        self.assertEqual(sum(f.split(";")[1] == "2025" for f in filas), 240)
        self.assertEqual(sum(int(f.split(";")[2]) for f in filas if f.split(";")[1] == "2025"), POBLACION_TOTAL)
        self.assertEqual({f.split(";")[3] for f in filas}, {"SINTETICO_INVENTADO"})

    def test_marcado_como_inventado_sin_ambiguedad(self):
        with tempfile.TemporaryDirectory() as td:
            G.escribir(td, "nativa")
            geo = json.loads((Path(td) / "inputs/celdas_2025.geojson").read_text(encoding="utf-8"))
            self.assertIn("INVENTADOS", geo["sintetico"])
            self.assertIn("SINTETICO", geo["name"])
            self.assertEqual({f["properties"]["ORIGEN"] for f in geo["features"]}, {"SINTETICO_INVENTADO"})
            self.assertTrue((Path(td) / "inputs/MANIFEST.sha256").read_text(encoding="utf-8").startswith("# DATOS INVENTADOS"))
            self.assertTrue((Path(td) / "configuracion/catalogo_territorios_espana_2025.yaml").read_text(encoding="utf-8").startswith("# DATOS INVENTADOS"))
            contrato = (Path(td) / PARAMS["nativa"]).read_text(encoding="utf-8")
            self.assertTrue(contrato.startswith("# DATOS INVENTADOS"))
            self.assertIn("sintetico: true", contrato)
            self.assertIn("INVENTADOS", contrato)
        self.assertIn("DATOS INVENTADOS", (ROOT / "pruebas/tests/fixtures/pais_sintetico/LEEME.md").read_text(encoding="utf-8"))


class LineasDelInventario(unittest.TestCase):
    def test_cada_causa_citada_sigue_en_el_codigo(self):
        for clave, e in INVENTARIO.items():
            with self.subTest(clave):
                self.assertGreater(linea(e["fichero"], e["ancla"]), 0)
                self.assertRegex(e["tarea"], r"^M-A(2|9GOB)-\d\d$")


class AdmisionDeProduccion(unittest.TestCase):
    def _admitir(self, variante: str, catalogo: str | None = None, crs: str | None = None) -> dict:
        from ddd_core.territory_contract import validate_production_contract
        with tempfile.TemporaryDirectory() as td:
            params = preparar(Path(td), variante)
            if crs:  # el mismo contrato con otro CRS de trabajo declarado
                texto = params.read_text(encoding="utf-8")
                assert f"working_crs: {G.CRS}" in texto
                params.write_text(texto.replace(f"working_crs: {G.CRS}", f"working_crs: {crs}"), encoding="utf-8")
            if catalogo:  # el mismo catálogo con un nombre que no es el español
                viejo = Path(td) / "configuracion/catalogo_territorios_espana_2025.yaml"
                viejo.rename(Path(td) / "configuracion" / catalogo)
            return validate_production_contract(params, expected_territory=("xx_cuadricula_ce" if variante == "clave_espanola" else "xx_cuadricula"))

    def test_hoy_la_admision_solo_se_niega_por_el_crs_de_otro_pais_y_con_un_crs_admitido_se_admite(self):
        """P17-09: con el catálogo en su nombre español, lo único que impide admitir el contrato sintético es la lista cerrada de CRS métricos."""
        for variante in ("nativa", "clave_espanola"):
            r = self._admitir(variante)
            self.assertEqual(r["status"], "REJECTED", variante)
            self.assertEqual(len(r["errors"]), 1, r["errors"])
            self.assertTrue(r["errors"][0].startswith("M02_CRS_NO_METRICO: working_crs='EPSG:32633'"), r["errors"])
            r = self._admitir(variante, crs="EPSG:25830")  # el mismo contrato con un CRS de la lista
            self.assertEqual((r["status"], r["errors"], r["production_authorized"]), ("ADMITTED", [], True), variante)

    @unittest.expectedFailure
    def test_un_crs_metrico_de_otro_pais_se_admite(self):
        r = self._admitir("clave_espanola")
        self.assertEqual(r["status"], "ADMITTED", donde("P17-09") + f" · errores={r['errors']}")

    def test_hoy_sin_el_nombre_espanol_del_catalogo_se_rechaza(self):
        r = self._admitir("nativa", catalogo="catalogo_territorios_xx_2025.yaml")
        self.assertEqual(r["status"], "REJECTED")
        self.assertIn("falta catálogo territorial canónico", r["errors"])

    @unittest.expectedFailure
    def test_el_catalogo_de_otro_pais_se_admite_con_su_propio_nombre(self):
        r = self._admitir("nativa", catalogo="catalogo_territorios_xx_2025.yaml")
        self.assertEqual(r["status"], "ADMITTED", donde("P17-06") + f" · errores={r['errors']}")


class CadenaConClaveEspanolaAdaptada(_ConPais):
    """El camino que hoy funciona: las mismas celdas con clave de 10 cifras 2+3+5, columnas del país, CRS proyectado."""

    @classmethod
    def setUpClass(cls):
        cls.dir = cls.carpeta()
        cls.params = preparar(cls.dir, "clave_espanola")
        cls.etapas = {}
        for n in range(1, 7):
            cls.etapas[n] = correr(n, cls.params)
            if cls.etapas[n].rc:
                break
        cls.validacion = validar(cls.params) if len(cls.etapas) == 6 and not cls.etapas[6].rc else None
        cls.cache = cls.dir / "cache" / RUN["clave_espanola"]

    def test_los_seis_modulos_terminan_bien(self):
        for n, e in self.etapas.items():
            self.assertEqual(e.rc, 0, f"M{n:02d}\n{e.salida[-1500:]}")
        self.assertEqual(len(self.etapas), 6)

    def test_huellas_doradas_de_las_salidas_deterministas(self):
        self.assertEqual(huellas_salidas(self.dir, "clave_espanola", "1236"), HUELLAS_ADAPTADA)

    def test_las_aristas_son_las_de_la_rejilla(self):
        esperadas = sorted(tuple(sorted((G.clave_espanola(a), G.clave_espanola(b)))) for a, b in
                           [(next(c for c in G.celdas() if c["CELDA_ID"] == x), next(c for c in G.celdas() if c["CELDA_ID"] == y))
                            for x, y in G.aristas_esperadas()])
        filas = [json.loads(l) for l in (self.cache / "m02_adyacencias.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(f["u"], f["v"]) for f in filas], esperadas)
        self.assertEqual({f["shared_border_m"] for f in filas}, {1000.0})        # el lado de la celda
        self.assertEqual({f["edge_type"] for f in filas}, {"geometric"})

    def test_el_grafo_conserva_celdas_aristas_y_poblacion(self):
        grafo = json.loads((self.cache / "m03_grafo.json").read_text(encoding="utf-8"))
        self.assertEqual((len(grafo["nodes"]), len(grafo["edges"])), (240, 448))
        self.assertEqual(sum(n["pop"] for n in grafo["nodes"]), POBLACION_TOTAL)

    def test_reparto_de_k_por_region_y_distritos_validos(self):
        comp = leer_csv(self.cache / "m06_composicion_distritos.csv")
        self.assertEqual(len(comp), 240)
        self.assertEqual(sum(int(r["section_pop"]) for r in comp), POBLACION_TOTAL)
        por_distrito: dict = {}
        for r in comp:
            por_distrito.setdefault(r["district_id"], []).append(r)
        self.assertEqual(len(por_distrito), 10)
        regiones = {d: {r["REGION"] for r in filas} for d, filas in por_distrito.items()}
        self.assertTrue(all(len(v) == 1 for v in regiones.values()), "un distrito cruza regiones")
        cuenta: dict = {}
        for v in regiones.values():
            (cod,) = v
            cuenta[cod] = cuenta.get(cod, 0) + 1
        self.assertEqual(cuenta, {"01": 3, "02": 4, "03": 3})                    # = Hamilton: A=3, B=4, C=3
        objetivo = POBLACION_TOTAL / 10
        for d, filas in por_distrito.items():
            pob = sum(int(r["section_pop"]) for r in filas)
            self.assertTrue(0.80 * objetivo <= pob <= 1.75 * objetivo, f"distrito {d}: {pob}")
        # un distrito administrativo cabe bajo el techo: no se parte
        distritos_adm: dict = {}
        for r in comp:
            distritos_adm.setdefault(r["DISTRITO_ADM"], set()).add(r["district_id"])
        self.assertTrue(all(len(v) == 1 for v in distritos_adm.values()), "un distrito administrativo se parte")

    def test_cada_distrito_es_contiguo_en_la_rejilla(self):
        comp = leer_csv(self.cache / "m06_composicion_distritos.csv")
        vecinos: dict = {}
        por_clave = {c["CELDA_ID"]: G.clave_espanola(c) for c in G.celdas()}
        for a, b in G.aristas_esperadas():
            vecinos.setdefault(por_clave[a], set()).add(por_clave[b])
            vecinos.setdefault(por_clave[b], set()).add(por_clave[a])
        grupos: dict = {}
        for r in comp:
            grupos.setdefault(r["district_id"], set()).add(r["CELDA_ID"])
        for d, miembros in grupos.items():
            visto, pila = set(), [next(iter(miembros))]
            while pila:
                u = pila.pop()
                if u in visto:
                    continue
                visto.add(u)
                pila += [v for v in vecinos[u] if v in miembros and v not in visto]
            self.assertEqual(visto, miembros, f"distrito {d} no es contiguo")

    def test_la_validacion_de_produccion_da_ok(self):
        self.assertIsNotNone(self.validacion, "la cadena no llegó a M06")
        self.assertEqual(self.validacion.rc, 0, self.validacion.salida[-1500:])
        self.assertIn("[OK] 10 distritos", self.validacion.salida)
        self.assertIn("no ejecutadas: ninguna", self.validacion.salida)

    def test_la_admision_de_produccion_solo_se_niega_por_el_crs(self):
        """La cadena corre de M01 a M06 y la validación de producción da OK, pero la admisión rechaza el CRS de otro país (P17-09)."""
        from ddd_core.territory_contract import validate_production_contract
        r = validate_production_contract(self.params, expected_territory="xx_cuadricula_ce")
        self.assertEqual(r["status"], "REJECTED")
        self.assertEqual([e.split(":")[0] for e in r["errors"]], ["M02_CRS_NO_METRICO"], r["errors"])


class CadenaConClaveNativa(_ConPais):
    """El país tal cual: clave `A01C001`. M01 no la admite; M02-M06 se alimentan con el equivalente de M01 para ver qué pasa después."""

    @classmethod
    def setUpClass(cls):
        cls.dir = cls.carpeta()
        cls.params = preparar(cls.dir, "nativa")
        cls.cache = cls.dir / "cache" / RUN["nativa"]
        cls.m01 = correr(1, cls.params)                       # M01 real sobre las fuentes
        poner_m01_equivalente(cls.dir, "nativa")             # valor de verdad en su lugar para seguir
        cls.siguientes = {}
        for n in range(2, 7):
            cls.siguientes[n] = correr(n, cls.params)
            if n == 4:
                continue                                      # M04 aborta al final pero deja su salida: M05/M06 la consumen
            if cls.siguientes[n].rc:
                break
        cls.validacion = validar(cls.params)

    # --- lo que hoy pasa (pins: si cambian, la tarea correspondiente se ha cerrado y hay que actualizar el inventario) ---
    def test_hoy_m01_rechaza_la_clave_nativa(self):
        self.assertNotEqual(self.m01.rc, 0)
        # M-A2-11 (M01 7.4.0): el normalizador es estricto; antes la deformaba a 10 cifras y M01 abortaba por duplicados tras normalizar
        self.assertIn("SECTION_ID_INVALID", self.m01.salida)

    def test_hoy_m02_y_m03_aceptan_la_clave_nativa_con_huella_dorada(self):
        for n in (2, 3):
            self.assertEqual(self.siguientes[n].rc, 0, f"M{n:02d}\n{self.siguientes[n].salida[-1500:]}")
        filas = [json.loads(l) for l in (self.cache / "m02_adyacencias.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(f["u"], f["v"]) for f in filas], G.aristas_esperadas())      # la rejilla, no el motor
        self.assertEqual({f["shared_border_m"] for f in filas}, {1000.0})
        grafo = json.loads((self.cache / "m03_grafo.json").read_text(encoding="utf-8"))
        self.assertEqual((len(grafo["nodes"]), len(grafo["edges"])), (240, 448))
        self.assertEqual(huellas_salidas(self.dir, "nativa", "23"), HUELLAS_NATIVA_M02_M03)

    def test_hoy_m03_audita_con_los_codigos_rellenados(self):
        inf = json.loads((self.cache / "m03_informe.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(inf["province_component_audit"]["details"]), ["0A", "0B", "0C"])
        self.assertEqual(sorted(inf["municipality_component_audit"]["details"])[:2], ["0A/00A01", "0A/00A02"])

    def test_hoy_m04_aborta_por_el_reparto_declarado(self):
        e = self.siguientes[4]
        self.assertNotEqual(e.rc, 0)
        self.assertIn("COMPONENTES_DECLARADO_FUERA", e.salida)
        self.assertIn("['A', 'B', 'C']", e.salida)
        self.assertIn("['0A', '0B', '0C']", e.salida)

    def test_hoy_m06_escribe_el_codigo_de_region_rellenado(self):
        self.assertEqual(self.siguientes[6].rc, 0, self.siguientes[6].salida[-1500:])
        comp = leer_csv(self.cache / "m06_composicion_distritos.csv")
        self.assertEqual({r["REGION"] for r in comp}, {"0A", "0B", "0C"})

    def test_hoy_la_validacion_de_produccion_rechaza_ese_resultado(self):
        self.assertEqual(self.validacion.rc, 3)
        self.assertIn("provincia A: distritos=0, esperados=3", self.validacion.salida)

    # --- lo que debería pasar: cada uno es una tarea del backlog ---
    @unittest.expectedFailure
    def test_cadena_m01_m06_de_extremo_a_extremo_con_la_clave_nativa(self):
        self.assertEqual(self.m01.rc, 0, donde("P17-01") + "\n" + self.m01.salida[-600:])

    @unittest.expectedFailure
    def test_m03_audita_con_los_codigos_del_pais(self):
        inf = json.loads((self.cache / "m03_informe.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(inf["province_component_audit"]["details"]), ["A", "B", "C"], donde("P17-03"))

    @unittest.expectedFailure
    def test_m04_termina_con_el_reparto_declarado(self):
        self.assertEqual(self.siguientes[4].rc, 0, donde("P17-04") + "\n" + self.siguientes[4].salida[-300:])

    @unittest.expectedFailure
    def test_m06_conserva_el_codigo_de_region_de_la_fuente(self):
        comp = leer_csv(self.cache / "m06_composicion_distritos.csv")
        self.assertEqual({r["REGION"] for r in comp}, {"A", "B", "C"}, donde("P17-05"))

    @unittest.expectedFailure
    def test_la_validacion_de_produccion_acepta_el_resultado(self):
        self.assertEqual(self.validacion.rc, 0, donde("P17-05") + "\n" + self.validacion.salida[-300:])


class AlcanceRapidoHoy(unittest.TestCase):
    """Segundo test, rápido: solo lo que hoy funciona (M01 con la clave española adaptada) y, sin lanzar procesos, lo que no."""

    @classmethod
    def setUpClass(cls):
        cls.m01 = _cargar("m01_preparar_base_territorial_p17", ROOT / M01)

    def test_m01_con_la_clave_espanola_adaptada(self):
        with tempfile.TemporaryDirectory() as td:
            params = preparar(Path(td), "clave_espanola")
            e = correr(1, params)
            self.assertEqual(e.rc, 0, e.salida[-1500:])
            self.assertIn("OK rows=240 missing_population=0", e.salida)
            informe = json.loads((Path(td) / "cache" / RUN["clave_espanola"] / "m01_informe.json").read_text(encoding="utf-8"))
            self.assertEqual((informe["section_id_field"], informe["population_field"]), ("CELDA_ID", "HAB"))
            self.assertEqual(huellas_salidas(Path(td), "clave_espanola", "1")["m01_geojson_interior"],
                             HUELLAS_ADAPTADA["m01_geojson_interior"])

    def test_hoy_la_clave_nativa_no_es_una_clave_de_10_cifras(self):
        f = self.m01.normalize_section_key
        self.assertEqual(f("0100101001"), "0100101001")                              # la española pasa tal cual
        self.assertIsNone(f("A01C001"))                                               # estricto (M-A2-11): ni se deforma ni se rellena
        self.assertIsNone(f("1010001"))                                               # 7 cifras: ya no se rellena a 10
        g = lambda x: f(x, strict=False)                                              # el comportamiento anterior, solo para herramientas ajenas
        self.assertEqual(g("A01C001"), g("B01C001"))                                  # dos celdas distintas colisionaban
        self.assertEqual(g("A01C001"), "0000001001")                                  # letras fuera y ceros delante

    @unittest.expectedFailure
    def test_la_clave_nativa_se_conserva(self):
        self.assertEqual(self.m01.normalize_section_key("A01C001"), "A01C001", donde("P17-01"))

    def _cip(self, region_codes):
        with tempfile.TemporaryDirectory() as td:
            ruta = Path(td) / "p.csv"
            filas = ["Secciones;Periodo;Total"] + [f"{r}{d:02d}{k:07d};2025;100" for r in (1, 2) for d in (1, 2) for k in (1, 2, 3)]
            ruta.write_text("\n".join(filas) + "\n", encoding="utf-8")
            filtros = {"year_col": "Periodo", "year_value": 2025}
            return self.m01.load_cip([str(ruta)], "Secciones", "Total", 2025, ";", filtros, region_codes)

    def test_hoy_la_region_es_siempre_la_clave_cortada_a_2_caracteres(self):
        # clave de 10 cifras con la región en la 1.ª cifra (1+2+7): `main` rellena el código «1» a «01» y filtra por clave[:2] = «10»
        with self.assertRaises(Exception) as cm:
            self._cip(["01"])
        self.assertIn("POPULATION_MISSING", str(cm.exception))

    @unittest.expectedFailure
    def test_la_region_se_lee_con_el_ancho_que_declara_el_pais(self):
        try:
            cip = self._cip(["01"])
        except Exception as exc:
            self.fail(donde("P17-02") + f" · {exc}")
        self.assertEqual(len(cip), 6)

    def test_hoy_el_filtro_temprano_del_seccionado_usa_el_campo_cpro(self):
        import geopandas as gpd
        from shapely.geometry import box
        with tempfile.TemporaryDirectory() as td:
            g = gpd.GeoDataFrame({"CELDA_ID": ["1", "2"], "REGION": ["A", "B"]}, geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)], crs="EPSG:32633")
            g.to_file(Path(td) / "c.shp")
            z = Path(td) / "c.zip"
            with zipfile.ZipFile(z, "w") as zz:
                for p in sorted(Path(td).glob("c.*")):
                    if p.suffix != ".zip":
                        zz.write(p, p.name)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.m01.load_seccionado(str(z), "", ["A"], container="zip", materialized_format="shapefile")
            self.assertIn("AVISO filtro temprano no disponible", buf.getvalue())

    @unittest.expectedFailure
    def test_el_filtro_temprano_usa_el_campo_de_region_del_contrato(self):
        self.fail(donde("P17-07") + " · el filtro `where` se arma con «CPRO» y no admite el campo de región del contrato")

    def test_hoy_el_resolutor_de_ids_no_conoce_el_pais(self):
        from ddd_core import territorio_ids as T
        with self.assertRaises(T.IdTerritorioDesconocido):
            T.resolver_id("xx_cuadricula")
        self.assertTrue(T.mismo_territorio("xx_cuadricula", "xx_cuadricula"))        # solo consigo mismo

    @unittest.expectedFailure
    def test_el_resolutor_de_ids_acepta_el_territorio_de_otro_pais(self):
        from ddd_core import territorio_ids as T
        try:
            T.resolver_id("xx_cuadricula")
        except T.IdTerritorioDesconocido as exc:
            self.fail(donde("P17-08") + f" · {exc}")


def _huellas_para_pegar() -> None:
    """`--huellas`: corre las dos cadenas y escribe los diccionarios dorados (no es un test)."""
    with tempfile.TemporaryDirectory() as td:
        for variante, etapas in (("clave_espanola", "1236"), ("nativa", "23")):
            d = Path(td) / variante
            params = preparar(d, variante)
            if variante == "nativa":
                poner_m01_equivalente(d, variante)
            for n in range(1, 7) if variante == "clave_espanola" else range(2, 4):
                e = correr(n, params)
                if e.rc:
                    raise SystemExit(f"M{n:02d} rc={e.rc}\n{e.salida[-800:]}")
            print(f"{'HUELLAS_ADAPTADA' if variante == 'clave_espanola' else 'HUELLAS_NATIVA_M02_M03'} = "
                  + json.dumps(huellas_salidas(d, variante, etapas), indent=4))
        print("HUELLAS_FUENTES = " + json.dumps({v: G.escribir(Path(td) / f"f_{v}", v) for v in ("nativa", "clave_espanola")}, indent=4))


if __name__ == "__main__":
    if "--huellas" in sys.argv:
        _huellas_para_pegar()
    else:
        unittest.main()
