#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: mutación de la certificación — el validador de producción y el verificador independiente rechazan los planes inválidos
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Diez mutantes de plan y doce mutantes del código del validador
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-03 y -02).
MOTIVO: la auditoría fabricó diez planes inválidos sobre Aragón real (`a4_cert_scratch/mut.py`): el validador de producción dejaba
  pasar dos (una sección sin asignar y una población de sección alterada) y ningún test detectaba que se le desactivase una
  comprobación (0/7 mutantes de código). Aquí los mismos mutantes, sobre un territorio sintético de 36 secciones (sin datos reales
  ni red), con M06 real y el verificador independiente; y mutaciones del código del validador que ESTE test debe notar.
ANTERIOR: ninguna (fichero nuevo)
CRITERIOS: (1) el plan válido (M0) lo aceptan el validador y el verificador; (2) cada mutante lo rechaza el validador POR LA RAZÓN
  esperada (texto del fallo) y el verificador independiente por su fallo técnico; M2b (fuera de la tolerancia del 12 % pero dentro
  del suelo y el techo) lo acepta el validador a propósito: la tolerancia no es puerta de producción (criterio del propietario,
  se documenta aquí para que un cambio no pase inadvertido) y el verificador lo marca `BLOCKED_TARGET_TOLERANCE`; (3) para cada
  mutación de código (una comprobación desactivada o relajada) hay un plan para el que la copia mutada YA NO da el fallo que da
  el validador real: si alguien desactiva esa comprobación, el criterio (2) falla.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import _territorio_validacion as T

ROOT = T.ROOT


def _texto(informe: dict | None) -> str:
    """Fallos del validador más las razones por municipio (para distinguir `max=` de `mixtos=`)."""
    if not informe:
        return ""
    razones = [r for v in informe.get("municipality_violations") or [] for r in v["reasons"]]
    return "\n".join(list(informe.get("failures") or []) + razones)


# ---------------------------------------------------------------- mutantes de plan (sobre `filas_base`)
def _m1(f):  # distrito no contiguo: una sección del distrito 0 pasa al 2 (misma provincia, sin vecindad)
    T.seccion(f, 2, 0)["district_id"] = 2


def _m2a(f):  # distrito 2 por debajo del suelo duro (660 < 800): dos secciones pasan al distrito 1
    T.seccion(f, 0, 4)["district_id"] = 1
    T.seccion(f, 1, 4)["district_id"] = 1


def _m2b(f):  # distrito 1 a 850 (fuera del 12 %, dentro de [800; 1750])
    T.seccion(f, 2, 2)["district_id"] = 0


def _m3(f):  # sección repetida en dos distritos
    f.append({**T.seccion(f, 5, 5), "district_id": 4})


def _m4(f):  # sección sin asignar (distrito 4 queda en 830, dentro de límites)
    f.remove(T.seccion(f, 5, 3))


def _m5a(f):  # K-1: se fusionan los distritos 4 y 5
    for x in f:
        if x["district_id"] == 5:
            x["district_id"] = 4


def _m5b(f):  # K+1: el distrito 0 se parte en sus dos columnas
    for x in f:
        if x["district_id"] == 0 and x["_c"] == 0:
            x["district_id"] = 6


def _m6(f):  # distrito que cruza provincias: una sección de la provincia 01 pasa a un distrito de la 02
    T.seccion(f, 2, 0)["district_id"] = 3


def _m7(f):  # municipio pequeño (2 secciones, 340 hab.) partido entre dos distritos sin permiso
    T.seccion(f, 1, 1)["district_id"] = 1


def _m9(f):  # población de una sección alterada en los productos M06 (+100, dentro de todos los límites); el grafo no cambia
    T.seccion(f, 0, 2)["POP_2025"] += 100


# nombre: (mutación, ¿M06 acepta el plan?, texto del fallo del validador, fallo técnico del verificador independiente)
MUTANTES = {
    "M1_distrito_no_contiguo": (_m1, True, "desconectados", "disconnected_districts"),
    "M2a_poblacion_bajo_suelo_duro": (_m2a, True, "bajo límite", "hard_population_violations"),
    "M3_seccion_repetida": (_m3, False, "duplicados", "duplicate_sections"),
    "M4_seccion_sin_asignar": (_m4, True, "sin asignar", "section_universe_mismatch"),
    "M5a_K_menos_1": (_m5a, False, "distritos=5", "k_mismatch"),
    "M5b_K_mas_1": (_m5b, False, "distritos=7", "k_mismatch"),
    "M6_distrito_cruza_provincia": (_m6, False, "interprovinciales", "province_crossings"),
    "M7_municipio_partido_sin_permiso": (_m7, True, "fragmentación", "municipality_atomicity_violations"),
    "M9_poblacion_de_seccion_alterada": (_m9, True, "frente al grafo", "section_population_mismatch"),
}


