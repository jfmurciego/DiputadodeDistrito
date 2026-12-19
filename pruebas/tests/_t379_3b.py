"""T-379 PR 3b: deshace sobre P10 o P20 ya cargados los cambios de la 3b (registro en ensayo con campaña) para comparar con
la 1.0.1 congelada en `pruebas/tests/fixtures/t379_3b_workflows/`. `tests._t379_2b.deshacer` lo aplica primero, así que las
equivalencias antiguas siguen comparando contra su versión de origen. La igualdad exacta la fija `pruebas/tests/test_t379_3b_workflows.py`.
"""
import copy
import re

ENSAYO = "Registro en ensayo (campaña)"
CAPTURA = "Capturar el registro (campaña)"
SOLO_SIN_CAMPANA = "${{ !inputs.campana }}"
JOBS = {
    "p10-fuentes": ("p11_registrar", "p11_generation_pending", "p12_registrar"),
    "p20-distritos": ("pre_m04_evidence", "pre_m04_diagnostic", "registrar"),
}
PERSIST_3B = "${{ toJSON(inputs.persist_state) }}"
PERSIST_2B = "${{ inputs.campana && 'false' || toJSON(inputs.persist_state) }}"
REF_3B = re.compile(r"\$\{\{ inputs\.campana && github\.sha \|\| (needs\.[a-z0-9_]*registrar\.outputs\.promotion_sha) \}\}")
GRUPO = re.compile(r"\$\{\{ inputs\.campana && format\('ddd-campana-\{0\}-\{1\}', inputs\.campana, [a-z0-9_.]+\) \|\| '([a-z-]+)' \}\}")


def jobs_3b(doc):
    """Jobs con el paso de ensayo (vale para P10, P20 y las vistas de P10, que renombran los jobs)."""
    return [j for j, job in (doc.get("jobs") or {}).items() if any(s.get("name") == ENSAYO for s in job.get("steps") or [])]


def es_3b(nombre, doc):
    return bool(jobs_3b(doc))


P30_PASOS = ("Doble vuelta con coaliciones (D-171; no fatal)", "Cargar persistidor vigente compatible con main",
             "Archivo en origen — M08 a R2 y votos por partido a git", "Registrar disponibilidad del producto electoral")
P30_REF_3B = "${{ inputs.campana && github.sha || 'main' }}"
P30_SUSTITUYE_3B = ('''sustituye="$TERRITORIAL_RUN_ID"; [[ -z "${CAMPANA:-}" ]] || sustituye=''  # T-379 3b: con campaña retira el cierre
''', '--sustituye-m06-run "$sustituye"')
P30_SUSTITUYE_ANTES = '--sustituye-m06-run "$TERRITORIAL_RUN_ID"'


def _deshacer_p30(d):
    job = d["jobs"]["incorporar"]
    job["steps"] = [s for s in job["steps"] if s.get("name") not in (ENSAYO, CAPTURA)]
    for s in job["steps"]:
        if s.get("name") in P30_PASOS:
            s["if"] = s["if"][: -len(" }}")] + " && !inputs.campana }}"
        if (s.get("with") or {}).get("ref") == P30_REF_3B:
            s["with"]["ref"] = "main"
        if s.get("name") == P30_PASOS[2]:
            s["env"].pop("CAMPANA", None)
            s["run"] = s["run"].replace(P30_SUSTITUYE_3B[0], "").replace(P30_SUSTITUYE_3B[1], P30_SUSTITUYE_ANTES)
    return d


