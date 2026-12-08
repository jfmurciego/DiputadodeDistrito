"""T-545: gobernanza ligera de archivo/legacy/. La regla no cuesta árbol por semana y ninguna cita viva apunta a un hueco."""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RX = re.compile(r"(?<![\w/.-])(?:archivo/)?legacy/[\w./\-]+\.(?:py|md|yml|yaml|json|csv|cff|txt|sh|html|js|css)\b")  # mudanza:vieja
# T-762 4/4: las copias viven en archivo/legacy/; una cita «legacy» + «/x» (nombre lógico, p. ej. en un fichero de huella que no se
# reescribe) y el índice de retirados (rutas de su commit) se resuelven allí.


def _fisica(ruta):
    return ruta if ruta.startswith("archivo/") else "archivo/" + ruta
SALTAR = ("archivo/legacy/", "documentacion/registro/", "docs/AUDITORIAS/", "archivo/docs/AUDITORIAS/", "documentacion/REGISTRO_DE_CAMBIOS.md", "pruebas/tests/fixtures/")


# Rutas ya ausentes en origin/main antes de T-545 (informe T-509, D-2): ninguna sale de esta retirada. Corregirlas exige
# subir la VERSIÓN del fichero citante. La lista no debe crecer.
ROTAS_PREVIAS = {
    "archivo/legacy/1.0.0/ddd.py",
    "archivo/legacy/1.1.0/AUTO.md",
    "archivo/legacy/1.1.0/ENTREGA.json",
    "archivo/legacy/1.1.0/auto-policy.json",
    "archivo/legacy/1.1.0/ddd.py",
    "archivo/legacy/1.1.0/ddd_auto.py",
    "archivo/legacy/1.1.0/instalar_actualizacion.py",
    "archivo/legacy/1.1.0/test_ddd_auto.py",
    "archivo/legacy/1.2.0/AUTO.md",
    "archivo/legacy/1.2.0/ENTREGA.json",
    "archivo/legacy/1.2.0/auto-policy.json",
    "archivo/legacy/1.2.0/codex_simulado.py",
    "archivo/legacy/1.2.0/ddd_auto.py",
    "archivo/legacy/1.2.0/evidencias/revision-1.2.0.json",
    "archivo/legacy/1.2.0/evidencias/validacion-1.2.0.json",
    "archivo/legacy/1.2.0/test_ddd_auto.py",
    "archivo/legacy/1.3.0/codex_simulado.py",
    "archivo/legacy/1.3.1/codex_simulado.py",
    "archivo/legacy/2026-09-11_modulo01_v7.0.2/01_preparar_base_territorial.py",
    "archivo/legacy/2026-09-11_modulo08_v7.0.0/08_integrar_resultados.py",
    "archivo/legacy/ci_followup_20261026/test_continuar_ultimo_resultado_valido_cff5d3c.py",
    "archivo/legacy/ci_followup_20261026/test_ejecucion_completa_cff5d3c.py",
    "archivo/legacy/ci_followup_20261026/test_gestor_campana_nacional_cff5d3c.py",
    "archivo/legacy/ci_followup_20261026/test_materializacion_contratos_nacionales_cff5d3c.py",
    "archivo/legacy/docs/a.md",
    "archivo/legacy/docs/a.py",
    "archivo/legacy/docs/otro.md",
    "archivo/legacy/herramientas/evaluar_preparacion_territorial_v1.1.0.py",
    "archivo/legacy/recuperado_2026-09-11_v6/scripts/ddd_step7_aggregate_election_results_v6_1_params.py",
    "archivo/legacy/workflows/a_v1.0.0.yml",
    "archivo/legacy/workflows/a_v1.3.4.yml",
    "archivo/legacy/x.yaml",
}


def _ls(*prefijos):
    """Ficheros del árbol por el sistema de ficheros (el contenedor de la suite no tiene .git utilizable)."""
    salida = []
    for dirpath, dirnames, nombres in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__", "node_modules")]
        for n in nombres:
            rel = (Path(dirpath) / n).relative_to(ROOT).as_posix()
            if not prefijos or rel.startswith(tuple(p if p.endswith("/") else p + "/" for p in prefijos)):
                salida.append(rel)
    return salida


INDICE = ROOT / "archivo/legacy/INDICE_RETIRADOS.tsv"
# La imagen de la suite (.dockerignore) deja fuera casi todo archivo/legacy/ y su índice: esas comprobaciones no tienen qué mirar allí.
COMPLETO = INDICE.is_file()


@unittest.skipUnless(COMPLETO, "árbol sin archivo/legacy/ completo (imagen de la suite): se comprueba en el árbol del repositorio")
class LegacyLigero(unittest.TestCase):
    def test_indice_de_retirados_no_contiene_ficheros_presentes(self):
        presentes = set(_ls("archivo/legacy"))
        filas = [l.split("\t") for l in (ROOT / "archivo/legacy/INDICE_RETIRADOS.tsv").read_text(encoding="utf-8").splitlines()
                 if l and not l.startswith("#")]
        self.assertGreater(len(filas), 1000)
        for sha, tam, ruta in filas:
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
            self.assertNotIn(_fisica(ruta), presentes, ruta)

    def test_citas_vivas_a_legacy_apuntan_a_ficheros_existentes(self):
        """Cabeceras (ANTERIOR, Previous, Predecesor, CAMBIOS) de todo fichero vivo y rutas literales en código y tests."""
        presentes = set(_ls("archivo/legacy"))
        codigo = ("pruebas/tests/", "motor/herramientas/", "motor/modulos/", "motor/ddd_core/", "motor/ddd_motor2/", ".github/", "motor/configuracion/", "orquestacion/")
        malas = []
        for f in _ls():
            if f.startswith(SALTAR):
                continue
            try:
                texto = (ROOT / f).read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            citas = {_fisica(c) for c in RX.findall(texto[:5000])}
            if f.startswith(codigo):
                citas |= {_fisica(c) for c in RX.findall(texto)}
            for ruta in citas:
                if ruta not in presentes and ruta not in ROTAS_PREVIAS:
                    malas.append(f"{f} -> {ruta}")
        self.assertEqual(sorted(malas), [], "cita viva a un fichero ausente de legacy")

    def test_legacy_no_vuelve_a_crecer_con_copias_del_registro(self):
        """Las copias hechas con la herramienta vieja (hasta 1.0.796 al abrir la PR, mientras seguía abierta) se toleran;
        desde la 1.1.0 de numerar_registro.py ninguna numeración crea una nueva."""
        import re
        nuevas = []
        for p in _ls("archivo/legacy/docs"):
            m = re.search(r"REGISTRO_DE_CAMBIOS_v1\.0\.(\d+)_registro_", p)
            if m and int(m.group(1)) > 820:
                nuevas.append(p)
        self.assertEqual(nuevas, [])


if __name__ == "__main__":
    unittest.main()
