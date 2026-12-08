"""V4 · «Busca tu distrito» (T-579): lógica del buscador, bandera apagada, peso y prueba con TODOS los tramos del INE.

VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: `test_todos_los_tramos` (solo con DDD_CALLEJERO_ZIP=ruta del ZIP oficial de 30-06-2023, sha256 comprobado por el constructor) construye el
  índice y pasa cada tramo de los 47 municipios repartidos por mapa/buscar.js. El lector del callejero de este test es otro código que el
  constructor (expresiones regulares sobre el texto, no cortes por posición) y la composición sale del CSV publicado, no del constructor.
"""
import collections
import csv
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
NODE = shutil.which("node")
ZIP = os.environ.get("DDD_CALLEJERO_ZIP")


class Visor(unittest.TestCase):
    @unittest.skipUnless(NODE, "sin node")
    def test_logica_y_bandera_apagada(self):
        r = subprocess.run([NODE, str(RAIZ / "pruebas/tests/test_visor_v4_busca.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_buscar_js_pesa_poco_y_no_esta_en_la_carga_inicial(self):
        self.assertLessEqual(len(gzip.compress((RAIZ / "web/visor/v4/mapa/buscar.js").read_bytes(), 9)), 8 * 1024)
        self.assertNotIn("buscar.js", (RAIZ / "web/visor/v4/mapa/index.html").read_text(encoding="utf-8"))


def lector_independiente(zip_ruta, muni_repartidos, dist_por_seccion):
    """Líneas «municipio, código de vía, par, desde, hasta, distrito» de cada tramo con vía en los municipios repartidos, y cifras de cobertura."""
    z = zipfile.ZipFile(zip_ruta)
    nom = lambda p: next(n for n in z.namelist() if n.startswith(p))
    rv = re.compile(r"^(\d{5})(\d{5})\s+\d{8}\s\d{5}(.{5}).(.{40})")
    nombres = {}
    for l in z.open(nom("P01v")):
        m = rv.match(l.decode("latin-1"))
        if m and m.group(1) in muni_repartidos:
            nombres[(m.group(1), m.group(2))] = (m.group(3).strip(), m.group(4).strip())
    rt = re.compile(r"^(\d{10}).{3}(\d{7}).{27}(\d)(.{4}).(.{4}).(.{102})(\d{5})")
    salida, tot, con_distrito = [], 0, 0
    for l in z.open(nom("P01t")):
        t = l.decode("latin-1")
        if t[:5] not in muni_repartidos:
            continue
        m = rt.match(t)
        tot += 1
        sec, unidad, tipo, d1, h1 = m.group(1), m.group(2), m.group(3), m.group(4).strip(), m.group(5).strip()  # 1 sección, 2 unidad, 3 tipo, 4 desde, 5 hasta, 7 vía
        dist = dist_por_seccion.get(sec)
        if dist is not None:
            con_distrito += 1
        via = m.group(7)
        if dist is None or via == "00000" or (t[:5], via) not in nombres:
            continue
        par = {"1": 1, "2": 2}.get(tipo, 0)
        salida.append("\t".join([t[:5], via + "-" + unidad, str(par), d1 or "0", h1 or "9999", str(dist)]))
    return salida, tot, con_distrito


@unittest.skipUnless(ZIP and Path(ZIP).is_file() and NODE, "sin DDD_CALLEJERO_ZIP (ZIP oficial del INE de 30-06-2023) o sin node")
class TodosLosTramos(unittest.TestCase):
    def test_todos_los_tramos(self):
        from herramientas import construir_indice_calles as c
        from ddd_motor2.vigente import vigente_publicado
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            r = c.construir(Path(ZIP), RAIZ, tmp / "calles")
            c.construir(Path(ZIP), RAIZ, tmp / "con_codigos", con_codigos=True)  # mismo índice con el código de cada vía, para casar tramos
            # composición publicada leída aquí por separado: sección → distrito público (id interno + 1)
            idx = json.loads((RAIZ / "datos/abiertos/INDEX.json").read_text(encoding="utf-8"))["territorios"]
            dist, por_mun = {}, collections.defaultdict(set)
            for t in idx:
                with open(vigente_publicado(t, RAIZ).ruta, encoding="utf-8") as fh:
                    for f in csv.DictReader(fh):
                        dist[f["seccion"].zfill(10)] = int(f["distrito"]) + 1
                        por_mun[f["seccion"].zfill(10)[:5]].add(int(f["distrito"]) + 1)
            repartidos = {m for m, ds in por_mun.items() if len(ds) > 1}
            self.assertEqual(len(repartidos), 47)
            self.assertEqual({m[0] for m in json.loads((tmp / "calles/municipios.json").read_text(encoding="utf-8"))}, repartidos)
            # peso: ≤ 1,1 MB comprimidos en total y ningún fichero > 110 KB
            gz = {f.name: len(gzip.compress(f.read_bytes(), 9)) for f in (tmp / "calles").glob("*.json") if f.name != "MANIFEST.json"}
            self.assertLessEqual(sum(gz.values()), 1_100_000)
            self.assertLessEqual(max(gz.values()), 110_000)
            # cobertura y buscador con TODOS los tramos
            lineas, total, con = lector_independiente(ZIP, repartidos, dist)
            self.assertEqual(total, r["tramos"])
            self.assertGreaterEqual(con / total, 0.998)
            (tmp / "tramos.tsv").write_text("\n".join(lineas) + "\n", encoding="utf-8")
            p = subprocess.run([NODE, str(RAIZ / "pruebas/tests/herramienta_busca_tramos.js"), str(tmp / "con_codigos"), str(tmp / "tramos.tsv")], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            res = json.loads(p.stdout)
            print("\nT-579 tramos:", total, "con distrito:", con, f"({con / total:.4%})", "comprobados:", res, "gzip total:", sum(gz.values()), "mayor:", max(gz.values()))
            self.assertEqual(res["tramos"], len(lineas))
            self.assertEqual(res["vias_ausentes"], 0)
            self.assertEqual(res["distrito_distinto"], 0, res["ejemplos"])
            # Ningún tramo se asigna a dos distritos (cada registro del INE es de una sola sección). Lo que sí existe en el propio callejero: otro
            # tramo de la misma vía y unidad poblacional reclama un número del tramo (extremos compartidos, p. ej. 38-46 y 46-46). El buscador lo dice
            # («no decide entre los distritos…»), no lo adivina. Medido el 30-11 sobre 200.988 tramos con vía: 125 (0,06 %); tope 0,1 %.
            self.assertLessEqual(res["tramos_con_dos_distritos"], 0.001 * res["tramos"], res["solapes_ejemplos"])


if __name__ == "__main__":
    unittest.main()
