"""P40 1.16.0 (M-A6-11, M-A7-05, M-A1-09 y M-A6-04, consolidación del 19-12-2026): se deshace solo eso para comparar con las copias congeladas anteriores.

Quita (1) el paso «Consistencia entre sitio, registro y R2 (M-A6-11)» y las tres líneas que la salida 48 de «Persistir registro sólo después del despliegue» añade
(`P40_REGISTRO_PENDIENTE`, `registro_pendiente=true` y la línea del resumen), que vuelven a la línea única de antes; (2) el `env: INCLUDE_CONGRESO_ANALYTICAL_PREVIEW`
de «Validar sitio candidato completo» (solo si es exactamente ese) y devuelve a su `run:` el `${{ inputs.include_congreso_analytical_preview }}`; (3) la huella del
seccionado leída de `motor/inputs/MANIFEST.sha256` (y la marca `mudanza:vieja` de esa línea), que vuelve a ser el literal de antes; (4) las versiones fijadas de M-A6-04: `pyproj==3.7.2` vuelve a `pyproj` y
`-r operacion/requirements.lock` (capa de secciones del v2) a `geopandas pyogrio`. Tolerante: sobre un documento que no lleva el cambio (una copia congelada
anterior) no hace nada, y deshacer dos veces es lo mismo que una. Que el cambio exista de verdad lo fija `pruebas/tests/test_p10_p40_consolidado.py`.
"""
import copy
import re

PASO_CONSISTENCIA = "Consistencia entre sitio, registro y R2 (M-A6-11)"
PASO_VALIDAR = "Validar sitio candidato completo"
VARIABLE = "INCLUDE_CONGRESO_ANALYTICAL_PREVIEW"
EXPRESION = "${{ inputs.include_congreso_analytical_preview }}"
LINEAS_48 = (
    r'echo "::error::P40_REGISTRO_PENDIENTE: no se pudo persistir el registro de publicaciones; Pages ya sirve esta publicación y main no la tiene. '
    r'La próxima P40 «Solo el sitio» o «Territorios» parará con P40_REGISTRO_RETRASADO \(46\)\."',
    r'echo "registro_pendiente=true" >> "\$GITHUB_OUTPUT"',
    r'echo "- REGISTRO PENDIENTE: Pages desplegó el run \$GITHUB_RUN_ID y el registro de main no lo tiene \(salida 48\); '
    r'R2 no se actualiza \(\\`subir_r2\\` no corre\)\." >> "\$GITHUB_STEP_SUMMARY"',
)
BLOQUE_48 = re.compile(r"(?m)^(?P<sp> *)" + r"\n(?P=sp)".join(LINEAS_48) + r"\n(?P=sp)exit 48;\n")
LINEA_48_ANTES = 'echo "::error::No se pudo persistir el registro de publicaciones."; exit 48;\n'
HUELLA_NUEVA = ("grep -E '^[0-9a-f]{64}  inputs/seccionado_2025\\.zip$' motor/inputs/MANIFEST.sha256 | "
                "sed 's#  inputs/seccionado_2025.zip$#  /tmp/seccionado_2025.zip#' | sha256sum -c - >/dev/null")
HUELLA_ANTES = 'echo "55c9da7e34d3bb3cb725400c35b58e72f4db2ea8321ef91237a89e708d2dbcc4  /tmp/seccionado_2025.zip" | sha256sum -c - >/dev/null'
# M-A6-04: las dos instalaciones que iban sin versión y 1.16.0 fija (`pruebas/tests/test_p40_pip_fijado.py` vigila que sigan fijas).
PIN_NUEVO = "python -m pip install --disable-pip-version-check pyproj==3.7.2 PyYAML==6.0.2"
PIN_ANTES = "python -m pip install --disable-pip-version-check pyproj PyYAML==6.0.2"
SECCIONES_NUEVO = "python -m pip install --disable-pip-version-check -q -r operacion/requirements.lock && python motor/herramientas/generar_secciones_visor.py"
SECCIONES_ANTES = "python -m pip install --disable-pip-version-check -q geopandas pyogrio && python motor/herramientas/generar_secciones_visor.py"
# La clave `inputs/seccionado_2025.zip` es la del manifiesto (relativa a motor/), no una ruta del repositorio: la marca evita que `test_mudanza` la tome por ruta vieja.
MARCA_MUDANZA = " # mudanza:vieja (clave del manifiesto, relativa a motor/)"


def deshacer(doc):
    if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict):
        return doc
    d = copy.deepcopy(doc)
    subir = d["jobs"].get("subir_r2")
    if isinstance(subir, dict) and subir.get("timeout-minutes") == 120:
        subir["timeout-minutes"] = 60  # 1.16.0 sube de 60 a 120 min el tope de la subida a R2 (una completa tardó 71 min el 30-11)
    for job in d["jobs"].values():
        if not isinstance(job, dict) or not isinstance(job.get("steps"), list):
            continue
        job["steps"] = [s for s in job["steps"] if not (isinstance(s, dict) and s.get("name") == PASO_CONSISTENCIA)]
        for s in job["steps"]:
            if not isinstance(s, dict) or not isinstance(s.get("run"), str):
                continue
            if s.get("name") == PASO_VALIDAR and s.get("env") == {VARIABLE: EXPRESION}:
                del s["env"]
                s["run"] = s["run"].replace(f'"${VARIABLE}"', f'"{EXPRESION}"')
            s["run"] = BLOQUE_48.sub(lambda m: m.group("sp") + LINEA_48_ANTES, s["run"]).replace(HUELLA_NUEVA, HUELLA_ANTES).replace(MARCA_MUDANZA, "")
            s["run"] = s["run"].replace(PIN_NUEVO, PIN_ANTES).replace(SECCIONES_NUEVO, SECCIONES_ANTES)
    return d
