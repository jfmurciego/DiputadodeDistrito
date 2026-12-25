"""M-A1-09, mitad de ESTADO VIVO: `motor/orchestracion/fuentes_r2.json` repite las huellas y los bytes de los dos ZIP nacionales del INE.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
MOTIVO: `fuentes_r2.json` es estado que reescriben los robots (P10, P40), no una fixture: una prueba bloqueante que lo lea pone `main` en rojo cuando
  un robot lo toca sin pasar la suite (guardián `test_sin_reloj_ni_estado_vivo`, auditoría M-A7-03). Estas dos comprobaciones salieron de
  `test_arbol_fuentes_unico_origen` en la revisión de M-A1-09; allí siguen las que no leen estado vivo (manifiesto único contra el paso de P40, el
  manifiesto congelado de Aragón y el contrato de Castilla y León).
CÓMO SE EJECUTA: solo con DDD_ESTADO_VIVO=1, hoy a mano: `DDD_ESTADO_VIVO=1 python -m unittest tests.test_arbol_fuentes_unico_origen_vivo`. Ningún job
  de CI lo exporta todavía: el cableado en el job `estado_vivo` y la nocturna de `p90-automatico.yml` (ruta protegida) está propuesto en
  `PROPUESTA_p90_estado_vivo.diff`. Sin la variable se salta con motivo (declarado en skips_declarados.json); NO está desactivado.
  La segunda prueba además necesita `motor/inputs/partes/` (la imagen de CI lo excluye): sin ellas se salta con su motivo.
No cambia ningún criterio del motor; solo lee. Sin red.
"""
import hashlib
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTES = ROOT / "motor/inputs/partes"
MANIFIESTO = ROOT / "motor/inputs/MANIFEST.sha256"
FUENTES_R2 = ROOT / "motor/orchestracion/fuentes_r2.json"
ZIP_PARTES = {"seccionado_2025.zip": 3, "65034.csv.zip": 4}  # ZIP -> número de partes (los mismos de `test_arbol_fuentes_unico_origen`)
HEX64 = re.compile(r"[0-9a-f]{64}")


def leer_manifiesto(ruta: Path) -> dict:
    """«<sha256>  <ruta>» -> {ruta: sha256} (misma lectura que `test_arbol_fuentes_unico_origen.leer_manifiesto`)."""
    filas = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        trozos = linea.split(None, 1)
        if len(trozos) == 2 and HEX64.fullmatch(trozos[0]):
            filas[trozos[1].strip().lstrip("*")] = trozos[0]
    return filas


@unittest.skipUnless(os.environ.get("DDD_ESTADO_VIVO") == "1", "estado vivo: solo con DDD_ESTADO_VIVO=1 (el cableado en el workflow está propuesto y aún no aplicado)")
class FuentesR2VivoFrenteAlManifiesto(unittest.TestCase):
    def fuentes(self) -> dict:
        return json.loads(FUENTES_R2.read_text(encoding="utf-8"))["fuentes"]

    def test_fuentes_r2_repite_las_huellas_de_los_dos_zip(self):
        fuentes = self.fuentes()
        manifiesto = leer_manifiesto(MANIFIESTO)
        for nombre in ZIP_PARTES:
            self.assertEqual(manifiesto[f"inputs/{nombre}"], fuentes[nombre]["sha256"], nombre)

    def test_fuentes_r2_suma_de_bytes_igual_a_la_de_las_partes(self):
        if not (PARTES / "MANIFEST_PARTES.sha256").is_file():
            self.skipTest("sin motor/inputs/partes: la imagen de CI lo excluye; corre en local")
        nombres_de_las_partes = leer_manifiesto(PARTES / "MANIFEST_PARTES.sha256")
        fuentes = self.fuentes()
        for zip_ in ZIP_PARTES:
            partes = sorted(n for n in nombres_de_las_partes if n.startswith(zip_ + ".part"))
            self.assertEqual([f"{zip_}.part{i:02d}" for i in range(ZIP_PARTES[zip_])], partes, "partes contiguas desde 00")
            self.assertEqual(sum((PARTES / n).stat().st_size for n in partes), fuentes[zip_]["bytes"], zip_)


if __name__ == "__main__":
    unittest.main()
