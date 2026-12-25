#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: certificado técnico endurecido — sello propio, sha256 de las salidas recalculado, versiones y una sola compuerta
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Certificado 1.2 (M-A4CERT-10)
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-10). Revisión R6: la compuerta no es PASS con las salidas sin verificar (`OUTPUTS_NOT_VERIFIED`,
  código 3), `verify_certificate` rechaza `attestation` no nula, comprueba la coherencia interna y no lanza nunca.
MOTIVO: `certify` copiaba el `output_sha256` del manifiesto sin recalcularlo, el certificado no llevaba sello ni versiones y repetía
  la política de `estado_produccion.certification_gate` (H-A4CERT-09). Aquí: un manifiesto con sha256 falso bloquea cuando se le dan
  los ficheros; el sello se rehace con un JSON canónico escrito a mano (no con el código bajo prueba); y nada que la compuerta de
  producción bloquee puede salir certificado. Revisión R6: con las salidas sin recalcular (sin `--outputs-dir`) la compuerta de producción
  del certificado es BLOCK; un sello rehecho no basta (reglas de coherencia entre decisión, errores, verificación de salidas y compuerta);
  ni NaN ni tipos inesperados hacen lanzar a `verify_certificate`.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_certificar_ejecucion as tc
from herramientas import certificar_ejecucion as C
from herramientas.estado_produccion import certification_gate

# Valores de referencia independientes del código bajo prueba (sha256sum de GNU coreutils y vector de prueba del NIST para «abc»).
SHA_ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
SHA_VACIO = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
SHA_HOLA = "b221d9dbb083a7f33428d7c2a3c3198ae925614d70210e28716ccaa7cd4ddb79"
# sha256 de los bytes UTF-8 de {"a":1,"b":[1,2],"z":"ñ"} (JSON canónico escrito a mano).
SHA_JSON_CANONICO = "449ed77a537178baf7afb2acb4cc1a95170bc0753eb3b99aa273b3c7f916c936"
M06, M07, M08 = "x_m06_distritos.geojson.zip", "x_m07_reconciliacion.json", "x_m08_distritos_resultados.geojson.zip"
CONTENIDOS = {M06: b"abc", M07: b"", M08: b"hola"}
SHAS = {M06: SHA_ABC, M07: SHA_VACIO, M08: SHA_HOLA}


def evidencia(**kw):
    """Evidencia válida (la del contrato de certificación) con el manifiesto apuntando a los sha256 de `CONTENIDOS`."""
    ev = list(tc.TechnicalCertificationTests("test_population_met_geometry_pass_is_certifiable").evidence(**{"v2": True, "geometric_decision": "PASS", **kw}))
    ev[3] = copy.deepcopy(ev[3])
    for nombre, sha in SHAS.items():
        ev[3]["outputs"][nombre]["sha256"] = sha
    ev[5] = dict(ev[5], status="PASS")  # reconciliación limpia: el resultado sano es CERTIFIED, sin excepciones declaradas
    return ev


def escribir_salidas(directorio: Path, *, omitir: tuple = ()) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    for nombre, contenido in CONTENIDOS.items():
        if nombre not in omitir:
            (directorio / nombre).write_bytes(contenido)
    return directorio


def certificar(ev, **kw):
    return C.certify(*ev, source_commit="a" * 40, workflow_run_id="123", **kw)


