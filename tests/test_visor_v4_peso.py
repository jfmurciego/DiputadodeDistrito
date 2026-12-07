"""V4 · techo de peso del mapa (T-537, F-8 de T-509; D-192).

VERSIÓN: 1.0.0 · FECHA: 2026-11-28 · ESTADO: candidato · ANTERIOR: (ninguna)
CAMBIOS: 1.0.0: el peso comprimido de lo que carga `mapa/` al abrirse (HTML, CSS y JS que enlaza, MapLibre y los tres JSON del mapa) no puede
  superar TECHO_BYTES. El techo solo baja: al recortar peso se baja la constante; subirla exige decisión del propietario (D-192: la carga ligera
  del mapa llega con la web nueva). Los datos de la doble vuelta y el índice se piden después y no cuentan aquí.
  Esperado: literal (bytes medidos el 28-11 con zlib nivel 9 sobre main); el contador es otro código que el visor.
"""
import re
import unittest
import zlib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MAPA = RAIZ / "web/visor/v4/mapa"
# Medido el 28-11 con T-537: 465.737 B. Techo: + 4 KB de holgura (añadir 30 KB al JS propio lo rompe).
TECHO_BYTES = 470_000
DATOS_DEL_MAPA = ["../v2/datos/provincias.json", "../v2/datos/comunidades.json", "puntos_v5_2023.json"]


def en_disco(ref: str) -> Path:
    """`../v2/…` es web/visor/v2 (se monta junto a v4 al construir el sitio); lo demás es relativo a web/visor/v4/mapa."""
    return RAIZ / "web/visor/v2" / ref[len("../v2/"):] if ref.startswith("../v2/") else (MAPA / ref).resolve()


def recursos():
    html = (MAPA / "index.html").read_text(encoding="utf-8")
    refs = [r for r in re.findall(r'<(?:script|link)[^>]*(?:src|href)="([^"#?]+\.(?:js|css))"', html) if not r.startswith("http")]
    return ["index.html"] + refs + DATOS_DEL_MAPA


def peso(refs, extra=None):
    """Bytes comprimidos de `refs`; `extra` = {ref: bytes} añade contenido a un fichero (para simular crecimiento)."""
    extra = extra or {}
    return sum(len(zlib.compress(en_disco(r).read_bytes() + extra.get(r, b""), 9)) for r in refs)


class PesoDelMapa(unittest.TestCase):
    def test_recursos_conocidos_existen(self):
        refs = recursos()
        for esperado in ("explorar.js", "dv.js", "puntos.js", "explorar.css", "../v2/vendor/maplibre-gl/5.7.0/maplibre-gl.js"):
            self.assertIn(esperado, refs)
        for r in refs:
            self.assertTrue(en_disco(r).is_file(), r)

    def test_peso_comprimido_bajo_el_techo(self):
        total = peso(recursos())
        self.assertLessEqual(total, TECHO_BYTES, f"el mapa pesa {total} B comprimidos y el techo es {TECHO_BYTES} B (+{total - TECHO_BYTES}); "
                             "recorta peso: el techo solo baja (D-192)")

    def test_30_kb_de_mas_en_explorar_js_dejan_la_prueba_en_rojo(self):
        """Añadir 30 KB (sin comprimir mejor que ruido) a explorar.js supera el techo: es lo que haría fallar la prueba anterior."""
        import os
        total = peso(recursos(), {"explorar.js": b"/*" + os.urandom(15 * 1024).hex().encode() + b"*/"})  # 30 KB de texto hexadecimal
        self.assertGreater(total, TECHO_BYTES)


if __name__ == "__main__":
    unittest.main()