def deshacer(nombre, doc):
    from tests import _t573  # T-573 (P00 1.12.x, P30 1.0.7), posterior: se deshace antes que la 3b
    from tests import _t612  # T-612 (P10 1.0.10), posterior: se deshace primero
    from tests import _t625  # T-625 (P20 1.0.4), posterior: se deshace primero
    from tests import _t629  # T-629 (P20 1.0.5), posterior a T-625: se deshace antes
    from tests import _t632  # T-632 (P20 1.0.6), posterior a T-629: se deshace antes
    from tests import _t634  # T-634 (P20 1.0.7), posterior a T-632: se deshace antes
    from tests import _t684  # T-684 (P20 1.0.8), posterior a T-634: se deshace antes
    from tests import _t690  # T-690 (P20 1.0.9), posterior a T-684: se deshace antes
    from tests import _t694  # T-694 (P20 1.0.10, P30 1.0.8, P10 1.0.12), posterior a T-690: se deshace antes
    from tests import _t653  # T-653 (P20 1.0.11), posterior a T-694: se deshace antes
    from tests import _t698  # T-698 (P20 1.0.12), posterior a T-653: se deshace primero
    from tests import _t704  # T-704 (P20 1.0.13), posterior a T-698: se deshace el primero de todos
    from tests import _t598b  # T-598b (P10, P20, P30 1.1.0; cadena 1.8.0), la más reciente: se deshace la primera
    from tests import _t726  # T-726 (P20 1.0.14), posterior a T-704: se deshace el primero de todos en P20
    from tests import _t716  # T-716 (P20 1.0.16), posterior a T-721: se deshace el primero de todos en P20
    from tests import _t686  # T-686 (P20 1.0.17), posterior a T-716: se deshace el primero de todos en P20
    from tests import _t712  # T-712 (P10 1.0.13, P00 1.4.1), posterior a todas salvo T-704 (P20): se deshace antes que las demás
    from tests import _t721  # T-721 (P10 1.0.14, P20 1.0.15, P30 1.0.9), posterior a todas: se deshace la primera
    from tests import _t737  # T-737 (P10 1.2.0), la más reciente: se deshace la primera de todas
    from tests import _t754  # T-754: adaptaciones posteriores a la mudanza del motor a motor/ (la primera capa)
    from tests import _t800  # P10 1.3.0 (escaños de autonómicas), la más reciente de todas
    from tests import _p10_1_4_0, _p40_1_16_0  # 19-12 (P10 1.4.0, P40 1.16.0): lo más nuevo, se deshace lo primero
    if _p10_1_4_0.es_p10(nombre):
        doc = _p10_1_4_0.deshacer(doc)
    elif nombre == "p40-publicacion":
        doc = _p40_1_16_0.deshacer(doc)
    doc = _t737.deshacer(nombre, _t800.deshacer(nombre, _t754.deshacer(doc)))
    doc = _t721.deshacer(nombre, _t716.deshacer(nombre, _t686.deshacer(nombre, _t598b.deshacer(nombre, doc))))  # T-598b (P10, P20, P30 1.1.0; cadena 1.8.0), la más reciente, primero; luego T-686 (P20 1.0.17), T-716 (1.0.16) y T-721
    d = copy.deepcopy(_t573.deshacer(nombre, _t612.deshacer(nombre, _t625.deshacer(nombre, _t629.deshacer(nombre, _t632.deshacer(nombre, _t634.deshacer(nombre, _t684.deshacer(nombre, _t690.deshacer(nombre, _t694.deshacer(nombre, _t653.deshacer(nombre, _t698.deshacer(nombre, _t704.deshacer(nombre, _t726.deshacer(nombre, _t712.deshacer(nombre, doc)))))))))))))))
    if nombre.startswith("p40"):  # G4: `preparar` pide `produccion` también desde P00 Campaña nueva
        job = d["jobs"]["preparar"]
        job["environment"] = sin_p00_en_p40(job["environment"])
        return d
    if not es_3b(nombre, d):
        return d
    if nombre.startswith("p30"):
        return _deshacer_p30(d)
    for j in jobs_3b(d):
        job = d["jobs"][j]
        m = re.fullmatch(r"\$\{\{ (.*) \}\}", job["if"])
        job["if"] = "${{ (" + m.group(1) + ") && !inputs.campana }}"
        job["steps"] = [s for s in job["steps"] if s.get("name") not in (ENSAYO, CAPTURA)]
        for s in job["steps"]:
            if s.get("name") == "Credencial de registro" and s.get("if") == SOLO_SIN_CAMPANA:
                del s["if"]
            m = REF_3B.fullmatch(str((s.get("with") or {}).get("ref", "")))
            if m:
                s["with"]["ref"] = "${{ " + m.group(1) + " }}"
        c = job.get("concurrency")
        if isinstance(c, dict) and isinstance(c.get("group"), str):
            g = GRUPO.fullmatch(c["group"])
            if g:
                c["group"] = g.group(1)
    if nombre != "p20-distritos":  # P10 y sus vistas: los resolutores vuelven a forzar sin persistencia con campaña
        for j, job in d["jobs"].items():
            if j.endswith("resolver"):
                for s in job.get("steps") or []:
                    if (s.get("env") or {}).get("PERSIST_INPUT") == PERSIST_3B:
                        s["env"]["PERSIST_INPUT"] = PERSIST_2B
    return d


P40_P00 = "(github.workflow == 'P40 Publicación' || contains(github.workflow_ref, '/.github/workflows/p00-campana.yml@'))"
P40_ANTES = "github.workflow == 'P40 Publicación'"


def sin_p00_en_p40(expresion):
    """La condición de `produccion` de P40 sin lo que añade la 3b (G4)."""
    return expresion.replace(P40_P00, P40_ANTES)
