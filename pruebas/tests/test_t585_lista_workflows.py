"""T-585 (D-129, D-130, D-159, D-234, D-235): lista aprobada de workflows (PR 1 de la limpieza).

Diseño aprobado: PR #1110 (`archivo/docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/DISENO.md`), con seis botones (D-235).
Falla si: (1) hay un workflow fuera de la lista (aprobada o de transición) o falta uno aprobado;
(2) dos workflows tienen el mismo nombre visible (salvo el par de transición «P00 Campaña»);
(3) el botón (`workflow_dispatch`) no coincide con el diseño; un workflow con botón no empieza por «P»
y uno sin botón no empieza por «_» (salvo las excepciones listadas).
Los valores son literales del diseño, no recalculados del código. Cada PR posterior que retire o funda un workflow
acorta TRANSICION en el mismo commit (una entrada que ya no existe en disco también falla).
"""
import re
import unittest
from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows"

# Lista aprobada: fichero -> (nombre visible final, botón final). Seis botones (D-235).
APROBADOS = {
    "p00-campana.yml": ("P00 Campaña", True),
    "p10-fuentes.yml": ("P10 Fuentes", True),
    "p20-distritos.yml": ("P20 Distritos", False),
    "p30-resultados-electorales.yml": ("P30 Resultados electorales", False),
    "p40-publicacion.yml": ("P40 Publicación", True),
    "p50-publicacion-academica.yml": ("P50 Publicación académica", True),
    "p70-archivo.yml": ("P70 Archivo", True),
    "p80-verificacion-motor.yml": ("P80 Verificación del motor", True),
    "p90-automatico.yml": ("PAUT Automáticos", False),  # T-596 (D-239): P90, fusión y revisor en uno
    "p00-cadena.yml": ("P00 Campaña · paso interno (no se lanza)", False),  # T-591b (opción A): único paso interno
    "_reutilizable-puerta-validacion.yml": ("_Paso interno · puerta de validación", False),
    "seguridad.yml": ("P60 Seguridad", True),  # M-A8-19b (auditoría 18-12): informe semanal de pip-audit y ruff, solo lectura (séptimo botón: a confirmar por el propietario)
}

# Sin «_» pese a no tener botón: «P90 Automático» (diseño §B2); P20 y P30 pierden el botón (D-235) y su nombre
# final no está fijado en el diseño (se decide en la PR de formularios).
SIN_BOTON_SIN_GUION = {"PAUT Automáticos", "P20 Distritos", "P30 Resultados electorales",
                       "P00 Campaña · paso interno (no se lanza)"}  # T-591b: nombre elegido por el Planificador

# Transición: lo que existe hoy y el diseño retira, funde o cambia. fichero -> {nombre, boton, pr, que}.
# `pr` es la PR de la secuencia del diseño (§B6) que lo quita de aquí.
TRANSICION_RETIRADOS = {}  # T-591a-3c: la 00 y la Legislatura ya están en RETIRADOS
# Retirados: ya no existen en `.github/workflows/`; su última versión está en `archivo/legacy/workflows/`.
# fichero -> {pr, legacy}. Si reaparece uno, `comprobar` lo marca como fuera de la lista.
RETIRADOS = {
    "auto-merge.yml": {"pr": "T-596 PR 2 (D-239: dentro de PAUT)", "legacy": "auto-merge_v1.3.5_20261201.yml"},
    "revisor-pr.yml": {"pr": "T-596 PR 2 (D-239: dentro de PAUT)", "legacy": "revisor-pr_v1.1.4_20261201.yml"},
    "activacion-por-eleccion.yml": {"pr": "PR 3 (T-589)",
                                    "legacy": "activacion-por-eleccion_v1.1.4_20261130.yml"},
    "gestor-campanas.yml": {"pr": "PR 7a (T-591a-2)", "legacy": "gestor-campanas_v1.11.3_20261117.yml"},
    "ejecucion-completa-proyecto.yml": {"pr": "PR 7b (T-591a-3c)", "legacy": "ejecucion-completa-proyecto_v1.12.2_20261201.yml"},
    "preparacion-legislatura-vigente.yml": {"pr": "PR 7b (T-591a-3c)",
                                            "legacy": "preparacion-legislatura-vigente_v1.0.14_20261201.yml"},
    "espejo-guiones-so.yml": {"pr": "T-724c (opción B: dos jobs de PAUT)", "legacy": "espejo-guiones-so_v1.0.0_20261204.yml"},
}
# Aprobados cuyo nombre o botón de hoy aún difiere del final: fichero -> {nombre, boton, pr}.
TRANSICION_CAMBIOS = {
    "_reutilizable-puerta-validacion.yml": {"nombre": "Interno · P40 Puerta de validación", "pr": "PR 5"},
    "p20-distritos.yml": {"boton": True, "pr": "PR 4 (D-235: quitar el botón)"},
    "p30-resultados-electorales.yml": {"boton": True, "pr": "PR 4 (D-235: quitar el botón)"},
}
# Pares de nombre repetido admitidos hasta que la PR indicada borre el segundo.
NOMBRES_REPETIDOS_TRANSITORIOS = {}  # T-614: la 00 antigua ya no repite «P00 Campaña»


def leer(f: Path):
    doc = yaml.safe_load(f.read_text(encoding="utf-8"))
    disparos = doc.get("on", doc.get(True))  # PyYAML lee `on:` como True
    boton = isinstance(disparos, dict) and "workflow_dispatch" in disparos
    return str(doc["name"]).strip(), boton


