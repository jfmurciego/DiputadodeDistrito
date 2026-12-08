"""T-609 — la batería de P80 nunca valida un paquete de fuentes de otra referencia temporal contra la vigente (D-236).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la P80 de nac42 (run 46622745179) acabó en BATERIA_PAQUETE_P10_CORRUPTO al validar el paquete registrado de 2023
  contra la referencia 2025. Con el comprobador de T-600, la batería prepara las fuentes de la referencia o para con causa.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import unittest
from pathlib import Path
from unittest import mock

from herramientas import bateria_motor as b
from herramientas import campana_estado

ROOT = Path(__file__).resolve().parents[2]


def _args(t: str = "nac42") -> argparse.Namespace:
    return argparse.Namespace(territorios=[t], todos=False, out="/nonexistent", desde_fuente=False,
                              seccionado="shapefile", permitir_red_ine=False)


class P80ReferenciaTemporal(unittest.TestCase):
    def _entradas(self, **parches):
        llamadas = []

        def uno(t, out, nac, seccionado="shapefile", paquete=None):
            llamadas.append({"t": t, "nac": nac, "seccionado": seccionado, "paquete": paquete})
            return {"estado": "OK", "tiempos": {}}
        buf = io.StringIO()
        with contextlib.ExitStack() as st:
            st.enter_context(mock.patch.object(b, "paquete_p10_desde_r2", side_effect=AssertionError("paquete de otra referencia bajado")))
            st.enter_context(mock.patch.object(b, "entradas_uno", uno))
            for nombre, valor in parches.items():
                st.enter_context(mock.patch.object(b, nombre, valor, create=True))
            st.enter_context(contextlib.redirect_stdout(buf))
            rc = b.entradas(_args())
        return rc, buf.getvalue(), llamadas

    def test_nac42_paquete_2023_no_se_valida_contra_2025(self):
        """Caso real (run 46622745179): contrato y paquete de nac42 de 2023, referencia 2025 (D-236). Para sin bajar ni calcular."""
        if b._cfg("nac42")["meta"]["source_population_year"] != 2023:
            self.skipTest("el contrato de nac42 ya está generado con otra referencia")
        rc, salida, llamadas = self._entradas(fuentes_de_referencia=mock.Mock(side_effect=AssertionError("no debe preparar")))
        self.assertEqual(rc, 1)
        self.assertNotIn("CORRUPTO", salida)
        self.assertIn("BATERIA_CONTRATO_OTRA_REFERENCIA nac42", salida)
        self.assertIn("2023/2023", salida)
        self.assertIn("2025/2025", salida)
        self.assertEqual(llamadas, [])

    def test_contrato_de_la_referencia_prepara_las_fuentes(self):
        """Contrato ya de 2025 y paquete registrado de 2023: se preparan las fuentes de 2025, sin bajar el paquete."""
        nac = {"seccionado_2025.zip": {"sha256": "s"}, "65034_totales.csv.zip": {"sha256": "p"}}
        rc, salida, llamadas = self._entradas(causa_referencia=lambda t: "PAQUETE_FUENTES_OTRA_REFERENCIA",
                                              referencia_contrato=lambda t: (2025, 2025),
                                              fuentes_de_referencia=mock.Mock(return_value=nac))
        self.assertEqual(rc, 0, salida)
        self.assertEqual(llamadas, [{"t": "nac42", "nac": nac, "seccionado": "shapefile", "paquete": None}])
        self.assertIn("referencia 2025", salida)

    def test_referencia_de_nac42_es_2025(self):
        self.assertEqual(b.ediciones_referencia("nac42"), (2025,))

    def test_reutiliza_el_comprobador_de_t600(self):
        with mock.patch.object(campana_estado, "causa_paquete_territorial", return_value="X") as c:
            self.assertEqual(b.causa_referencia("nac42"), "X")
        c.assert_called_once_with("nac42", b.ROOT, "2025")
        self.assertNotIn("def _package_years", Path(b.__file__).read_text(encoding="utf-8"))

    def test_paquete_sin_referencia_para_sin_computo(self):
        fuentes = mock.Mock(side_effect=AssertionError("no debe preparar"))
        rc, salida, llamadas = self._entradas(causa_referencia=lambda t: "PAQUETE_FUENTES_SIN_REFERENCIA",
                                              referencia_contrato=lambda t: (2025, 2025), fuentes_de_referencia=fuentes)
        self.assertEqual(rc, 1)
        self.assertIn("BATERIA_PAQUETE_P10_SIN_REFERENCIA nac42: PAQUETE_FUENTES_SIN_REFERENCIA", salida)
        self.assertEqual(llamadas, [])

    def test_sin_copias_nacionales_de_la_referencia_para(self):
        rc, salida, llamadas = self._entradas(
            causa_referencia=lambda t: "PAQUETE_FUENTES_OTRA_REFERENCIA", referencia_contrato=lambda t: (2025, 2025),
            fuentes_de_referencia=mock.Mock(side_effect=b.FuenteNacionalError("seccionado_2025.zip: sin copia")))
        self.assertEqual(rc, 1)
        self.assertIn("BATERIA_FUENTES_REFERENCIA_NO_DISPONIBLES nac42", salida)
        self.assertEqual(llamadas, [])


if __name__ == "__main__":
    unittest.main()