class SelloPropio(unittest.TestCase):
    def test_json_canonico_escrito_a_mano(self):
        self.assertEqual(C.canonical_json({"z": "ñ", "b": [1, 2], "a": 1}), '{"a":1,"b":[1,2],"z":"ñ"}'.encode("utf-8"))

    def test_digest_literal_sin_el_sello_ni_la_firma(self):
        cert = {"z": "ñ", "b": [1, 2], "a": 1, "certificate_sha256": "cualquier cosa", "attestation": {"ref": "x"}}
        self.assertEqual(C.certificate_digest(cert), SHA_JSON_CANONICO)
        self.assertEqual(C.certificate_digest({"a": 1, "b": [1, 2], "z": "ñ"}), SHA_JSON_CANONICO)

    def test_el_certificado_va_sellado_y_el_sello_se_rehace_a_mano(self):
        import hashlib
        cert = certificar(evidencia())
        cuerpo = {k: v for k, v in cert.items() if k not in ("certificate_sha256", "attestation")}
        a_mano = hashlib.sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        self.assertEqual(cert["certificate_sha256"], a_mano)
        self.assertEqual(C.verify_certificate(cert), [])

    def test_cualquier_cambio_del_contenido_rompe_el_sello(self):
        cert = certificar(evidencia())
        for campo, nuevo in (("decision", "BLOCKED"), ("territory_id", "otro"), ("errors", ["X"]), ("source_commit", "b" * 40),
                             ("output_sha256", {M06: SHA_VACIO}), ("validator_version", "9.9.9")):
            with self.subTest(campo):
                self.assertIn("CERTIFICATE_SHA256_MISMATCH", C.verify_certificate({**cert, campo: nuevo}))  # `decision`/`errors` además son incoherentes

    def test_sello_ausente_o_mal_formado(self):
        cert = certificar(evidencia())
        sin = {k: v for k, v in cert.items() if k != "certificate_sha256"}
        self.assertEqual(C.verify_certificate(sin), ["CERTIFICATE_SHA256_MISSING"])
        for malo in ("", "abc", "G" * 64, cert["certificate_sha256"].upper(), None, 7):
            with self.subTest(malo):
                self.assertEqual(C.verify_certificate({**cert, "certificate_sha256": malo}), ["CERTIFICATE_SHA256_MISSING"])

    def test_attestation_es_un_hueco_null_que_no_entra_en_el_sello(self):
        cert = certificar(evidencia())
        self.assertIn("attestation", cert)
        self.assertIsNone(cert["attestation"])
        self.assertEqual(C.verify_certificate(cert), [])
        self.assertEqual(C.certificate_digest({**cert, "attestation": {"bundle": "una referencia futura"}}), cert["certificate_sha256"])  # fuera del sello
        self.assertEqual(C.verify_certificate({k: v for k, v in cert.items() if k != "attestation"}), [])  # ausente equivale a null

    def test_attestation_distinto_de_null_se_rechaza_hasta_que_exista_una_firma_real(self):
        """R6: antes cualquier texto, dict, número o lista en `attestation` verificaba con `[]` y podía leerse como una firma."""
        cert = certificar(evidencia())
        for valor in ("Firmado por Sigstore: OK (bundle sha256:" + "0" * 64 + ")", {"signed": True, "by": "propietario"}, 123, ["x", "y", "z"],
                      "", 0, False, [], {}, 1.5, {"bundle": "una referencia futura"}):
            with self.subTest(repr(valor)):
                self.assertEqual(C.verify_certificate({**cert, "attestation": valor}), ["ATTESTATION_NOT_SUPPORTED"])

    def test_el_sello_no_depende_del_formato_en_disco(self):
        cert = certificar(evidencia())
        for texto in (json.dumps(cert, ensure_ascii=False, indent=2), json.dumps(cert, ensure_ascii=True), json.dumps(cert, separators=(",", ":"))):
            self.assertEqual(C.verify_certificate(json.loads(texto)), [])

    def test_un_valor_no_finito_no_se_sella(self):
        with self.assertRaises(ValueError):
            C.canonical_json({"a": float("nan")})

    def test_el_certificado_bloqueado_tambien_va_sellado(self):
        ev = evidencia()
        ev[1] = dict(ev[1], execution_outcome="failure")
        cert = certificar(ev)
        self.assertEqual(cert["decision"], "BLOCKED")
        self.assertEqual(C.verify_certificate(cert), [])


