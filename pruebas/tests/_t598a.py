"""T-598a (P40 1.10.0, P50 1.4.0, P70 1.2.0, P80 1.2.0): se deshace solo el paso de subida a R2 para comparar con las copias congeladas.

Los pasos `producto_ci_r2.py` vuelven a ser los `actions/upload-artifact` / `actions/download-artifact` de antes (mismos nombres, rutas y
retención). Idempotente y sin efecto en un documento que ya los lleva. Lo usan los tests de equivalencia con versiones previas;
`pruebas/tests/test_t598a_sin_artefactos_r2.py` lee los workflows reales, sin deshacer nada.
"""
import copy

import yaml

UP = "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2"
DN = "actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2"

# (workflow, job, nombre del paso nuevo) -> pasos de Actions anteriores (texto YAML de una lista)
ANTES = {
    ("p80-verificacion-motor", "bateria", "Guardar el producto en R2"): f"""
- uses: {UP}
  if: always()
  with:
    name: bateria-motor-${{{{ github.run_id }}}}
    path: |
      bateria/MATRIZ.*
      bateria/entradas/*/ENTRADAS.json
      bateria/motor/*/*/RESULTADO.json
      bateria/motor/*/*/VALIDACION.json
    retention-days: 14
""",
    ("p80-verificacion-motor", "competicion", "Guardar la competición en R2"): f"""
- uses: {UP}
  if: always()
  with:
    name: bateria-motor2-${{{{ github.run_id }}}}-${{{{ matrix.t }}}}
    path: |
      bateria/competicion/${{{{ matrix.t }}}}
      bateria/entradas/${{{{ matrix.t }}}}/ENTRADAS.json
    retention-days: 14
""",
    ("p80-verificacion-motor", "aceptacion", "Recibir las competiciones desde R2"): f"""
- uses: {DN}
  with:
    pattern: bateria-motor2-${{{{ github.run_id }}}}-*
    path: bateria
    merge-multiple: true
""",
    ("p80-verificacion-motor", "aceptacion", "Guardar la aceptación en R2"): f"""
- uses: {UP}
  if: always()
  with:
    name: bateria-motor2-${{{{ github.run_id }}}}-aceptacion
    path: |
      bateria/ACEPTACION.*
      bateria/competicion/RESUMEN.*
    retention-days: 30
""",
    ("p50-publicacion-academica", "resolver", "Guardar el plan en R2"): f"""
- uses: {UP}
  with:
    name: p50-plan
    path: plan.json
""",
    ("p50-publicacion-academica", "publicar", "Recibir el plan desde R2"): f"""
- uses: {DN}
  with:
    name: p50-plan
    github-token: ${{{{ github.token }}}}
""",
    ("p50-publicacion-academica", "publicar", "Guardar el lote de prueba en R2 (sin Release)"): f"""
- name: Guardar el lote de prueba (sin Release)
  if: ${{{{ inputs.destino == 'prueba' }}}}
  uses: {UP}
  with:
    name: p50-lote-prueba
    path: |
      salida/ddd-*-v*.tar.gz
      salida/SHA256SUMS
      salida/MAPAS.json
    retention-days: 7
""",
    ("p50-publicacion-academica", "zenodo", "Lote de prueba de este run (sin Release), desde R2"): f"""
- name: Lote de prueba de este run (sin Release)
  if: ${{{{ needs.resolver.outputs.modo == 'nueva' && inputs.destino == 'prueba' }}}}
  uses: {DN}
  with:
    name: p50-lote-prueba
    path: lote
""",
    ("p40-publicacion", "publicar", "Publicar evidencia (en R2)"): f"""
- name: Publicar evidencia
  if: always()
  uses: {UP}
  with:
    name: ddd-publication-${{{{ github.run_id }}}}
    path: .ddd-publication
    include-hidden-files: true
    if-no-files-found: error
    retention-days: 30
""",
    ("p70-archivo", "archivar_p10", "Guardar el informe del paquete P10 en R2"): f"""
- uses: {UP}
  if: always()
  with:
    name: p70-paquete-p10-${{{{ github.run_id }}}}
    path: bateria/ARCHIVO_PAQUETES_P10.json
    retention-days: 30
""",
    ("p70-archivo", "podar", "Conservar informe y manifiesto en R2"): f"""
- name: Conservar informe y manifiesto como artefacto
  if: ${{{{ always() && !inputs.simular }}}}
  uses: {UP}
  with:
    name: poda-r2-informe-${{{{ github.run_id }}}}
    path: |
      archivo/docs/ESTUDIOS/T145_PODA_R2/informes/
      motor/orchestracion/archivo_r2.json
    if-no-files-found: warn
    retention-days: 90
""",
    ("p70-archivo", "listar", "Conservar el JSON de duplicados en R2"): f"""
- name: Conservar el JSON de duplicados
  if: ${{{{ always() }}}}
  uses: {UP}
  with:
    name: p74-duplicados-${{{{ github.run_id }}}}
    path: salida_p74/duplicados_r2.json
    if-no-files-found: warn
    retention-days: 30
""",
    ("p70-archivo", "listar", "Conservar el inventario de R2 en R2"): f"""
- name: Conservar el inventario de R2
  if: ${{{{ always() }}}}
  uses: {UP}
  with:
    name: p74-inventario-${{{{ github.run_id }}}}
    path: salida_p74/inventario_r2.csv
    if-no-files-found: warn
    retention-days: 30
""",
    ("p70-archivo", "doble_vuelta_r2", "Conservar el informe en R2"): f"""
- name: Conservar el informe
  if: ${{{{ always() }}}}
  uses: {UP}
  with:
    name: p75-informe-${{{{ github.run_id }}}}
    path: salida_p75/INFORME.json
    if-no-files-found: ignore
    retention-days: 14
""",
}
MENSAJE_NUEVO = "del producto poda-r2-informe en R2 (ci-productos/p70/$GITHUB_RUN_ID/poda-r2-informe.tar.gz; mira PRODUCTO_R2 en el log)."
MENSAJE_ANTES = "del artefacto poda-r2-informe-$GITHUB_RUN_ID."
_PASOS = {k: yaml.safe_load(v)[0] for k, v in ANTES.items()}


