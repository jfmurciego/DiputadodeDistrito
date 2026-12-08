"""T-748: comparación de particiones del P30 con el publicado, sin etiqueta de distrito (datos sintéticos).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t748_comparar_particion_p30_v1.0.0_20261207.py
FECHA: 2026-12-07
CAMBIOS: test nuevo (T-748).
ANTERIOR (1.0.0): ninguna (fichero nuevo)
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from herramientas import comparar_particion_p30 as cp  # noqa: E402

SECCIONES = [f"990010100{i}" for i in range(1, 7)]  # 6 secciones sintéticas (provincia 99: no existe)
POB = dict(zip(SECCIONES, (100, 110, 120, 130, 140, 150)))
PUBLICADO = dict(zip(SECCIONES, ("1", "1", "2", "2", "3", "3")))
RENOMBRADO = dict(zip(SECCIONES, ("3", "3", "1", "1", "2", "2")))  # misma partición, otras etiquetas
MOVIDO = dict(zip(SECCIONES, ("1", "1", "1", "2", "3", "3")))      # una sección cambia de distrito


def _escribir_publicado(ruta: Path, asig: dict) -> None:
    with open(ruta, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["seccion", "distrito", "poblacion"])
        for s in SECCIONES:
            w.writerow([s, asig[s], POB[s]])


def _escribir_m06(ruta: Path, asig: dict) -> str:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["CUSEC_KEY", "district_id", "section_pop"])
        for s in SECCIONES:
            w.writerow([int(s), asig[s], POB[s]])  # sin ceros a la izquierda: la clave se normaliza
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _estado(raiz: Path, candidatos: dict[str, dict], ganador: str, con_sha: bool = True) -> Path:
    comp_dir = raiz / "run" / "p30_motor2" / "competicion"
    lista = []
    for cid, asig in candidatos.items():
        sha = _escribir_m06(comp_dir / cid / "aut99_2025_m06_composicion_distritos.csv", asig)
        lista.append({"id": cid, "generador": cid.split("-")[0], "estado": "VALIDO", "desvio_max": 0.05,
                      "composicion": f"/app/ejecuciones/x/p30_motor2/competicion/{cid}/aut99_2025_m06_composicion_distritos.csv",
                      "composicion_sha256": sha if con_sha else "0" * 64})
    (comp_dir / "COMPETICION.json").write_text(json.dumps({"ganador": ganador, "huella_resultado": "h", "candidatos": lista}),
                                               encoding="utf-8")
    return raiz


class Comparar(unittest.TestCase):
    def test_misma_particion_con_otras_etiquetas_coincide(self):
        r = cp.comparar(RENOMBRADO, PUBLICADO, POB)
        self.assertTrue(r["coincide"])
        self.assertEqual(r["secciones_distintas"], 0)

    def test_una_seccion_movida_se_cuenta(self):
        r = cp.comparar(MOVIDO, PUBLICADO, POB)
        self.assertFalse(r["coincide"])
        self.assertEqual(r["secciones_distintas"], 1)
        self.assertEqual(r["distritos_distintos"], 2)
        self.assertEqual(r["poblacion_movida"], 120)

    def test_secciones_distintas_es_error(self):
        otra = dict(PUBLICADO)
        otra.pop(SECCIONES[0])
        with self.assertRaises(cp.ErrorComparacion):
            cp.comparar(otra, PUBLICADO)

    def test_emparejamiento_voraz_sin_scipy(self):
        m, metodo = cp._emparejar(cp._grupos(MOVIDO), cp._grupos(PUBLICADO))
        self.assertIn(metodo, ("voraz", "optimo"))
        self.assertEqual(len(set(m.values())), len(m))


class Territorio(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.pub = self.tmp / "publicado.csv"
        _escribir_publicado(self.pub, PUBLICADO)

    def test_ponderado_igual_y_ganador_distinto(self):
        est = _estado(self.tmp / "estado", {"ponderado-s1": RENOMBRADO, "ponderado-s2": MOVIDO, "pulido": MOVIDO,
                                            "vigente": PUBLICADO}, ganador="pulido")
        r = cp.comparar_territorio("aut99", est, self.pub)
        filas = {f["candidato"]: f for f in r["candidatos"]}
        self.assertEqual(set(filas), {"ponderado-s1", "ponderado-s2", "pulido", "vigente"})
        self.assertTrue(filas["ponderado-s1"]["coincide"])
        self.assertFalse(filas["ponderado-s2"]["coincide"])
        self.assertTrue(filas["pulido"]["ganador"])
        self.assertEqual(filas["pulido"]["secciones_distintas"], 1)
        self.assertTrue(filas["vigente"]["coincide"])
        md = cp.tabla([r])
        self.assertIn("| aut99 | pulido (ganador) | NO | 1 de 6 |", md)
        self.assertIn("| aut99 | ponderado-s1 | sí | 0 de 6 |", md)

    def test_sha256_distinto_falla_cerrado(self):
        est = _estado(self.tmp / "estado", {"ponderado-s1": PUBLICADO, "pulido": MOVIDO, "vigente": PUBLICADO},
                      ganador="pulido", con_sha=False)
        with self.assertRaises(cp.ErrorComparacion):
            cp.comparar_territorio("aut99", est, self.pub)

    def test_sin_competicion_sale_con_2(self):
        (self.tmp / "vacio").mkdir()
        salida = self.tmp / "s.jsonl"
        rc = cp.main(["--territorio", "aut99", "--estado", str(self.tmp / "vacio"), "--publicado", str(self.pub),
                      "--json", str(salida), "--resumen", str(self.tmp / "s.md")])
        self.assertEqual(rc, 2)
        self.assertIn("error", json.loads(salida.read_text(encoding="utf-8")))
        self.assertIn("ERROR", (self.tmp / "s.md").read_text(encoding="utf-8"))

    def test_candidato_pedido_inexistente_falla(self):
        est = _estado(self.tmp / "estado", {"pulido": MOVIDO}, ganador="pulido")
        with self.assertRaises(cp.ErrorComparacion):
            cp.comparar_territorio("aut99", est, self.pub, ["ponderado"])

    def test_main_rc0_y_linea_json(self):
        est = _estado(self.tmp / "estado", {"ponderado-s1": RENOMBRADO, "pulido": MOVIDO, "vigente": PUBLICADO}, ganador="pulido")
        salida = self.tmp / "s.jsonl"
        rc = cp.main(["--territorio", "aut99", "--estado", str(est), "--publicado", str(self.pub), "--json", str(salida)])
        self.assertEqual(rc, 0)
        d = json.loads(salida.read_text(encoding="utf-8"))
        self.assertEqual(d["competicion"]["ganador"], "pulido")
        self.assertEqual(len(d["candidatos"]), 3)


class GuionP80(unittest.TestCase):
    """El paso del job `comparar_p30` (motor/herramientas/p80_comparar_p30.sh) bajo `bash -eo pipefail`, con la bajada sustituida."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.fuente = _estado(self.tmp / "fuente", {"ponderado-s1": RENOMBRADO, "pulido": MOVIDO, "vigente": PUBLICADO},
                              ganador="pulido")
        self.bajar = self.tmp / "bajar.sh"
        self.bajar.write_text(f'#!/usr/bin/env bash\nset -e\n[[ "$2" == ddd-state-"$1"-M06* ]]\ncp -a "{self.fuente}/." "$4/"\n',
                              encoding="utf-8")
        self.bajar.chmod(0o755)
        # territorio sintético: evidencia y publicado en una raíz temporal que replica las rutas que lee la herramienta
        self.raiz = self.tmp / "raiz"
        (self.raiz / "motor/herramientas").mkdir(parents=True)
        for f in ("comparar_particion_p30.py", "p80_comparar_p30.sh", "rutas_logicas.py"):  # T-754: la herramienta importa rutas_logicas
            (self.raiz / "motor/herramientas" / f).write_bytes((ROOT / "motor/herramientas" / f).read_bytes())
        ev = self.raiz / "motor/territorios" / "aut99" / "evidencia" / "generaciones_m06"
        ev.mkdir(parents=True)
        (ev / "123.json").write_text(json.dumps({"artifacts": {"m06": {"artifact_name": "ddd-state-123-M06-x--aut99",
                                                                         "artifact_sha256": "a" * 64}}}), encoding="utf-8")

    def _correr(self, pares, publicado=True):
        import subprocess
        env = {"PATH": "/usr/bin:/bin", "PARES": pares, "RUNNER_TEMP": str(self.tmp), "P80_BAJAR": str(self.bajar),
               "GITHUB_STEP_SUMMARY": str(self.tmp / "resumen.md"), "PYTHON": sys.executable}
        guion = ("cd " + str(self.raiz) + " && " + (f"export P80_PUBLICADO={self.tmp}/publicado.csv && " if publicado else "")
                 + "bash motor/herramientas/p80_comparar_p30.sh")
        _escribir_publicado(self.tmp / "publicado.csv", PUBLICADO)
        return subprocess.run(["bash", "-eo", "pipefail", "-c", guion], env=env, capture_output=True, text=True)

    def test_par_valido_rc0_y_tabla(self):
        r = self._correr("aut99:123")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        md = (self.tmp / "resumen.md").read_text(encoding="utf-8")
        self.assertIn("| aut99 | ponderado-s1 | sí | 0 de 6 |", md)
        self.assertIn("COMPARACION_P30", r.stdout)

    def test_par_invalido_o_sin_evidencia_rc2(self):
        for pares in ("aut99", "aut99:abc", "aut99:999", ""):
            with self.subTest(pares):
                self.assertEqual(self._correr(pares).returncode, 2)


if __name__ == "__main__":
    unittest.main()