def _plan(nombre: str) -> list[dict]:
    filas = T.filas_base()
    MUTANTES[nombre][0](filas)
    return filas


def _escenario(td: str, nombre: str) -> T.Escenario:
    """Escenario por nombre: los nueve mutantes, `M10` (M06 cambia la asignación de M05) y `MIXTO_2` (contrato con dos mixtos)."""
    raiz = Path(td)
    if nombre == "M10":  # un plan válido que M05 entrega y M06 cambia en una sección (solo lo ve el validador, con la salida M05)
        mutado = T.filas_base()
        T.seccion(mutado, 2, 1)["district_id"] = 1
        return T.Escenario(raiz, mutado, filas_m05=T.filas_base())
    if nombre == "MIXTO_2":  # municipio de 1.170 hab. repartido entre dos distritos mixtos: válido solo con max_mixed=2
        grande = {pos: "01950" for pos in ((0, 1), (1, 1), (2, 1), (0, 2), (1, 2), (2, 2), (0, 3))}
        return T.Escenario(raiz, T.filas_base(grande), validation={"max_mixed_districts_per_split_municipality": 2})
    return T.Escenario(raiz, _plan(nombre))


class PlanesMutados(unittest.TestCase):
    def test_m0_plan_valido_lo_aceptan_validador_y_verificador(self):
        with tempfile.TemporaryDirectory() as td:
            esc = T.Escenario(Path(td), T.filas_base())
            self.assertEqual(esc.m06_rc, 0, esc.m06_salida)
            rc, informe, salida = esc.validar()
            self.assertEqual(rc, 0, salida)
            self.assertEqual(informe["estado"], "PASS", informe)
            self.assertEqual(informe["failures"], [])
            self.assertEqual(informe["comprobaciones"]["no_ejecutadas"], {})
            ind = esc.verificar_independiente()
            self.assertEqual((ind["decision"], ind["technical_failures"]), ("PASS", []))

    def test_cada_mutante_lo_rechazan_el_validador_y_el_verificador_independiente(self):
        for nombre, (_, m06_acepta, fallo, tecnico) in MUTANTES.items():
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                esc = _escenario(td, nombre)
                self.assertEqual(esc.m06_rc == 0, m06_acepta, f"{nombre}: M06 rc={esc.m06_rc} {esc.m06_salida}")
                rc, informe, salida = esc.validar()
                self.assertEqual(rc, 3, f"{nombre}: el validador debe rechazar el plan\n{salida}")
                self.assertEqual(informe["estado"], "FAIL")
                self.assertIn(fallo, _texto(informe), f"{nombre}: rechazado, pero no por «{fallo}»:\n{salida}")
                ind = esc.verificar_independiente()
                self.assertEqual(ind["decision"], "BLOCKED_INDEPENDENT_VALIDATION", nombre)
                self.assertIn(tecnico, ind["technical_failures"], nombre)

    def test_m4_y_m9_los_dos_escapes_demostrados_sobre_aragon_estan_cerrados(self):
        """Antes (validador 1.3.8) ambos daban `[OK]`: M06 los acepta y la población cuadra entre sus propios productos."""
        casos = {"M4_seccion_sin_asignar": ("secciones del grafo sin asignar en el plan=1", "target_section_count"),
                 "M9_poblacion_de_seccion_alterada": ("población de secciones no conservada frente al grafo=1",
                                                     "población total no conservada frente al contrato")}
        for nombre, textos in casos.items():
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                esc = _escenario(td, nombre)
                self.assertEqual(esc.m06_rc, 0, "M06 acepta el plan: solo el validador lo puede parar")
                rc, informe, _ = esc.validar()
                self.assertEqual(rc, 3)
                for texto in textos:
                    self.assertIn(texto, _texto(informe))

    def test_m2b_fuera_de_tolerancia_dentro_de_limites_el_validador_lo_acepta_a_proposito(self):
        """La tolerancia del 12 % NO es una puerta de producción (criterio del propietario: medir y documentar, no cambiar)."""
        f = T.filas_base()
        _m2b(f)
        with tempfile.TemporaryDirectory() as td:
            esc = T.Escenario(Path(td), f)
            self.assertEqual(esc.m06_rc, 0, esc.m06_salida)
            rc, informe, salida = esc.validar()
            self.assertEqual((rc, informe["estado"]), (0, "PASS"), salida)
            ind = esc.verificar_independiente()
            self.assertEqual((ind["decision"], ind["technical_failures"]), ("BLOCKED_TARGET_TOLERANCE", []))
            self.assertEqual(ind["outside_target_tolerance"], [0, 1])

    def test_m10_m06_no_puede_cambiar_la_asignacion_que_le_entrega_m05(self):
        with tempfile.TemporaryDirectory() as td:
            esc = _escenario(td, "M10")
            self.assertEqual(esc.m06_rc, 0, esc.m06_salida)
            rc, informe, salida = esc.validar()
            self.assertEqual(rc, 3, salida)
            self.assertEqual(informe["failures"], ["asignación M06 distinta de la de M05: 1 secciones cambian de distrito "
                                                   f"({T.seccion(esc.filas, 2, 1)['CUSEC_KEY']})"])


