"""T-703: los puentes de los contratos nac*_2025 solo usan códigos que existen en la edición del contrato.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato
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

ROOT = Path(__file__).resolve().parents[1]
TABLA = ROOT / "docs/ESTUDIOS/T703_PUENTES_2025/TABLA.json"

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
    """La tabla versionada (generada con el espejo verificado por sha256) cubre exactamente los puentes de los contratos."""

    @classmethod
    def setUpClass(cls):
        cls.tabla = json.loads(TABLA.read_text(encoding="utf-8"))

    def test_tabla_y_contratos_declaran_los_mismos_puentes(self):
        en_contratos = set()
        for ruta in cp.contratos_2025(ROOT):
            cfg = yaml.safe_load(ruta.read_text(encoding="utf-8"))
            for p in cfg["modulos"]["modulo_02_construir_adyacencias"].get("topology_bridges") or []:
                en_contratos.add((ruta.name.split("_")[0], str(p["u"]), str(p["v"])))
        en_tabla = {(f["territorio"], f["u_2025"], f["v_2025"]) for f in self.tabla["puentes"]
                    if f["accion"] != "retirar"}
        self.assertEqual(en_contratos, en_tabla)

    def test_ningun_puente_sin_correspondencia_ni_pendiente(self):
        self.assertEqual(self.tabla["resumen"]["sin_correspondencia"], 0)
        self.assertEqual(self.tabla["resumen"]["contratos"], 52)
        for f in self.tabla["puentes"]:
            self.assertIn(f["estado"], ("casa", "corregido"))
            self.assertNotEqual(f["clase_t667"] + f["naturaleza"], "?sin clasificar", f)

    def test_las_fuentes_de_la_tabla_son_las_versionadas(self):
        f = self.tabla["fuentes"]
        man = ROOT / "orchestracion/espejo_ine_ogc_secciones.json"
        self.assertEqual(f["espejo"]["manifiesto_sha256"], hashlib.sha256(man.read_bytes()).hexdigest())
        self.assertEqual(f["tabla"]["sha256"], hashlib.sha256((ROOT / f["tabla"]["csv"]).read_bytes()).hexdigest())

    def test_tremp_retirado_con_contacto_comprobado(self):
        tremp = [f for f in self.tabla["puentes"] if f["territorio"] == "nac25"]
        self.assertEqual(len(tremp), 1)
        self.assertEqual((tremp[0]["accion"], tremp[0]["contacto"]["conexo"]), ("retirar", True))


if __name__ == "__main__":
    unittest.main()
