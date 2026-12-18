#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: cobertura por época en el índice público de datos abiertos (M-A5-18, auditoría 18-12-2026)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `datos/abiertos/cobertura_epoca.json` dice, por provincia y elección, `LISTA`, `BLOQUEADA_…` o `APARTADA_…`, y todo no-LISTA lleva su motivo. Un contrato
  sintético de cinco provincias con la respuesta escrita a mano; un estado desconocido falla cerrado; el fichero versionado es el que salen de los contratos reales y los
  recuentos y los no-LISTA se leen aquí por otro camino (directamente de los contratos), sin usar `cobertura_epoca.construir`. Revisión R4: `LISTA` no afirma que haya mapa de la época
  (el contrato solo la da por lista para generarlo; las épocas están sin publicar): ni el estado, ni la descripción del JSON, ni el README de abiertos dicen «hay mapa».
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import cobertura_epoca as ce  # noqa: E402

PUBLICO = ROOT / "datos/abiertos/cobertura_epoca.json"
CONTRATOS = ROOT / "motor/configuracion/historico_epoca"


def _contrato(eleccion: str, estados: dict[str, str]) -> dict:
    return {"eleccion": eleccion, "fecha": eleccion + "-20",
            "provincias": {c: {"territorio": f"nac{c}", "provincia": f"Provincia {c}", "estado": e} for c, e in estados.items()}}