# mutación de código: (nombre, (texto, sustituto), escenario, ¿el validador real da el fallo?, texto del fallo)
# La copia mutada ya NO debe dar ese fallo para ese plan: es lo que hace fallar a `PlanesMutados` si alguien desactiva la comprobación.
CODIGO = [
    ("A contigüidad desactivada", ("if n!=1:disconnected.append", "if n<0:disconnected.append"), "M1_distrito_no_contiguo", "desconectados"),
    ("B provincia desactivada", ("if len(provs)!=1:province_crossings.append", "if len(provs)<0:province_crossings.append"),
     "M6_distrito_cruza_provincia", "interprovinciales"),
    ("C suelo desactivado", ("    if below:fails.append", "    if False:fails.append"), "M2a_poblacion_bajo_suelo_duro", "bajo límite"),
    ("D duplicados desactivado", ("if sec[sid].duplicated().any():fails.append", "if False:fails.append"), "M3_seccion_repetida", "duplicados"),
    ("E K desactivado", ("if k!=expected:fails.append", "if False:fails.append"), "M5a_K_menos_1", "distritos=5"),
    ("F techo desactivado", ("    if above:fails.append", "    if False:fails.append"), "M5a_K_menos_1", "sobre límite"),
    ("G máximo municipal relajado", ("if len(dids)>max_allowed and", "if len(dids)>max_allowed+9 and"),
     "M7_municipio_partido_sin_permiso", "max=1"),
    ("H universo de secciones desactivado", ("fails+=universe_failures(", "_=universe_failures("), "M4_seccion_sin_asignar", "sin asignar"),
    ("I población por sección desactivada", ("fails+=section_population_failures(", "_=section_population_failures("),
     "M9_poblacion_de_seccion_alterada", "frente al grafo"),
    ("J total y nº de secciones del contrato desactivados", ("fails+=baseline_failures(", "_=baseline_failures("),
     "M4_seccion_sin_asignar", "target_section_count"),
    ("K identidad M05→M06 desactivada", ("fails+=assignment_identity_failures(", "_=assignment_identity_failures("), "M10",
     "asignación M06 distinta"),
]


class MutantesDelCodigoDelValidador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fuente = (ROOT / "motor/herramientas/validar_ejecucion.py").read_text(encoding="utf-8")

    def test_cada_comprobacion_desactivada_se_nota(self):
        for nombre, parche, plan, fallo in CODIGO:
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                esc = _escenario(td, plan)
                _, informe, salida = esc.validar()
                self.assertIn(fallo, _texto(informe), f"el validador real no da «{fallo}» para {plan}:\n{salida}")
                _, mutado, _ = esc.validar(T.validador_mutado(self.fuente, parche))
                self.assertNotIn(fallo, _texto(mutado), f"«{nombre}» no se nota: la copia mutada sigue dando «{fallo}» para {plan}")

    def test_max_mixed_se_lee_del_contrato_y_no_es_un_1_fijo(self):
        """Mutante L: volver al 1 fijo hace que el contrato con dos mixtos permitidos se rechace."""
        with tempfile.TemporaryDirectory() as td:
            esc = _escenario(td, "MIXTO_2")
            rc, informe, salida = esc.validar()
            self.assertEqual((rc, informe["estado"]), (0, "PASS"), salida)
            rc, informe, _ = esc.validar(T.validador_mutado(self.fuente, ("base_mixed=max_mixed_base(val)", "base_mixed=1")))
            self.assertEqual(rc, 3)
            self.assertIn("mixtos=2>1", _texto(informe))


if __name__ == "__main__":
    unittest.main()
