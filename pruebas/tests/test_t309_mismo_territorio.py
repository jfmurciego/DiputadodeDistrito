"""Congela los usos de `mismo_territorio` (T-309, fase 1): inventario por riesgo y sin usos nuevos sin clasificar.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-16 · ESTADO: candidato
CAMBIOS 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: `territorio_ids.mismo_territorio` acepta ids legacy (`congreso_alava` = `nac01`); endurecerlo exige `LECTURAS_LEGACY` a
  cero un ciclo (T-170) y toca ddd_core y ~30 herramientas (cambia huellas). Hasta entonces: el inventario versionado
  (`documentacion/INVENTARIO_MISMO_TERRITORIO_T309.tsv`, riesgo por ubicación) solo puede encoger; un fichero con un uso
  nuevo, o más usos que los inventariados, falla. Regenerar: `python pruebas/tests/test_t309_mismo_territorio.py --escribir`.
"""
from __future__ import annotations

import re
import sys
import unittest
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
INVENTARIO = RAIZ / "documentacion" / "INVENTARIO_MISMO_TERRITORIO_T309.tsv"
USO = re.compile(r"\bmismo_territorio\(")
DEFINICION = re.compile(r"^\s*def\s+mismo_territorio\(")
SIN_COMENTARIO = re.compile(r"^\s*#")


def riesgo(ruta: str) -> str:
    """ALTO: contratos y motor compartido (cambia huellas); MEDIO: herramientas que escriben o promueven; BAJO: el resto."""
    if ruta.startswith(("motor/ddd_core/", "motor/ddd_motor2/")):
        return "ALTO"
    nombre = Path(ruta).name
    if re.match(r"(promover|persistir|materializar|registrar|manifest|resolver|gestor|linaje|catalogo|consumir)", nombre):
        return "MEDIO"
    return "BAJO"


def contar() -> Counter:
    usos: Counter = Counter()
    for p in sorted((RAIZ / "motor").rglob("*.py")):
        for linea in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if USO.search(linea) and not DEFINICION.match(linea) and not SIN_COMENTARIO.match(linea):
                usos[p.relative_to(RAIZ).as_posix()] += 1
    return usos


def leer_inventario() -> dict[str, int]:
    out: dict[str, int] = {}
    for linea in INVENTARIO.read_text(encoding="utf-8").splitlines():
        if linea and not linea.startswith("#") and not linea.startswith("fichero\t"):
            f, n, _ = linea.split("\t")
            out[f] = int(n)
    return out


def texto(usos: Counter) -> str:
    cab = ["# T-309 fase 1: usos de `mismo_territorio(` en motor/ (sin la definición ni comentarios). Solo encoge.",
           "# Riesgo provisional por ubicación; el endurecimiento espera a LECTURAS_LEGACY a cero un ciclo (T-170).",
           "# Regenerar: python pruebas/tests/test_t309_mismo_territorio.py --escribir", "fichero\tusos\triesgo"]
    orden = {"ALTO": 0, "MEDIO": 1, "BAJO": 2}
    filas = sorted(usos.items(), key=lambda kv: (orden[riesgo(kv[0])], kv[0]))
    return "\n".join(cab + [f"{f}\t{n}\t{riesgo(f)}" for f, n in filas]) + "\n"


class UsosDeMismoTerritorio(unittest.TestCase):
    def test_ningun_uso_nuevo_ni_mayor_que_el_inventariado(self):
        base, hoy = leer_inventario(), contar()
        nuevos = {f: n for f, n in hoy.items() if n > base.get(f, 0)}
        self.assertEqual(nuevos, {}, "usos de `mismo_territorio` sin inventariar: usa la comparación estricta de ids "
                                     "(`territorio_ids.resolver_id`) o, si hace falta el alias legacy, justifícalo en el inventario")

    def test_el_inventario_no_lista_usos_ya_retirados(self):
        base, hoy = leer_inventario(), contar()
        retirados = {f: (n, hoy.get(f, 0)) for f, n in base.items() if hoy.get(f, 0) < n}
        self.assertEqual(retirados, {}, "ya hay menos usos: baja el inventario con --escribir (solo encoge)")

    def test_el_inventario_clasifica_cada_fila_por_riesgo(self):
        for linea in INVENTARIO.read_text(encoding="utf-8").splitlines():
            if linea and not linea.startswith(("#", "fichero\t")):
                f, _, r = linea.split("\t")
                self.assertEqual(r, riesgo(f), f)

    def test_detecta_un_uso_nuevo_en_un_texto(self):
        self.assertTrue(USO.search("x = mismo_territorio(a, b)"))
        self.assertFalse(DEFINICION.match("    x = mismo_territorio(a, b)"))
        self.assertTrue(DEFINICION.match("def mismo_territorio(a: str, b: str) -> bool:"))


if __name__ == "__main__":
    if "--escribir" in sys.argv:
        INVENTARIO.write_text(texto(contar()), encoding="utf-8", newline="\n")
    else:
        unittest.main()