def esperado(fichero: str):
    """(nombres admitidos, botones admitidos) hoy para un fichero de la lista."""
    if fichero in TRANSICION_RETIRADOS:
        t = TRANSICION_RETIRADOS[fichero]
        return {t["nombre"]}, {t["boton"]}
    nombre, boton = APROBADOS[fichero]
    cambio = TRANSICION_CAMBIOS.get(fichero, {})
    return {nombre, cambio.get("nombre", nombre)}, {boton, cambio.get("boton", boton)}


def comprobar(actuales: dict):
    """actuales: fichero -> (nombre, botón). Devuelve la lista de fallos (vacía = verde)."""
    fallos = []
    permitidos = set(APROBADOS) | set(TRANSICION_RETIRADOS)
    for f in sorted(set(actuales) - permitidos):
        fallos.append(f"workflow fuera de la lista aprobada: {f}")
    for f in sorted(set(APROBADOS) - set(actuales)):
        fallos.append(f"falta un workflow aprobado: {f}")
    for f in sorted(set(TRANSICION_RETIRADOS) - set(actuales)):
        fallos.append(f"{f} ya no existe: quítalo de TRANSICION_RETIRADOS ({TRANSICION_RETIRADOS[f]['pr']})")
    por_nombre = {}
    for f, (n, b) in actuales.items():
        por_nombre.setdefault(n, set()).add(f)
        if f not in permitidos:
            continue
        nombres, botones = esperado(f)
        if n not in nombres:
            fallos.append(f"{f}: nombre «{n}», el diseño dice {sorted(nombres)}")
        if b not in botones:
            fallos.append(f"{f}: {'tiene' if b else 'no tiene'} botón y el diseño dice lo contrario")
        if f in TRANSICION_RETIRADOS:
            continue  # sus nombres de hoy no cumplen el patrón; salen con su PR
        if b and not n.startswith("P"):
            fallos.append(f"{f}: con botón, «{n}» debe empezar por «P»")
        if not b and not n.startswith("_") and n not in SIN_BOTON_SIN_GUION and f not in TRANSICION_CAMBIOS:
            fallos.append(f"{f}: sin botón, «{n}» debe empezar por «_»")
    for n, fs in sorted(por_nombre.items()):
        if len(fs) > 1 and fs != NOMBRES_REPETIDOS_TRANSITORIOS.get(n):
            fallos.append(f"nombre visible repetido «{n}»: {sorted(fs)}")
    return fallos


class ListaWorkflows(unittest.TestCase):
    def actuales(self):
        return {f.name: leer(f) for f in sorted(WF.glob("*.yml"))}

    def test_main_cumple_la_lista(self):
        self.assertEqual(comprobar(self.actuales()), [])

    def test_transicion_coherente(self):
        self.assertFalse(set(TRANSICION_RETIRADOS) & set(APROBADOS))
        self.assertTrue(set(TRANSICION_CAMBIOS) <= set(APROBADOS))
        for t in TRANSICION_RETIRADOS.values():
            self.assertRegex(t["pr"], r"^PR \d")
        for t in TRANSICION_CAMBIOS.values():
            self.assertRegex(t["pr"], r"^PR \d")

    def test_retirados_fuera_de_disco_y_con_copia_en_legacy(self):
        self.assertFalse(set(RETIRADOS) & (set(APROBADOS) | set(TRANSICION_RETIRADOS)))
        for f, r in RETIRADOS.items():
            self.assertFalse((WF / f).exists(), f)
            self.assertTrue((WF.parents[1] / "archivo/legacy" / "workflows" / r["legacy"]).is_file(), r["legacy"])

    # Controles negativos: el test debe ponerse en rojo.
    def test_negativo_workflow_fuera_de_lista(self):
        a = self.actuales()
        a["nuevo-extra.yml"] = ("P99 Extra", True)
        self.assertTrue(any("fuera de la lista" in x for x in comprobar(a)))

    def test_negativo_nombre_repetido(self):
        a = self.actuales()
        a["p10-fuentes.yml"] = ("P20 Distritos", True)
        self.assertTrue(any("repetido" in x for x in comprobar(a)))

    def test_negativo_interno_con_boton(self):
        a = self.actuales()
        a["p00-cadena.yml"] = (a["p00-cadena.yml"][0], True)  # T-596: auto-merge.yml, retirado
        self.assertTrue(any("p00-cadena.yml" in x and "botón" in x for x in comprobar(a)))

    def test_negativo_falta_aprobado(self):
        a = self.actuales()
        del a["p70-archivo.yml"]
        self.assertTrue(any("falta un workflow aprobado" in x for x in comprobar(a)))

    def test_negativo_retirado_ya_borrado_sigue_en_lista(self):
        # T-591a-3c: sin retirados en transición, se simula uno que sigue en la lista y ya no existe.
        from unittest import mock
        with mock.patch.dict(TRANSICION_RETIRADOS, {"x-retirado.yml": {"nombre": "_X", "boton": True, "pr": "PR x", "que": "x"}}):
            self.assertTrue(any("ya no existe" in x for x in comprobar(self.actuales())))

    def test_negativo_retirado_que_reaparece(self):
        a = self.actuales()
        a["activacion-por-eleccion.yml"] = ("_P00 Campaña — Elección", True)
        self.assertTrue(any("fuera de la lista" in x for x in comprobar(a)))


if __name__ == "__main__":
    unittest.main()
