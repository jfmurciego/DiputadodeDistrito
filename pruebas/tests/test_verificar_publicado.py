"""M-A4CERT-09 (auditoría 18-12-2026): `verificar_publicado.py` comprueba el producto público de un territorio con solo la stdlib.

VERSIÓN: 1.0.0 · FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo. Producto sintético mínimo con la estructura de `datos/abiertos/` (INDEX.json 1.1, GeoJSON con las
  propiedades de M06, resultados.csv, fichas) más la composición del repositorio; el verificador da PASS y rechaza los mutantes
  aplicables a lo publicado. Los valores esperados son literales (3 distritos, 10 secciones, 3000 habitantes), no recalculados
  con el código del verificador. Un último bloque lo ejecuta sobre los territorios reales versionados.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "motor/herramientas/verificar_publicado.py"
_spec = importlib.util.spec_from_file_location("verificar_publicado_bajo_prueba", SCRIPT)
vp = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = vp
_spec.loader.exec_module(vp)

T = "nac99"
RUN = "777"
# (sección, distrito interno 0..K-1, población): 3 distritos de 1000, 1050 y 950 hab.; objetivo 1000, suelo 850, techo 1150.
SECCIONES = [
    ("4400101001", 0, 260), ("4400101002", 0, 240), ("4400201001", 0, 300), ("4400201002", 0, 200),
    ("4400301001", 1, 350), ("4400301002", 1, 350), ("4400401001", 1, 350),
    ("4400501001", 2, 400), ("4400501002", 2, 300), ("4400501003", 2, 250),
]
# cadenas dentro de cada distrito y un puente entre distritos
ARISTAS = [("4400101001", "4400101002"), ("4400101002", "4400201001"), ("4400201001", "4400201002"),
           ("4400301001", "4400301002"), ("4400301002", "4400401001"),
           ("4400501001", "4400501002"), ("4400501002", "4400501003"),
           ("4400201002", "4400301001"), ("4400401001", "4400501001")]
# distrito público -> (votos totales, ganador, votos del ganador)
VOTOS = {1: (600, "Partido A", 300), 2: (640, "Partido B", 256), 3: (560, "Partido A", 210)}


def sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def construir(destino: Path, secciones=SECCIONES, aristas=ARISTAS, votos=VOTOS, limites=True, exenciones=False) -> dict:
    """Papel del productor: escribe INDEX.json, GeoJSON, CSV y fichas como `generar_datos_abiertos.py`, más la composición."""
    k = len({d for _, d, _ in secciones})
    pop = {d: sum(p for _, dd, p in secciones if dd == d) for d in range(k)}
    objetivo = sum(pop.values()) / k
    base = destino / "paquete"
    (base / T).mkdir(parents=True)
    filas = ["distrito,poblacion,votos_totales,ganador,votos_ganador,porcentaje_ganador"]
    distritos, feats = [], []
    for d in range(k):
        n, (vt, gan, vg) = d + 1, votos[d + 1]
        secs = [s for s, dd, _ in secciones if dd == d]
        filas.append(f"{n},{pop[d]},{vt},{gan},{vg},{100 * vg / vt:.4f}")
        distritos.append({"distrito": n, "nombre": None, "poblacion": pop[d], "municipios": len({s[:5] for s in secs}),
                          "secciones": len(secs), "ganador": gan})
        props = {"distrito": n, "district_pop": pop[d], "target": objetivo, "section_count": len(secs),
                 "municipality_count": len({s[:5] for s in secs}), "within_hard_bounds": True}
        if limites:
            props.update(population_floor=0.0 if exenciones and d == 1 else 0.85 * objetivo, population_cap=1.15 * objetivo)
        feats.append({"type": "Feature", "properties": props,
                      "geometry": {"type": "Polygon", "coordinates": [[[d, 0], [d + 1, 0], [d + 1, 1], [d, 0]]]}})
        ficha = (f'<!doctype html><html lang="es"><body><h1>Distrito {n}</h1><p>Provincia de Ficticia, distrito {n} de {k}.</p>'
                 f'<table><tr><th scope="row">Población</th><td>{pop[d]}</td></tr>'
                 f'<tr><th scope="row">Municipios</th><td>{distritos[-1]["municipios"]}</td></tr>'
                 f'<tr><th scope="row">Secciones censales</th><td>{len(secs)}</td></tr>'
                 f'<tr><th scope="row">Votos totales</th><td>{vt}</td></tr></table></body></html>')
        (base / T / f"distrito-{n}.html").write_text(ficha, encoding="utf-8")
    (base / T / "index.html").write_text("<html><body>índice</body></html>", encoding="utf-8")
    csv_b = ("\n".join(filas) + "\n").encode("utf-8")
    gj_b = json.dumps({"type": "FeatureCollection", "features": feats}).encode("utf-8")
    (base / T / "resultados.csv").write_bytes(csv_b)
    (base / T / "distritos.geojson").write_bytes(gj_b)
    ent = {"provincia": "Ficticia", "run_id": RUN, "blob_sha": "0" * 40, "sha256_origen": "0" * 64, "n_distritos": k,
           "nombres": {}, "numeracion": "1..K",
           "geojson": {"ruta": f"{T}/distritos.geojson", "sha256": sha(gj_b), "sha256_origen": "0" * 64},
           "resultados": {"ruta": f"{T}/resultados.csv", "sha256": sha(csv_b), "fuente_sha256": "0" * 64,
                          "blob_sha_m08": "0" * 40, "run_id": RUN}, "distritos": distritos}
    (base / "INDEX.json").write_text(json.dumps({"schema": "ddd.datos-abiertos/1.1", "territorios": {T: ent}}, indent=1), encoding="utf-8")
    ext = destino / "repositorio"
    ext.mkdir()
    comp = ext / f"{T}_{RUN}.csv"
    comp.write_text("seccion,distrito,poblacion\n" + "".join(f"{s},{d},{p}\n" for s, d, p in secciones), encoding="utf-8")
    man = ext / "MANIFEST_RUNS.json"
    rutas = {"base": base, "composicion": comp, "manifiesto": man, "adyacencias": ext / "adyacencias.csv", "contrato": ext / "contrato.yaml"}
    refrescar_manifiesto(rutas, len(secciones))
    rutas["adyacencias"].write_text("seccion_a,seccion_b\n" + "".join(f"{a},{b}\n" for a, b in aristas), encoding="utf-8")
    rutas["contrato"].write_text(
        f"meta:\n  territory_id: {T}\nterritory_contract:\n  k_districts: {k}\n  population_floor_ratio: 0.85\n  population_cap_ratio: 1.15\n"
        "validation:\n  population_floor_ratio: 0.85\n  population_cap_ratio: 1.15\n  population_floor_exempt_partitions: []\n", encoding="utf-8")
    return rutas


def refrescar_manifiesto(rutas: dict, secciones: int) -> None:
    rutas["manifiesto"].write_text(json.dumps({"schema": "ddd.composicion-runs/1.0", "ficheros": {f"runs/{T}_{RUN}.csv": {
        "territorio": T, "run_id": RUN, "sha256_m06": "0" * 64, "secciones": secciones,
        "sha256_csv": sha(rutas["composicion"].read_bytes())}}}), encoding="utf-8")


def correr(rutas: dict, completo=True, **extra) -> dict:
    kw = dict(composicion=rutas["composicion"], manifiesto_composicion=rutas["manifiesto"], adyacencias=rutas["adyacencias"],
              contrato=rutas["contrato"]) if completo else {}
    kw.update(extra)
    return vp.verificar(rutas["base"], T, **kw)


def estados(r: dict) -> dict:
    return {c["id"]: c["estado"] for c in r["comprobaciones"]}


def fallan(r: dict) -> set:
    return {i for i, e in estados(r).items() if e == "FAIL"}


def detalle(r: dict, id_: str) -> str:
    return " | ".join(next(c["detalle"] for c in r["comprobaciones"] if c["id"] == id_))


def reindexar(rutas: dict, clave: str) -> None:
    """El productor «blanquea» el hash de un fichero editado: solo la lógica del verificador puede delatarlo."""
    idx = json.loads((rutas["base"] / "INDEX.json").read_text(encoding="utf-8"))
    f = rutas["base"] / idx["territorios"][T][clave]["ruta"]
    idx["territorios"][T][clave]["sha256"] = sha(f.read_bytes())
    (rutas["base"] / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")


class Base(unittest.TestCase):
    def nuevo(self, **kw) -> dict:
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return construir(Path(d.name), **kw)


class ProductoSintetico(Base):
    def test_producto_completo_da_pass_y_cifras_literales(self):
        r = correr(self.nuevo())
        self.assertEqual((r["resultado"], r["rc"]), ("PASS", 0), json.dumps(r, ensure_ascii=False, indent=1))
        self.assertEqual(r["recuento"], {"PASS": 10, "FAIL": 0, "NO_VERIFICABLE": 0})
        det = {c["id"]: " ".join(c["detalle"]) for c in r["comprobaciones"]}
        self.assertIn("total 3000", det["poblacion"])
        self.assertIn("K = 3", det["k"])
        self.assertIn("10 secciones únicas, 3 distritos", det["composicion"])
        self.assertIn("objetivo recalculado = 3000/3 = 1000.00", det["limites"])

    def test_sin_adyacencias_se_declara_no_verificable_y_no_se_omite(self):
        r = correr(self.nuevo(), adyacencias=None)
        self.assertEqual((r["resultado"], r["rc"]), ("NO_VERIFICABLE", 2))
        self.assertEqual(estados(r)["contiguidad"], "NO_VERIFICABLE")
        self.assertIn("no verificable: adyacencias no publicadas", detalle(r, "contiguidad"))
        self.assertEqual(fallan(r), set())

    def test_sin_composicion_no_se_inventa_nada(self):
        r = correr(self.nuevo(), completo=False)
        est = estados(r)
        for i in ("composicion_sha256", "composicion", "poblacion", "contiguidad"):
            self.assertEqual(est[i], "NO_VERIFICABLE", i)
        self.assertEqual((r["rc"], fallan(r)), (2, set()))

    def test_limites_no_declarados_ni_aportados_no_se_inventan(self):
        r = correr(self.nuevo(limites=False), contrato=None)
        self.assertEqual(estados(r)["limites"], "NO_VERIFICABLE")
        self.assertIn("no se inventan", detalle(r, "limites"))
        r = correr(self.nuevo(limites=False), contrato=None, suelo=0.85, techo=1.15)  # razones explícitas del tercero
        self.assertEqual(estados(r)["limites"], "PASS")

    def test_exencion_declarada_por_el_producto_es_no_verificable_no_pass(self):
        # distrito 2 con 700 hab. (suelo 850): solo vale si el producto declara la exención; entonces no es PASS, es «no verificable»
        sec = [("4400101001", 0, 260), ("4400101002", 0, 240), ("4400201001", 0, 300), ("4400201002", 0, 350),
               ("4400301001", 1, 350), ("4400301002", 1, 350),
               ("4400501001", 2, 400), ("4400501002", 2, 300), ("4400501003", 2, 250), ("4400601001", 2, 200)]
        r = correr(self.nuevo(secciones=sec, exenciones=True), adyacencias=None)
        self.assertEqual(estados(r)["limites"], "NO_VERIFICABLE", detalle(r, "limites"))
        self.assertIn("distrito 2: suelo declarado 0 por el producto con población 700", detalle(r, "limites"))
        self.assertEqual(fallan(r), set())
        r = correr(self.nuevo(secciones=sec, exenciones=False), adyacencias=None)  # sin exención declarada, 700 < 850 es FAIL
        self.assertEqual(fallan(r), {"limites"})
        self.assertIn("distrito 2: población 700 bajo el suelo 850.00", detalle(r, "limites"))
        self.assertEqual(estados(correr(self.nuevo(exenciones=True)))["limites"], "PASS")  # suelo 0 declarado pero no usado: 1050 ≥ 850


class Mutantes(Base):
    def assert_rechaza(self, r: dict, *ids: str):
        self.assertEqual(r["rc"], 1, json.dumps(r["comprobaciones"], ensure_ascii=False))
        self.assertTrue(set(ids) <= fallan(r), f"esperado FAIL en {ids}, obtenido {fallan(r)}")

    def reescribir_composicion(self, rutas, filas):
        rutas["composicion"].write_text("seccion,distrito,poblacion\n" + "".join(f"{s},{d},{p}\n" for s, d, p in filas), encoding="utf-8")
        refrescar_manifiesto(rutas, len(filas))  # manifiesto coherente: solo la lógica puede detectarlo

    def test_seccion_eliminada_de_la_composicion(self):
        rutas = self.nuevo()
        self.reescribir_composicion(rutas, SECCIONES[1:])
        r = correr(rutas)
        self.assert_rechaza(r, "composicion", "poblacion")
        self.assertIn("distrito 1: 3 secciones en la composición, 4 en el INDEX", detalle(r, "composicion"))

    def test_poblacion_de_una_seccion_alterada(self):
        rutas = self.nuevo()
        self.reescribir_composicion(rutas, [(s, d, p + 300 if s == "4400301001" else p) for s, d, p in SECCIONES])
        r = correr(rutas)
        self.assert_rechaza(r, "poblacion")
        self.assertIn("distrito 2: INDEX = 1050, recalculada (composición) = 1350", detalle(r, "poblacion"))

    def test_composicion_ajena_al_manifiesto(self):
        rutas = self.nuevo()
        texto = rutas["composicion"].read_text(encoding="utf-8")
        rutas["composicion"].write_text(texto.replace(",260\n", ",261\n"), encoding="utf-8")  # sin refrescar el manifiesto
        self.assert_rechaza(correr(rutas), "composicion_sha256")

    def test_ficheros_alterados_o_ausentes(self):
        for nombre, id_ in (("resultados.csv", "ficheros"), ("distritos.geojson", "ficheros")):
            rutas = self.nuevo()
            f = rutas["base"] / T / nombre
            f.write_bytes(f.read_bytes() + b" ")  # un solo byte
            r = correr(rutas)
            self.assert_rechaza(r, id_)
            self.assertIn("sha256 distinto del INDEX", detalle(r, "ficheros"))
        rutas = self.nuevo()
        (rutas["base"] / T / "resultados.csv").unlink()
        self.assert_rechaza(correr(rutas), "ficheros", "resultados")
        rutas = self.nuevo()
        (rutas["base"] / T / "distrito-2.html").unlink()
        self.assert_rechaza(correr(rutas), "ficheros")

    def test_indice_alterado_frente_al_sha256_fijado(self):
        rutas = self.nuevo()
        fijado = sha((rutas["base"] / "INDEX.json").read_bytes())
        self.assertEqual(estados(correr(rutas, sha256_indice=fijado))["indice"], "PASS")
        idx = rutas["base"] / "INDEX.json"
        idx.write_text(idx.read_text(encoding="utf-8").replace('"Ficticia"', '"Otra"'), encoding="utf-8")
        self.assert_rechaza(correr(rutas, sha256_indice=fijado), "indice")

    def test_k_incorrecto(self):
        rutas = self.nuevo()  # INDEX dice 4 distritos
        idx = json.loads((rutas["base"] / "INDEX.json").read_text(encoding="utf-8"))
        idx["territorios"][T]["n_distritos"] = 4
        (rutas["base"] / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        self.assert_rechaza(correr(rutas), "k")
        rutas = self.nuevo()  # el contrato público dice K=4
        rutas["contrato"].write_text(rutas["contrato"].read_text(encoding="utf-8").replace("k_districts: 3", "k_districts: 4"), encoding="utf-8")
        self.assert_rechaza(correr(rutas), "k")
        rutas = self.nuevo()  # la composición reparte en 4 distritos
        self.reescribir_composicion(rutas, [(s, 3 if s == "4400501003" else d, p) for s, d, p in SECCIONES])
        self.assert_rechaza(correr(rutas), "k", "composicion")

    def test_distrito_sin_secciones_en_la_composicion(self):
        rutas = self.nuevo()
        self.reescribir_composicion(rutas, [x for x in SECCIONES if x[1] != 2])  # el distrito 3 desaparece
        r = correr(rutas)
        self.assert_rechaza(r, "k", "composicion", "poblacion", "limites")
        self.assertIn("distrito 3: sin población publicada ni recalculada", detalle(r, "limites"))

    def test_distritos_de_la_composicion_no_son_1_a_k(self):
        rutas = self.nuevo()
        self.reescribir_composicion(rutas, [(s, 5 if d == 2 else d, p) for s, d, p in SECCIONES])  # ids 0, 1, 5
        r = correr(rutas)
        self.assert_rechaza(r, "composicion")
        self.assertIn("los distritos de la composición son [1, 2, 6]…, se esperaba 1..3", detalle(r, "composicion"))

    def test_seccion_repetida_y_seccion_en_dos_distritos(self):
        rutas = self.nuevo()
        self.reescribir_composicion(rutas, SECCIONES + [("4400101001", 2, 260)])
        r = correr(rutas)
        self.assert_rechaza(r, "composicion")
        self.assertIn("1 sección(es) repetida(s), p. ej. 4400101001", detalle(r, "composicion"))

    def test_distrito_que_cruza_provincia(self):
        sec = [("4500101001" if s == "4400101001" else s, d, p) for s, d, p in SECCIONES]
        r = correr(self.nuevo(secciones=sec, aristas=[("4500101001" if a == "4400101001" else a, "4500101001" if b == "4400101001" else b)
                                                      for a, b in ARISTAS]))
        self.assert_rechaza(r, "composicion")
        self.assertIn("distrito 1 cruza provincias: ['44', '45']", detalle(r, "composicion"))
        self.assertEqual(fallan(r), {"composicion"})  # lo demás es coherente: solo la provincia lo delata

    def test_poblacion_bajo_el_suelo_declarado(self):
        sec = [(s, 2 if s == "4400201002" else d, p) for s, d, p in SECCIONES]  # distrito 1: 800 hab. (suelo 850); distrito 3: 1150 (= techo)
        r = correr(self.nuevo(secciones=sec), adyacencias=None)
        self.assert_rechaza(r, "limites")
        self.assertEqual(fallan(r), {"limites"})
        self.assertIn("distrito 1: población 800 bajo el suelo 850.00", detalle(r, "limites"))

    def test_poblacion_sobre_el_techo_declarado(self):
        sec = [("4400101001", 0, 260), ("4400101002", 0, 240), ("4400201001", 0, 300), ("4400201002", 0, 350), ("4400201003", 0, 100),
               ("4400301001", 1, 350), ("4400301002", 1, 350),
               ("4400501001", 2, 400), ("4400501002", 2, 400), ("4400501003", 2, 250)]  # 1250 / 700 (suelo exento declarado) / 1050
        r = correr(self.nuevo(secciones=sec, exenciones=True), adyacencias=None)
        self.assertEqual(fallan(r), {"limites"})  # el FAIL del techo prevalece sobre la exención «no verificable» del suelo
        self.assertIn("distrito 1: población 1250 sobre el techo 1150.00", detalle(r, "limites"))

    def test_geometria_vacia_en_el_geojson(self):
        rutas = self.nuevo()
        f = rutas["base"] / T / "distritos.geojson"
        gj = json.loads(f.read_text(encoding="utf-8"))
        gj["features"][1]["geometry"] = {"type": "Polygon", "coordinates": []}
        f.write_text(json.dumps(gj), encoding="utf-8")
        reindexar(rutas, "geojson")
        r = correr(rutas)
        self.assertEqual(fallan(r), {"geojson"})
        self.assertIn("distrito 2: geometría vacía o de tipo 'Polygon'", detalle(r, "geojson"))

    def test_distrito_no_contiguo_solo_con_adyacencias(self):
        # intercambio de dos secciones de población parecida: todo coherente (INDEX, CSV, GeoJSON, límites) salvo la contigüidad
        sec = [(s, {"4400101001": 1, "4400301001": 0}.get(s, d), p + (90 if s == "4400101001" else -90 if s == "4400301001" else 0))
               for s, d, p in SECCIONES]
        rutas = self.nuevo(secciones=sec)
        r = correr(rutas)
        self.assert_rechaza(r, "contiguidad")
        self.assertEqual(fallan(r), {"contiguidad"})
        self.assertIn("distrito 2 no es contiguo: 2 componentes de [2, 1] secciones", detalle(r, "contiguidad"))
        sin = correr(rutas, adyacencias=None)  # sin adyacencias el mutante no se puede juzgar: no verificable, no PASS
        self.assertEqual((estados(sin)["contiguidad"], sin["rc"]), ("NO_VERIFICABLE", 2))

    def test_adyacencia_con_secciones_ajenas_o_grafo_con_poblacion_distinta(self):
        rutas = self.nuevo()
        rutas["adyacencias"].write_text(rutas["adyacencias"].read_text(encoding="utf-8") + "4400101001,9999999999\n", encoding="utf-8")
        self.assert_rechaza(correr(rutas), "contiguidad")
        rutas = self.nuevo()
        grafo = {"nodes": [{"id": s, "pop": p + (1 if s == "4400101001" else 0)} for s, _, p in SECCIONES],
                 "edges": [{"u": a, "v": b} for a, b in ARISTAS]}
        g = rutas["adyacencias"].with_suffix(".json")
        g.write_text(json.dumps(grafo), encoding="utf-8")
        r = correr(rutas, adyacencias=g)
        self.assert_rechaza(r, "contiguidad")
        grafo["nodes"][0]["pop"] = 260
        g.write_text(json.dumps(grafo), encoding="utf-8")
        self.assertEqual(estados(correr(rutas, adyacencias=g))["contiguidad"], "PASS")

    def test_votos_que_no_suman(self):
        r = correr(self.nuevo(votos={**VOTOS, 2: (200, "Partido B", 256)}))  # el ganador supera los votos totales
        self.assert_rechaza(r, "resultados")
        self.assertIn("votos del ganador (256) superan los votos totales (200)", detalle(r, "resultados"))
        rutas = self.nuevo()  # la ficha publica otros votos que el CSV
        ficha = rutas["base"] / T / "distrito-3.html"
        ficha.write_text(ficha.read_text(encoding="utf-8").replace("<td>560</td>", "<td>561</td>"), encoding="utf-8")
        r = correr(rutas)
        self.assert_rechaza(r, "resultados")
        self.assertIn("la suma de votos de las fichas (1801) ≠ suma de resultados.csv (1800)", detalle(r, "resultados"))
        rutas = self.nuevo()  # porcentaje que no corresponde a ganador/total
        f = rutas["base"] / T / "resultados.csv"
        f.write_text(f.read_text(encoding="utf-8").replace("50.0000", "55.0000"), encoding="utf-8")
        reindexar(rutas, "resultados")
        r = correr(rutas)
        self.assert_rechaza(r, "resultados")
        self.assertEqual(fallan(r), {"resultados"})
        self.assertIn("porcentaje 55.0000 ≠ 100·300/600", detalle(r, "resultados"))


class FallaCerrado(Base):
    def test_indice_ausente_ilegible_o_territorio_inexistente(self):
        rutas = self.nuevo()
        r = vp.verificar(rutas["base"], "nac00")
        self.assertEqual(r["rc"], 1)
        self.assertIn("el territorio nac00 no está en el INDEX (hay 1)", detalle(r, "indice"))
        (rutas["base"] / "INDEX.json").write_text("{no es json", encoding="utf-8")
        r = correr(rutas)
        self.assertEqual((r["rc"], fallan(r)), (1, {"indice"}))
        (rutas["base"] / "INDEX.json").unlink()
        self.assertEqual(correr(rutas)["rc"], 1)
        (rutas["base"] / "INDEX.json").write_text("[1, 2]", encoding="utf-8")  # JSON válido pero no es un INDEX
        self.assertEqual(correr(rutas)["rc"], 1)

    def test_ruta_del_indice_fuera_del_directorio(self):
        rutas = self.nuevo()
        idx = json.loads((rutas["base"] / "INDEX.json").read_text(encoding="utf-8"))
        idx["territorios"][T]["resultados"]["ruta"] = "../repositorio/MANIFEST_RUNS.json"
        (rutas["base"] / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        r = correr(rutas)
        self.assertEqual(r["rc"], 1)
        self.assertIn("ruta fuera del directorio del producto", detalle(r, "ficheros"))

    def test_geojson_ilegible_o_con_numeracion_cero(self):
        rutas = self.nuevo()
        gj = rutas["base"] / T / "distritos.geojson"
        gj.write_text("{roto", encoding="utf-8")
        self.assertEqual(correr(rutas)["rc"], 1)
        rutas = self.nuevo()
        f = rutas["base"] / T / "resultados.csv"
        f.write_text(f.read_text(encoding="utf-8").replace("\n1,", "\n0,", 1), encoding="utf-8")
        reindexar(rutas, "resultados")
        r = correr(rutas)
        self.assertIn("resultados", fallan(r))
        self.assertIn("no existe el distrito 0", detalle(r, "resultados"))

    def test_sin_geojson_es_no_verificable_solo_si_se_pide(self):
        rutas = self.nuevo()
        (rutas["base"] / T / "distritos.geojson").unlink()
        self.assertEqual(correr(rutas)["rc"], 1)
        r = correr(rutas, sin_geojson=True)
        self.assertEqual((r["rc"], fallan(r)), (2, set()))
        self.assertEqual(estados(r)["geojson"], "NO_VERIFICABLE")

    def test_ficheros_aportados_que_no_existen_son_fail_no_no_aportados(self):
        rutas = self.nuevo()
        r = correr(rutas, composicion=rutas["composicion"].with_name("no_existe.csv"))
        self.assertIn("composicion_sha256", fallan(r))
        self.assertIn("el fichero no existe", detalle(r, "composicion_sha256"))
        r = correr(rutas, adyacencias=rutas["adyacencias"].with_name("no_existe.csv"))
        self.assertIn("contiguidad", fallan(r))

    def test_entrada_del_territorio_mal_formada(self):
        rutas = self.nuevo()
        (rutas["base"] / "INDEX.json").write_text(json.dumps({"schema": "ddd.datos-abiertos/1.1", "territorios": {T: None}}), encoding="utf-8")
        r = correr(rutas)
        self.assertEqual((r["rc"], fallan(r)), (1, {"indice"}))
        self.assertIn("no es un objeto", detalle(r, "indice"))

    def test_producto_que_declara_solo_el_techo_no_rompe_la_comprobacion(self):
        rutas = self.nuevo()
        f = rutas["base"] / T / "distritos.geojson"
        gj = json.loads(f.read_text(encoding="utf-8"))
        for feat in gj["features"]:
            del feat["properties"]["population_floor"]
        f.write_text(json.dumps(gj), encoding="utf-8")
        reindexar(rutas, "geojson")
        self.assertEqual(estados(correr(rutas, contrato=None))["limites"], "PASS")

    def test_error_interno_nunca_sale_como_traza_ni_como_pass(self):
        rutas = self.nuevo()
        with unittest.mock.patch.object(vp, "cargar", side_effect=RuntimeError("fallo simulado")):
            r = correr(rutas)
        self.assertEqual((r["resultado"], r["rc"]), ("FAIL", 1))
        self.assertIn("RuntimeError: fallo simulado", detalle(r, "interno"))

    def test_error_inesperado_en_una_comprobacion_es_fail(self):
        inf = vp.Informe("x")
        self.assertEqual(inf.correr("a", "boom", lambda: 1 / 0), vp.FAIL)
        self.assertEqual(inf.global_(), vp.FAIL)
        self.assertEqual(vp.Informe("vacío").global_(), vp.FAIL)  # sin comprobaciones nunca es PASS


class SoloBibliotecaEstandar(unittest.TestCase):
    def test_imports_solo_stdlib(self):
        arbol = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        nombres = set()
        for n in ast.walk(arbol):
            if isinstance(n, ast.Import):
                nombres |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                self.assertEqual(n.level, 0, "import relativo")
                nombres.add((n.module or "").split(".")[0])
        self.assertTrue(nombres)
        self.assertEqual(sorted(n for n in nombres if n not in sys.stdlib_module_names), [])
        for prohibido in ("ddd_core", "herramientas", "modulos", "deslinde"):
            self.assertNotIn(prohibido, nombres)

    def test_directorio_limpio_modo_aislado_rc_y_json(self):
        with tempfile.TemporaryDirectory() as raiz:
            rutas = construir(Path(raiz) / "datos")
            limpio = Path(raiz) / "limpio"
            limpio.mkdir()
            shutil.copy(SCRIPT, limpio / "verificar_publicado.py")  # solo el script, sin el resto del repositorio
            cmd = [sys.executable, "-I", str(limpio / "verificar_publicado.py"), str(rutas["base"]), "--territorio", T]
            todo = ["--composicion", str(rutas["composicion"]), "--manifiesto-composicion", str(rutas["manifiesto"]),
                    "--adyacencias", str(rutas["adyacencias"]), "--contrato", str(rutas["contrato"])]
            ok = subprocess.run(cmd + todo + ["--json"], cwd=limpio, capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertEqual(json.loads(ok.stdout)["resultado"], "PASS")
            txt = subprocess.run(cmd + todo, cwd=limpio, capture_output=True, text=True)
            self.assertIn("RESULTADO: PASS (rc 0)", txt.stdout)
            self.assertIn("[PASS] (iv) Cada distrito es contiguo", txt.stdout)
            sin = subprocess.run(cmd, cwd=limpio, capture_output=True, text=True)
            self.assertEqual(sin.returncode, 2, sin.stdout)
            self.assertIn("[NO VERIFICABLE]", sin.stdout)
            (rutas["base"] / T / "resultados.csv").write_bytes(b"x")
            mal = subprocess.run(cmd + todo, cwd=limpio, capture_output=True, text=True)
            self.assertEqual(mal.returncode, 1)
            self.assertIn("[FAIL] (i) Ficheros del INDEX", mal.stdout)
            uso = subprocess.run([sys.executable, "-I", str(limpio / "verificar_publicado.py")], capture_output=True, text=True)
            self.assertEqual(uso.returncode, 3)  # 2 queda reservado a «no verificable»


class TerritoriosReales(unittest.TestCase):
    """Sobre `datos/abiertos/` versionado: ningún territorio puede dar FAIL; lo que no se pueda comprobar es «no verificable»."""

    DATOS = ROOT / "datos/abiertos"
    COMP = ROOT / "motor/datos/composicion"

    def reales(self):
        """Territorios del INDEX cuya composición está en el repositorio y registrada en el manifiesto para ese run."""
        idx = json.loads((self.DATOS / "INDEX.json").read_text(encoding="utf-8"))["territorios"]
        registrados = json.loads((self.COMP / "MANIFEST_RUNS.json").read_text(encoding="utf-8"))["ficheros"]
        return {t: e for t, e in idx.items() if (self.COMP / "runs" / f"{t}_{e['run_id']}.csv").is_file()
                and f"runs/{t}_{e['run_id']}.csv" in registrados}

    def kw(self, t, e):
        contrato = ROOT / f"motor/territorios/{t}/config/{t}_2025.yaml"
        return dict(composicion=self.COMP / "runs" / f"{t}_{e['run_id']}.csv", manifiesto_composicion=self.COMP / "MANIFEST_RUNS.json",
                    contrato=contrato if contrato.is_file() else None, sin_geojson=True)

    def test_un_territorio_pequeno_alava(self):
        if "nac01" not in self.reales():
            self.skipTest("nac01 sin composición del run del INDEX")
        r = vp.verificar(self.DATOS, "nac01", **self.kw("nac01", self.reales()["nac01"]))
        est = estados(r)
        self.assertEqual(fallan(r), set(), json.dumps(r["comprobaciones"], ensure_ascii=False))
        for i in ("indice", "composicion_sha256", "k", "composicion", "poblacion", "limites", "resultados"):
            self.assertEqual(est[i], "PASS", i)
        self.assertEqual((est["contiguidad"], est["geojson"], est["ficheros"]), ("NO_VERIFICABLE",) * 3)  # adyacencias y GeoJSON no versionados
        self.assertEqual(r["rc"], 2)

    def test_los_territorios_reales_con_composicion_no_dan_fail(self):
        reales = self.reales()
        self.assertGreater(len(reales), 0)
        for t, e in reales.items():
            r = vp.verificar(self.DATOS, t, **self.kw(t, e))
            self.assertEqual(fallan(r), set(), f"{t}: {json.dumps(r['comprobaciones'], ensure_ascii=False)}")
            self.assertEqual(estados(r)["contiguidad"], "NO_VERIFICABLE", t)


if __name__ == "__main__":
    unittest.main()
