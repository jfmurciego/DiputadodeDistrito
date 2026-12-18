#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: la puerta P40 del producto puede exigir el digest del productor y exige el mapa dentro del artefacto
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Artefacto vacío = BLOQUEADO (H-A4CERT-16)
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-18).
MOTIVO: `validar_puerta_ejecucion.validate_gate` daba VALIDADO a un artefacto sin mapa (solo `CHAIN_STATE.json`, `production_status.json` y tres
  carpetas vacías) cuando no se pasaba `expected_digest`, que es opcional en el workflow reutilizable. Desde la 1.1.0 `territorial_product` exige la
  composición M06 y que K, población y nº de secciones cuadren con el contrato, y los productos pueden exigir el digest (`exigir_digest=True`,
  `--exigir-digest` o `DDD_PUERTA_DIGEST_OBLIGATORIO=1`); TRANSICIÓN: por defecto su ausencia es un aviso, porque `p00-cadena.yml` aún no lo pasa.
ANTERIOR: ninguna (fichero nuevo)
CRITERIOS: valores esperados literales (los del producto sintético: K=2, 400 habitantes, 4 secciones); cada mutante se rechaza por SU razón;
  el producto válido (control) se acepta; la fase electoral exige el digest (si se pide) pero no el CSV de composición.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _puerta_producto as P  # noqa: E402
from herramientas import validar_puerta_ejecucion as gate  # noqa: E402
from herramientas.validar_puerta_ejecucion import main as main_puerta, validate_gate  # noqa: E402

DIGEST = "a" * 64


def puerta(raiz: Path, *, fase: str = "territorial_product", digest_esperado=DIGEST, exigir_digest=True, **kw) -> dict:
    partes = P.producto(raiz, **kw)
    return validate_gate(phase=fase, artifact_root=partes["state"], audit_root=partes["audit"], params=partes["params"], territory_id="demo",
                         edition="2025", run_id="123", artifact_name="ddd-state-123-M06" if fase == "territorial_product" else "ddd-state-123-M08",
                         artifact_digest=DIGEST, expected_digest=digest_esperado, exigir_digest=exigir_digest)


class ArtefactoVacio(unittest.TestCase):
    def test_el_artefacto_vacio_de_h_a4cert_16_queda_bloqueado(self):
        """Antes (1.0.2) daba VALIDADO con reasons=[]: solo CHAIN_STATE + production_status + carpetas vacías y un digest de formato válido."""
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            partes = P.producto(raiz, composicion=False)
            (raiz / "state/run/CHAIN_STATE.json").rename(raiz / "state/CHAIN_STATE.json")  # la forma exacta del hallazgo
            (partes["params"]).write_text("meta:\n  year: 2025\n", encoding="utf-8")  # el contrato mínimo del hallazgo
            r = validate_gate(phase="territorial_product", artifact_root=partes["state"], audit_root=partes["audit"], params=partes["params"],
                              territory_id="demo", edition="2025", run_id="123", artifact_name="ddd-state-123-M06", artifact_digest=DIGEST,
                              exigir_digest=True)
            self.assertEqual(r["decision"], "BLOQUEADO")
            self.assertIn("DIGEST_ESPERADO_AUSENTE", r["reasons"])
            self.assertIn("COMPOSICION_M06_AUSENTE", r["reasons"])
            # con el comportamiento por defecto (transición) el falso verde también se cierra: por la falta del mapa, no por el digest
            r = validate_gate(phase="territorial_product", artifact_root=partes["state"], audit_root=partes["audit"], params=partes["params"],
                              territory_id="demo", edition="2025", run_id="123", artifact_name="ddd-state-123-M06", artifact_digest=DIGEST)
            self.assertEqual((r["decision"], r["reasons"], r["avisos"]), ("BLOQUEADO", ["COMPOSICION_M06_AUSENTE"], ["DIGEST_ESPERADO_AUSENTE"]))


