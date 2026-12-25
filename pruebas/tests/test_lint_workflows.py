#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M-A7-05 — lint de workflows con línea base que solo baja (trinquete), sin instalar nada en la CI.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la CI no puede instalar `actionlint` ni `shellcheck` sin tocar los workflows (ruta protegida). `motor/herramientas/lint_workflows.py`
  mide con PyYAML, por fichero: YAML válido con `jobs` y desencadenador, pasos `run:` con interpolación directa de `github.event.*`,
  `github.head_ref` o `inputs.*`, `uses:` sin ref fija y jobs sin `permissions`; y, si `actionlint` está en el PATH, sus avisos. La línea
  base (`motor/configuracion/lint_workflows_base.json`) fija las cuentas de hoy: esta prueba falla si una cuenta SUBE, si aparece un
  workflow nuevo con cuenta mayor que 0, y TAMBIÉN si una cuenta BAJA sin actualizar la base (la mejora queda fijada).
  Los casos sintéticos (YAML roto, interpolación nueva, interpolación en `env:` que NO cuenta…) prueban el detector sin depender de la base.
NO COMPRUEBA: la sintaxis de los scripts de shell (eso lo hace `test_workflow_shell_syntax`), los permisos mínimos ni los sha de las acciones
  (`test_t553_permisos_workflows`): aquí solo el trinquete de lo que esos guardianes no miden.
