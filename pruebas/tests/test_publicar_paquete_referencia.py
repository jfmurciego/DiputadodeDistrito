"""PROYECTO: Diputado de Distrito
PRUEBA: publicar_paquete_referencia (P79): comprueba el bundle antes de publicar, lee la ruta por territorio (y arc-e si falta) y nunca publica en simulación.
VERSIÓN: 1.1.0
CAMBIOS: 1.1.0: lectura de la ruta por territorio de P71 con respaldo en arc-e (simulación 49253115700: FALTA_ORIGEN en nac22).
ANTERIOR: archivo/legacy/tests/test_publicar_paquete_referencia_v1.0.0_20261212.py
FECHA: 2026-12-14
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


def falso_r2(objetos: dict):
    """objetos: clave de R2 → bytes del bundle que lleva dentro el zip."""
    pedidas: list[str] = []

    def bajar(clave: str, destino: Path) -> None:
        pedidas.append(clave)
        if clave not in objetos:
            raise FileNotFoundError(clave)
        with zipfile.ZipFile(destino, "w") as z:
            z.writestr("manifest.json", "{}")
            z.writestr("prepared_sources.zip", objetos[clave])
    bajar.pedidas = pedidas
    return bajar


def raiz_de_prueba(d: Path, shas=None) -> dict:
    """Contratos con package_sha256 de prueba; devuelve territorio → (sha, bundle)."""
    out = {}
    for t in p.REFERENCIA:
        data = f"bundle {t}".encode()
        sha = (shas or {}).get(t) or hashlib.sha256(data).hexdigest()
        y = d / f"motor/territorios/{t}/config/{t}_2025.yaml"
        y.parent.mkdir(parents=True)
        y.write_text(f"x:\n  package_sha256: {sha}\n")
        out[t] = (sha, data)
    return out


class Paquete(unittest.TestCase):
    def test_ok_desde_la_ruta_por_territorio_y_sumas(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            c = raiz_de_prueba(d)
            bajar = falso_r2({p.RUTA_TERRITORIO[t]: data for t, (sha, data) in c.items()})
            filas = p.preparar(d / "w", bajar, root=d)
            self.assertEqual(len(filas), 2)
            self.assertEqual({f["origen_r2"] for f in filas}, set(p.RUTA_TERRITORIO.values()))
            self.assertFalse([k for k in bajar.pedidas if k.startswith("arc-e/")])
            self.assertIn(filas[0]["fichero"], (d / "w/SHA256SUMS").read_text())

    def test_respaldo_en_arc_e_si_falta_la_ruta_por_territorio(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            c = raiz_de_prueba(d)
            filas = p.preparar(d / "w", falso_r2({f"arc-e/paquetes-p10/{sha}.zip": data for sha, data in c.values()}), root=d)
            self.assertTrue(all(f["origen_r2"].startswith("arc-e/") for f in filas))

    def test_bundle_distinto_para(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            raiz_de_prueba(d, {t: "a" * 64 for t in p.REFERENCIA})
            with self.assertRaises(SystemExit) as e:
                p.preparar(d / "w", falso_r2({p.RUTA_TERRITORIO[t]: b"otro" for t in p.REFERENCIA}), root=d)
            self.assertIn("PAQUETE_DISTINTO", str(e.exception))

    def test_falta_origen_nombra_las_dos_rutas(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            raiz_de_prueba(d, {t: "b" * 64 for t in p.REFERENCIA})
            with self.assertRaises(SystemExit) as e:
                p.preparar(d / "w", falso_r2({}), root=d)
            msg = str(e.exception)
            self.assertIn("FALTA_ORIGEN", msg)
            self.assertIn("fuentes/por-territorio/", msg)
            self.assertIn("arc-e/paquetes-p10/", msg)


if __name__ == "__main__":
    unittest.main()