class ProductoTerritorial(unittest.TestCase):
    def _razones(self, **kw) -> list[str]:
        with tempfile.TemporaryDirectory() as td:
            return puerta(Path(td), **kw)["reasons"]

    def test_control_el_producto_con_digest_y_mapa_se_valida(self):
        with tempfile.TemporaryDirectory() as td:
            r = puerta(Path(td))
            self.assertEqual((r["decision"], r["reasons"]), ("VALIDADO", []))

    def test_sin_expected_digest_se_bloquea_y_solo_por_eso(self):
        self.assertEqual(self._razones(digest_esperado=None), ["DIGEST_ESPERADO_AUSENTE"])
        self.assertEqual(self._razones(digest_esperado=""), ["DIGEST_ESPERADO_AUSENTE"])

    def test_sin_composicion_se_bloquea_y_solo_por_eso(self):
        self.assertEqual(self._razones(composicion=False), ["COMPOSICION_M06_AUSENTE"])

    def test_m4_una_seccion_sin_asignar_no_cuadra_con_el_contrato(self):
        self.assertEqual(self._razones(filas=P.FILAS[:3]),
                         ["COMPOSICION_M06:section_count_mismatch", "COMPOSICION_M06:total_population_mismatch"])

    def test_k_distinto_del_contrato(self):
        filas = [{**f, "district_id": 0} for f in P.FILAS]
        self.assertEqual(self._razones(filas=filas), ["COMPOSICION_M06:k_mismatch"])

    def test_seccion_repetida_y_poblacion_alterada(self):
        self.assertIn("COMPOSICION_M06:duplicate_sections", self._razones(filas=P.FILAS + [P.FILAS[0]]))
        alterada = [dict(P.FILAS[0], section_pop=250)] + P.FILAS[1:]
        self.assertEqual(self._razones(filas=alterada), ["COMPOSICION_M06:total_population_mismatch"])

    def test_contrato_sin_la_base_de_verificacion_falla_cerrado(self):
        self.assertEqual(self._razones(cfg=P.contrato(sin=("source_baseline",))),
                         ["COMPOSICION_M06:CLAVE_CONTRATO_AUSENTE: validation.source_baseline"])
        self.assertEqual(self._razones(cfg=P.contrato(sin=("expected_districts",))),
                         ["COMPOSICION_M06:CLAVE_CONTRATO_AUSENTE: validation.expected_districts"])

    def test_composicion_sin_las_columnas_esperadas_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as td:
            partes = P.producto(Path(td))
            destino = next((partes["state"]).rglob("*composicion_distritos.csv"))
            destino.write_text("a,b\n1,2\n", encoding="utf-8")
            r = validate_gate(phase="territorial_product", artifact_root=partes["state"], audit_root=partes["audit"], params=partes["params"],
                              territory_id="demo", edition="2025", run_id="123", artifact_name="ddd-state-123-M06", artifact_digest=DIGEST,
                              expected_digest=DIGEST)
            self.assertEqual(r["decision"], "BLOQUEADO")
            self.assertEqual([x.split(":")[0] for x in r["reasons"]], ["COMPOSICION_M06_ILEGIBLE"])

    def test_la_puerta_solo_juzga_la_integridad_no_el_suelo_ni_el_techo(self):
        """Suelo, techo, provincia y municipios los juzgan el validador de producción y el lote: un reparto 3-1 con K, secciones y población bien pasa aquí."""
        filas = [dict(P.FILAS[0], district_id=0), dict(P.FILAS[1], district_id=0), dict(P.FILAS[2], district_id=0), dict(P.FILAS[3], district_id=1)]
        self.assertEqual(self._razones(filas=filas), [])

    def test_las_razones_previas_se_conservan_junto_a_las_nuevas(self):
        razones = self._razones(digest_esperado=None, composicion=False, escribir_status=False)
        self.assertEqual(razones[:2], ["DIGEST_ESPERADO_AUSENTE", "COMPOSICION_M06_AUSENTE"])
        self.assertIn("PRODUCTION_STATUS_AUSENTE", razones)


