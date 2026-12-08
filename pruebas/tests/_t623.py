"""T-623 (P90 1.7.2): deshace en memoria SOLO lo que añadió la ejecución de los tests de navegador en el job `web` (paso de Playwright,
`DDD_EXIGE_PLAYWRIGHT`, la línea del test del solape, el plazo de 15 min) y la ruta del test del solape en RUTAS_WEB, para comparar con las
copias congeladas. Si algo no está exactamente una vez, falla."""
import copy

RUTA = "|pruebas/tests/test_t621_portada_solape\\.(py|js)"
LINEA = "python -m unittest -v tests.test_t621_portada_solape  # T-623: Chromium real; el log muestra «ok», no «skipped»\n"


IF_NUEVO = "${{ needs.cambios.outputs.web == 'true' || needs.cambios.outputs.web_navegador == 'true' }}"
IF_VIEJO = "${{ needs.cambios.outputs.web == 'true' }}"
GRUPO_NUEVO = "${{ format('ddd-pr-{0}-web', github.event.pull_request.number || github.run_id) }}"
GRUPO_VIEJO = "${{ format('ddd-pr-{0}-web', github.event.pull_request.number) }}"
PRUEBAS_NUEVO = """# T-623: si `web` corrió junto a la batería (toca la web, el test del solape o este workflow), también ha de estar en verde.
if [[ "$WEB" != "success" && "$WEB" != "skipped" ]]; then
  echo "::error::pruebas en rojo: web=$WEB."; exit 1
fi
"""
BLOQUE = """# T-623: el job `web` (tests de navegador) corre también aunque la PR toque más ficheros, si toca la web, el test del solape o este
# workflow; y siempre en la nocturna (`todo`). Sin esto, el test Playwright solo corría en PR de solo web.
web_navegador=false
if [[ "$files" == "todo" ]] || grep -qE '^(web/visor/v4/|pruebas/tests/test_t621_portada_solape\\.|pruebas/tests/test_visor_v4|\\.github/workflows/p90-automatico\\.yml$)' <<<"$files"; then web_navegador=true; fi
echo "web_navegador=$web_navegador" >> "$GITHUB_OUTPUT"
echo "web_navegador=$web_navegador"
"""


def _uno(texto, viejo, nuevo, que):
    assert texto.count(viejo) == 1, f"falta {que} de T-623"
    return texto.replace(viejo, nuevo)


def deshacer(p90):
    p = copy.deepcopy(p90)
    paso = next(s for s in p["jobs"]["cambios"]["steps"] if s.get("id") == "f")
    assert paso["env"]["RUTAS_WEB"].count(RUTA) == 1, "falta la ruta del test del solape en RUTAS_WEB (T-623)"
    paso["env"]["RUTAS_WEB"] = paso["env"]["RUTAS_WEB"].replace(RUTA, "")
    c = p["jobs"]["cambios"]
    assert c["outputs"].pop("web_navegador") == "${{ steps.f.outputs.web_navegador }}", "falta la salida web_navegador (T-623)"
    paso["run"] = _uno(paso["run"], BLOQUE, "", "el bloque web_navegador")
    web = p["jobs"]["web"]
    assert web["if"] == IF_NUEVO and web["concurrency"]["group"] == GRUPO_NUEVO, "falta el if o el grupo de web (T-623)"
    web["if"], web["concurrency"]["group"] = IF_VIEJO, GRUPO_VIEJO
    pr = next(s for s in p["jobs"]["pruebas"]["steps"])
    pr["run"] = _uno(pr["run"], PRUEBAS_NUEVO, "", "la comprobación de web en pruebas")
    pasos = [s for s in web["steps"] if "(T-623)" not in s.get("name", "")]
    assert len(pasos) == len(web["steps"]) - 1, "falta el paso de Playwright (T-623)"
    web["steps"] = pasos
    ult = web["steps"][-1]
    assert ult["env"].pop("DDD_EXIGE_PLAYWRIGHT") == "1" and not ult["env"], "falta DDD_EXIGE_PLAYWRIGHT (T-623)"
    del ult["env"]
    assert ult["run"].count(LINEA) == 1, "falta la línea del test del solape (T-623)"
    ult["run"] = ult["run"].replace(LINEA, "")
    assert web["timeout-minutes"] == 15
    web["timeout-minutes"] = 10
    return p