def deshacer_job(nombre, job_nombre, job):
    j = copy.deepcopy(job)
    if "steps" not in j:
        return j
    j["steps"] = [_PASOS[(nombre, job_nombre, p.get("name"))] if (nombre, job_nombre, p.get("name")) in _PASOS else p
                  for p in j["steps"]]
    for p in j["steps"]:
        if "run" in p:
            p["run"] = p["run"].replace(MENSAJE_NUEVO, MENSAJE_ANTES)
    return j


def deshacer(nombre, doc):
    """`doc` = el YAML cargado del workflow `nombre` (sin .yml); devuelve el de antes de T-598a."""
    from tests import _t598b  # T-598b (P40 1.12.0), posterior: se deshace antes
    doc = _t598b.deshacer(nombre, doc)
    if not any(k[0] == nombre for k in ANTES):
        return doc
    d = copy.deepcopy(doc)
    for jn, job in list((d.get("jobs") or {}).items()):
        d["jobs"][jn] = deshacer_job(nombre, jn, job)
    return d


NOMBRES = {"P40 Publicación": "p40-publicacion", "P50 Publicación académica": "p50-publicacion-academica",
           "P70 Archivo": "p70-archivo", "P80 Verificación del motor": "p80-verificacion-motor"}


def deshacer_auto(doc):
    """Como `deshacer`, reconociendo el workflow por su `name:` (para los cargadores comunes de los tests de equivalencia)."""
    from tests import _a306  # M-A3-06 y M-A3-09 (auditoría 18-12, P80 1.7.0), la más nueva: matriz de pilas y matriz `huella`
    doc = _a306.deshacer(doc)
    from tests import _a704  # M-A7-04 (auditoría 18-12), posterior: los `timeout-minutes` añadidos a 24 jobs
    doc = _a704.deshacer_auto(doc)
    from tests import _t777  # T-777 (P80 1.6.0), posterior: «comparativa GerryChain y redist»
    doc = _t777.deshacer(doc)
    from tests import _t754  # T-754: adaptaciones posteriores a la mudanza del motor a motor/ (la primera capa)
    doc = _t754.deshacer(doc)
    from tests import _t554  # T-554 (P50 1.6.0, P70 1.5.0), la más nueva: la puerta humana `irreversible`
    doc = _t554.deshacer_auto(doc)
    if isinstance(doc, dict) and doc.get("name") in NOMBRES:
        if doc["name"] == "P80 Verificación del motor":  # T-748 (P80 1.4.0), posterior: «comparar con el publicado»
            from tests import _t748
            doc = _t748.deshacer(doc)
        if doc["name"] == "P80 Verificación del motor":  # T-697 (P80 1.3.0), posterior: el motor pasa a la imagen
            from tests import _t697
            doc = _t697.deshacer(doc)
        if doc["name"] == "P40 Publicación":  # T-709 (P40 1.12.0), posterior a T-695: respaldo de R2 de la descarga completa
            from tests import _t709
            doc = _t709.deshacer(doc)
        if doc["name"] in ("P40 Publicación", "P70 Archivo"):  # T-695 (P40 1.11.1, P70 1.3.1), posterior: listados por nombre
            from tests import _t695
            doc = _t695.deshacer(doc)
        return deshacer(NOMBRES[doc["name"]], doc)
    from tests import _t598b  # T-598b: P10, P20, P30, cadena de P00 y puerta, reconocidos por su `name:`
    if isinstance(doc, dict) and doc.get("name") in _NOMBRES_598B:
        return _t598b.deshacer(_NOMBRES_598B[doc["name"]], doc)
    return doc


_NOMBRES_598B = {"P00 Campaña · paso interno (no se lanza)": "p00-cadena", "P10 Fuentes": "p10-fuentes", "P20 Distritos": "p20-distritos",
                 "P30 Resultados electorales": "p30-resultados-electorales",
                 "Interno · P40 Puerta de validación": "_reutilizable-puerta-validacion"}
