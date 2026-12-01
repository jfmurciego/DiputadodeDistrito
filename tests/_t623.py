"""T-623 (P90 1.7.2): deshace en memoria SOLO lo que añadió la ejecución de los tests de navegador en el job `web` (paso de Playwright,
`DDD_EXIGE_PLAYWRIGHT`, la línea del test del solape, el plazo de 15 min) y la ruta del test del solape en RUTAS_WEB, para comparar con las
copias congeladas. Si algo no está exactamente una vez, falla."""
import copy

RUTA = "|tests/test_t621_portada_solape\\.(py|js)"
LINEA = "python -m unittest -v tests.test_t621_portada_solape  # T-623: Chromium real; el log muestra «ok», no «skipped»\n"


def deshacer(p90):
    p = copy.deepcopy(p90)
    paso = next(s for s in p["jobs"]["cambios"]["steps"] if s.get("id") == "f")
    assert paso["env"]["RUTAS_WEB"].count(RUTA) == 1, "falta la ruta del test del solape en RUTAS_WEB (T-623)"
    paso["env"]["RUTAS_WEB"] = paso["env"]["RUTAS_WEB"].replace(RUTA, "")
    web = p["jobs"]["web"]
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