class Sintetico(unittest.TestCase):
    def _raiz(self, t: str, contratos: dict[str, dict]) -> Path:
        raiz = Path(t)
        (raiz / ce.CONTRATOS).mkdir(parents=True)
        for nombre, c in contratos.items():
            (raiz / ce.CONTRATOS / nombre).write_text(json.dumps(c), encoding="utf-8")
        return raiz

    def test_respuesta_escrita_a_mano(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._raiz(t, {
                "contrato_2011_11.json": _contrato("2011-11", {"01": "LISTA", "02": "APARTADA_VOTOS"}),
                "contrato_2015_12.json": _contrato("2015-12", {"01": "BLOQUEADA_RELLENO", "02": "BLOQUEADA_SIN_DATO"}),
            })
            r = ce.construir(raiz)
        self.assertEqual(r["elecciones"]["2011-11"]["por_estado"], {"APARTADA_VOTOS": 1, "LISTA": 1})
        self.assertEqual(r["elecciones"]["2015-12"]["por_estado"], {"BLOQUEADA_RELLENO": 1, "BLOQUEADA_SIN_DATO": 1})
        self.assertEqual(r["provincias"]["nac01"], {"provincia": "Provincia 01", "elecciones": {
            "2011-11": {"estado": "LISTA"},
            "2015-12": {"estado": "BLOQUEADA_RELLENO", "motivo": ce.MOTIVOS["BLOQUEADA_RELLENO"]}}})
        self.assertEqual(r["provincias"]["nac02"]["elecciones"]["2011-11"],
                         {"estado": "APARTADA_VOTOS", "motivo": ce.MOTIVOS["APARTADA_VOTOS"]})
        self.assertEqual(r["provincias"]["nac02"]["elecciones"]["2015-12"]["estado"], "BLOQUEADA_SIN_DATO")

    def test_un_estado_desconocido_falla_cerrado_y_no_se_publica_sin_motivo(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._raiz(t, {"contrato_2011_11.json": _contrato("2011-11", {"01": "NUEVA_RAZON"})})
            with self.assertRaises(ValueError) as cm:
                ce.construir(raiz)
            self.assertIn("COBERTURA_ESTADO_SIN_MOTIVO", str(cm.exception))

    def test_sin_contratos_falla(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):
                ce.construir(self._raiz(t, {}))

    def test_comprobar_detecta_un_fichero_desfasado(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._raiz(t, {"contrato_2011_11.json": _contrato("2011-11", {"01": "LISTA"})})
            self.assertEqual(ce.main(["generar", "--raiz", str(raiz)]), 0)
            self.assertEqual(ce.comprobar(raiz), [])
            (raiz / "datos/abiertos/cobertura_epoca.json").write_text("{}\n", encoding="utf-8")
            self.assertEqual(len(ce.comprobar(raiz)), 1)

    def test_todo_estado_no_lista_conocido_tiene_motivo_no_vacio(self):
        self.assertEqual(set(ce.ESTADOS) - {"LISTA"}, set(ce.MOTIVOS))
        for estado, motivo in ce.MOTIVOS.items():
            with self.subTest(estado=estado):
                self.assertGreater(len(motivo.split()), 5)


class Versionado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.publico = json.loads(PUBLICO.read_text(encoding="utf-8"))
        # lectura independiente de los contratos reales: {(territorio, elección): estado}
        cls.contratos = {}
        for f in sorted(CONTRATOS.glob("contrato_*.json")):
            c = json.loads(f.read_text(encoding="utf-8"))
            for p in c["provincias"].values():
                cls.contratos[(p["territorio"], c["eleccion"])] = p["estado"]

    def test_el_fichero_versionado_es_el_que_salen_de_los_contratos(self):
        self.assertEqual(ce.comprobar(ROOT), [])

    def test_cada_provincia_y_eleccion_de_los_contratos_esta_publicada(self):
        publicado = {(t, e): f["estado"] for t, p in self.publico["provincias"].items() for e, f in p["elecciones"].items()}
        self.assertEqual(publicado, self.contratos)
        self.assertEqual(len({t for t, _ in self.contratos}), 52)

    def test_todo_no_lista_aparece_con_motivo(self):
        no_lista = {k for k, estado in self.contratos.items() if estado != "LISTA"}
        self.assertTrue(no_lista)  # hay provincias bloqueadas o apartadas: el control no es vacío
        for t, e in sorted(no_lista):
            with self.subTest(territorio=t, eleccion=e):
                fila = self.publico["provincias"][t]["elecciones"][e]
                self.assertEqual(fila["estado"], self.contratos[(t, e)])
                self.assertTrue(fila["motivo"].strip())
        for t, p in self.publico["provincias"].items():  # y ninguna LISTA lleva motivo
            for e, fila in p["elecciones"].items():
                self.assertEqual("motivo" in fila, fila["estado"] != "LISTA")

    def test_los_recuentos_por_eleccion_son_los_de_los_contratos(self):
        for e, v in self.publico["elecciones"].items():
            cuenta: dict[str, int] = {}
            for (t, el), estado in self.contratos.items():
                if el == e:
                    cuenta[estado] = cuenta.get(estado, 0) + 1
            with self.subTest(eleccion=e):
                self.assertEqual(v["por_estado"], dict(sorted(cuenta.items())))
                self.assertEqual(v["provincias"], sum(cuenta.values()))

    def test_lista_no_afirma_que_haya_mapa_de_la_epoca(self):
        # revisión R4: «LISTA: hay mapa de la época» era falso (el contrato dice «lista para generar»; documentacion/ESTADO.md: épocas «sin publicar»)
        readme = (ROOT / "datos/abiertos/README.md").read_text(encoding="utf-8")
        falsa = r"(?i)\b(hay|tiene|tienen)\s+mapa\b"
        for nombre, texto in {"estados.LISTA del JSON": self.publico["estados"]["LISTA"], "descripcion del JSON": self.publico["descripcion"],
                              "TEXTO_LISTA": ce.TEXTO_LISTA, "README de abiertos": readme}.items():
            with self.subTest(texto=nombre):
                self.assertNotRegex(texto, falsa)
        lista = self.publico["estados"]["LISTA"]
        self.assertIn("lista para generar", lista)
        self.assertRegex(lista, r"no quiere decir que el mapa esté ya generado ni publicado")
        self.assertEqual(lista, ce.TEXTO_LISTA)  # el JSON versionado lleva el texto de la herramienta (regenerado con `cobertura_epoca.py generar`)
        self.assertIn("lista para generar el mapa de su época", readme)

    def test_el_indice_publico_lo_describe(self):
        readme = (ROOT / "datos/abiertos/README.md").read_text(encoding="utf-8")
        self.assertIn("cobertura_epoca.json", readme)
        self.assertEqual(self.publico["schema"], ce.SCHEMA)


if __name__ == "__main__":
    unittest.main()
