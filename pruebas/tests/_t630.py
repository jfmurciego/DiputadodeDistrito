"""T-630 (PAUT 1.7.3): vuelve a poner en memoria los cinco pasos de subida de artefactos que se quitaron, para comparar con las copias
congeladas (`test_t366`, `test_t379_2a`, `test_t556`). Lo aplica `pruebas/tests/_t583.deshacer` antes que nada (es lo más reciente). Si un paso
ya está o el sitio donde iba no existe, falla."""
import copy

UP = "actions/upload-artifact"  # el cargador de las equivalencias (`pruebas/tests/_uses_sin_version.py`) quita la versión de `uses`
# (job, nombre del paso tras el que iba o None si iba al final, paso)
PASOS = (
    ("suite", "Exportar expedientes nominales N08 originales (rama de expedientes)", {
        "name": "Conservar expedientes nominales N08 y sus CUSEC",
        "if": "${{ failure() && matrix.grupo == 1 && github.event_name == 'pull_request' && github.head_ref == 'work/n08-nominal-exceptions-20261019' }}",
        "continue-on-error": True, "uses": UP,
        "with": {"name": "n08-cinco-provincias-cusec-original", "path": "n08-casos-certificados/expedientes-n08-cinco-provincias.json",
                 "retention-days": 1, "if-no-files-found": "warn"}}),
    ("suite", None, {
        "name": "Conservar diagnóstico de la suite", "if": "failure()", "continue-on-error": True, "uses": UP,
        "with": {"name": "ci-unittest-${{ github.run_id }}-${{ github.run_attempt }}-grupo-${{ matrix.grupo }}",
                 "path": "ci-test-discovery.log\nci-unittest.log\nci-gerrychain.log\nci-n08-nine-cases.log\n",
                 "if-no-files-found": "warn", "retention-days": 1}}),
    ("contratos", None, {
        "name": "Conservar diagnóstico de contratos", "if": "failure()", "continue-on-error": True, "uses": UP,
        "with": {"name": "validaciones-contratos-${{ github.run_id }}", "path": "validaciones-contratos", "retention-days": 1}}),
    ("docs", None, {
        "name": "Conservar diagnóstico de la documentación", "if": "failure()", "continue-on-error": True, "uses": UP,
        "with": {"name": "ddd-documentacion-${{ github.sha }}", "path": "documentacion/documentacion_publica/site", "if-no-files-found": "warn",
                 "retention-days": 1}}),
    ("productos", None, {
        "name": "Conservar diagnóstico del producto", "if": "failure()", "continue-on-error": True, "uses": UP,
        "with": {"name": "visor-publico-verificado-${{ github.run_id }}", "path": "site", "retention-days": 1}}),
)


def deshacer(p90):
    p = copy.deepcopy(p90)
    for job, tras, paso in PASOS:
        pasos = p["jobs"][job]["steps"]
        assert not any(s.get("name") == paso["name"] for s in pasos), f"ya está el paso «{paso['name']}» (T-630)"
        if tras is None:
            pasos.append(copy.deepcopy(paso))
        else:
            i = next(i for i, s in enumerate(pasos) if s.get("name") == tras)
            pasos.insert(i + 1, copy.deepcopy(paso))
    return p
