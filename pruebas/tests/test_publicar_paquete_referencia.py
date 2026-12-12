"""PROYECTO: Diputado de Distrito
PRUEBA: publicar_paquete_referencia (P79): comprueba el bundle antes de publicar y nunca publica en simulación.
VERSIÓN: 1.0.0
FECHA: 2026-12-12
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import publicar_paquete_referencia as p  # noqa: E402


def falso_r2(contenidos):
    def bajar(clave: str, destino: Path) -> None:
        sha = Path(clave).stem
        if sha not in contenidos:
            raise FileNotFoundError(clave)
        with zipfile.ZipFile(destino, "w") as z:
            z.writestr("manifest.json", "{}")
            z.writestr("prepared_sources.zip", contenidos[sha])
    return bajar


class Paquete(unittest.TestCase):
    def test_ok_y_sumas(self):
        shas = {t: p.package_sha256(t) for t in p.REFERENCIA}
        # un bundle cuyo sha256 sea el del contrato no se puede fabricar: se simula con una raíz de prueba
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            cont = {}
            for t in p.REFERENCIA:
                data = f"bundle {t}".encode()
                sha = hashlib.sha256(data).hexdigest()
                y = d / f"motor/territorios/{t}/config/{t}_2025.yaml"
                y.parent.mkdir(parents=True)
                y.write_text(f"x:\n  package_sha256: {sha}\n")
                cont[sha] = data
            filas = p.preparar(d / "w", falso_r2(cont), root=d)
            self.assertEqual(len(filas), 2)
            self.assertIn(filas[0]["fichero"], (d / "w/SHA256SUMS").read_text())
        self.assertTrue(all(len(s) == 64 for s in shas.values()))

    def test_bundle_distinto_para(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for t in p.REFERENCIA:
                y = d / f"motor/territorios/{t}/config/{t}_2025.yaml"
                y.parent.mkdir(parents=True)
                y.write_text("x:\n  package_sha256: " + "a" * 64 + "\n")
            with self.assertRaises(SystemExit) as e:
                p.preparar(d / "w", falso_r2({"a" * 64: b"otro"}), root=d)
            self.assertIn("PAQUETE_DISTINTO", str(e.exception))

    def test_falta_origen(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for t in p.REFERENCIA:
                y = d / f"motor/territorios/{t}/config/{t}_2025.yaml"
                y.parent.mkdir(parents=True)
                y.write_text("x:\n  package_sha256: " + "b" * 64 + "\n")
            with self.assertRaises(SystemExit) as e:
                p.preparar(d / "w", falso_r2({}), root=d)
            self.assertIn("FALTA_ORIGEN", str(e.exception))


if __name__ == "__main__":
    unittest.main()
