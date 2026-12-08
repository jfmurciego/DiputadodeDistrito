"""T-709 (P40 1.12.0): deshace en memoria SOLO el respaldo de R2 de la descarga completa (`motor/herramientas/p40_respaldo_r2.py`).

Devuelve el paso al texto de la 1.11.1 (la descarga completa fallida salía con «no se pudo descargar» sin mirar R2). Sirve a los tests de
equivalencia con copias anteriores; `pruebas/tests/test_t709_p40_respaldo_r2.py` lee el workflow real, sin deshacer nada.
Idempotente: un texto que ya no lleva lo nuevo queda igual.
"""
from __future__ import annotations

# Con la sangría del `run:` ya quitada (10 espacios), como llega tras cargar el YAML.
NUEVO = r'''  if ! gh run download "$run" --pattern 'ddd-*' --dir "$root"; then
    # T-709: run caducado en Actions: el producto archivado en R2 (ddd-minimo-<run>-M08, sha256 verificado) o PARADA P40_PRODUCTO_CADUCADO.
    rm -rf "$root"; mkdir -p "$root"; respaldo_rc=0
    python motor/herramientas/p40_respaldo_r2.py "$run" "$root" > ".ddd-publication/descargas/$run.r2" 2>&1 || respaldo_rc=$?
    cat ".ddd-publication/descargas/$run.r2"
    if (( respaldo_rc != 0 )); then
      if (( respaldo_rc == 44 )); then sed -n 's/^.*::error::\(P40_PRODUCTO_CADUCADO\)/\1/p' ".ddd-publication/descargas/$run.r2" | sed -n 1p > ".ddd-publication/descargas/$run.fallo"
      else echo "el run $run no se pudo descargar" > ".ddd-publication/descargas/$run.fallo"; fi
      exit 1
    fi
    modo=r2; estado_usado=R2
    # Una sola lista (lista_completa: lo que leen los pasos siguientes), la misma que con Actions: si el paquete de R2 no la cumple, el territorio PARA.
    lista_completa || { echo "P40_PRODUCTO_CADUCADO: $(python motor/herramientas/p40_respaldo_r2.py --territorio "$run"): el run $run caducó en Actions y el paquete de R2 no trae lo que leen los pasos siguientes (estado, manifiesto, contigüidad y producto); no se elige otro run" > ".ddd-publication/descargas/$run.fallo"; exit 1; }
  fi
  if [[ "$modo" != r2 ]] && ! lista_completa; then'''
VIEJO = r'''  gh run download "$run" --pattern 'ddd-*' --dir "$root" || { echo "el run $run no se pudo descargar" > ".ddd-publication/descargas/$run.fallo"; exit 1; }
  if ! lista_completa; then'''
NOMBRES = ("P40 Publicación",)


# Decisión del Planificador (03-12): una sola `lista_completa`, la de lo que leen los pasos siguientes (`decision.json` solo si el estado no trae `params`).
LISTA_NUEVA = "completa production_status.json && completa manifest.json && completa '*_contiguedad_geometrica.json' && { completa decision.json || params_en_estado; } \\"
PARAMS_NUEVO = r'''# production_metadata lee `params` de production_status.json o, si falta, de decision.json: basta una de las dos fuentes.
params_en_estado() { local f; f="$(find "$root" -name production_status.json -print -quit)"; [[ -n "$f" ]] && jq -e '.params // empty' "$f" > /dev/null; }
'''
LISTA_VIEJA = "completa production_status.json && completa decision.json && completa manifest.json && completa '*_contiguedad_geometrica.json' \\"


def texto(t: str) -> str:
    from tests import _t598b  # T-598b (P40 1.14.0), la más reciente: su cambio de la descarga de una campaña se deshace primero
    t = _t598b.texto_p40(t)
    from tests import _t733  # T-733 (P40 1.13.0), posterior: su respaldo del M06 de campaña se deshace antes
    t = _t733.texto(t)
    return t.replace(NUEVO, VIEJO).replace(LISTA_NUEVA, LISTA_VIEJA).replace(PARAMS_NUEVO, "")


def deshacer(o):
    """Recorre un documento YAML ya cargado y deshace el literal en todas sus cadenas."""
    if isinstance(o, dict):
        return {k: deshacer(v) for k, v in o.items()}
    if isinstance(o, list):
        return [deshacer(v) for v in o]
    return texto(o) if isinstance(o, str) else o
