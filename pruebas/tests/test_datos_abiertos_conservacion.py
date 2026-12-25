#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de la conservación de votos declarada en el producto abierto (M-A5-05, auditoría 18-12-2026, H-A5-02)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `datos_abiertos_votos.conservacion` da, por provincia, `votos_fuente`, `votos_incorporados`, `votos_no_asignados` y `ratio`; el test
  compara Σ `votos_totales` de datos/abiertos/<nac>/resultados.csv con ello y con la reagregación versionada, y falla si falta un campo o la
  suma no cuadra. Brechas conocidas (16 provincias, 34 510 votos, 0,142 %) en una lista cerrada que solo baja: se midió con los ficheros de
  git (no se regeneró datos/abiertos/) y las cifras coinciden con la comparación independiente de la auditoría (Badajoz 3 368, Valencia 10 859,
  Barcelona 6 289). Los valores sintéticos están escritos a mano.
"""
import contextlib
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import datos_abiertos_votos as dav  # noqa: E402

# nacNN → votos de la reagregación que NO llegan al producto abierto (fuente − Σ votos_totales). Trinquete: solo baja (cada cifra baja o la
# provincia sale de la lista cuando se regenere datos/abiertos/ con la causa corregida: T-103/T-104 «secciones del ZIP sin M06»).
BRECHAS_CONOCIDAS = {
    "nac02": 1387, "nac03": 1717, "nac04": 1637, "nac06": 3368, "nac08": 6289, "nac10": 751, "nac15": 3118, "nac26": 579,
    "nac27": 401, "nac28": 1023, "nac29": 497, "nac36": 654, "nac41": 657, "nac45": 806, "nac46": 10859, "nac50": 767,
}
# nacNN cuyo INDEX real aún NO lleva `conservacion` (el INDEX no se regenera en esta PR). Trinquete: solo baja; una provincia que la lleve
# debe salir de la lista y una que no la lleve y no esté aquí falla.
INDEX_SIN_CONSERVACION = {f"nac{n:02d}" for n in range(1, 53)}
CAMPOS = ("votos_fuente", "votos_incorporados", "votos_no_asignados", "ratio")


def escribir(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding="utf-8")


def arbol(raiz: Path, abiertos: dict) -> None:
    """INDEX y ficheros mínimos: {nac: (provincia, fuente [votos_candidaturas por distrito], incorporados [votos_totales por distrito])}."""
    territorios = {}
    for nac, (provincia, fuente, incorporados) in abiertos.items():
        territorios[nac] = {"provincia": provincia, "resultados": {"ruta": f"{nac}/resultados.csv"}}
        escribir(raiz / f"datos/abiertos/{nac}/resultados.csv", "distrito,poblacion,votos_totales,ganador,votos_ganador,porcentaje_ganador\n"
                 + "".join(f"{i + 1},1,{v},X,1,1.0\n" for i, v in enumerate(incorporados)))
        legacy = dav.tid.id_legacy(nac)
        escribir(raiz / f"datos/resultados/historico/202307/{legacy}.csv", "distrito,censo,votantes,votos_candidaturas,ganador,votos_ganador,porcentaje_ganador\n"
                 + "".join(f"{i},1,1,{v},X,1,1.0\n" for i, v in enumerate(fuente)))
    escribir(raiz / "datos/abiertos/INDEX.json", json.dumps({"schema": "ddd.datos-abiertos/1.1", "territorios": territorios}))


class ConservacionSintetica(unittest.TestCase):
    def test_valores_a_mano_y_ratio(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            arbol(raiz, {"nac01": ("Álava", [600, 400], [600, 400]), "nac02": ("Albacete", [300, 200], [300, 197])})
            c = dav.conservacion(raiz)
            self.assertEqual(c["nac01"], {"provincia": "Álava", "votos_fuente": 1000, "votos_incorporados": 1000, "votos_no_asignados": 0, "ratio": 0.0})
            self.assertEqual(c["nac02"], {"provincia": "Albacete", "votos_fuente": 500, "votos_incorporados": 497, "votos_no_asignados": 3, "ratio": 0.006})
            idx = dav.indice_con_conservacion(raiz)
            self.assertEqual(idx["territorios"]["nac02"]["conservacion"],
                             {"votos_fuente": 500, "votos_incorporados": 497, "votos_no_asignados": 3, "ratio": 0.006})
            self.assertEqual(idx["territorios"]["nac02"]["provincia"], "Albacete")  # lo que ya traía el INDEX se conserva
            self.assertEqual(dav.verificar_conservacion(idx, raiz), [])

    def test_falla_si_falta_el_campo_o_no_cuadra(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            arbol(raiz, {"nac01": ("Álava", [600, 400], [600, 400]), "nac02": ("Albacete", [300, 200], [300, 197])})
            bueno = dav.indice_con_conservacion(raiz)

            def con(nac, **cambios):
                idx = json.loads(json.dumps(bueno))
                idx["territorios"][nac]["conservacion"].update(cambios)
                return idx

            sin_bloque = json.loads(json.dumps(bueno))
            del sin_bloque["territorios"]["nac01"]["conservacion"]
            self.assertEqual(dav.verificar_conservacion(sin_bloque, raiz), [("nac01", "falta `conservacion`")])
            sin_campo = con("nac02")
            del sin_campo["territorios"]["nac02"]["conservacion"]["ratio"]
            self.assertEqual(dav.verificar_conservacion(sin_campo, raiz), [("nac02", "falta ratio")])
            self.assertEqual(dav.verificar_conservacion(con("nac02", votos_no_asignados=2), raiz), [
                ("nac02", "fuente − incorporados ≠ no asignados"), ("nac02", "ratio ≠ no asignados / fuente")])
            self.assertEqual(dav.verificar_conservacion(con("nac02", ratio=0.5), raiz), [("nac02", "ratio ≠ no asignados / fuente")])
            # la suma de votos_totales ya no es lo incorporado declarado (alguien editó resultados.csv sin regenerar el INDEX)
            escribir(raiz / "datos/abiertos/nac02/resultados.csv", "distrito,poblacion,votos_totales,ganador,votos_ganador,porcentaje_ganador\n1,1,300,X,1,1.0\n2,1,190,X,1,1.0\n")
            self.assertEqual(dav.verificar_conservacion(bueno, raiz), [("nac02", "Σ votos_totales 490 ≠ votos_incorporados 497")])

    def test_falla_cerrado_sin_fichero_o_con_exceso(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            arbol(raiz, {"nac01": ("Álava", [600, 400], [600, 400])})
            (raiz / "datos/abiertos/nac01/resultados.csv").unlink()
            with self.assertRaisesRegex(FileNotFoundError, "CONSERVACION_SIN_FICHERO"):
                dav.conservacion(raiz)
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            arbol(raiz, {"nac01": ("Álava", [600, 400], [600, 401])})
            with self.assertRaisesRegex(ValueError, "CONSERVACION_EXCESO nac01: incorporados 1001 > fuente 1000"):
                dav.conservacion(raiz)
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            arbol(raiz, {"nac01": ("Álava", [0], [0])})
            with self.assertRaisesRegex(ValueError, "CONSERVACION_FUENTE_SIN_VOTOS nac01"):
                dav.conservacion(raiz)


class ProductoAbiertoReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.medido = dav.conservacion()

    def test_la_suma_de_votos_totales_cuadra_con_lo_declarado_salvo_las_brechas_conocidas(self):
        self.assertEqual(len(self.medido), 52)
        for nac, x in sorted(self.medido.items()):
            with self.subTest(nac=nac):
                with open(ROOT / f"datos/abiertos/{nac}/resultados.csv", encoding="utf-8", newline="") as f:
                    suma = sum(int(r["votos_totales"]) for r in csv.DictReader(f))
                self.assertEqual(x["votos_incorporados"], suma)
                self.assertEqual(x["votos_fuente"] - suma, x["votos_no_asignados"])
                self.assertEqual(x["ratio"], round(x["votos_no_asignados"] / x["votos_fuente"], 8))
                esperado = BRECHAS_CONOCIDAS.get(nac, 0)
                if x["votos_no_asignados"] > esperado:
                    self.fail(f"{nac}: pierde {x['votos_no_asignados']} votos, más que la brecha conocida ({esperado}): el trinquete solo baja")
                if x["votos_no_asignados"] < esperado:
                    self.fail(f"{nac}: la brecha bajó a {x['votos_no_asignados']}: actualiza (o quita de) BRECHAS_CONOCIDAS, que solo baja")

    def test_las_brechas_conocidas_son_las_de_la_comparacion_independiente_de_la_auditoria(self):
        self.assertEqual(len(BRECHAS_CONOCIDAS), 16)
        self.assertEqual(sum(BRECHAS_CONOCIDAS.values()), 34510)
        self.assertEqual({k for k, v in self.medido.items() if v["votos_no_asignados"]}, set(BRECHAS_CONOCIDAS))
        self.assertEqual(sum(v["votos_fuente"] for v in self.medido.values()), 24284335)  # reagregación 2023-07 (misma cifra que la auditoría)
        self.assertEqual(sum(v["votos_incorporados"] for v in self.medido.values()), 24249825)  # Σ votos_totales de los 52 resultados.csv
        self.assertEqual(self.medido["nac06"]["provincia"], "Badajoz")
        self.assertEqual(round(100 * self.medido["nac06"]["ratio"], 3), 0.871)
        self.assertEqual(round(100 * self.medido["nac46"]["ratio"], 3), 0.765)  # Valencia

    def test_el_indice_que_escribe_la_herramienta_declara_y_cuadra_en_las_52(self):
        idx = dav.indice_con_conservacion()
        self.assertEqual(dav.verificar_conservacion(idx), [])
        for nac, e in idx["territorios"].items():
            self.assertEqual(sorted(e["conservacion"]), sorted(CAMPOS), nac)

    def test_el_index_real_declara_la_conservacion_o_esta_en_la_lista_cerrada(self):
        real = json.loads((ROOT / "datos/abiertos/INDEX.json").read_text(encoding="utf-8"))
        problemas = dav.verificar_conservacion(real)
        sin = {nac for nac, _ in problemas}
        nuevos = sorted(sin - INDEX_SIN_CONSERVACION)
        self.assertEqual(nuevos, [], f"el INDEX no declara la conservación de {nuevos} y no están en la lista cerrada")
        ya_declaran = sorted(INDEX_SIN_CONSERVACION - sin)
        self.assertEqual(ya_declaran, [], f"el INDEX ya declara y cuadra en {ya_declaran}: quítalas de INDEX_SIN_CONSERVACION (solo baja)")
        self.assertLessEqual(INDEX_SIN_CONSERVACION, set(real["territorios"]))

    def test_conservacion_no_regenera_datos_abiertos(self):
        antes = hashlib.sha256((ROOT / "datos/abiertos/INDEX.json").read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(dav.main(["conservacion", "--salida", str(Path(t) / "INDEX_conservacion.json")]), 0)
            salida = json.loads((Path(t) / "INDEX_conservacion.json").read_text(encoding="utf-8"))
        self.assertIn("conservación: 16 de 52 provincias pierden votos; fuente 24284335, no asignados 34510", out.getvalue())
        self.assertEqual(len(salida["territorios"]), 52)
        self.assertEqual(salida["territorios"]["nac06"]["conservacion"]["votos_no_asignados"], 3368)
        self.assertEqual(hashlib.sha256((ROOT / "datos/abiertos/INDEX.json").read_bytes()).hexdigest(), antes)


if __name__ == "__main__":
    unittest.main()
