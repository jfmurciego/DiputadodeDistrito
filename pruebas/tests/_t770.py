"""T-770 (P90 1.13.0): restaura en memoria los 2 grupos del job `documentacion` (ahora 3: `doc_grupo_3`, matriz [1, 2, 3], MODULOS y título del paso),
para comparar con las copias congeladas (`test_t366`, `test_t379_2a`, `test_t556`). Lo aplica `pruebas/tests/_t583.deshacer` el primero (es lo más
reciente), antes de `_t766`. Si algo no está exactamente una vez, falla."""
import copy

CAMBIOS = (
    ('doc_grupo_1=""; doc_grupo_2=""; doc_grupo_3=""\nif [[', 'doc_grupo_1=""; doc_grupo_2=""\nif [['),
    ("for g in grupos_documentacion(sys.argv[1:], tiempos, 3):", "for g in grupos_documentacion(sys.argv[1:], tiempos, 2):"),
    ('doc_grupo_2="$(sed -n 2p <<<"$grupos")"; doc_grupo_3="$(sed -n 3p <<<"$grupos")"\n', 'doc_grupo_2="$(sed -n 2p <<<"$grupos")"\n'),
    ('[[ -n "$doc_grupo_1" && -n "$doc_grupo_2" && -n "$doc_grupo_3" ]]; then', '[[ -n "$doc_grupo_1" && -n "$doc_grupo_2" ]]; then'),
    ('doc_grupo_1=""; doc_grupo_2=""; doc_grupo_3=""; fi\n', 'doc_grupo_1=""; doc_grupo_2=""; fi\n'),
    ('echo "doc_grupo_3=$doc_grupo_3" >> "$GITHUB_OUTPUT"\n', ""),
    (' · grupo 3: $doc_grupo_3"', '"'),
)
MODULOS_NUEVO = "${{ matrix.grupo == 1 && needs.cambios.outputs.doc_grupo_1 || matrix.grupo == 2 && needs.cambios.outputs.doc_grupo_2 || needs.cambios.outputs.doc_grupo_3 }}"
MODULOS_VIEJO = "${{ matrix.grupo == 1 && needs.cambios.outputs.doc_grupo_1 || needs.cambios.outputs.doc_grupo_2 }}"


def _uno(texto, viejo, nuevo, que):
    assert texto.count(viejo) == 1, f"falta {que} de T-770"
    return texto.replace(viejo, nuevo)


def deshacer(p90):
    p = copy.deepcopy(p90)
    c = p["jobs"]["cambios"]
    assert c["outputs"].pop("doc_grupo_3") == "${{ steps.f.outputs.doc_grupo_3 }}", "falta la salida doc_grupo_3"
    paso = next(s for s in c["steps"] if s.get("id") == "f")
    for nuevo, viejo in CAMBIOS:
        paso["run"] = _uno(paso["run"], nuevo, viejo, nuevo[:40])
    d = p["jobs"]["documentacion"]
    assert d["strategy"]["matrix"]["grupo"] == [1, 2, 3], "falta la matriz de 3 grupos"
    d["strategy"]["matrix"]["grupo"] = [1, 2]
    d["env"]["MODULOS"] = _uno(d["env"]["MODULOS"], MODULOS_NUEVO, MODULOS_VIEJO, "MODULOS")
    for s in d["steps"]:
        if "(grupo ${{ matrix.grupo }} de 3)" in s.get("name", ""):
            s["name"] = s["name"].replace("de 3)", "de 2)")
    assert any("de 2)" in s.get("name", "") for s in d["steps"]), "falta el título del paso"
    return p

