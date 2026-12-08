#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de que ninguna sección con votos queda fuera de la tabla año→2023 ni del mapa 2023 (T-775)
VERSIÓN: 1.0.0 · FECHA: 2026-12-08 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: toda sección esperada de `documentacion/AUDITORIA_EQUIVALENCIA_SECCIONADOS_T775.tsv` está en la tabla de su época o en el
  mapa 2023, salvo las declaradas sin resolver (2011-11: falta el seccionado de nov-2011); control negativo y mutación.
"""
import csv
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import auditar_equivalencia_votos as au  # noqa: E402

TSV = ROOT / "documentacion/AUDITORIA_EQUIVALENCIA_SECCIONADOS_T775.tsv"
RAIZ = ROOT / "motor"


def filas():
    with TSV.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


class EquivalenciaCubreVotos(unittest.TestCase):
    # foto: 2026-12-08 lista de secciones con votos (Observatorio, indicativo) y tablas/mapa 2023 versionados
    def test_toda_seccion_esperada_en_tabla_o_mapa_salvo_declaradas(self):
        mapa = au.mapa_2023(RAIZ)
        for f in filas():
            if f["estado"] == "declarada_sin_resolver":
                continue
            h = au.huecos({f["seccion"]: int(f["votos_candidaturas"])}, au.ANIO[f["epoca"]], mapa, RAIZ)
            self.assertEqual(h, [], f"{f['epoca']} {f['seccion']} fuera de tabla y mapa")

    def test_declaradas_son_las_13_de_2011_y_siguen_sin_cubrir(self):
        dec = [f for f in filas() if f["estado"] == "declarada_sin_resolver"]
        self.assertEqual(len(dec), 13)
        self.assertEqual({f["epoca"] for f in dec}, {"201111"})
        mapa = au.mapa_2023(RAIZ)
        # control negativo: si alguna entrara en tabla o mapa, hay que quitarla de las declaradas
        h = au.huecos({f["seccion"]: 1 for f in dec}, "2012", mapa, RAIZ)
        self.assertEqual(len(h), 13)

    def test_mutacion_sin_las_filas_anadidas_el_hueco_reaparece(self):
        comp = [f for f in filas() if f["estado"] == "completada_fila_tabla_2019"]
        self.assertEqual(len(comp), 8)
        mapa = au.mapa_2023(RAIZ)
        t = au.tabla("2020", RAIZ)
        quitadas = {f["seccion"] for f in comp}
        self.assertLessEqual(quitadas, t)
        t_mut = t - quitadas
        self.assertTrue(all(s not in t_mut and s not in mapa for s in quitadas))

    def test_filas_anadidas_iguales_a_las_de_2019_y_sha_fijado(self):
        def lee(a):
            with (RAIZ / f"configuracion/equivalencia_seccionado_ine_{a}_a_2023.csv").open(encoding="utf-8", newline="") as fh:
                return {r[0]: r for r in list(csv.reader(fh))[1:]}
        t19, t20 = lee("2019"), lee("2020")
        mapa = au.mapa_2023(RAIZ)
        for f in filas():
            if f["estado"] == "completada_fila_tabla_2019":
                self.assertEqual(t20[f["seccion"]], t19[f["seccion"]])
                self.assertIn(t20[f["seccion"]][1], mapa)
        ficha = json.loads((RAIZ / "configuracion/equivalencia_seccionado_ine_2020_a_2023.json").read_text(encoding="utf-8"))
        real = hashlib.sha256((RAIZ / "configuracion/equivalencia_seccionado_ine_2020_a_2023.csv").read_bytes()).hexdigest()
        self.assertEqual(ficha["csv"]["sha256"], real)

    def test_auditor_detecta_hueco_sintetico(self):
        self.assertEqual(au.huecos({"9999999999": 5}, "2020", au.mapa_2023(RAIZ), RAIZ), [("9999999999", 5)])


if __name__ == "__main__":
    unittest.main()
