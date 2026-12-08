"""T-766 (P90 1.12.0): restaura en memoria el snippet que calculaba los grupos de `documentacion` en el paso `f` de `cambios` (ahora llama a
`repartir_tests.grupos_documentacion`), para comparar con las copias congeladas (`test_t366`, `test_t379_2a`, `test_t556`).
Lo aplica `pruebas/tests/_t583.deshacer` antes que nada (es lo más reciente). Si lo añadido no está exactamente una vez, falla."""
import copy

NUEVO = 'import json, sys\nsys.path.insert(0, "herramientas")\nfrom repartir_tests import grupos_documentacion  # T-766: sin EXCLUIDOS_DESCUBRIMIENTO\ntiempos = json.load(open("pruebas/tests/tiempos_ci.json", encoding="utf-8")).get("modulos", {})\nfor g in grupos_documentacion(sys.argv[1:], tiempos, 2):\n    print(" ".join(g))\n'
VIEJO = 'import json, re, sys\nfrom pathlib import Path\nsys.path.insert(0, "herramientas")\nfrom repartir_tests import pesos_de, repartir\nleen = [Path(a) for a in sys.argv[1:]]\nmods = {p.stem for p in leen if p.name.startswith("test_")}\nayudantes = sorted(p.stem for p in leen if not p.name.startswith("test_"))\nif ayudantes:  # un test que importa o cita un ayudante que lee la documentación también entra\n    patron = re.compile(r"\\b(" + "|".join(map(re.escape, ayudantes)) + r")\\b")\n    mods |= {p.stem for p in Path("pruebas/tests").glob("test_*.py") if patron.search(p.read_text(encoding="utf-8"))}\nmods = sorted(mods)\ntiempos = json.load(open("pruebas/tests/tiempos_ci.json", encoding="utf-8")).get("modulos", {})\nfor g in repartir(pesos_de(mods, tiempos), 2):\n    print(" ".join(g))\n'


def deshacer(p90):
    p = copy.deepcopy(p90)
    paso = next(s for s in p["jobs"]["cambios"]["steps"] if s.get("id") == "f")
    assert paso["run"].count(NUEVO) == 1, "el snippet de T-766 no está exactamente una vez"
    paso["run"] = paso["run"].replace(NUEVO, VIEJO)
    return p