class ProductoElectoral(unittest.TestCase):
    def test_exige_el_digest_pero_no_el_csv_de_composicion(self):
        with tempfile.TemporaryDirectory() as td:
            partes = P.producto(Path(td), composicion=False, stage=8)
            (partes["audit"] / "production_status.json").write_text(
                json.dumps({"territory_id": "demo", "decision": "PASS", "scope_through_stage": "M06", "electoral_application": True}), encoding="utf-8")
            comunes = dict(phase="electoral_product", artifact_root=partes["state"], audit_root=partes["audit"], params=partes["params"],
                           territory_id="demo", edition="2025", run_id="123", artifact_name="ddd-state-123-M08", artifact_digest=DIGEST)
            self.assertEqual(validate_gate(**comunes, exigir_digest=True)["reasons"], ["DIGEST_ESPERADO_AUSENTE"])
            self.assertEqual(validate_gate(**comunes, expected_digest=DIGEST, exigir_digest=True)["decision"], "VALIDADO")
            por_defecto = validate_gate(**comunes)  # transición: sin el digest, aviso y no bloqueo
            self.assertEqual((por_defecto["decision"], por_defecto["reasons"], por_defecto["avisos"]), ("VALIDADO", [], ["DIGEST_ESPERADO_AUSENTE"]))


class LineaDeOrdenes(unittest.TestCase):
    def test_el_codigo_de_salida_y_el_informe_reflejan_el_bloqueo(self):
        with tempfile.TemporaryDirectory() as td:
            partes = P.producto(Path(td), composicion=False)
            salida = Path(td) / "puerta.json"
            argv = ["validar_puerta_ejecucion", "--phase", "territorial_product", "--artifact-root", str(partes["state"]), "--audit-root",
                    str(partes["audit"]), "--params", str(partes["params"]), "--territory-id", "demo", "--edition", "2025", "--run-id", "123",
                    "--artifact-name", "ddd-state-123-M06", "--artifact-digest", DIGEST, "--output", str(salida)]
            anterior = sys.argv
            try:
                sys.argv = argv + ["--exigir-digest"]
                self.assertEqual(main_puerta(), 2)
                informe = json.loads(salida.read_text(encoding="utf-8"))
                self.assertEqual(informe["decision"], "BLOQUEADO")
                self.assertEqual(informe["reasons"], ["DIGEST_ESPERADO_AUSENTE", "COMPOSICION_M06_AUSENTE"])
                sys.argv = argv  # sin la bandera (transición): el digest ausente es un aviso; el mapa ausente sigue bloqueando
                self.assertEqual(main_puerta(), 2)
                informe = json.loads(salida.read_text(encoding="utf-8"))
                self.assertEqual((informe["reasons"], informe["avisos"]), (["COMPOSICION_M06_AUSENTE"], ["DIGEST_ESPERADO_AUSENTE"]))
            finally:
                sys.argv = anterior


class TransicionDelDigest(unittest.TestCase):
    def test_por_defecto_la_falta_de_digest_es_un_aviso(self):
        self.assertIs(gate.DIGEST_OBLIGATORIO_POR_DEFECTO, False)  # al volverlo True (workflows cableados) este test cambia con él
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(gate.ENV_DIGEST_OBLIGATORIO, None)
            r = puerta(Path(td), digest_esperado=None, exigir_digest=None)
            self.assertEqual((r["decision"], r["reasons"], r["avisos"]), ("VALIDADO", [], ["DIGEST_ESPERADO_AUSENTE"]))

    def test_con_el_digest_no_hay_aviso(self):
        with tempfile.TemporaryDirectory() as td:
            r = puerta(Path(td), exigir_digest=None)
            self.assertEqual((r["decision"], r["avisos"]), ("VALIDADO", []))

    def test_la_variable_de_entorno_lo_vuelve_obligatorio_y_el_argumento_manda_sobre_ella(self):
        with mock.patch.dict(os.environ, {gate.ENV_DIGEST_OBLIGATORIO: "1"}):
            with tempfile.TemporaryDirectory() as td:
                r = puerta(Path(td), digest_esperado=None, exigir_digest=None)
                self.assertEqual((r["decision"], r["reasons"], r["avisos"]), ("BLOQUEADO", ["DIGEST_ESPERADO_AUSENTE"], []))
            with tempfile.TemporaryDirectory() as td:
                r = puerta(Path(td), digest_esperado=None, exigir_digest=False)
                self.assertEqual((r["decision"], r["avisos"]), ("VALIDADO", ["DIGEST_ESPERADO_AUSENTE"]))


if __name__ == "__main__":
    unittest.main()
