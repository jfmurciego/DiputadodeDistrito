#!/usr/bin/env python3
"""La documentación de M01-M03 dice lo que hacen el código y los contratos (auditoría 18-12: M-A2-02).

PROYECTO: Diputado de Distrito
PRUEBA: `documentacion/MODULOS/M02_ADYACENCIAS.md` nombra el predicado, la longitud mínima, el solape tolerado y el CRS de los contratos; su tabla de casos
  coincide con `_shared_if_ok`; y M01-M03 no llevan literales de la base de Aragón.
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Documentación de M02 al día con los contratos y con el código
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo.
MOTIVO: H-A2-03 (la documentación de M02 decía predicado `touches` y «sin longitud mínima» cuando los 120 contratos `_2025` y los 52 `_2026` declaran
  `contact` con `min_shared_border_m` 1,0) y literales de la base de Aragón («1.463 secciones», `aragon_2025_*`, «4.293 relaciones») en M01-M03.
  Los valores esperados de la tabla de casos son literales calculados a mano sobre cuadrados de lado 10 m (ver comentarios); los de los contratos se
  leen de los contratos, no del código de M02. No toca ningún umbral: documenta los vigentes.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

import yaml
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "documentacion/MODULOS/M02_ADYACENCIAS.md"
DOCS_M01_M03 = [ROOT / f"documentacion/MODULOS/{n}.md" for n in ("M01_BASE_TERRITORIAL", "M02_ADYACENCIAS", "M03_GRAFO_TERRITORIAL")]
BLOQUE = "modulo_02_construir_adyacencias"


def _es(valor) -> str:
    """1.0 -> «1,0»; 0.025 -> «0,025» (como se escribe en la documentación)."""
    return str(float(valor)).replace(".", ",")


def _contratos_m02() -> list[tuple[str, dict]]:
    out = []
    for p in sorted(ROOT.glob("motor/territorios/*/config/*_20??.yaml")):
        if p.name == "fuentes_oficiales.yaml":
            continue
        bloque = ((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("modulos") or {}).get(BLOQUE)
        if bloque:
            out.append((p.stem, bloque))
    return out


def _seccion_criterio() -> str:
    texto = DOC.read_text(encoding="utf-8")
    return texto.split("## Criterio vigente")[1].split("\n## ")[0]


class CriterioVigenteFrenteAContratos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contratos = _contratos_m02()
        cls.seccion = _seccion_criterio()

    def test_se_leen_los_contratos_vigentes(self):
        self.assertGreaterEqual(len(self.contratos), 120)                    # los `_2025` de aut, nac y congreso350 (y los `_2026`)
        for nombre, b in self.contratos:
            self.assertIn("predicate", b, nombre)
            self.assertIn("min_shared_border_m", b, nombre)

    def test_el_texto_nombra_el_predicado_y_la_longitud_minima_de_cada_contrato(self):
        for pred in {b["predicate"] for _, b in self.contratos}:
            self.assertIn(f"`{pred}`", self.seccion, f"el predicado `{pred}` de los contratos no está en «Criterio vigente»")
        for minimo in {b["min_shared_border_m"] for _, b in self.contratos}:
            self.assertIn(f"`min_shared_border_m`: {_es(minimo)} m", self.seccion)

    def test_el_texto_nombra_el_solape_tolerado_y_el_crs_de_los_contratos(self):
        self.assertIn("max_precision_overlap_area_m2", self.seccion)
        for v in {b["max_precision_overlap_area_m2"] for _, b in self.contratos if "max_precision_overlap_area_m2" in b}:
            self.assertIn(f"{_es(v)} m²", self.seccion, f"el solape tolerado {v} de un contrato no está en «Criterio vigente»")
        for crs in {b["working_crs"] for _, b in self.contratos if "working_crs" in b}:
            self.assertIn(crs, self.seccion, f"el CRS de trabajo {crs} de un contrato no está en «Criterio vigente»")

    def test_no_afirma_lo_que_los_contratos_desmienten(self):
        usados = {b["predicate"] for _, b in self.contratos}
        for pred in {"touches", "intersects", "contact"} - usados:
            self.assertIsNone(re.search(rf"Predicado\s+`{pred}`", self.seccion), f"presenta como vigente `{pred}`, que ningún contrato usa")
        self.assertNotIn("sin longitud mínima", self.seccion.lower())
        self.assertTrue(all(b.get("buffer_m", 0) == 0 and b.get("simplify_m", 0) == 0 for _, b in self.contratos))  # «sin buffer ni simplificación»


class TablaDeCasosFrenteAlCodigo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("ddd_m02_doc", ROOT / "motor/modulos/02_construir_adyacencias.py")
        cls.m02 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.m02)
        cls.tabla = _seccion_criterio()

    def _arista(self, a, b):
        return self.m02._shared_if_ok(a, b, "contact", 1.0, 1.0)

    def test_casos_documentados(self):
        a = box(0, 0, 10, 10)
        # (fila de la tabla, geometría vecina, longitud de frontera esperada o None); calculados a mano con A = [0,10]x[0,10]
        casos = [
            ("Se tocan en un solo vértice", box(10, 10, 20, 20), None),         # frontera 0 m < 1,0
            ("Comparten un borde de 0,99 m", box(10, 0, 20, 0.99), None),       # 0,99 m < 1,0
            ("Comparten un borde de 1,00 m", box(10, 0, 20, 1.0), 1.0),         # 1,0 m >= 1,0
            ("Se solapan 5 m²", box(9.5, 0, 20, 10), None),                     # solape 0,5 x 10 = 5 m² > 1,0 (frontera 0,5 + 0,5 = 1,0 m)
            ("No se intersecan", box(11, 0, 20, 10), None),
        ]
        for fila, vecino, esperado in casos:
            self.assertIn(f"| {fila} |", self.tabla, fila)
            self.assertEqual(self._arista(a, vecino), esperado, fila)
        # solape 0,5 m² con 1,0 m de borde común: cuadrados de 10 x 1 que se montan 0,5 m (frontera 0,5 + 0,5 = 1,0 m; 0,5 m² <= 1,0)
        self.assertIn("| Se solapan 0,5 m² y comparten 1,0 m de borde |", self.tabla)
        self.assertEqual(self._arista(box(0, 0, 10, 1), box(9.5, 0, 20, 1)), 1.0)

    def test_la_tabla_marca_arista_solo_en_los_casos_con_arista(self):
        filas = dict(re.findall(r"^\| (.+?) \| (Sí|No) \|$", self.tabla, flags=re.M))
        self.assertEqual({k: v for k, v in filas.items() if v == "Sí"},
                         {"Comparten un borde de 1,00 m": "Sí", "Se solapan 0,5 m² y comparten 1,0 m de borde": "Sí"})
        self.assertEqual(len(filas), 6)


class SinLiteralesDeAragon(unittest.TestCase):
    def test_m01_m02_m03_no_llevan_la_base_de_una_provincia(self):
        for p in DOCS_M01_M03:
            texto = p.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"aragon_2025_", texto), f"{p.name}: nombre de producto de Aragón")
            self.assertIsNone(re.search(r"1\.463", texto), f"{p.name}: «1.463 secciones»")
            self.assertIsNone(re.search(r"4\.293", texto), f"{p.name}: «4.293 relaciones»")


if __name__ == "__main__":
    unittest.main()
