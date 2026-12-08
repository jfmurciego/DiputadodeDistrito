"""T-583 (P90 1.6.0, D-232): deshace en memoria SOLO la CI por niveles (salidas y bloque de `cambios`, variables RUTAS_DOC,
LECTORES_DOC y BARRIDOS_DOC, job `documentacion`, su hueco en `pruebas`, `suite` y `estado_vivo`) para comparar con las copias
congeladas (`test_t366`, `test_t379_2a`). Se aplica antes que los demás deshacer. Si algo no está exactamente una vez, falla."""
import copy

BLOQUE_CAMBIOS = '# T-583 (D-232): nivel 1 · documentación. Diff entero en RUTAS_DOC; cualquier duda (rc de grep > 1, sin módulos, reparto\n# fallido o un grupo vacío) -> batería completa. Push a main (opción M): solo guardián, como un robot. PR: job `documentacion`.\ndocumentacion=false; doc_grupo_1=""; doc_grupo_2=""\nif [[ ( "$EVENTO" == "push" || "$EVENTO" == "pull_request" ) && "$files" != "todo" && -n "$files" && "$robot" != "true" ]]; then\n  rc=0; ajeno="$(grep -vE "$RUTAS_DOC" <<<"$files")" || rc=$?  # 0: hay ajenos; 1: ninguno; >1: error -> batería completa\n  if (( rc > 1 )); then echo "::notice::No se pudo clasificar como solo documentación (grep rc=$rc): batería completa."\n  elif [[ -z "$ajeno" && "$EVENTO" == "push" ]]; then documentacion=true; robot=true\n  elif [[ -z "$ajeno" ]]; then\n    rc=0; lectores="$(grep -lE "$LECTORES_DOC" pruebas/tests/*.py)" || rc=$?  # tests y ayudantes (pruebas/tests/_*.py, generar_*.py)\n    grupos=""\n    if (( rc == 0 )) && [[ -n "$lectores" ]]; then\n      rc=0; grupos="$(python3 - $lectores $BARRIDOS_DOC <<\'PY\'\nimport json, re, sys\nfrom pathlib import Path\nsys.path.insert(0, "herramientas")\nfrom repartir_tests import pesos_de, repartir\nleen = [Path(a) for a in sys.argv[1:]]\nmods = {p.stem for p in leen if p.name.startswith("test_")}\nayudantes = sorted(p.stem for p in leen if not p.name.startswith("test_"))\nif ayudantes:  # un test que importa o cita un ayudante que lee la documentación también entra\n    patron = re.compile(r"\\b(" + "|".join(map(re.escape, ayudantes)) + r")\\b")\n    mods |= {p.stem for p in Path("pruebas/tests").glob("test_*.py") if patron.search(p.read_text(encoding="utf-8"))}\nmods = sorted(mods)\ntiempos = json.load(open("pruebas/tests/tiempos_ci.json", encoding="utf-8")).get("modulos", {})\nfor g in repartir(pesos_de(mods, tiempos), 2):\n    print(" ".join(g))\nPY\n      )" || rc=$?\n    fi\n    doc_grupo_1="$(sed -n 1p <<<"$grupos")"; doc_grupo_2="$(sed -n 2p <<<"$grupos")"\n    if (( rc == 0 )) && [[ -n "$doc_grupo_1" && -n "$doc_grupo_2" ]]; then documentacion=true\n    else echo "::notice::Sin lista de módulos de documentación (rc=$rc): batería completa."; doc_grupo_1=""; doc_grupo_2=""; fi\n  fi\nfi\necho "documentacion=$documentacion" >> "$GITHUB_OUTPUT"\necho "doc_grupo_1=$doc_grupo_1" >> "$GITHUB_OUTPUT"\necho "doc_grupo_2=$doc_grupo_2" >> "$GITHUB_OUTPUT"\necho "documentacion=$documentacion · grupo 1: $doc_grupo_1 · grupo 2: $doc_grupo_2"\n'
NUEVO_PRUEBAS = '# ...o en una PR solo de documentación (T-583, nivel 1): entonces el job `documentacion` tiene que estar en verde.\nif [[ "$ES_DOC" == "true" && "$ROBOT" != "true" && "$DOCUMENTACION" != "success" ]]; then\n  echo "::error::pruebas en rojo: PR solo de documentación y documentacion=$DOCUMENTACION."; exit 1\nfi\nif [[ "$SUITE" != "success" && ! ( "$SUITE" == "skipped" && "$ROBOT" == "true" ) && ! ( "$SUITE" == "skipped" && "$ES_WEB" == "true" && "$WEB" == "success" ) \\\n      && ! ( "$SUITE" == "skipped" && "$ES_DOC" == "true" && "$DOCUMENTACION" == "success" ) ]]; then\n  echo "::error::pruebas en rojo: suite=$SUITE (robot=$ROBOT, web=$ES_WEB/$WEB, documentacion=$ES_DOC/$DOCUMENTACION)."; exit 1\nfi\n'
VIEJO_PRUEBAS = """if [[ "$SUITE" != "success" && ! ( "$SUITE" == "skipped" && "$ROBOT" == "true" ) && ! ( "$SUITE" == "skipped" && "$ES_WEB" == "true" && "$WEB" == "success" ) ]]; then
  echo "::error::pruebas en rojo: suite=$SUITE (robot=$ROBOT, web=$ES_WEB/$WEB)."; exit 1
fi
"""
SIN_DOC = " && needs.cambios.outputs.documentacion != 'true'"


