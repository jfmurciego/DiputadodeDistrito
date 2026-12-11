#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test de regresión T-502 — Deslinde en Sevilla (nac41, K=16) debe alcanzar el óptimo D8 demostrado
VERSIÓN: 1.2.0
FECHA: 2026-12-11
ANTERIOR: git (1.1.0 en T-503)
CAMBIOS: 1.2.0 — (T-790) el óptimo depende de la población de las entradas: 9 partidas con 2025 (contrato vigente) y
  6 con 2023 (T-466). El año sale de ENTRADAS.json (nombre del contrato, `nac41_<año>.yaml`) o de DDD_T502_ANIO.
  1.1.0 — (T-503) activado: sin DDD_T502_ACTIVO; el exacto se aplica por tamaño (Deslinde 1.2) y da 6.
  1.0.0 — desactivado salvo DDD_T502_ACTIVO=1.
MOTIVO: el piloto del banco (T-466, #1025) demostró con CP-SAT (optimo_d8.py, 5 etapas OPTIMAL) que en Sevilla hay un
  plan válido con 6 demarcaciones partidas; el ganador de Deslinde parte 8. Causa (T-502): el candidato exacto no se
  aplica con K > 4 (exacto.K_MAX) y el exhaustivo no se intenta (cota de nodos > presupuesto), así que solo compiten
  las cadenas, que no bajan de 8.
Por qué 9 con 2025 (T-790): cambia el dato, no el criterio. Regla del contrato: techo 115 % y un municipio que cabe
  bajo el techo no se divide. Dos Hermanas (INE 65034): 2023, 138.991 ≤ techo 140.831, indivisible y obliga a un
  distrito al +13,497 % (el desvío de T-466); 2025, 142.463 > techo 142.145, pasa a divisible (112 átomos, no 111).
  El exceso sobre el 8 % (etapa anterior a las partidas en D8) baja entonces a 0 y eso cuesta 3 partidas: CP-SAT
  da 9 con la etapa de partidas OPTIMAL (T-523, documentacion/ESTUDIOS/T523_COTA_CERTIFICADO/resultados/nac41_cpsat.json).
  PENDIENTE: el 9 no tiene aún certificado de un segundo resolutor (HiGHS no cerró en 25 min; cota combinatoria 5).
Necesita las entradas de la batería
  de Sevilla (no están en git): DDD_BATERIA_OUT=<carpeta> con <carpeta>/entradas/nac41, generadas con
  `python motor/herramientas/bateria_motor.py entradas --desde-fuente --seccionado shapefile --out <carpeta> nac41`.
Valores esperados: literales de los estudios, no recalculados: fuera 0 y demarcaciones partidas 9 (2025, T-523) o
  6 (2023, archivo/docs/ESTUDIOS/T465_BANCO_PILOTO/resultados/exacto/nac41.json).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BATERIA = os.environ.get("DDD_BATERIA_OUT")
OPTIMO_FUERA = 0
# Año de población de las entradas → partidas del óptimo D8 (CP-SAT, etapa OPTIMAL).
OPTIMO_PARTIDAS = {2025: 9, 2023: 6}


def anio_entradas(carpeta: Path) -> int | None:
    """Año de población de las entradas: DDD_T502_ANIO o el del contrato en ENTRADAS.json (`nac41_<año>.yaml`)."""
    if os.environ.get("DDD_T502_ANIO"):
        return int(os.environ["DDD_T502_ANIO"])
    f = carpeta / "ENTRADAS.json"
    if not f.is_file():
        return None
    contrato = ((json.loads(f.read_text(encoding="utf-8")).get("identidad_contrato") or {}).get("contrato") or "")
    m = re.search(r"nac41_(\d{4})\.ya?ml$", contrato)
    return int(m.group(1)) if m else None


class AnioDeLasEntradas(unittest.TestCase):
    def test_lee_el_anio_del_contrato(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "ENTRADAS.json").write_text(json.dumps(
                {"identidad_contrato": {"contrato": "territorios/nac41/config/nac41_2025.yaml"}}), encoding="utf-8")
            viejo = os.environ.pop("DDD_T502_ANIO", None)
            try:
                self.assertEqual(anio_entradas(d), 2025)
            finally:
                if viejo is not None:
                    os.environ["DDD_T502_ANIO"] = viejo

    def test_sin_entradas_no_hay_anio(self):
        with tempfile.TemporaryDirectory() as tmp:
            if not os.environ.get("DDD_T502_ANIO"):
                self.assertIsNone(anio_entradas(Path(tmp)))


class SevillaAlcanzaElOptimo(unittest.TestCase):
    def test_ganador_alcanza_el_optimo_de_partidas(self):
        if not BATERIA or not (Path(BATERIA) / "entradas" / "nac41").is_dir():
            self.skipTest("faltan las entradas de la batería de nac41 (DDD_BATERIA_OUT)")
        anio = anio_entradas(Path(BATERIA) / "entradas" / "nac41")
        if anio not in OPTIMO_PARTIDAS:
            self.skipTest(f"sin óptimo de referencia para la población {anio} (hay {sorted(OPTIMO_PARTIDAS)}; DDD_T502_ANIO)")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "entradas").symlink_to(Path(BATERIA).resolve() / "entradas")
            env = {**os.environ, "PYTHONHASHSEED": "0"}
            r = subprocess.run([sys.executable, "-m", "ddd_motor2.competir", "--out", str(out), "nac41"],
                               cwd=ROOT, env=env, capture_output=True, text=True, timeout=1800)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            comp = json.loads((out / "competicion" / "nac41" / "COMPETICION.json").read_text(encoding="utf-8"))
        gan = next(c for c in comp["candidatos"] if c["id"] == comp["ganador"])
        clave = gan["clave_naturalidad"]
        self.assertEqual(clave[0], OPTIMO_FUERA)
        self.assertEqual(clave[2], OPTIMO_PARTIDAS[anio],
                         f"población {anio}: ganador {comp['ganador']} parte {clave[2]} demarcaciones")


if __name__ == "__main__":
    unittest.main()
