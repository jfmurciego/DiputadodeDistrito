#!/usr/bin/env python3
"""VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
T-605 (D-243) · Paso de la P40: sube al sitio los datos de calles de «Busca tu distrito».

QUÉ HACE: si `BUSCA_TU_DISTRITO=true` en `visor/v4/mapa/explorar.js` (la bandera), baja el Callejero del Censo Electoral del INE, comprueba su
  sha256 y deja en `<sitio>/datos/calles/` el índice que construye `construir_indice_calles.py`. Con la bandera en false no hace nada.
  Si la bandera está encendida y falta cualquier pieza (ZIP, huella, índice, buscar.js), falla: el sitio no sale con el buscador roto.
LICENCIA: aviso legal del INE; el panel cita «Elaboración propia con datos extraídos del sitio web del INE: www.ine.es» (ATRIBUCION de buscar.js).
Uso: python herramientas/preparar_busca_distrito.py --site /tmp/site-candidate [--zip RUTA]
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import construir_indice_calles as idx  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
EPOCA = "2023-06-30"


def bandera_encendida(raiz: Path = RAIZ) -> bool:
    m = re.search(r"const BUSCA_TU_DISTRITO=(true|false);", (raiz / "visor/v4/mapa/explorar.js").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("BANDERA_NO_ENCONTRADA: explorar.js no declara BUSCA_TU_DISTRITO")
    return m.group(1) == "true"


def descargar(destino: Path, intentos: int = 4) -> None:
    for n in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(idx.URL_ZIP[EPOCA], timeout=300) as r, open(destino, "wb") as f:
                while (b := r.read(1 << 20)):
                    f.write(b)
            return
        except OSError as e:  # red: reintento con espera creciente; la huella la comprueba el constructor
            if n == intentos:
                raise SystemExit(f"CALLEJERO_NO_DESCARGADO: {e}")
            time.sleep(5 * n)


def preparar(site: Path, zip_ruta: Path | None = None, raiz: Path = RAIZ) -> bool:
    if not bandera_encendida(raiz):
        print("Busca tu distrito: bandera apagada, no se sube nada")
        return False
    if not (site / "mapa" / "buscar.js").is_file():
        raise SystemExit("BUSCAR_JS_AUSENTE: el sitio no trae mapa/buscar.js")
    with tempfile.TemporaryDirectory() as tmp:
        z = zip_ruta or Path(tmp) / "caj_esp_072023.zip"
        if zip_ruta is None:
            descargar(z)
        rc = idx.main(["--zip", str(z), "--salida", str(site / "datos" / "calles"), "--raiz", str(raiz)])
    if rc or not (site / "datos" / "calles" / "municipios.json").is_file():
        raise SystemExit("INDICE_CALLES_NO_GENERADO")
    print("Busca tu distrito: datos de calles en", site / "datos" / "calles")
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", required=True, type=Path)
    ap.add_argument("--zip", type=Path, default=None)
    a = ap.parse_args(argv)
    preparar(a.site, a.zip)
    return 0


if __name__ == "__main__":
    sys.exit(main())