class SalidasRecalculadas(unittest.TestCase):
    def test_sha256_de_un_fichero_literal(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "abc.txt"
            f.write_bytes(b"abc")
            self.assertEqual(C.sha256_file(f), SHA_ABC)

    def test_manifest_con_sha_falso_es_bloqueado_cuando_se_dan_los_ficheros(self):
        ev = evidencia()
        ev[3]["outputs"][M06]["sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as td:
            cert = certificar(ev, outputs_dir=escribir_salidas(Path(td)))
        self.assertEqual(cert["decision"], "BLOCKED")
        self.assertEqual(cert["errors"], [f"OUTPUT_SHA256_MISMATCH:{M06}"])
        self.assertEqual(cert["output_sha256"][M06], SHA_ABC)  # consta la verdad recalculada, no lo que dijo el manifiesto
        self.assertEqual(cert["output_verification"], "RECOMPUTED")
        self.assertEqual(C.verify_certificate(cert), [])

    def test_manifest_correcto_se_acepta_y_consta_recalculado(self):
        with tempfile.TemporaryDirectory() as td:
            cert = certificar(evidencia(), outputs_dir=escribir_salidas(Path(td)))
        self.assertEqual((cert["decision"], cert["errors"]), ("CERTIFIED", []))
        self.assertEqual(cert["output_sha256"], SHAS)
        self.assertEqual(cert["output_verification"], "RECOMPUTED")

    def test_un_fichero_alterado_despues_del_manifiesto_se_nota(self):
        with tempfile.TemporaryDirectory() as td:
            d = escribir_salidas(Path(td))
            (d / M08).write_bytes(b"hola!")
            cert = certificar(evidencia(), outputs_dir=d)
        self.assertEqual((cert["decision"], cert["errors"]), ("BLOCKED", [f"OUTPUT_SHA256_MISMATCH:{M08}"]))

    def test_fichero_ausente_bloquea(self):
        with tempfile.TemporaryDirectory() as td:
            cert = certificar(evidencia(), outputs_dir=escribir_salidas(Path(td), omitir=(M07,)))
        self.assertEqual((cert["decision"], cert["errors"]), ("BLOCKED", [f"OUTPUT_FILE_MISSING:{M07}"]))

    def test_sha_ausente_del_manifiesto_con_ficheros_bloquea(self):
        ev = evidencia()
        del ev[3]["outputs"][M06]["sha256"]
        with tempfile.TemporaryDirectory() as td:
            cert = certificar(ev, outputs_dir=escribir_salidas(Path(td)))
        self.assertEqual((cert["decision"], cert["errors"]), ("BLOCKED", [f"OUTPUT_SHA256_MISMATCH:{M06}"]))

    def test_nombre_con_ruta_no_se_sigue_fuera_del_directorio(self):
        with tempfile.TemporaryDirectory() as td:
            fuera = Path(td) / "fuera_m06_distritos.geojson.zip"
            fuera.write_bytes(b"abc")  # tiene el sha256 que declara el manifiesto
            d = escribir_salidas(Path(td) / "salidas")
            ev = evidencia()
            ev[3]["outputs"] = {"../fuera_m06_distritos.geojson.zip": {"sha256": SHA_ABC}, M07: {"sha256": SHA_VACIO}, M08: {"sha256": SHA_HOLA}}
            cert = certificar(ev, outputs_dir=d)
        self.assertEqual((cert["decision"], cert["errors"]), ("BLOCKED", ["OUTPUT_NAME_UNSAFE:../fuera_m06_distritos.geojson.zip"]))

    def test_sin_ficheros_solo_consta_lo_declarado_y_la_aceptacion_no_cambia(self):
        """Con las entradas del contrato de siempre (sha256 de pega) el certificado sigue aceptándose: los campos nuevos son aditivos."""
        ev = list(tc.TechnicalCertificationTests("test_population_met_geometry_pass_is_certifiable").evidence(v2=True, geometric_decision="PASS"))
        cert = certificar(ev)
        self.assertEqual((cert["decision"], cert["errors"]), ("CERTIFIED_WITH_GOVERNED_EXCEPTIONS", []))
        self.assertEqual(cert["output_verification"], "DECLARED_ONLY")
        self.assertEqual(cert["output_sha256"], {M06: "1", M07: "2", M08: "3"})
        self.assertEqual(cert["production_gate"]["decision"], "BLOCK")  # R6: la decisión técnica no cambia, pero la compuerta no aprueba
        self.assertEqual(cert["production_gate"]["block_cause"], "OUTPUTS_NOT_VERIFIED")

    def test_salida_requerida_ausente_del_manifiesto_sigue_bloqueando(self):
        ev = evidencia()
        del ev[3]["outputs"][M07]
        with tempfile.TemporaryDirectory() as td:
            cert = certificar(ev, outputs_dir=escribir_salidas(Path(td)))
        self.assertEqual(cert["decision"], "BLOCKED")
        self.assertEqual(cert["errors"], ["MISSING_REQUIRED_OUTPUTS:_m07_reconciliacion.json"])


class VersionesYSellos(unittest.TestCase):
    def test_versiones_explicitas_constan_en_el_certificado(self):
        cert = certificar(evidencia(), validator_version="1.4.0", policy_version="1.2.0")
        self.assertEqual((cert["validator_version"], cert["policy_version"]), ("1.4.0", "1.2.0"))
        self.assertEqual(cert["schema"], "ddd.technical-certification/1.2")

    def test_sin_versiones_constan_como_null(self):
        cert = certificar(evidencia())
        self.assertIsNone(cert["validator_version"])
        self.assertIsNone(cert["policy_version"])

    def test_la_version_entra_en_el_sello(self):
        a = certificar(evidencia(), validator_version="1.4.0")
        b = certificar(evidencia(), validator_version="1.5.0")
        self.assertNotEqual(a["certificate_sha256"], b["certificate_sha256"])

    def test_lectura_de_versiones_desde_las_cabeceras(self):
        with tempfile.TemporaryDirectory() as td:
            v, p, sin = Path(td) / "v.py", Path(td) / "p.md", Path(td) / "sin.md"
            v.write_text('"""\nPROYECTO: X\nVERSIÓN: 2.3.4\nNOMBRE DE VERSIÓN: Algo\n"""\n', encoding="utf-8")
            p.write_text("# Política\n\n**Versión:** 5.6.7\n**Fecha:** 2026-09-13\n", encoding="utf-8")
            sin.write_text("sin versión\n", encoding="utf-8")
            self.assertEqual(C.read_validator_version(v), "2.3.4")
            self.assertEqual(C.read_policy_version(p), "5.6.7")
            with self.assertRaises(ValueError):
                C.read_policy_version(sin)

    def test_los_ficheros_vivos_declaran_una_version(self):
        self.assertRegex(C.read_validator_version(), r"^\d+\.\d+\.\d+$")
        self.assertRegex(C.read_policy_version(), r"^\d+\.\d+\.\d+$")


# (nombre, cambios al estado de producción, auditoría geométrica v2 «con excepción sin explicar», causa de bloqueo esperada de la compuerta)
CASOS_COMPUERTA = [
    ("todo en orden", {}, False, None),
    ("ejecución fallida", {"execution_outcome": "failure"}, False, "EXECUTION_FAILED"),
    ("evidencia de población ausente", {"population_outcome": "failure", "population_evidence_status": "MISSING"}, False,
     "M05_POPULATION_EVIDENCE_MISSING"),
    ("evidencia de población inválida", {"population_outcome": "failure", "population_evidence_status": "INVALID"}, False,
     "M05_POPULATION_EVIDENCE_INVALID"),
    ("límite duro de población", {"population_decision": "HARD_BLOCK", "population_hard_constraints_after": 1}, False, "POPULATION_HARD_BLOCK"),
    ("objetivo exigido sin cumplir", {"population_target_required": True, "population_decision": "TARGET_NOT_MET", "population_outliers_after": 2},
     False, "POPULATION_TARGET_NOT_MET"),
    ("geometría no completada", {"geometric_outcome": "failure"}, False, "GEOMETRIC_BLOCK"),
    ("excepción geométrica sin demostrar", {}, True, "GEOMETRIC_EXCEPTION_NOT_PROVEN"),
]


class UnaSolaCompuerta(unittest.TestCase):
    def _caso(self, cambios, excepcion_sin_explicar):
        ev = evidencia(geometric_decision="PASS_WITH_EXCEPTIONS" if excepcion_sin_explicar else "PASS")
        ev[1] = {**ev[1], "geometric_outcome": "success", "geometric_decision": ev[2]["decision"], **cambios}
        if excepcion_sin_explicar:
            ev[2] = copy.deepcopy(ev[2])
            ev[2]["districts"][0]["unexplained_components"] = [3]
        return ev

    def test_lo_que_la_compuerta_de_produccion_bloquea_no_sale_certificado(self):
        for nombre, cambios, sin_explicar, causa in CASOS_COMPUERTA:
            with self.subTest(nombre):
                ev = self._caso(cambios, sin_explicar)
                decision, causa_real = certification_gate(
                    execution_outcome=ev[1]["execution_outcome"], population=ev[1], geometric_outcome=ev[1]["geometric_outcome"],
                    geometric_decision=ev[1]["geometric_decision"], geometric_audit=ev[2],
                    population_target_required=bool(ev[1].get("population_target_required")))
                self.assertEqual(causa_real, causa, "la compuerta de producción ya no da la causa esperada")
                with tempfile.TemporaryDirectory() as td:
                    cert = certificar(ev, outputs_dir=escribir_salidas(Path(td)))  # con las salidas recalculadas: la compuerta puede ser PASS
                if causa is None:
                    self.assertEqual((cert["decision"], cert["errors"]), ("CERTIFIED", []))
                    self.assertEqual(cert["production_gate"], {"decision": decision, "block_cause": None, "geometry_in_gate": True})
                    self.assertEqual(decision, "PASS")
                else:
                    self.assertEqual(cert["decision"], "BLOCKED")
                    self.assertIn(causa, cert["errors"])
                    self.assertEqual(cert["production_gate"]["block_cause"], causa)

    def test_el_veredicto_de_ejecucion_poblacion_y_geometria_sale_de_la_compuerta(self):
        """Sustituida la compuerta por una que bloquea, `certify` bloquea con SU causa: no hay una segunda política en el certificado."""
        with mock.patch.object(C, "certification_gate", return_value=("BLOCK", "CAUSA_DE_LA_COMPUERTA")):
            cert = certificar(evidencia())
        self.assertEqual(cert["decision"], "BLOCKED")
        self.assertEqual(cert["errors"], ["CAUSA_DE_LA_COMPUERTA"])
        with mock.patch.object(C, "certification_gate", return_value=("PASS", None)) as gate:
            cert = certificar(evidencia())
        self.assertEqual(cert["decision"], "CERTIFIED")
        gate.assert_called_once()

    def test_un_estado_que_dice_pass_con_la_evidencia_de_poblacion_ausente_ya_no_se_certifica(self):
        ev = evidencia()
        ev[1] = dict(ev[1], population_outcome="failure", population_evidence_status="MISSING")  # `decision` sigue en PASS
        cert = certificar(ev)
        self.assertEqual(cert["decision"], "BLOCKED")
        self.assertIn("M05_POPULATION_EVIDENCE_MISSING", cert["errors"])

    def test_auditoria_geometrica_v1_historica_se_sigue_juzgando_aqui(self):
        cert = certificar(tc.TechnicalCertificationTests("test_certifies_legacy_v1_governed_exceptions_when_population_met").evidence())
        self.assertEqual((cert["decision"], cert["errors"]), ("CERTIFIED_WITH_GOVERNED_EXCEPTIONS", []))
        self.assertFalse(cert["production_gate"]["geometry_in_gate"])

    def test_los_codigos_propios_de_la_certificacion_se_conservan(self):
        ev = evidencia()
        ev[1] = dict(ev[1], population_decision="HARD_BLOCK", population_hard_constraints_after=1)
        cert = certificar(ev)
        self.assertEqual(cert["errors"][0], "POPULATION_HARD_BLOCK")
        self.assertIn("POPULATION_HARD_CONSTRAINTS", cert["errors"])


class LineaDeOrdenes(unittest.TestCase):
    def _escribir(self, raiz: Path, ev) -> list[str]:
        nombres = ["decision", "production-status", "geometric-audit", "manifest", "validation", "reconciliation"]
        args = []
        for nombre, contenido in zip(nombres, ev):
            f = raiz / f"{nombre}.json"
            f.write_text(json.dumps(contenido), encoding="utf-8")
            args += [f"--{nombre}", str(f)]
        return args

    def _main(self, args):
        self.stderr = io.StringIO()
        with mock.patch.object(sys, "argv", ["certificar_ejecucion.py", *args]), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(self.stderr):
            with self.assertRaises(SystemExit) as cm:
                C.main()
        return cm.exception.code

    def test_con_outputs_dir_y_manifiesto_correcto_certifica_y_sella(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            args = self._escribir(raiz, evidencia()) + ["--source-commit", "a" * 40, "--workflow-run-id", "9",
                                                         "--outputs-dir", str(escribir_salidas(raiz / "salidas")), "--output", str(raiz / "c.json")]
            self.assertEqual(self._main(args), 0)
            cert = json.loads((raiz / "c.json").read_text(encoding="utf-8"))
        self.assertEqual(cert["decision"], "CERTIFIED")
        self.assertEqual(C.verify_certificate(cert), [])
        self.assertEqual(cert["validator_version"], C.read_validator_version())
        self.assertEqual(cert["policy_version"], C.read_policy_version())
        self.assertEqual(cert["output_verification"], "RECOMPUTED")

    def test_con_outputs_dir_y_sha_falso_sale_con_codigo_1_y_bloqueado(self):
        ev = evidencia()
        ev[3]["outputs"][M08]["sha256"] = "f" * 64
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            args = self._escribir(raiz, ev) + ["--source-commit", "a" * 40, "--workflow-run-id", "9",
                                               "--outputs-dir", str(escribir_salidas(raiz / "salidas")), "--output", str(raiz / "c.json")]
            self.assertEqual(self._main(args), 1)
            cert = json.loads((raiz / "c.json").read_text(encoding="utf-8"))
        self.assertEqual((cert["decision"], cert["errors"]), ("BLOCKED", [f"OUTPUT_SHA256_MISMATCH:{M08}"]))
        self.assertEqual(C.verify_certificate(cert), [])

    def test_sin_outputs_dir_el_certificado_sale_con_la_compuerta_bloqueada_y_codigo_3(self):
        """R6: antes salía `CERTIFIED`, `DECLARED_ONLY` y código 0 aunque nadie hubiera comprobado un solo fichero."""
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            args = self._escribir(raiz, evidencia()) + ["--source-commit", "a" * 40, "--workflow-run-id", "9", "--output", str(raiz / "c.json")]
            self.assertEqual(self._main(args), 3)
            cert = json.loads((raiz / "c.json").read_text(encoding="utf-8"))
        self.assertEqual(cert["output_verification"], "DECLARED_ONLY")
        self.assertEqual((cert["decision"], cert["errors"]), ("CERTIFIED", []))  # la decisión técnica es la de siempre
        self.assertEqual(cert["production_gate"], {"decision": "BLOCK", "block_cause": "OUTPUTS_NOT_VERIFIED", "geometry_in_gate": True})
        self.assertEqual(C.verify_certificate(cert), [])
        self.assertIn("OUTPUTS_NOT_VERIFIED", self.stderr.getvalue())
        self.assertIn("--outputs-dir", self.stderr.getvalue())

    def test_el_caso_del_manifiesto_con_sha_de_ceros_sin_outputs_dir_no_sale_aprobado(self):
        """El caso de la revisión R6: sha256 `0*64` en el manifiesto y sin `--outputs-dir`."""
        ev = evidencia()
        for nombre in ev[3]["outputs"]:
            ev[3]["outputs"][nombre]["sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            args = self._escribir(raiz, ev) + ["--source-commit", "a" * 40, "--workflow-run-id", "9", "--output", str(raiz / "c.json")]
            self.assertEqual(self._main(args), 3)
            sin = json.loads((raiz / "c.json").read_text(encoding="utf-8"))
            con = args + ["--outputs-dir", str(escribir_salidas(raiz / "salidas"))]
            con[con.index("--output") + 1] = str(raiz / "d.json")
            self.assertEqual(self._main(con), 1)  # con los ficheros la mentira se descubre
            descubierta = json.loads((raiz / "d.json").read_text(encoding="utf-8"))
        self.assertEqual((sin["decision"], sin["production_gate"]["decision"], sin["production_gate"]["block_cause"]),
                         ("CERTIFIED", "BLOCK", "OUTPUTS_NOT_VERIFIED"))
        self.assertEqual(descubierta["decision"], "BLOCKED")
        self.assertEqual(len(descubierta["errors"]), 3)
        self.assertTrue(all(e.startswith("OUTPUT_SHA256_MISMATCH:") for e in descubierta["errors"]))
        self.assertEqual(descubierta["production_gate"]["decision"], "BLOCK")  # tampoco aprueba con el recálculo fallido

    def test_con_outputs_dir_y_todo_en_regla_codigo_0_y_compuerta_pass(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            args = self._escribir(raiz, evidencia()) + ["--source-commit", "a" * 40, "--workflow-run-id", "9",
                                                         "--outputs-dir", str(escribir_salidas(raiz / "salidas")), "--output", str(raiz / "c.json")]
            self.assertEqual(self._main(args), 0)
            cert = json.loads((raiz / "c.json").read_text(encoding="utf-8"))
        self.assertEqual(cert["production_gate"], {"decision": "PASS", "block_cause": None, "geometry_in_gate": True})
        self.assertEqual(self.stderr.getvalue(), "")


class CompuertaYSalidasSinVerificar(unittest.TestCase):
    """R6: la compuerta (única) no es PASS mientras las salidas no se hayan recalculado y coincidan."""

    def test_sin_outputs_dir_la_decision_tecnica_es_la_de_siempre_pero_la_compuerta_bloquea(self):
        cert = certificar(evidencia())
        self.assertEqual((cert["decision"], cert["errors"], cert["output_verification"]), ("CERTIFIED", [], "DECLARED_ONLY"))
        self.assertEqual(cert["production_gate"], {"decision": "BLOCK", "block_cause": "OUTPUTS_NOT_VERIFIED", "geometry_in_gate": True})
        self.assertEqual(C.verify_certificate(cert), [])

    def test_con_las_salidas_recalculadas_y_coincidentes_la_compuerta_es_pass(self):
        with tempfile.TemporaryDirectory() as td:
            cert = certificar(evidencia(), outputs_dir=escribir_salidas(Path(td)))
        self.assertEqual(cert["production_gate"], {"decision": "PASS", "block_cause": None, "geometry_in_gate": True})

    def test_un_recalculo_fallido_o_una_salida_requerida_ausente_tampoco_aprueban_la_compuerta(self):
        casos = []
        ev = evidencia()
        ev[3]["outputs"][M06]["sha256"] = "0" * 64
        casos.append(("sha falso", ev, {}))
        casos.append(("fichero ausente", evidencia(), {"omitir": (M07,)}))
        ev = evidencia()
        del ev[3]["outputs"][M08]
        casos.append(("salida requerida fuera del manifiesto", ev, {}))
        for nombre, ev, kw in casos:
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                cert = certificar(ev, outputs_dir=escribir_salidas(Path(td), **kw))
            self.assertEqual(cert["decision"], "BLOCKED")
            self.assertEqual((cert["production_gate"]["decision"], cert["production_gate"]["block_cause"]), ("BLOCK", "OUTPUTS_NOT_VERIFIED"))
            self.assertEqual(C.verify_certificate(cert), [])

    def test_una_causa_previa_de_la_compuerta_se_conserva_aunque_las_salidas_tampoco_esten_verificadas(self):
        ev = evidencia()
        ev[1] = dict(ev[1], execution_outcome="failure")
        cert = certificar(ev)  # sin outputs_dir
        self.assertEqual(cert["output_verification"], "DECLARED_ONLY")
        self.assertEqual((cert["production_gate"]["decision"], cert["production_gate"]["block_cause"]), ("BLOCK", "EXECUTION_FAILED"))
        self.assertIn("EXECUTION_FAILED", cert["errors"])
        self.assertNotIn("OUTPUTS_NOT_VERIFIED", cert["errors"])  # la causa de salidas no entra en `errors`: no cambia la decisión técnica
        self.assertEqual(C.verify_certificate(cert), [])

    def test_los_certificados_de_la_herramienta_cumplen_siempre_las_reglas_de_coherencia(self):
        """Todas las combinaciones que `certify` puede producir (con y sin salidas, casos de la compuerta, v1 histórica) verifican `[]`."""
        for nombre, cambios, sin_explicar, _ in CASOS_COMPUERTA:
            for con_salidas in (False, True):
                with self.subTest(nombre, con_salidas=con_salidas), tempfile.TemporaryDirectory() as td:
                    ev = UnaSolaCompuerta()._caso(cambios, sin_explicar)
                    cert = certificar(ev, outputs_dir=escribir_salidas(Path(td)) if con_salidas else None)
                    self.assertEqual(C.verify_certificate(cert), [])
        for con_salidas in (False, True):
            with self.subTest("v1 histórica", con_salidas=con_salidas), tempfile.TemporaryDirectory() as td:
                ev = tc.TechnicalCertificationTests("test_certifies_legacy_v1_governed_exceptions_when_population_met").evidence()
                self.assertEqual(C.verify_certificate(certificar(ev, outputs_dir=escribir_salidas(Path(td)) if con_salidas else None)), [])


def falsificar(cert, **cambios):
    """Cambia campos de un certificado y REHACE el sello, como haría quien lo falsifica (solo el sello no basta)."""
    falso = {**copy.deepcopy(cert), **cambios}
    falso["certificate_sha256"] = C.certificate_digest(falso)
    return falso


COMPUERTA_EJECUCION = {"decision": "BLOCK", "block_cause": "EXECUTION_FAILED", "geometry_in_gate": True}
COMPUERTA_PASS = {"decision": "PASS", "block_cause": None, "geometry_in_gate": True}
COMPUERTA_SALIDAS = {"decision": "BLOCK", "block_cause": "OUTPUTS_NOT_VERIFIED", "geometry_in_gate": True}


class CoherenciaInterna(unittest.TestCase):
    """R6: `verify_certificate` no se fía del sello; exige coherencia entre `decision`, `errors`, `output_verification` y `production_gate`."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as td:
            cls.sano = certificar(evidencia(), outputs_dir=escribir_salidas(Path(td)))  # RECOMPUTED, compuerta PASS
        cls.sin_verificar = certificar(evidencia())  # DECLARED_ONLY, compuerta BLOCK OUTPUTS_NOT_VERIFIED

    def _incoherente(self, cert, regla):
        self.assertEqual(C.verify_certificate(cert), [f"CERTIFICATE_INCOHERENT:{regla}"])

    def test_los_certificados_sanos_verifican(self):
        self.assertEqual(C.verify_certificate(self.sano), [])
        self.assertEqual(C.verify_certificate(self.sin_verificar), [])

    def test_certified_con_errores_y_compuerta_block_con_el_sello_rehecho_ya_no_verifica(self):
        """El caso de la revisión R6: `CERTIFIED`, `errors: [EXECUTION_FAILED]`, compuerta BLOCK y sello rehecho verificaba con `[]`."""
        falso = falsificar(self.sano, decision="CERTIFIED", errors=["EXECUTION_FAILED"], production_gate=COMPUERTA_EJECUCION)
        self._incoherente(falso, "decision_errors")

    def test_blocked_sin_errores(self):
        self._incoherente(falsificar(self.sano, decision="BLOCKED"), "decision_errors")

    def test_causa_de_la_compuerta_que_no_consta_en_los_errores(self):
        self._incoherente(falsificar(self.sano, production_gate=COMPUERTA_EJECUCION), "gate_cause_not_in_errors")

    def test_certificado_con_la_compuerta_de_ejecucion_bloqueada_y_la_causa_en_los_errores_pero_decision_certified(self):
        self._incoherente(falsificar(self.sano, errors=["EXECUTION_FAILED"], production_gate=COMPUERTA_EJECUCION), "decision_errors")

    def test_compuerta_pass_con_las_salidas_solo_declaradas(self):
        """Quien lea solo la compuerta no puede tomar por aprobado un certificado con las salidas sin verificar."""
        self._incoherente(falsificar(self.sin_verificar, production_gate=COMPUERTA_PASS), "outputs_not_verified_gate_pass")
        self._incoherente(falsificar(self.sano, output_verification="DECLARED_ONLY"), "outputs_not_verified_gate_pass")

    def test_compuerta_pass_con_errores_de_salidas(self):
        for error in (f"OUTPUT_SHA256_MISMATCH:{M06}", f"OUTPUT_FILE_MISSING:{M07}", f"OUTPUT_NAME_UNSAFE:..", "MISSING_REQUIRED_OUTPUTS:_m07_reconciliacion.json"):
            with self.subTest(error):
                self._incoherente(falsificar(self.sano, decision="BLOCKED", errors=[error]), "outputs_not_verified_gate_pass")

    def test_la_causa_de_salidas_sin_verificar_solo_con_las_salidas_sin_verificar(self):
        self._incoherente(falsificar(self.sano, production_gate=COMPUERTA_SALIDAS), "outputs_gate_cause")

    def test_valores_fuera_de_dominio(self):
        for valor in ("OK", None, ["CERTIFIED"], {}, 3):
            with self.subTest(decision=valor):
                self._incoherente(falsificar(self.sano, decision=valor), "decision")
        for valor in ("EXECUTION_FAILED", {"a": 1}, None, [1], [None], 0):
            with self.subTest(errors=valor):
                self._incoherente(falsificar(self.sano, errors=valor), "errors")
        for valor in ("RECALCULADO", None, ["RECOMPUTED"], 1):
            with self.subTest(output_verification=valor):
                self.assertIn("CERTIFICATE_INCOHERENT:output_verification", C.verify_certificate(falsificar(self.sano, output_verification=valor)))

    def test_compuerta_con_forma_inesperada(self):
        formas = ["BLOCK", [], None, 3, {}, {"decision": "MAYBE", "block_cause": None}, {"decision": "BLOCK", "block_cause": None},
                  {"decision": "BLOCK", "block_cause": ""}, {"decision": "BLOCK", "block_cause": 7}, {"decision": "PASS", "block_cause": "X"},
                  {"decision": ["PASS"], "block_cause": None}, {"block_cause": None}]
        for forma in formas:
            with self.subTest(repr(forma)):
                self._incoherente(falsificar(self.sano, production_gate=forma), "production_gate")
        sin_gate = {k: v for k, v in self.sano.items() if k != "production_gate"}
        sin_gate["certificate_sha256"] = C.certificate_digest(sin_gate)
        self._incoherente(sin_gate, "production_gate")

    def test_decision_pass_with_exceptions_de_la_compuerta_es_valida(self):
        valida = falsificar(self.sano, production_gate={"decision": "PASS_WITH_EXCEPTIONS", "block_cause": None, "geometry_in_gate": True})
        self.assertEqual(C.verify_certificate(valida), [])


class NuncaLanza(unittest.TestCase):
    """R6: `verify_certificate` devuelve siempre una lista de errores ante cualquier JSON decodificable, incluidos NaN e Infinity."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as td:
            cls.sano = certificar(evidencia(), outputs_dir=escribir_salidas(Path(td)))

    def test_valores_que_no_son_un_objeto(self):
        for texto in ("null", "true", "1", "1.5", '"texto"', "[]", "[1]", "[{}]", "NaN", "Infinity", "-Infinity"):
            with self.subTest(texto):
                self.assertEqual(C.verify_certificate(json.loads(texto)), ["CERTIFICATE_NOT_OBJECT"])

    def test_nan_o_infinito_en_cualquier_sitio_del_certificado(self):
        for ruta, valor in ((("x",), float("nan")), (("x",), float("inf")), (("x",), float("-inf")), (("population", "outliers_after"), float("nan")),
                            (("errors",), [float("nan")]), (("output_sha256", M06), float("inf")), (("production_gate", "block_cause"), float("nan")),
                            (("decision",), float("nan"))):
            with self.subTest(ruta=ruta, valor=repr(valor)):
                cert = copy.deepcopy(self.sano)
                destino = cert
                for clave in ruta[:-1]:
                    destino = destino[clave]
                destino[ruta[-1]] = valor
                # el JSON de disco con `NaN`/`Infinity` (que `json.loads` acepta) es lo que llega a la herramienta
                resultado = C.verify_certificate(json.loads(json.dumps(cert)))
                self.assertIsInstance(resultado, list)
                self.assertIn("CERTIFICATE_NOT_CANONICAL", resultado)

    def test_nan_con_el_sello_ausente_no_lanza(self):
        sin_sello = {k: v for k, v in self.sano.items() if k != "certificate_sha256"}
        self.assertEqual(C.verify_certificate(json.loads(json.dumps({**sin_sello, "x": float("nan")}))), ["CERTIFICATE_SHA256_MISSING"])

    def test_campos_esperados_con_tipos_inesperados_no_lanzan(self):
        for campo in ("decision", "errors", "output_verification", "production_gate", "attestation", "output_sha256", "population", "certificate_sha256"):
            for valor in (None, 1, 1.5, "x", [], [None], {}, {"a": [1, {"b": None}]}, True):
                if valor == self.sano[campo] and type(valor) is type(self.sano[campo]):
                    continue  # el valor sano de ese campo (`[]` en `errors`, `None` en `attestation`) sí verifica
                with self.subTest(campo=campo, valor=repr(valor)):
                    resultado = C.verify_certificate({**self.sano, campo: valor})
                    self.assertIsInstance(resultado, list)
                    self.assertTrue(resultado, "un certificado con un campo clave de otro tipo no puede verificar")

    def test_certificado_vacio_o_casi_vacio(self):
        for cert in ({}, {"certificate_sha256": "a" * 64}, {"production_gate": {"decision": "BLOCK"}}):
            with self.subTest(repr(cert)):
                self.assertTrue(C.verify_certificate(cert))


if __name__ == "__main__":
    unittest.main()
