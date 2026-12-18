"""PRUEBAS: el esquema del contrato electoral, aplicado (M-A1-10, auditoría 18-12-2026).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
QUÉ PRUEBA: `motor/herramientas/validar_paquete_electoral.py` por su interfaz pública (`validar_con_esquema`,
  `errores_contrato_electoral`, `errores_manifiesto_paquete`, `errores_contratos_infoelectoral`, `validar_contratos_vigentes`,
  `validate_package`, `main`). Sin red ni R2: todo contra ficheros versionados o árboles temporales.
  1. Los contratos reales validan y se cuentan: 104 Infoelectoral (103 ZIP de Interior + 1 CSV de La Rioja, recuento del informe de
     la auditoría) y 3 contratos electorales de territorios vigentes (los tres `election_contract` de motor/territorios/*/config).
  2. Mutaciones: `adapter.kind` desconocido, fuente sin sha256, `schema_version` ajeno, `boundary_independence` = 1 (no `true`),
     fecha imposible, `party_applicability` sin procedencia estructural, sin fuentes: cada una falla con su motivo; el control
     positivo (el contrato sin mutar) pasa.
  3. Un contrato Infoelectoral sin `source_sha256` o con un formato desconocido falla en el validador Y en la cadena real
     (`fuente_infoelectoral_mesas.resolve`): el validador no se aparta de lo que admite la cadena.
  4. El intérprete falla cerrado ante una palabra clave que no conoce y distingue `true` de `1`.
  5. `validate_package`: el manifiesto se comprueba siempre; el contrato estático solo con `esquema_estricto` (la línea de órdenes
     lo pone), de modo que los llamadores programáticos con contratos sintéticos mínimos no cambian; el contrato embebido, siempre.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import shutil
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stdout
from pathlib import Path

import yaml

from herramientas import validar_paquete_electoral as vpe
from herramientas import fuente_infoelectoral_mesas as fim

ROOT = Path(__file__).resolve().parents[2]
CONTRATO_GALICIA = ROOT / "motor/territorios/aut12/config/elecciones/galicia_parlamento_2024.json"


def _contrato_galicia() -> dict:
    return json.loads(CONTRATO_GALICIA.read_text(encoding="utf-8"))


def _infoelectoral() -> dict:
    return yaml.safe_load((ROOT / "motor/configuracion/contratos_infoelectoral.yaml").read_text(encoding="utf-8"))


class ContratosReales(unittest.TestCase):
    # foto: 2026-12-18 recuento del informe de la auditoría a1 (104 Infoelectoral = 103 ZIP + 1 CSV La Rioja; 3 contratos de territorio vigentes)
    def test_los_contratos_vigentes_validan_y_se_cuentan(self):
        resumen = vpe.validar_contratos_vigentes(ROOT)
        self.assertEqual(resumen["decision"], "OK", resumen)
        self.assertEqual(resumen["contratos_infoelectoral"], {"total": 104, "errores": []})
        self.assertEqual(resumen["contratos_electorales"]["total"], 3)
        self.assertEqual(sorted(d["contrato"] for d in resumen["contratos_electorales"]["detalle"]), [
            "motor/territorios/aut02/config/elecciones/aragon_cortes_2026.json",
            "motor/territorios/aut07/config/elecciones/castilla_y_leon_cortes_2026.json",
            "motor/territorios/aut12/config/elecciones/galicia_parlamento_2024.json"])
        documento = _infoelectoral()
        formatos = [str(f.get("formato") or "zip") for f in documento["contracts"].values()]
        self.assertEqual((formatos.count("zip"), formatos.count("csv_detalle_votos_mesa_larioja")), (103, 1))

    def test_la_linea_de_ordenes_sale_con_cero_y_cuenta(self):
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
            vpe.main(["--contratos", "--root-dir", str(ROOT)])
        self.assertEqual(cm.exception.code, 0)
        self.assertEqual(json.loads(salida.getvalue())["decision"], "OK")

    def test_sin_paquete_ni_contratos_la_linea_de_ordenes_exige_los_argumentos(self):
        with self.assertRaises(SystemExit) as cm, redirect_stdout(io.StringIO()):
            with unittest.mock.patch("sys.stderr", io.StringIO()):
                vpe.main([])
        self.assertEqual(cm.exception.code, 2)


class MutacionesDelContratoElectoral(unittest.TestCase):
    def test_control_positivo_sin_mutar(self):
        self.assertEqual(vpe.errores_contrato_electoral(_contrato_galicia()), [])

    def _falla(self, mutar, fragmento):
        contrato = _contrato_galicia()
        mutar(contrato)
        errores = vpe.errores_contrato_electoral(contrato)
        self.assertTrue(any(fragmento in e for e in errores), (fragmento, errores))

    def test_adapter_kind_desconocido(self):
        self._falla(lambda c: c["sources"][0]["adapter"].__setitem__("kind", "excel_inventado"), "adapter.kind 'excel_inventado' desconocido")

    def test_fuente_sin_sha256(self):
        self._falla(lambda c: c["sources"][0].pop("sha256"), "falta sha256")
        self._falla(lambda c: c["sources"][0].__setitem__("sha256", "abc123"), "falta sha256")

    def test_fuente_sin_adapter(self):
        self._falla(lambda c: c["sources"][0].pop("adapter"), "falta adapter")

    def test_version_de_esquema_ajena(self):
        self._falla(lambda c: c.__setitem__("schema_version", "2.0.0"), "$.schema_version: debe ser \"1.0.0\"")

    def test_boundary_independence_uno_no_es_true(self):
        self._falla(lambda c: c.__setitem__("boundary_independence", 1), "$.boundary_independence: debe ser true")

    def test_fecha_imposible(self):
        self._falla(lambda c: c.__setitem__("election_date", "2024-02-30"), "$.election_date: debe ser una fecha AAAA-MM-DD")

    def test_party_applicability_exige_procedencia_estructural(self):
        self._falla(lambda c: c["sources"][0]["adapter"].pop("structural_provenance"), "falta «structural_provenance»")

    def test_sin_fuentes_o_sin_diccionario(self):
        self._falla(lambda c: c.__setitem__("sources", []), "$.sources: debe tener al menos 1 elementos")
        self._falla(lambda c: c.pop("party_dictionary"), "falta «party_dictionary»")


class IntérpreteDelEsquema(unittest.TestCase):
    def test_palabra_clave_desconocida_falla_cerrado(self):
        errores = vpe.validar_con_esquema({"a": 1}, {"properties": {"a": {"multipleOf": 2}}})
        self.assertEqual(errores, ["$.a: el esquema usa «multipleOf», que este validador no aplica (falla cerrado)"])
        self.assertTrue(vpe.validar_con_esquema({}, {"$ref": "#/x"}))
        self.assertTrue(vpe.validar_con_esquema("2024-01-01", {"type": "string", "format": "uri"}))

    def test_true_no_es_uno_y_el_resto_de_palabras(self):
        self.assertEqual(vpe.validar_con_esquema(True, {"const": True}), [])
        self.assertEqual(vpe.validar_con_esquema(1, {"const": True}), ["$: debe ser true"])
        self.assertEqual(vpe.validar_con_esquema(True, {"type": "integer"}), ["$: debe ser de tipo integer"])
        self.assertEqual(vpe.validar_con_esquema("c", {"enum": ["a", "b"]}), ["$: debe ser uno de [\"a\", \"b\"]"])
        self.assertEqual(vpe.validar_con_esquema(["a", "a"], {"uniqueItems": True}), ["$: tiene elementos repetidos"])
        self.assertEqual(vpe.validar_con_esquema("x", {"oneOf": [{"type": "string"}, {"minLength": 1}]}),
                         ["$: debe cumplir exactamente una de las alternativas del esquema (cumple 2)"])
        esquema = {"if": {"required": ["a"]}, "then": {"required": ["b"]}, "else": {"required": ["c"]}}
        self.assertEqual(vpe.validar_con_esquema({"a": 1}, esquema), ["$: falta «b»"])
        self.assertEqual(vpe.validar_con_esquema({}, esquema), ["$: falta «c»"])
        self.assertEqual(vpe.validar_con_esquema({"a": 1, "x": 2}, {"properties": {"a": {}}, "additionalProperties": False}),
                         ["$.x: no admitido por el esquema"])


class ContratosInfoelectoral(unittest.TestCase):
    def _fila(self, documento, clave):
        return documento["contracts"][clave]

    def test_sin_source_sha256_falla_en_el_validador_y_en_la_cadena_real(self):
        documento = _infoelectoral()
        clave = "congreso_huesca_2023-07-23"
        del documento["contracts"][clave]["source_sha256"]
        errores = vpe.errores_contratos_infoelectoral(documento)
        self.assertEqual(errores, [f"$.contracts.{clave}: incompleto, faltan ['source_sha256']"])
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "c.yaml").write_text(yaml.safe_dump(documento, allow_unicode=True), encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                fim.resolve(election_id=clave, territory_id="nac22", election_date="2023-07-23", root_dir=Path(d),
                            contract_path=Path("c.yaml"), comprobar_registro=False)
        self.assertIn("incompleto", str(cm.exception))

    def test_formato_desconocido_falla_en_el_validador_y_en_la_cadena_real(self):
        documento = _infoelectoral()
        clave = "la_rioja_parlamento_2023"
        documento["contracts"][clave]["formato"] = "excel_inventado"
        errores = vpe.errores_contratos_infoelectoral(documento)
        self.assertEqual(len(errores), 1)
        self.assertIn("formato 'excel_inventado' desconocido", errores[0])
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "c.yaml").write_text(yaml.safe_dump(documento, allow_unicode=True), encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                fim.resolve(election_id=clave, territory_id="aut17", election_date="2023-05-28", root_dir=Path(d),
                            contract_path=Path("c.yaml"), comprobar_registro=False)
        self.assertIn("Formato de contrato Infoelectoral desconocido", str(cm.exception))

    def test_otras_mutaciones(self):
        for cambio, fragmento in (
            (lambda f: f.__setitem__("source_sha256", "e78f"), "source_sha256 no son 64 hexadecimales"),
            (lambda f: f.__setitem__("election_date", "2023-13-01"), "election_date debe ser una fecha AAAA-MM-DD"),
            (lambda f: f.__setitem__("source_bytes", 0), "source_bytes debe ser un entero positivo"),
            (lambda f: f.__setitem__("expected", {}), "expected debe ser un objeto no vacío"),
            (lambda f: f.__setitem__("files", {"mesas": "09022307.DAT"}), "files debe nombrar mesas, candidaturas_mesa y candidaturas"),
        ):
            documento = _infoelectoral()
            cambio(documento["contracts"]["congreso_huesca_2023-07-23"])
            errores = vpe.errores_contratos_infoelectoral(documento)
            self.assertTrue(any(fragmento in e for e in errores), (fragmento, errores))
        documento = _infoelectoral()
        documento["schema"] = "otro/1.0"
        self.assertEqual(vpe.errores_contratos_infoelectoral(documento), ["$.schema debe ser ddd-infoelectoral-contracts/1.0"])

    def test_la_cadena_real_admite_los_que_el_validador_admite(self):
        # muestra: el primero, el CSV de La Rioja y uno con totales oficiales (resolver los 104 repetiría 104 veces el YAML)
        for clave, territorio, fecha in (("congreso_huesca_2023-07-23", "nac22", "2023-07-23"),
                                         ("la_rioja_parlamento_2023", "aut17", "2023-05-28"),
                                         ("ceuta_asamblea_local_2023", "aut18", "2023-05-28")):
            fila = fim.resolve(election_id=clave, territory_id=territorio, election_date=fecha, root_dir=ROOT, comprobar_registro=False)
            self.assertEqual(fila["election_id"], clave)


class ValidatePackage(unittest.TestCase):
    """Paquete mínimo con contrato estático en un árbol temporal (raíz con `motor/`, como el repositorio)."""

    def _montar(self, raiz: Path, contrato: dict, manifiesto_extra: dict | None = None):
        motor = raiz / "motor"
        (motor / "territorios/x/config/elecciones").mkdir(parents=True, exist_ok=True)
        paquete = raiz / "paquete"
        (paquete / "data").mkdir(parents=True, exist_ok=True)
        votos = b"CUSEC_KEY;party;votes\n0100101001;A;5\n"
        (paquete / "data/votos.csv").write_bytes(votos)
        sha = hashlib.sha256(votos).hexdigest()
        (motor / "territorios/x/config/elecciones/votos.csv").write_bytes(votos)
        contrato = copy.deepcopy(contrato)
        for fuente in contrato["sources"]:
            fuente["sha256"] = sha
        (motor / "territorios/x/config/elecciones/contrato.json").write_text(json.dumps(contrato), encoding="utf-8")
        manifiesto = {"schema": "ddd-electoral-package/1.0", "decision": "ACQUIRE", "territory_id": "aut99", "edition": "2025",
                      "election_id": contrato["election_id"], "election_date": contrato["election_date"],
                      "selected_source": {"path": "data/votos.csv", "sha256": sha, "bytes": len(votos)}}
        manifiesto.update(manifiesto_extra or {})
        (paquete / "manifest.json").write_text(json.dumps(manifiesto), encoding="utf-8")
        params = raiz / "params.yaml"
        params.write_text("meta:\n  territory_id: aut99\n  year: 2025\nmodulos:\n  modulo_07_agregar_resultados_electorales:\n"
                          "    election_contract: territorios/x/config/elecciones/contrato.json\n", encoding="utf-8")
        return paquete, params

    @staticmethod
    def _minimo() -> dict:
        return {"schema_family": "ddd-election", "schema_version": "1.0.0", "election_id": "e", "territory_id": "aut99",
                "election_date": "2026-01-01", "sources": [{"path": "territorios/x/config/elecciones/votos.csv", "sha256": "0" * 64}]}

    @staticmethod
    def _completo() -> dict:
        contrato = ValidatePackage._minimo()
        contrato.update({"title": "e", "input_mode": "verifiable_file", "boundary_independence": True,
                         "party_dictionary": {"path": "territorios/x/config/elecciones/d.json", "sha256": "1" * 64},
                         "reconciliation": {"policy": "fail_unless_declared"}})
        contrato["sources"][0].update({"publisher": "p", "source_url": "https://example.invalid/", "retrieved_at": "2026-01-02",
                                       "adapter": {"kind": "long_csv", "separator": ";", "section_field": "CUSEC_KEY",
                                                   "party_field": "party", "votes_field": "votes"}})
        return contrato

    def _validar(self, raiz, paquete, params, **opciones):
        return vpe.validate_package(package=paquete, params=params, territory_id="aut99", edition="2025", root=raiz, **opciones)

    def test_contrato_completo_pasa_en_los_dos_modos(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            paquete, params = self._montar(raiz, self._completo())
            self.assertEqual(self._validar(raiz, paquete, params)["decision"], "READY_PACKAGE")
            self.assertEqual(self._validar(raiz, paquete, params, esquema_estricto=True)["decision"], "READY_PACKAGE")

    def test_contrato_minimo_pasa_como_hasta_ahora_y_falla_en_estricto(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            paquete, params = self._montar(raiz, self._minimo())
            self.assertEqual(self._validar(raiz, paquete, params)["decision"], "READY_PACKAGE")
            with self.assertRaises(ValueError) as cm:
                self._validar(raiz, paquete, params, esquema_estricto=True)
            self.assertIn("contrato electoral estático incumple el esquema", str(cm.exception))
            self.assertIn("$.sources[0]: falta adapter", str(cm.exception))

    def test_la_linea_de_ordenes_aplica_el_esquema_estricto(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            paquete, params = self._montar(raiz, self._minimo())
            argv = ["--package", str(paquete), "--params", str(params), "--territory-id", "aut99", "--edition", "2025",
                    "--root-dir", str(raiz)]
            salida = io.StringIO()
            with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
                vpe.main(argv)
            self.assertEqual(cm.exception.code, 2)
            self.assertEqual(json.loads(salida.getvalue())["decision"], "BLOCK")
            self.assertIn("incumple el esquema", json.loads(salida.getvalue())["reason"])
            paquete, params = self._montar(raiz, self._completo())
            with redirect_stdout(io.StringIO()):
                vpe.main(argv)  # sin SystemExit: READY_PACKAGE

    def test_el_manifiesto_se_comprueba_siempre(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            paquete, params = self._montar(raiz, self._completo(), {"source_sha256": "no-es-un-sha"})
            with self.assertRaises(ValueError) as cm:
                self._validar(raiz, paquete, params)
            self.assertIn("manifiesto del paquete electoral incumple el contrato: $.source_sha256 no son 64 hexadecimales", str(cm.exception))

    def test_errores_del_manifiesto(self):
        base = {"schema": "ddd-electoral-package/1.0", "decision": "REUSE", "territory_id": "aut99", "edition": 2025,
                "selected_source": {"path": "data/v.csv", "sha256": "a" * 64, "bytes": 3}}
        self.assertEqual(vpe.errores_manifiesto_paquete(base), [])
        for cambio, fragmento in (
            (lambda m: m.__setitem__("decision", "MAYBE"), "$.decision debe ser una de ACQUIRE, REUSE"),
            (lambda m: m.__setitem__("schema", "x"), "$.schema debe ser ddd-electoral-package/1.0"),
            (lambda m: m["selected_source"].__setitem__("bytes", -1), "$.selected_source.bytes debe ser un entero no negativo"),
            (lambda m: m["selected_source"].__setitem__("bytes", True), "$.selected_source.bytes debe ser un entero no negativo"),
            (lambda m: m["selected_source"].__setitem__("sha256", "ab"), "$.selected_source.sha256 ausente o no son 64 hexadecimales"),
            (lambda m: m.pop("selected_source"), "$.selected_source ausente"),
            (lambda m: m.__setitem__("territory_id", ""), "$.territory_id ausente o vacío"),
            (lambda m: m.__setitem__("election_date", "2023-05"), "$.election_date debe ser una fecha AAAA-MM-DD"),
        ):
            manifiesto = copy.deepcopy(base)
            cambio(manifiesto)
            self.assertTrue(any(fragmento in e for e in vpe.errores_manifiesto_paquete(manifiesto)), fragmento)
        self.assertEqual(vpe.errores_manifiesto_paquete([]), ["$: el manifiesto debe ser un objeto"])


class ContratosVigentesEnArbolTemporal(unittest.TestCase):
    def test_un_contrato_con_kind_desconocido_bloquea_con_dos(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            motor = raiz / "motor"
            (motor / "configuracion/esquemas").mkdir(parents=True)
            shutil.copy(ROOT / "motor" / vpe.ESQUEMA_CONTRATO, motor / vpe.ESQUEMA_CONTRATO)
            documento = _infoelectoral()
            documento["contracts"] = {"congreso_huesca_2023-07-23": documento["contracts"]["congreso_huesca_2023-07-23"]}
            (motor / vpe.CONTRATOS_INFOELECTORAL).write_text(yaml.safe_dump(documento, allow_unicode=True), encoding="utf-8")
            (motor / "territorios/aut12/config/elecciones").mkdir(parents=True)
            contrato = _contrato_galicia()
            contrato["sources"][0]["adapter"]["kind"] = "excel_inventado"
            (motor / "territorios/aut12/config/elecciones/c.json").write_text(json.dumps(contrato), encoding="utf-8")
            (motor / "territorios/aut12/config/aut12_2025.yaml").write_text(
                "modulos:\n  modulo_07_agregar_resultados_electorales:\n    election_contract: territorios/aut12/config/elecciones/c.json\n",
                encoding="utf-8")
            salida = io.StringIO()
            with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
                vpe.main(["--contratos", "--root-dir", str(raiz)])
            self.assertEqual(cm.exception.code, 2)
            resumen = json.loads(salida.getvalue())
            self.assertEqual(resumen["decision"], "BLOCK")
            self.assertEqual(resumen["contratos_electorales"]["con_errores"], 1)
            self.assertEqual(resumen["contratos_infoelectoral"], {"total": 1, "errores": []})


if __name__ == "__main__":
    unittest.main()