def _uno(texto, viejo, nuevo, que):
    assert texto.count(viejo) == 1, f"falta {que} de T-583"
    return texto.replace(viejo, nuevo)


def deshacer(p90):
    from tests import _t770  # T-770 (P90 1.13.0): 3 grupos de documentación, lo último: se deshace antes que nada
    from tests import _t766  # T-766 (P90 1.12.0): snippet de los grupos de documentación, lo último: se deshace antes que nada
    from tests import _t735  # T-735 (P90 1.8.3): RUTAS_ROBOT a aut01..aut19, lo último: se deshace antes que nada
    from tests import _t612b  # T-612b (P90 1.7.1): RUTAS_ROBOT ampliada, posterior; se deshace primero
    from tests import _t623  # T-623 (P90 1.7.2): tests de navegador en el job web, posterior a T-612b
    from tests import _t630  # T-630 (PAUT 1.7.3): sin subidas de artefactos, posterior a T-623
    from tests import _t637  # T-637 (P90 1.7.4): RUTAS_ROBOT_CON_PRUEBAS, lo último: se deshace antes que nada
    from tests import _t724c  # T-724c (P90 1.7.6): jobs del espejo en macOS y Windows, lo último
    from tests import _t707  # T-707 (P90 1.7.5): paso de legacy completo en el guardián, lo último
    p = _t612b.deshacer(_t735.deshacer(_t623.deshacer(_t630.deshacer(_t637.deshacer(_t707.deshacer(_t724c.deshacer(_t766.deshacer(_t770.deshacer(p90)))))))))
    c = p["jobs"]["cambios"]
    for k in ("documentacion", "doc_grupo_1", "doc_grupo_2"):
        assert c["outputs"].pop(k) == "${{ steps.f.outputs.%s }}" % k, f"falta la salida {k}"
    paso = next(s for s in c["steps"] if s.get("id") == "f")
    for k in ("RUTAS_DOC", "LECTORES_DOC", "BARRIDOS_DOC"):
        assert paso["env"].pop(k), f"falta {k}"
    paso["run"] = _uno(paso["run"], BLOQUE_CAMBIOS, "", "el bloque de cambios")
    pr = p["jobs"]["pruebas"]
    assert pr["needs"][-1] == "documentacion", "falta documentacion en needs"
    pr["needs"] = pr["needs"][:-1]
    s = pr["steps"][0]
    assert s["env"].pop("ES_DOC") and s["env"].pop("DOCUMENTACION"), "faltan ES_DOC/DOCUMENTACION"
    s["run"] = _uno(s["run"], NUEVO_PRUEBAS, VIEJO_PRUEBAS, "la agregación de pruebas")
    for j in ("suite", "estado_vivo"):
        p["jobs"][j]["if"] = _uno(p["jobs"][j]["if"], SIN_DOC, "", f"el if de {j}")
    del p["jobs"]["documentacion"]
    return p
