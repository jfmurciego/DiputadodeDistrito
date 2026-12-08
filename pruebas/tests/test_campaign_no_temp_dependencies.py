from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ACTIVE_CONGRESS_CONSUMERS = (
    "motor/ddd_core/congreso_contract.py",
    "motor/ddd_core/congreso_preflight_adapter.py",
    "motor/herramientas/preflight_caceres_n08.py",
    "motor/herramientas/preflight_topologico_nacional.py",
    "motor/herramientas/verificar_topologia_nacional.py",
    "motor/herramientas/verificar_evidencia_n08_readonly.py",
    "motor/herramientas/registrar_anomalias_n08.py",
)


def test_active_congress_entrypoints_do_not_read_from_machine_local_temp_paths():
    forbidden = ("/private/tmp/", "/var/folders/", "DDD-n08-expediente")
    for rel in ACTIVE_CONGRESS_CONSUMERS:
        source = (ROOT / rel).read_text(encoding="utf-8")
        for marker in forbidden:
            assert marker not in source, f"{rel} embeds local temp dependency {marker}"


# Bridge function-style regressions into the repository's unittest CI.
def load_tests(loader, tests, pattern):
    import unittest

    suite = unittest.TestSuite()
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            suite.addTest(unittest.FunctionTestCase(fn, description=name))
    return suite
