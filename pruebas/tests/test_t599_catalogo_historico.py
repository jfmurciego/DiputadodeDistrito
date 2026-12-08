"""T-599 PR 1 (diseño T-393 §3-§5, §6): filas `<t>_hAAAA_MM` del catálogo de preparación, derivadas de los contratos por elección.

Las pruebas con raíz sintética fijan valores literales; la comprobación sobre el árbol real solo exige que el catálogo coincida con
sus contratos (no fija cifras del contrato vivo).
"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from herramientas import catalogo_historico_epoca as ch
from herramientas import catalogo_preparacion as cp
from herramientas.rutas_logicas import raiz_motor

ROOT = Path(__file__).resolve().parents[2]

MAESTRO = """territories: []
pilot_territories:
- {territory_id: nac01, pilot_code: 'C01', name: Congreso Álava}
- {territory_id: nac02, pilot_code: 'C02', name: Congreso Albacete}
- {territory_id: nac03, pilot_code: 'C03', name: Congreso Alicante}
"""

BASE = """schema: ddd-preparation-catalog/1.1
default_edition: '2025'
territories:
- territory_id: nac01
  name: Congreso Álava
  editions:
    '2025':
      territory_declared: false
      preparation_status: PENDING_INCORPORATION
      contract_path: null
      territorial_source_declaration: null
      electoral_source_declaration: null
      territorial_sources_prepared: false
      territorial_contract_complete: false
      territorial_product_available: false
      electoral_source_prepared: false
      electoral_product_available: false
      territorial_certification: NOT_CERTIFIED
      production_authorization: NONE
      last_valid_checkpoint: null
