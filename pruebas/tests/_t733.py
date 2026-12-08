"""T-733 (P40 1.13.0): deshace en memoria SOLO el respaldo de R2 del M06 en la descarga de una campaña (`p40_respaldo_r2.py --campana`).

Devuelve el paso al texto de la 1.12.1 (si `gh run download` de la campaña fallaba, «no se pudo descargar para <ns>» sin mirar R2). Sirve a los
tests de equivalencia con copias anteriores (encadenado en `pruebas/tests/_t709.texto`); `pruebas/tests/test_t733_p40_minimo_m06_r2.py` lee el workflow real.
Idempotente: un texto que ya no lleva lo nuevo queda igual.
"""
from __future__ import annotations

# Con la sangría del `run:` ya quitada (10 espacios), como llega tras cargar el YAML.
NUEVO = r'''  modo_campana=campana
  if ! gh run download "$run" "${pats[@]}" --dir "$root"; then
    # T-733: el M06 de la campaña caducó en Actions: el mínimo de R2 (ddd-minimo-<run>-M06-<ns>: sha256 del índice, MANIFEST_MINIMO y
    # digest del manifiesto en git) con la misma lista_completa; solo el mapa. Si no cuadra, PARADA P40_PRODUCTO_CADUCADO.
    rm -rf "$root"; mkdir -p "$root"; respaldo_rc=0
    python motor/herramientas/p40_respaldo_r2.py "$run" "$root" --campana "$ns" > ".ddd-publication/descargas/$k.r2" 2>&1 || respaldo_rc=$?
    cat ".ddd-publication/descargas/$k.r2"
    if (( respaldo_rc == 44 )); then
      sed -n 's/^.*::error::\(P40_PRODUCTO_CADUCADO\)/\1/p' ".ddd-publication/descargas/$k.r2" | sed -n 1p > ".ddd-publication/descargas/$k.fallo"; exit 1
    elif (( respaldo_rc != 0 )); then
      echo "el run $run no se pudo descargar para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1
    fi
    modo_campana=campana+r2
  fi
'''
VIEJO = r'''  if ! gh run download "$run" "${pats[@]}" --dir "$root"; then
    echo "el run $run no se pudo descargar para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1
  fi
'''
MODO_NUEVO = 'modo=$modo_campana segundos='
MODO_VIEJO = 'modo=campana segundos='


def texto(t: str) -> str:
    return t.replace(NUEVO, VIEJO).replace(MODO_NUEVO, MODO_VIEJO)


def deshacer(o):
    if isinstance(o, dict):
        return {k: deshacer(v) for k, v in o.items()}
    if isinstance(o, list):
        return [deshacer(v) for v in o]
    return texto(o) if isinstance(o, str) else o
