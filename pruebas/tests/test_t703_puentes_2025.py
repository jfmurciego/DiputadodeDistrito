"""T-703: los puentes de los contratos nac*_2025 solo usan códigos que existen en la edición del contrato.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-03 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: ninguna (fichero nuevo)
"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from herramientas import correspondencia_puentes_2025 as cp
from herramientas.verificar_puentes_congreso import classify

ROOT = Path(__file__).resolve().parents[2]
TABLA = ROOT / "archivo/docs/ESTUDIOS/T703_PUENTES_2025/TABLA.json"

# Edición sintética: municipio 25234 con 4 secciones (la 03001 ya no existe) y 47134/47183 con una cada uno.
EDICION = {"2523401001": "25234", "2523401002": "25234", "2523402001": "25234", "2523402002": "25234",
           "4713401001": "47134", "4718301001": "47183"}
TABLA_INE = {  # sección anterior -> filas de la tabla (literales, no recalculados)
    "2523403001": [{"seccion": "2523401002", "tipo": "1:1", "peso_area": 1.0}],
    "4713401009": [{"seccion": "4713401001", "tipo": "partida", "peso_area": 0.5},
                   {"seccion": "4718301001", "tipo": "partida", "peso_area": 0.5}],
    "4713401008": [{"seccion": "4713401001", "tipo": "contenida", "peso_area": 0.90}],
    "4713401007": [{"seccion": "4713401099", "tipo": "1:1", "peso_area": 1.0}],
    "4713401006": [{"seccion": "4718301001", "tipo": "1:1", "peso_area": 1.0}],
}
BASE = {"admin_scope": "province:47", "edge_type": "administrative_exclave", "reason": "r", "source": "s"}


def puente(u, v, **kw):
    return {**BASE, "u": u, "v": v, **kw}


class ResolverExtremo(unittest.TestCase):
    def test_estados(self):
        casos = {
            "casa": "4713401001",
            "corregido": "2523403001",
            "sin_correspondencia": "9999999999",
        }
        for esperado, codigo in casos.items():
            with self.subTest(codigo=codigo):
                self.assertEqual(cp.resolver_extremo(codigo, EDICION, TABLA_INE, 0.95)["estado"], esperado)

    def test_sin_correspondencia_por_partida_umbral_destino_o_municipio(self):
        for codigo in ("4713401009", "4713401008", "4713401007", "4713401006"):
            with self.subTest(codigo=codigo):
                r = cp.resolver_extremo(codigo, EDICION, TABLA_INE, 0.95)
                self.assertEqual(r["estado"], "sin_correspondencia")
                self.assertTrue(r["motivo"])

    def test_puente_con_dos_extremos_en_la_misma_seccion_se_retira(self):
        r = cp.evaluar_puente(puente("2523401002", "2523403001", admin_scope="municipality:25234"), EDICION, TABLA_INE, 0.95)
        self.assertEqual((r["estado"], r["accion"], r["u_2025"], r["v_2025"]),
                         ("corregido", "retirar", "2523401002", "2523401002"))

    def test_puente_sin_correspondencia_aparta_la_provincia(self):
        r = cp.evaluar_puente(puente("4713401001", "4713401009"), EDICION, TABLA_INE, 0.95)
        self.assertEqual((r["estado"], r["accion"]), ("sin_correspondencia", "apartar la provincia"))


class EdicionDelManifiesto(unittest.TestCase):
    def test_lee_la_edicion_principal_y_las_adicionales_y_falla_claro_si_falta(self):
        man = {"edicion": 2025, "release_tag": "r25", "piezas": [{"cpro": "01"}],
               "ediciones_adicionales": [{"edicion": 2023, "release_tag": "r23", "piezas": [{"cpro": "02"}]}]}
        self.assertEqual(cp.piezas_de_edicion(man, 2025), ("r25", [{"cpro": "01"}]))
        self.assertEqual(cp.piezas_de_edicion(man, 2023), ("r23", [{"cpro": "02"}]))
        with self.assertRaises(KeyError) as ctx:
            cp.piezas_de_edicion({"edicion": 2024, "release_tag": "r24", "piezas": []}, 2025)
        self.assertIn("2025", str(ctx.exception))


class RechazaCodigoAusenteDeLaEdicion(unittest.TestCase):
    def test_el_verificador_rechaza_un_codigo_que_no_existe_en_la_edicion(self):
        self.assertEqual(classify(puente("2523401002", "2523403001", admin_scope="municipality:25234"),
                                  set(EDICION), {"25"}), "CODIGO_SECCION_CAMBIADO")

    def test_contrato_con_codigo_ausente_no_casa(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "nac99_2025.yaml"
            ruta.write_text(yaml.safe_dump({"meta": {"territory": "X"}, "modulos": {"modulo_02_construir_adyacencias": {
                "topology_bridges": [puente("4713401001", "4718301001"), puente("4713401001", "4713401009")]}}}),
                encoding="utf-8")
            estados = [f["estado"] for f in cp.evaluar_contrato(ruta, EDICION, TABLA_INE, 0.95)]
        self.assertEqual(estados, ["casa", "sin_correspondencia"])


class ContratosRepositorio(unittest.TestCase):
    """La tabla versionada (generada con el espejo verificado por sha256) cubre los puentes de todos los contratos _2025."""

    @classmethod
    def setUpClass(cls):
        cls.tabla = json.loads(TABLA.read_text(encoding="utf-8"))
        cls.puentes = [f for f in cls.tabla["puentes"] if not f["tipo"].startswith("administrative_components")]

    def test_tabla_y_contratos_declaran_los_mismos_puentes(self):
        en_contratos = set()
        for ruta in cp.contratos_2025(ROOT):
            cfg = yaml.safe_load(ruta.read_text(encoding="utf-8"))
            for p in cfg["modulos"]["modulo_02_construir_adyacencias"].get("topology_bridges") or []:
                en_contratos.add((ruta.name.rsplit("_2025", 1)[0], str(p["u"]), str(p["v"])))
        en_tabla = {(f["territorio"], f["u"], f["v"]) for f in self.puentes if f["accion"] != "retirar"}
        self.assertEqual(en_contratos, en_tabla)

    def _retirados(self):
        return {(f["territorio"], f["u"], f["v"]) for f in self.puentes if f["accion"] == "retirar"}

    def test_los_puentes_retirados_ya_no_estan_en_el_contrato_vigente(self):
        self.assertEqual({t for t, _, _ in self._retirados()}, {"nac25", "congreso350_lerida"})
        for terr, _, _ in self._retirados():
            actual = yaml.safe_load((ROOT / "motor/territorios" / terr / "config" / f"{terr}_2025.yaml").read_text(encoding="utf-8"))
            self.assertEqual(actual["modulos"]["modulo_02_construir_adyacencias"]["topology_bridges"], [])

    def test_la_copia_anterior_en_legacy_conserva_el_puente_retirado(self):
        # La imagen de pruebas deja pasar solo parte de archivo/legacy/ (.dockerignore, T-642: de archivo/legacy/territorios/ solo
        # congreso/): cada copia se comprueba solo si existe en esta imagen, y las que faltan se declaran.
        ausentes = []
        for terr, u, v in sorted(self._retirados()):
            ruta = ROOT / "archivo/legacy/territorios" / terr / "config" / f"{terr}_2025_v1.0.0_20261203.yaml"
            if not ruta.is_file():
                ausentes.append(ruta.relative_to(ROOT).as_posix())
                continue
            with self.subTest(territorio=terr):
                previo = ruta.read_text(encoding="utf-8")
                self.assertIn(f"u: '{u}'", previo)
                self.assertIn(f"v: '{v}'", previo)
        if ausentes:
            self.skipTest(f"copias de archivo/legacy/ ausentes de esta imagen de pruebas (.dockerignore): {ausentes}")

    def test_ningun_puente_sin_correspondencia_y_las_acreditaciones_apartadas_son_las_declaradas(self):
        self.assertEqual(self.tabla["resumen"]["contratos"], 120)
        for f in self.puentes:
            self.assertIn(f["estado"], ("casa", "corregido"), f)
            self.assertNotEqual(f["naturaleza"], "sin clasificar", f)
        apartadas = {(f["territorio"], f["u"]) for f in self.tabla["puentes"] if f["tipo"].startswith("administrative_components")}
        self.assertEqual(apartadas, {("aut09", "2523403001")})
        self.assertIn("2523403001", (ROOT / "motor/territorios/aut09/config/aut09_2025.yaml").read_text(encoding="utf-8"))

    def test_las_fuentes_de_la_tabla_son_las_versionadas(self):
        # Estable frente a cambios del manifiesto del espejo (T-683c lo reescribe al añadir ediciones): lo que fija la
        # edición son los sha256 de sus 52 piezas, inmutables, que la tabla congela; el sha256 del manifiesto entero
        # solo es la constancia de con cuál se generó y no se compara con el fichero vivo.
        f = self.tabla["fuentes"]
        release, piezas = cp.piezas_de_edicion(json.loads((ROOT / "motor/orchestracion/espejo_ine_ogc_secciones.json").read_text(encoding="utf-8")))
        self.assertEqual(f["espejo"]["release"], release)
        self.assertEqual(f["espejo"]["piezas"], {p["cpro"]: p["sha256"] for p in piezas if p["cpro"] != "padron"})
        self.assertEqual(len(f["espejo"]["piezas"]), 52)
        self.assertEqual(f["tabla"]["sha256"], hashlib.sha256((ROOT / "motor" / f["tabla"]["csv"]).read_bytes()).hexdigest())

    def test_tremp_retirado_con_contacto_y_solape_geometrico_comprobados(self):
        tremp = [f for f in self.puentes if f["accion"] == "retirar"]
        self.assertEqual(len(tremp), 2)
        for f in tremp:
            self.assertTrue(f["contacto"]["conexo"])
            self.assertTrue(f["solape_geometrico"]["coincide"])


if __name__ == "__main__":
    unittest.main()