"""


def _prov(cod, nac, estado, k, sin_seccionado=()):
    return {"territorio": nac, "provincia": f"P{cod}", "K": k, "estado": estado,
            "contrato_base": {"ruta": f"territorios/{nac}/config/{nac}_2025.yaml", "sha256": "0" * 64},
            "poblacion": {"secciones_sin_seccionado": list(sin_seccionado)}}


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = Path(self._t.name)
        (self.root / "motor/configuracion/historico_epoca").mkdir(parents=True)
        (raiz_motor(self.root) / ch.MAESTRO).write_text(MAESTRO, encoding="utf-8")
        (self.root / cp.CATALOG).write_text(BASE, encoding="utf-8")
        # contratos vigentes de cada provincia: la autorización la fija el contrato, nunca el estado de la fila (decisión del Planificador, 05-12)
        for nac, auth in (("nac01", "AUTHORIZED"), ("nac02", "NONE"), ("nac03", "AUTHORIZED")):
            f = self.root / f"motor/territorios/{nac}/config/{nac}_2025.yaml"
            f.parent.mkdir(parents=True)
            f.write_text(f"meta:\n  territory_id: {nac}\n  production_authorization: {auth}\n", encoding="utf-8")
        self.contrato = {"eleccion": "2019-11", "provincias": {
            "01": _prov("01", "nac01", "LISTA", 4),
            "02": _prov("02", "nac02", "BLOQUEADA_RELLENO", 4),
            "03": _prov("03", "nac03", "LISTA", 12, sin_seccionado=["0301401024"])}}
        self._escribir_contrato()

    def _escribir_contrato(self):
        (self.root / "motor/configuracion/historico_epoca/contrato_2019_11.json").write_text(
            json.dumps(self.contrato, sort_keys=True), encoding="utf-8")

    def sha(self):
        return hashlib.sha256((self.root / "motor/configuracion/historico_epoca/contrato_2019_11.json").read_bytes()).hexdigest()

    def filas(self):
        return {f["territory_id"]: f["editions"]["2019-11"] for f in ch.filas(self.root)}


class Filas(Base):
    def test_una_fila_por_provincia_con_su_estado(self):
        f = self.filas()
        self.assertEqual(list(f), ["nac01_h2019_11", "nac02_h2019_11", "nac03_h2019_11"])
        ok = f["nac01_h2019_11"]
        self.assertEqual((ok["territory_declared"], ok["preparation_status"], ok["territorial_contract_complete"]),
                         (True, "READY_INITIAL", True))
        self.assertEqual(ok["contract_path"], "territorios/nac01/config/nac01_h2019_11.yaml")
        self.assertEqual(ok["territorial_source_declaration"], "configuracion/historico_epoca/contrato_2019_11.json")
        self.assertEqual(ok["historico_epoca"], {"eleccion": "2019-11", "contrato": "configuracion/historico_epoca/contrato_2019_11.json",
                                                 "contrato_sha256": self.sha(), "estado": "LISTA", "K": 4})

    def test_bloqueada_o_sin_seccionado_no_se_declara(self):
        f = self.filas()
        for t in ("nac02_h2019_11", "nac03_h2019_11"):  # BLOQUEADA_RELLENO; LISTA pero con secciones sin geometría
            with self.subTest(t=t):
                self.assertEqual((f[t]["territory_declared"], f[t]["preparation_status"], f[t]["territorial_contract_complete"]),
                                 (False, "PENDING_INCORPORATION", False))
                self.assertIsNone(f[t]["territorial_source_declaration"])

    def test_la_autorizacion_la_hereda_del_contrato_vigente(self):
        f = self.filas()
        # nac02 está BLOQUEADA y su contrato vigente es NONE; nac03 no es generable y su contrato es AUTHORIZED: manda el contrato
        self.assertEqual([f[t]["production_authorization"] for t in ("nac01_h2019_11", "nac02_h2019_11", "nac03_h2019_11")],
                         ["AUTHORIZED", "NONE", "AUTHORIZED"])

    def test_sin_contrato_vigente_falla_cerrado(self):
        (self.root / "motor/territorios/nac01/config/nac01_2025.yaml").unlink()
        with self.assertRaisesRegex(ValueError, "contrato base"):
            ch.filas(self.root)

    def test_nada_nace_producido(self):
        for t, e in self.filas().items():
            for campo in ("territorial_sources_prepared", "territorial_product_available", "electoral_source_prepared",
                          "electoral_product_available"):
                with self.subTest(t=t, campo=campo):
                    self.assertIs(e[campo], False)
            self.assertIsNone(e["last_valid_checkpoint"])

    def test_nombre_es_el_del_maestro_mas_la_eleccion(self):
        nombres = {f["territory_id"]: f["name"] for f in ch.filas(self.root)}
        self.assertEqual(nombres["nac01_h2019_11"], "Congreso Álava (2019-11)")

    def test_contrato_con_otra_eleccion_que_su_nombre_falla(self):
        self.contrato["eleccion"] = "2019-04"
        self._escribir_contrato()
        with self.assertRaises(ValueError):
            ch.filas(self.root)


class Generacion(Base):
    def test_generar_es_idempotente_y_no_toca_el_catalogo_vivo(self):
        self.assertTrue(ch.generar(self.root))
        self.assertEqual((self.root / cp.CATALOG).read_text(encoding="utf-8"), BASE)  # el catálogo vivo queda como estaba
        lateral = (raiz_motor(self.root) / ch.CATALOGO).read_text(encoding="utf-8")
        self.assertFalse(ch.generar(self.root))
        self.assertEqual((raiz_motor(self.root) / ch.CATALOGO).read_text(encoding="utf-8"), lateral)
        ids = [r["territory_id"] for r in yaml.safe_load(lateral)["territories"]]
        self.assertEqual(ids, ["nac01_h2019_11", "nac02_h2019_11", "nac03_h2019_11"])

    def test_comprobar_detecta_contrato_alterado_o_fichero_ausente(self):
        self.assertEqual(ch.comprobar(self.root), ["falta el fichero lateral del histórico"])
        ch.generar(self.root)
        self.assertEqual(ch.comprobar(self.root), [])
        self.contrato["provincias"]["01"]["K"] = 5
        self._escribir_contrato()
        self.assertTrue(ch.comprobar(self.root))

    def test_regenerar_refleja_el_cambio_de_estado_sin_duplicar(self):
        ch.generar(self.root)
        self.contrato["provincias"]["02"]["estado"] = "LISTA"
        self._escribir_contrato()
        self.assertTrue(ch.generar(self.root))
        filas = yaml.safe_load((raiz_motor(self.root) / ch.CATALOGO).read_text(encoding="utf-8"))["territories"]
        self.assertEqual([r["territory_id"] for r in filas].count("nac02_h2019_11"), 1)
        self.assertTrue(next(r for r in filas if r["territory_id"] == "nac02_h2019_11")["editions"]["2019-11"]["territory_declared"])


class Validacion(Base):
    def setUp(self):
        super().setUp()
        ch.generar(self.root)

    def _validar(self):
        return cp.validate_repository(cp.CATALOG, self.root)

    def _editar(self, fn):
        ruta = raiz_motor(self.root) / ch.CATALOGO  # el fichero lateral
        d = yaml.safe_load(ruta.read_text(encoding="utf-8"))
        fn(next(r for r in d["territories"] if r["territory_id"] == "nac01_h2019_11"))
        ruta.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def test_valida_sin_yaml_materializado(self):
        self.assertEqual(self._validar(), [])  # el YAML de motor/territorios/ no está en el repositorio (T-393 §4)

    def test_rojo_con_contrato_alterado(self):
        self.contrato["provincias"]["01"]["K"] = 9
        self._escribir_contrato()
        with self.assertRaisesRegex(ValueError, "sha256 del contrato"):
            self._validar()

    def test_rojo_con_k_distinto(self):
        self._editar(lambda r: r["editions"]["2019-11"]["historico_epoca"].update(K=99))
        with self.assertRaisesRegex(ValueError, "K del catálogo"):
            self._validar()

    def test_rojo_con_estado_distinto(self):
        self._editar(lambda r: r["editions"]["2019-11"]["historico_epoca"].update(estado="BLOQUEADA_RELLENO"))
        with self.assertRaisesRegex(ValueError, "estado del catálogo"):
            self._validar()

    def test_rojo_con_nombre_sin_eleccion(self):
        self._editar(lambda r: r.update(name="Congreso Álava"))
        with self.assertRaisesRegex(ValueError, "nombre no coincide"):
            self._validar()

    def test_rojo_con_edicion_distinta_de_la_del_id(self):
        def mover(r):
            r["editions"] = {"2019-04": r["editions"]["2019-11"]}
        self._editar(mover)
        with self.assertRaisesRegex(ValueError, "solo la edición"):
            self._validar()

    def test_rojo_sin_historico_epoca(self):
        self._editar(lambda r: r["editions"]["2019-11"].pop("historico_epoca"))
        with self.assertRaisesRegex(ValueError, "historico_epoca"):
            self._validar()

    def test_rojo_con_id_sin_contrato(self):
        (self.root / "motor/configuracion/historico_epoca/contrato_2019_11.json").unlink()
        with self.assertRaisesRegex(ValueError, "contrato por elección inexistente"):
            self._validar()


class ArbolReal(unittest.TestCase):
    def test_el_catalogo_coincide_con_los_contratos(self):
        self.assertEqual(ch.comprobar(ROOT), [])

    def test_cada_fila_historica_tiene_la_autorizacion_de_su_contrato_vigente(self):
        # fuente independiente del generador: el YAML vigente de la provincia, leído aquí
        filas = yaml.safe_load((raiz_motor(ROOT) / ch.CATALOGO).read_text(encoding="utf-8"))["territories"]
        self.assertTrue(filas)
        for r in filas:
            base = r["territory_id"].split("_h")[0]
            vigente = yaml.safe_load((ROOT / f"motor/territorios/{base}/config/{base}_2025.yaml").read_text(encoding="utf-8"))["meta"]
            estado = next(iter(r["editions"].values()))
            with self.subTest(fila=r["territory_id"]):
                self.assertEqual(estado["production_authorization"], str(vigente["production_authorization"]))

    def test_validate_real_en_verde(self):
        self.assertEqual(cp.validate_repository(Path(cp.CATALOG), ROOT), [])

    def test_lookup_resuelve_el_id_propio_y_no_el_vigente(self):
        fila = cp.lookup("nac22_h2019_11", "2019-11", ROOT / cp.CATALOG)
        self.assertEqual((fila["territory_id"], fila["name"]), ("nac22_h2019_11", "Congreso Huesca (2019-11)"))
        self.assertEqual(cp.lookup("nac22", "2025", ROOT / cp.CATALOG)["territory_id"], "nac22")
        with self.assertRaises(SystemExit):
            cp.lookup("nac22", "2019-11", ROOT / cp.CATALOG)

    def test_sin_producto_no_hay_aplicacion_electoral_ni_generacion(self):
        for modo in ("electoral_application", "generation", "production"):
            with self.subTest(modo=modo), self.assertRaises(SystemExit):
                cp.resolve(modo, "nac22_h2019_11", "2019-11", ROOT / cp.CATALOG)

    def test_el_catalogo_vivo_no_tiene_filas_del_historico(self):
        import re
        ids = [r["territory_id"] for r in yaml.safe_load((ROOT / cp.CATALOG).read_text(encoding="utf-8"))["territories"]]
        self.assertEqual([i for i in ids if re.search(r"_h\d{4}_\d{2}$", i)], [])
        self.assertEqual([r["territory_id"] for r in cp.rows_for("preparation", ROOT / cp.CATALOG) if "_h2" in r["territory_id"]], [])


if __name__ == "__main__":
    unittest.main()
