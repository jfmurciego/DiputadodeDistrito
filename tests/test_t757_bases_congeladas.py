# -*- coding: utf-8 -*-
"""Bases congeladas de los contratos de época (T-757): la época no depende del fichero vivo de territorios/.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Puerta de bases congeladas
FECHA: 2026-12-07
ESTADO: candidato
CAMBIOS: fichero nuevo.
MOTIVO: T-757 (propietario, 07-12, opción A): el cierre de campaña 47056274691 reescribió los contratos vivos y la cadena caía con
  CONTRATO_BASE_HUELLA_DISTINTA. Cada contrato de época apunta a una copia exacta de su base original (sacada del historial de git por sha256)
  en configuracion/historico_epoca/bases_congeladas/. Una copia que no coincida con su sha falla aquí; el control de materializar sigue vivo.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
MOTOR = ROOT / "motor"
DIR = "configuracion/historico_epoca"  # lógica: física bajo motor/ (D-295)
CONTRATOS = sorted((MOTOR / DIR).glob("contrato_*.json"))
# Dato independiente: sha256 de la base original de nac22 (la del contrato fijado antes del cierre 47056274691).
SHA_NAC22 = "ea01c1ca5d5d43625bc9f20f0b8c358f075b7bc8c064dde860052fb667863ac1"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class BasesCongeladas(unittest.TestCase):
    def test_cinco_contratos_52_rutas_congeladas(self):
        self.assertEqual(len(CONTRATOS), 5)
        usadas = set()
        for f in CONTRATOS:
            c = json.loads(f.read_text(encoding="utf-8"))
            self.assertIn("opción A", c["base_congelada"], f.name)
            self.assertEqual(len(c["provincias"]), 52, f.name)
            for k, p in c["provincias"].items():
                b = p["contrato_base"]
                self.assertTrue(b["ruta"].startswith(f"{DIR}/bases_congeladas/"), f"{f.name} {k}: {b['ruta']}")
                self.assertEqual(_sha(MOTOR / b["ruta"]), b["sha256"], f"{f.name} {k}: copia congelada distinta de su sha256")
                usadas.add(b["ruta"])
        self.assertEqual(len(usadas), 52)
        self.assertEqual(usadas, {p.relative_to(MOTOR).as_posix() for p in (MOTOR / DIR / "bases_congeladas").glob("*.yaml")})

    def test_misma_base_en_los_cinco_contratos_y_dato_nac22(self):
        shas = {json.loads(f.read_text(encoding="utf-8"))["provincias"]["22"]["contrato_base"]["sha256"] for f in CONTRATOS}
        self.assertEqual(shas, {SHA_NAC22})

    def test_control_negativo_copia_alterada_falla(self):
        import contrato_historico_epoca as ce
        origen = MOTOR / DIR / "contrato_2019_11.json"
        c = json.loads(origen.read_text(encoding="utf-8"))
        cpro, p = next((k, p) for k, p in c["provincias"].items() if p["estado"] == "LISTA")
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            dst = root / "motor" / p["contrato_base"]["ruta"]
            dst.parent.mkdir(parents=True)
            shutil.copy(MOTOR / p["contrato_base"]["ruta"], dst)
            dst.write_bytes(dst.read_bytes() + b"# alterada\n")
            with self.assertRaises(ce.ErrorContrato) as cm:
                ce.materializar("2019-11", p["territorio"], root / "fuentes", root=root, contrato=origen)
            self.assertIn("CONTRATO_BASE_HUELLA_DISTINTA", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