"""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from herramientas import lint_workflows as lw

ROOT = Path(__file__).resolve().parents[2]
SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"


def wf(pasos: str, permisos_workflow: bool = True, permisos_job: bool = False, extra_job: str = "") -> str:
    """Workflow sintético de un job; `pasos` ya viene indentado a 6 espacios."""
    return ("name: sintetico\non:\n  workflow_dispatch:\n    inputs:\n      x:\n        type: string\n"
            + ("permissions:\n  contents: read\n" if permisos_workflow else "")
            + "jobs:\n  a:\n    runs-on: ubuntu-latest\n"
            + ("    permissions:\n      contents: read\n" if permisos_job else "") + extra_job
            + "    steps:\n" + pasos)


def cuenta(texto: str, metrica: str) -> int:
    return lw.analizar_texto(texto, "x.yml")[metrica]


class DetectorSintetico(unittest.TestCase):
    def test_yaml_roto_es_un_error(self):
        r = lw.analizar_texto("on: [push\njobs: {\n", "roto.yml")
        self.assertEqual(len(r["errores"]), 1)
        self.assertTrue(r["errores"][0].startswith("YAML inválido"), r["errores"])

    def test_sin_jobs_ni_desencadenador_es_un_error(self):
        self.assertEqual(lw.analizar_texto("name: nada\n")["errores"], ["sin desencadenador (`on`)", "sin `jobs`"])
        self.assertEqual(lw.analizar_texto("- a\n- b\n")["errores"], ["YAML inválido: la raíz no es un mapa"])
        self.assertEqual(lw.analizar_texto("on: push\njobs: {}\n")["errores"], ["sin `jobs`"])

    def test_on_no_se_lee_como_true_y_un_workflow_sano_no_da_errores(self):
        r = lw.analizar_texto(wf("      - run: echo hola\n"))
        self.assertEqual((r["errores"], r["inyeccion_run"], r["uses_sin_ref_fija"], r["jobs_sin_permisos"]), ([], 0, 0, 0))

    def test_interpolacion_directa_en_run_cuenta(self):
        casos = ["${{ github.event.pull_request.title }}", "${{ github.head_ref }}", "${{ inputs.x }}",
                 "${{ github.event.inputs.x }}", "${{github.event.head_commit.message}}", "${{ fromJSON(inputs.x).y }}"]
        for expr in casos:
            self.assertEqual(cuenta(wf(f"      - run: echo {expr}\n"), "inyeccion_run"), 1, expr)

    def test_cuenta_pasos_no_expresiones_y_mira_los_scripts_de_varias_lineas(self):
        multilinea = "      - run: |\n          echo ${{ inputs.x }}\n          echo ${{ github.head_ref }}\n"
        self.assertEqual(cuenta(wf(multilinea), "inyeccion_run"), 1)
        dos_pasos = "      - run: echo ${{ inputs.x }}\n      - run: echo ${{ inputs.x }}\n"
        self.assertEqual(cuenta(wf(dos_pasos), "inyeccion_run"), 2)

    def test_interpolacion_en_env_with_o_if_no_cuenta(self):
        pasos = ("      - name: a\n        env:\n          X: ${{ github.event.pull_request.title }}\n          Y: ${{ inputs.x }}\n"
                 "        run: echo \"$X $Y\"\n"
                 "      - uses: actions/checkout@" + SHA + "\n        with:\n          ref: ${{ github.head_ref }}\n"
                 "      - if: ${{ github.event.inputs.x == 'si' && github.head_ref == 'rama' }}\n        run: echo hola\n")
        self.assertEqual(cuenta(wf(pasos), "inyeccion_run"), 0)

    def test_otros_contextos_en_run_no_cuentan(self):
        pasos = ("      - run: echo ${{ github.event_name }} ${{ needs.a.outputs.x }} ${{ steps.s.outputs.y }} ${{ matrix.z }}"
                 " ${{ secrets.T }} ${{ github.sha }} ${{ github.run_id }}\n")
        self.assertEqual(cuenta(wf(pasos), "inyeccion_run"), 0)

    def test_el_detalle_da_fichero_linea_y_job(self):
        r = lw.analizar_texto(wf("      - run: echo ${{ inputs.x }}\n"), "w/p.yml")
        self.assertEqual(len(r["hallazgos"]), 1)
        h = r["hallazgos"][0]
        self.assertEqual((h["metrica"], h["fichero"], h["job"]), ("inyeccion_run", "w/p.yml", "a"))
        self.assertEqual(wf("      - run: echo ${{ inputs.x }}\n").splitlines()[h["linea"] - 1].strip(), "- run: echo ${{ inputs.x }}")

    def test_uses_sin_ref_fija(self):
        malos = ["actions/checkout@main", "actions/checkout@master", "owner/repo/sub@HEAD", "owner/accion", "owner/w/.github/workflows/x.yml@main"]
        for uses in malos:
            self.assertEqual(cuenta(wf(f"      - uses: {uses}\n"), "uses_sin_ref_fija"), 1, uses)
        buenos = [f"actions/checkout@{SHA}", "actions/checkout@v4", "./.github/actions/local", "docker://alpine:3.20"]
        for uses in buenos:
            self.assertEqual(cuenta(wf(f"      - uses: {uses}\n"), "uses_sin_ref_fija"), 0, uses)
        # un job que llama a un workflow reutilizable externo sin ref también cuenta; el local no
        llamada = "name: s\non: push\npermissions: {}\njobs:\n  a:\n    uses: owner/repo/.github/workflows/w.yml@main\n  b:\n    uses: ./.github/workflows/w.yml\n"
        self.assertEqual(cuenta(llamada, "uses_sin_ref_fija"), 1)

    def test_jobs_sin_permisos(self):
        paso = "      - run: echo hola\n"
        self.assertEqual(cuenta(wf(paso, permisos_workflow=False), "jobs_sin_permisos"), 1)
        self.assertEqual(cuenta(wf(paso, permisos_workflow=True), "jobs_sin_permisos"), 0)
        self.assertEqual(cuenta(wf(paso, permisos_workflow=False, permisos_job=True), "jobs_sin_permisos"), 0)
        dos = ("name: s\non: push\njobs:\n  a:\n    runs-on: x\n    permissions: {}\n    steps: []\n  b:\n    runs-on: x\n    steps: []\n")
        self.assertEqual(cuenta(dos, "jobs_sin_permisos"), 1)

    def test_accion_compuesta(self):
        accion = ("name: a\nruns:\n  using: composite\n  steps:\n    - run: echo ${{ inputs.nombre }}\n      shell: bash\n"
                  "    - uses: owner/otra@main\n")
        r = lw.analizar_texto(accion, ".github/actions/a/action.yml", tipo="accion")
        self.assertEqual((r["errores"], r["inyeccion_run"], r["uses_sin_ref_fija"], r["jobs_sin_permisos"]), ([], 1, 1, 0))
        self.assertEqual(lw.analizar_texto("name: a\n", "x", tipo="accion")["errores"], ["acción sin `runs`"])


class TrinqueteSintetico(unittest.TestCase):
    @staticmethod
    def medido(**cuentas) -> dict:
        base = {"errores": [], "inyeccion_run": 0, "uses_sin_ref_fija": 0, "jobs_sin_permisos": 0}
        return {"w.yml": {**base, **cuentas}}

    def test_cuentas_iguales_a_la_base_pasan(self):
        self.assertEqual(lw.comparar(self.medido(inyeccion_run=2), {"w.yml": {"inyeccion_run": 2}}), [])
        self.assertEqual(lw.comparar(self.medido(), {}), [])

    def test_una_cuenta_que_sube_falla(self):
        p = lw.comparar(self.medido(inyeccion_run=3), {"w.yml": {"inyeccion_run": 2}})
        self.assertEqual(p, ["w.yml: inyeccion_run: sube a 3 (base 2)"])

    def test_una_cuenta_que_baja_sin_actualizar_la_base_falla(self):
        p = lw.comparar(self.medido(inyeccion_run=1), {"w.yml": {"inyeccion_run": 2}})
        self.assertEqual(len(p), 1)
        self.assertIn("baja a 1 (base 2)", p[0])
        self.assertIn("--escribir-base", p[0])

    def test_un_workflow_nuevo_con_cuenta_mayor_que_cero_falla_y_a_cero_pasa(self):
        p = lw.comparar(self.medido(inyeccion_run=1), {})
        self.assertEqual(p, ["w.yml: inyeccion_run: sube a 1 (base 0) — fichero nuevo: debe empezar en 0"])
        self.assertEqual(lw.comparar(self.medido(), {}), [])

    def test_cada_metrica_tiene_su_propia_base(self):
        p = lw.comparar(self.medido(uses_sin_ref_fija=1, jobs_sin_permisos=1), {"w.yml": {"inyeccion_run": 0}})
        self.assertEqual(len(p), 2)

    def test_yaml_invalido_falla_aunque_las_cuentas_coincidan(self):
        m = self.medido()
        m["w.yml"]["errores"] = ["YAML inválido: x"]
        self.assertEqual(lw.comparar(m, {}), ["w.yml: YAML inválido: x"])

    def test_una_base_con_un_fichero_que_ya_no_existe_o_una_metrica_rara_falla(self):
        self.assertEqual(len(lw.comparar(self.medido(), {"borrado.yml": {"inyeccion_run": 1}})), 1)
        self.assertEqual(len(lw.comparar(self.medido(), {"w.yml": {"otra": 1}})), 1)

    def test_cuentas_solo_lista_los_ficheros_con_algo(self):
        m = {**self.medido(), "v.yml": self.medido(jobs_sin_permisos=2)["w.yml"]}
        self.assertEqual(lw.cuentas(m), {"v.yml": {"jobs_sin_permisos": 2}})

    def test_de_extremo_a_extremo_en_una_carpeta_temporal(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            (raiz / ".github/workflows").mkdir(parents=True)
            (raiz / ".github/workflows/bien.yml").write_text(wf("      - run: echo hola\n"), encoding="utf-8")
            (raiz / ".github/workflows/rota.yml").write_text("on: [push\n", encoding="utf-8")
            (raiz / ".github/workflows/nueva.yaml").write_text(wf("      - run: echo ${{ github.head_ref }}\n"), encoding="utf-8")
            m = lw.medir(raiz)
            self.assertEqual(sorted(m), [".github/workflows/bien.yml", ".github/workflows/nueva.yaml", ".github/workflows/rota.yml"])
            p = lw.comparar(m, {})
            self.assertEqual(len(p), 2, p)
            self.assertTrue(any("rota.yml: YAML inválido" in x for x in p))
            self.assertTrue(any("nueva.yaml: inyeccion_run: sube a 1" in x for x in p))
            # corregida la interpolación (pasa a `env:`) y reparado el YAML, la comparación queda limpia
            (raiz / ".github/workflows/rota.yml").write_text(wf("      - run: echo hola\n"), encoding="utf-8")
            (raiz / ".github/workflows/nueva.yaml").write_text(
                wf("      - env:\n          R: ${{ github.head_ref }}\n        run: echo \"$R\"\n"), encoding="utf-8")
            self.assertEqual(lw.comparar(lw.medir(raiz), {}), [])


class SalidaDeActionlint(unittest.TestCase):
    SALIDA = (
        ".github/workflows/a.yml:186:3: unexpected key \"queue\" for \"concurrency\" section. expected one of \"group\" [syntax-check]\n"
        "   |\n186 |   queue: max\n   |   ^~~~~~\n"
        ".github/workflows/a.yml:20:7: property \"result\" is not defined in object type {outputs: {x: string}} [expression]\n"
        ".github/workflows/b.yml:274:9: shellcheck reported issue in this script: SC2086:info:1:94: Double quote [shellcheck]\n"
    )

    def test_cuenta_por_fichero_y_separa_shellcheck(self):
        self.assertEqual(lw.parsear_actionlint(self.SALIDA),
                         {"actionlint": {".github/workflows/a.yml": 2}, "shellcheck": {".github/workflows/b.yml": 1}})
        self.assertEqual(lw.parsear_actionlint(""), {"actionlint": {}, "shellcheck": {}})

    def test_comparacion_con_la_base_de_actionlint(self):
        medido = {"version": "1.7.12", "avisos": {"a.yml": 2}, "shellcheck": {"version": "0.12.0", "avisos": {"b.yml": 1}}}
        base = {"version": "1.7.12", "avisos": {"a.yml": 2}, "shellcheck": {"version": "0.12.0", "avisos": {"b.yml": 1}}}
        self.assertEqual(lw.comparar_actionlint(medido, base), [])
        sube = {**medido, "avisos": {"a.yml": 3, "c.yml": 1}}
        self.assertEqual(len(lw.comparar_actionlint(sube, base)), 2)
        baja = {**medido, "shellcheck": {"version": "0.12.0", "avisos": {}}}
        self.assertEqual(len(lw.comparar_actionlint(baja, base)), 1)
        sin_shellcheck = {"version": "1.7.12", "avisos": {"a.yml": 2}, "shellcheck": None}  # sin shellcheck en el PATH no se compara
        self.assertEqual(lw.comparar_actionlint(sin_shellcheck, base), [])


class Repositorio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = lw.cargar_base(ROOT)
        cls.medido = lw.medir(ROOT)

    def test_los_workflows_reales_son_yaml_valido_con_jobs_y_desencadenador(self):
        self.assertGreaterEqual(len(self.medido), 1)
        self.assertEqual({rel: m["errores"] for rel, m in self.medido.items() if m["errores"]}, {})

    def test_las_cuentas_reales_coinciden_con_la_linea_base(self):
        """Trinquete: sube = falla; baja sin actualizar `motor/configuracion/lint_workflows_base.json` = falla."""
        self.assertEqual(lw.comparar(self.medido, self.base["workflows"]), [])

    def test_la_base_declara_como_se_midio(self):
        self.assertIn("_fuente", self.base)
        self.assertIn("2026-12-18", self.base["_fuente"])
        self.assertTrue(set(self.base) >= {"workflows", "actionlint"})

    def test_ningun_workflow_interpola_texto_libre_del_evento_en_un_run(self):
        """Más estricto que la base: `github.event.*` y `github.head_ref` son texto que controla un tercero; hoy solo hay `inputs.*`."""
        libres = [h for m in self.medido.values() for h in m["hallazgos"]
                  if h["metrica"] == "inyeccion_run" and ("github.event." in h["detalle"] or "github.head_ref" in h["detalle"])]
        self.assertEqual(libres, [])

    @unittest.skipUnless(shutil.which("actionlint"), "sin actionlint")
    def test_actionlint_no_sube_ni_baja_respecto_a_la_base(self):
        previsto = self.base["actionlint"]
        hallado = lw.ejecutar_actionlint(ROOT)
        if hallado["version"] != previsto["version"]:
            self.skipTest(f"actionlint {hallado['version']} distinto del de la base ({previsto['version']}): mide de nuevo con esa versión")
        if hallado["shellcheck"] and hallado["shellcheck"]["version"] != (previsto.get("shellcheck") or {}).get("version"):
            hallado["shellcheck"] = None  # otra versión de shellcheck: sus avisos no son comparables
        self.assertEqual(lw.comparar_actionlint(hallado, previsto), [])


if __name__ == "__main__":
    unittest.main()
