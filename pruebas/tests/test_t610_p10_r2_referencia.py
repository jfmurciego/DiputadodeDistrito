#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-610: P10 no restaura de R2 el paquete del contrato cuando es de otra referencia temporal que la pedida.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-01
ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo (T-610).
MOTIVO: D-236 (T-594) pasó la declaración de fuentes de las 52 provincias a 2025 sin rematerializar el contrato de generación, que sigue
  identificando el paquete de 2023. `p10_desde_r2` comparaba lo pedido con la declaración, restauraba el paquete de 2023 de R2 y salía con
  P10_PAQUETE_R2_CORRUPTO (53) (Tarragona, run 46624635943). Debe avisar y preparar la fuente oficial de 2025.
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: con contratos simulados (sin leer ni escribir `motor/territorios/`): paquete del contrato de 2023 y petición de 2025 → `desde_r2=false`
  sin tocar R2; paquete del contrato de 2025 → sí se intenta R2; contrato sin años → los de la declaración. Y, sobre las 52 provincias reales,
  que la declaración pide 2025 y que P10 nunca sale con 53 por un paquete de otra referencia. Los dos primeros y el último fallan en `main`.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from herramientas import bateria_motor as bm  # noqa: E402
from herramientas import p10_desde_r2 as p10  # noqa: E402

DECLARACION_2025 = ("2025", "2025", "2025")


def contrato(pob, sec, ed="2025"):
    return {"meta": {"source_population_year": pob, "source_section_year": sec},
            "validation": {"source_baseline": {"edition": ed, "population_year": pob, "section_year": sec, "package_sha256": "a" * 64}},
            "resolved_source_contract": {"territory": {"territory_id": "nac43", "project_edition": ed},
                                         "temporal": {"population_year": pob, "section_year": sec}},
            "generation_state": {"package_sha256": "a" * 64}}


class _Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.salida = Path(self.tmp.name) / "gh_output"
        self.salida.write_text("", encoding="utf-8")
        env = mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(self.salida)})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("GITHUB_STEP_SUMMARY", None)
        self.llamadas = []

    def preparar(self, cfg, pedido=DECLARACION_2025, restaurar=None):
        def restaurar_paquete_del_contrato(t, work):
            # R2 guarda el paquete que identifica el contrato: si es de otro año, la validación de la 00 lo rechaza (como en producción).
            self.llamadas.append(t)
            ed, pob, sec = pedido
            pkg = cfg.get("resolved_source_contract", {}).get("temporal", {})
            if str(pkg.get("population_year")) != pob or str(pkg.get("section_year")) != sec:
                raise bm.PaqueteP10Corrupto(f"paquete rechazado por la validación de la 00: año de población distinto: {pkg.get('population_year')} != {pob}")
            return None
        with mock.patch.object(bm, "_cfg", lambda t: cfg), mock.patch.object(bm, "_anios_fuentes", lambda t: DECLARACION_2025):
            rc = p10.preparar("nac43", *pedido, Path(self.tmp.name) / "paquete", restaurar=restaurar or restaurar_paquete_del_contrato,
                              head=lambda url: (_ for _ in ()).throw(AssertionError("no debe consultar el INE")))
        return rc, self.salida.read_text(encoding="utf-8")


class PaqueteDelContratoDeOtraReferencia(_Base):
    def test_paquete_2023_con_peticion_2025_no_se_restaura_y_se_adquiere(self):
        rc, salida = self.preparar(contrato(2023, 2023))
        self.assertEqual(rc, 0)
        self.assertIn("desde_r2=false", salida)
        self.assertEqual(self.llamadas, [], "no debe bajar de R2 un paquete de otra referencia")

    def test_anios_del_contrato_son_los_del_paquete_no_los_de_la_declaracion(self):
        with mock.patch.object(bm, "_cfg", lambda t: contrato(2023, 2023)), mock.patch.object(bm, "_anios_fuentes", lambda t: DECLARACION_2025):
            self.assertEqual(p10.anios_contrato("nac43"), ("2025", "2023", "2023"))

    def test_paquete_2025_si_se_busca_en_r2(self):
        rc, salida = self.preparar(contrato(2025, 2025))
        self.assertEqual(rc, 0)
        self.assertEqual(self.llamadas, ["nac43"])
        self.assertIn("desde_r2=false", salida)  # el doble de R2 no trae paquete: adquiere, sin 53

    def test_contrato_sin_anios_usa_la_declaracion(self):
        cfg = {"generation_state": {"package_sha256": "a" * 64}}
        with mock.patch.object(bm, "_cfg", lambda t: cfg), mock.patch.object(bm, "_anios_fuentes", lambda t: DECLARACION_2025):
            self.assertEqual(p10.anios_contrato("nac43"), DECLARACION_2025)

    def test_control_negativo_un_paquete_corrupto_del_mismo_anio_sigue_saliendo_con_53(self):
        def corrupto(t, work):
            raise bm.PaqueteP10Corrupto("el paquete no es el del contrato (sha256 del bundle distinto de package_sha256)")
        rc, salida = self.preparar(contrato(2025, 2025), restaurar=corrupto)
        self.assertEqual(rc, p10.SALIDA_CORRUPTO)


class LasCincuentaYDosProvincias(_Base):
    """Con los contratos reales (solo lectura): la declaración pide 2025 y P10 no sale con 53 por un paquete de otra referencia."""

    def test_nac01_a_nac52_piden_2025_y_no_restauran_otra_referencia(self):
        for i in range(1, 53):
            t = f"nac{i:02d}"
            with self.subTest(t=t):
                self.assertEqual(bm._anios_fuentes(t), DECLARACION_2025, "la declaración de fuentes debe pedir población y seccionado de 2025")
                temporal = (bm._cfg(t).get("resolved_source_contract") or {}).get("temporal") or {}
                paquete = ("2025", str(temporal.get("population_year")), str(temporal.get("section_year")))  # años del paquete que guarda R2

                def restaurar(tt, work, paquete=paquete):
                    if paquete != DECLARACION_2025:
                        raise bm.PaqueteP10Corrupto(f"paquete rechazado por la validación de la 00: año de población distinto: {paquete[1]} != 2025")
                    return None
                self.salida.write_text("", encoding="utf-8")
                rc = p10.preparar(t, *DECLARACION_2025, Path(self.tmp.name) / t, restaurar=restaurar)
                self.assertEqual(rc, 0)
                self.assertIn("desde_r2=false", self.salida.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
