#!/usr/bin/env python3
"""VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 (T-605; revisión D-233 incluida): el ZIP ya no se baja de www.ine.es en cada P40: se espeja UNA vez en R2 (`motor/orchestracion/fuentes_r2.json`, entrada
  `caj_esp_072023.zip`, sha256 fijado) y la P40 lo toma de R2 con `fuente_r2.bajar` (que comprueba la huella). Si cualquier pieza falla (sin espejo, sin
  credenciales, huella distinta, índice no generado) el paso DEGRADA: apaga la bandera en el `explorar.js` del sitio, quita `datos/calles/`, avisa con
  `::warning::` y no bloquea la publicación. `--estricto` (pruebas y diagnóstico en local) devuelve el error en vez de degradar.
T-605 (D-243) · Paso de la P40: sube al sitio los datos de calles de «Busca tu distrito».

QUÉ HACE: si `BUSCA_TU_DISTRITO=true` en `web/visor/v4/mapa/explorar.js` (la bandera), toma de R2 el Callejero del Censo Electoral del INE (espejo, sha256
  comprobado) y deja en `<sitio>/datos/calles/` el índice que construye `construir_indice_calles.py`. Con la bandera en false no hace nada.
  Los datos de `datos/` los sube después «Datos de la web en R2 (T-430)» al bucket web, como el resto.
LICENCIA: aviso legal del INE; el panel cita «Elaboración propia con datos extraídos del sitio web del INE: www.ine.es» (ATRIBUCION de buscar.js).
Uso: python motor/herramientas/preparar_busca_distrito.py --site /tmp/site-candidate [--zip RUTA] [--estricto]
"""
from __future__ import annotations

import argparse
import re
import sys
import shutil
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import construir_indice_calles as idx  # noqa: E402
import fuente_r2  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
NOMBRE_ZIP = "caj_esp_072023.zip"


def bandera_encendida(raiz: Path = RAIZ) -> bool:
    m = re.search(r"const BUSCA_TU_DISTRITO=(true|false);", (raiz / "web/visor/v4/mapa/explorar.js").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("BANDERA_NO_ENCONTRADA: explorar.js no declara BUSCA_TU_DISTRITO")
    return m.group(1) == "true"


def bajar_de_r2(destino: Path) -> None:
    rc = fuente_r2.bajar(NOMBRE_ZIP, destino)
    if rc:
        raise SystemExit(f"CALLEJERO_NO_DISPONIBLE_EN_R2: fuente_r2 rc={rc}")


def apagar_en_sitio(site: Path) -> None:
    """Degradación: el sitio sale con la bandera en false (el desplegable no se crea) y sin datos de calles."""
    shutil.rmtree(site / "datos" / "calles", ignore_errors=True)
    js = site / "mapa" / "explorar.js"
    t = js.read_text(encoding="utf-8")
    if "const BUSCA_TU_DISTRITO=true;" not in t:
        raise SystemExit("BANDERA_NO_APAGABLE: el explorar.js del sitio no trae la bandera encendida")
    js.write_text(t.replace("const BUSCA_TU_DISTRITO=true;", "const BUSCA_TU_DISTRITO=false;", 1), encoding="utf-8")


def _construir(site: Path, zip_ruta: Path | None, raiz: Path) -> None:
    if not (site / "mapa" / "buscar.js").is_file():
        raise SystemExit("BUSCAR_JS_AUSENTE: el sitio no trae mapa/buscar.js")
    with tempfile.TemporaryDirectory() as tmp:
        z = zip_ruta or Path(tmp) / NOMBRE_ZIP
        if zip_ruta is None:
            bajar_de_r2(z)
        rc = idx.main(["--zip", str(z), "--salida", str(site / "datos" / "calles"), "--raiz", str(raiz)])
    if rc or not (site / "datos" / "calles" / "municipios.json").is_file():
        raise SystemExit("INDICE_CALLES_NO_GENERADO")


def preparar(site: Path, zip_ruta: Path | None = None, raiz: Path = RAIZ, estricto: bool = False) -> bool:
    """True si el sitio sale con el buscador y sus datos; False si la bandera está apagada o el paso degradó (T-605: no bloquea la publicación)."""
    if not bandera_encendida(raiz):
        print("Busca tu distrito: bandera apagada, no se sube nada")
        return False
    try:
        _construir(site, zip_ruta, raiz)
    except (SystemExit, Exception) as e:  # noqa: BLE001 - degradar: la publicación sigue sin el buscador
        if estricto:
            raise
        apagar_en_sitio(site)
        print(f"::warning::Busca tu distrito apagado en esta publicación: {e}")
        return False
    print("Busca tu distrito: datos de calles en", site / "datos" / "calles")
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", required=True, type=Path)
    ap.add_argument("--zip", type=Path, default=None)
    ap.add_argument("--estricto", action="store_true", help="falla en vez de degradar")
    a = ap.parse_args(argv)
    preparar(a.site, a.zip, estricto=a.estricto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
