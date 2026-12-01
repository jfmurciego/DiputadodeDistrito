"""T-596 (PAUT 1.7.0, D-239): deshace en memoria SOLO lo que añade «PAUT Automáticos» a `p90-automatico.yml` (nombre, tipos de
`pull_request`, aviso «fusionar», run-name, guarda de acción de `pruebas_web` y los jobs de fusión y revisor) para comparar con las
copias congeladas de P90 (`test_t366`, `test_t379_2a`, `test_t556`). Se aplica después de `_t583`. Si algo no está, falla."""
import copy

TIPOS_PR = {"types": ["opened", "synchronize", "reopened", "ready_for_review", "labeled"]}
RUN_NAME_FUSION = "|| github.event_name == 'repository_dispatch' && github.event.action == 'fusionar' && 'PAUT · fusión automática' "  # `>-`: el salto es un espacio
GUARDA_ACCION = " && contains(fromJSON('[\"opened\",\"synchronize\",\"reopened\"]'), github.event.action)"
JOBS = ("aviso_fusion", "fusionar", "revisor_comprobar", "revisor", "veredicto")


def _on(d):
    return d["on"] if "on" in d else d[True]


def deshacer(p90):
    p = copy.deepcopy(p90)
    assert p["name"] == "PAUT Automáticos", "falta el nombre PAUT"
    p["name"] = "P90 Automático"
    on = _on(p)
    assert on["pull_request"] == TIPOS_PR, "faltan los tipos de pull_request del revisor"
    on["pull_request"] = None
    assert on["repository_dispatch"] == {"types": ["medir-web", "fusionar"]}, "falta el aviso «fusionar»"
    on["repository_dispatch"] = {"types": ["medir-web"]}
    rn = p["run-name"]
    assert rn.count(RUN_NAME_FUSION) == 1, "falta el run-name de la fusión"
    p["run-name"] = rn.replace(RUN_NAME_FUSION, "")
    w = p["jobs"]["pruebas_web"]
    assert w["if"].count(GUARDA_ACCION) == 1, "falta la guarda de acción de pruebas_web"
    w["if"] = w["if"].replace(GUARDA_ACCION, "")
    for j in JOBS:
        assert j in p["jobs"], f"falta el job {j}"
        del p["jobs"][j]
    return p
