#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: validador de producción — cada comprobación tiene un test que falla al mutarla (cierra H-A4CERT-06)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Mutantes de las comprobaciones restantes y registro exhaustivo
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-17: «un test por comprobación»; complementa `test_mutacion_certificacion`). Revisión R6:
  S18 («más distritos de los esperados») cierra el hueco de S11, que solo cubría «menos»: la mutación `!=` → `<` de la comparación
  por provincia sobrevivía.
MOTIVO: `test_mutacion_certificacion` mutila doce comprobaciones de `validar_ejecucion.py`; quedaban sin mutante otras (salida ausente,
  geometría inválida, nulos, geometrías distritales, población frente al resumen, campos del contrato, mínimo municipal...). Aquí
  cada una se muta (copia en memoria con UNA sustitución de texto) y se exige que la copia mutada YA NO dé el fallo que da el
  validador real para un plan concreto. Además, un registro exhaustivo: cada punto de fallo del validador debe constar con el test que
  lo mata; una comprobación nueva o cambiada sin test hace fallar este módulo.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

import _territorio_validacion as T
from herramientas import validar_ejecucion as V

RUTA = T.ROOT / "motor/herramientas/validar_ejecucion.py"
S6 = "modulo_06_consolidar_distritos"


def _ruta(esc, clave):
    return Path(esc.cfg["modulos"][S6][clave])


def _editar_geo(esc, clave, funcion):
    """Reescribe un producto M06 (GeoJSON comprimido) tras aplicar `funcion` al GeoDataFrame."""
    ruta = _ruta(esc, clave)
    gdf = funcion(V.read_geo(ruta))
    T.m06().ensure_geojson_zip(gdf, str(ruta))


def _editar_resumen(esc, funcion):
    import pandas as pd
    ruta = _ruta(esc, "out_summary_csv")
    funcion(pd.read_csv(ruta)).to_csv(ruta, index=False)


# ---------------------------------------------------------------- escenarios: cada uno devuelve el Escenario ya preparado
def _salida_ausente(td):
    esc = T.Escenario(Path(td), T.filas_base())
    _ruta(esc, "out_summary_csv").unlink()
    return esc


def _geometria_nula(td):
    esc = T.Escenario(Path(td), T.filas_base())

    def f(g):
        g.loc[g.index[0], "geometry"] = None
        return g
    _editar_geo(esc, "out_geojson", f)
    return esc


def _nulo_en(columna):
    def build(td):
        esc = T.Escenario(Path(td), T.filas_base())

        def f(g):
            g[columna] = g[columna].astype(object)
            g.loc[g.index[0], columna] = None
            return g
        _editar_geo(esc, "out_geojson", f)
        return esc
    return build


def _cinco_geometrias_distritales(td):
    esc = T.Escenario(Path(td), T.filas_base())
    _editar_geo(esc, "out_district_geojson", lambda g: g.iloc[:5].copy())
    return esc


def _resumen_no_cuadra(td):
    esc = T.Escenario(Path(td), T.filas_base())

    def f(r):
        r.loc[0, "district_pop"] += 50
        return r
    _editar_resumen(esc, f)
    return esc


def _resumen_sin_poblacion(td):
    import pandas as pd
    esc = T.Escenario(Path(td), T.filas_base())
    _editar_resumen(esc, lambda r: pd.DataFrame({"district_id": r["district_id"]}))
    return esc


def _resumen_con_poblacion_nula(td):
    esc = T.Escenario(Path(td), T.filas_base())

    def f(r):
        r.loc[0, "district_pop"] = None
        return r
    _editar_resumen(esc, f)
    return esc


def _poblacion_de_seccion_nula(td):
    esc = T.Escenario(Path(td), T.filas_base())

    def f(g):
        g["POP_2025"] = g["POP_2025"].astype(float)
        g.loc[g.index[0], "POP_2025"] = None
        return g
    _editar_geo(esc, "out_geojson", f)
    return esc


def _contrato(**validation):
    return lambda td: T.Escenario(Path(td), T.filas_base(), validation=validation)


def _m05_ilegible(td):
    esc = T.Escenario(Path(td), T.filas_base(), filas_m05=T.filas_base())
    T._gdf(T.filas_base()).drop(columns=["district_id"]).to_file(Path(td) / "m05_asignado.geojson", driver="GeoJSON")
    return esc


def _reescribir_contrato(esc, cambios):
    """Cambia el contrato DESPUÉS de ejecutar M06 (M06 no admite estos contratos: aquí solo se ejerce el validador)."""
    import yaml
    cambios(esc.cfg)
    esc.params.write_text(yaml.safe_dump(esc.cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return esc


def _exencion_de_techo_no_admitida(td):
    """Exención de techo para la partición «01», que tiene K=3: solo vale para una partición atómica de un distrito (K=1)."""
    esc = T.Escenario(Path(td), T.filas_base())
    return _reescribir_contrato(esc, lambda cfg: cfg["validation"].update(population_cap_exempt_partitions=["01"]))


def _certificado_de_escalera_ilegible(td):
    esc = T.Escenario(Path(td), T.filas_base())
    salida = Path(td) / "m04_semillas.geojson"
    Path(str(salida) + ".certificado_escalera.json").write_text("{ no es json", encoding="utf-8")
    return _reescribir_contrato(esc, lambda cfg: cfg["modulos"].update(modulo_04_generar_semillas={"out_geojson": str(salida)}))


def _municipio_grande_en_un_solo_distrito(td):
    """Distritos 4 y 5 fusionados (K=5) y un municipio de 1.830 hab. (11 secciones) entero dentro: pide al menos 2 distritos."""
    grande = {(r, c): "02950" for r in (3, 4, 5) for c in (2, 3, 4, 5) if (r, c) != (5, 5)}
    f = T.filas_base(grande)
    for x in f:
        if x["district_id"] == 5:
            x["district_id"] = 4
    return T.Escenario(Path(td), f)


# nombre: (escenario, (texto, sustituto) de la mutación, fragmento del fallo que da el validador real y que la copia mutada ya no da)
MUTANTES = {
    "S01 salida ausente": (_salida_ausente, ("if not p.exists():fails.append", "if False:fails.append"), "falta salida resumen"),
    "S02 geometría nula": (_geometria_nula, ("        fails.append(str(exc))\n    expected=", "        pass\n    expected="), "GEOMETRY_NULL"),
    "S03 district_id nulo": (_nulo_en("district_id"), ("if sec[did].isna().any():fails.append", "if False:fails.append"), "district_id nulo"),
    "S04 identificador nulo": (_nulo_en("CUSEC_KEY"), ("if sec[sid].isna().any():fails.append", "if False:fails.append"),
                               "identificador de sección nulo"),
    "S05 geometrías distritales": (_cinco_geometrias_distritales, ("if len(dist)!=expected:fails.append", "if False:fails.append"),
                                   "geometrías distritales=5"),
    "S06 población de secciones frente al resumen": (_resumen_no_cuadra, ("elif abs(section_pop-summary_pop)>0.5:fails.append",
                                                                          "elif False:fails.append"), "población no conservada:"),
    "S07 resumen sin población": (_resumen_sin_poblacion, ("if not pop_col:fails.append", "if False:fails.append"),
                                  "resumen sin columna de población"),
    "S08 población del resumen ilegible": (_resumen_con_poblacion_nula, ("            fails.append(str(exc));summary_pop=float('nan')",
                                                                         "            summary_pop=float('nan')"), "población resumen M06"),
    "S09 población de sección ilegible": (_poblacion_de_seccion_nula, ("        fails.append(str(exc));section_pop=float('nan')",
                                                                       "        section_pop=float('nan')"), "población validación"),
    "S10 población ilegible en la disciplina municipal": (_poblacion_de_seccion_nula,
                                                          ("                fails.append(str(exc));work[pop]=pd.Series(", "                work[pop]=pd.Series("),
                                                          "población disciplina municipal"),
    "S11 distritos por provincia (menos de los esperados)": (_contrato(province_districts={"01": 4, "02": 2}),
                                                             ("if got!=exp:fails.append", "if False:fails.append"),
                                                             "provincia 01: distritos=3, esperados=4"),
    # R6: misma comparación que S11 en el sentido contrario. Con solo «menos» sobrevivía `!=` → `<`; con solo «más», `!=` → `>`.
    "S18 distritos por provincia (más de los esperados)": (_contrato(province_districts={"01": 2, "02": 2}),
                                                           ("if got!=exp:fails.append", "if got<exp:fails.append"),
                                                           "provincia 01: distritos=3, esperados=2"),
    "S12 campo provincial ausente": (_contrato(province_field="NOEXISTE"), ("            fails.append(f'falta campo provincial {province_field}')",
                                                                            "            pass"), "falta campo provincial NOEXISTE"),
    "S13 campo municipal ausente": (_contrato(municipality_field="NOEXISTE"),
                                    ("            fails.append(f'falta campo de disciplina municipal {municipality_discipline_field}')", "            pass"),
                                    "falta campo de disciplina municipal NOEXISTE"),
    "S14 asignación M05 ilegible": (_m05_ilegible, ("except Exception as exc:fails.append(f'asignación M05 ilegible: {exc}')",
                                                    "except Exception as exc:pass"), "asignación M05 ilegible"),
    "S15 mínimo municipal": (_municipio_grande_en_un_solo_distrito, ("if len(dids)<min_allowed and", "if False and"), "min=2"),
    "S16 exención de techo no admitida": (_exencion_de_techo_no_admitida,
                                          ("except CapExemptionError as exc:fails.append(str(exc));cap_exempt_ids=set()",
                                           "except CapExemptionError as exc:cap_exempt_ids=set()"), "exención de techo 01: K=3"),
    "S17 certificado de escalera ilegible": (_certificado_de_escalera_ilegible,
                                             ("except escalera_d268.EscaleraError as exc:fails.append(f'escalera D-268: {exc}');relaj=escalera_d268.VACIA",
                                              "except escalera_d268.EscaleraError as exc:relaj=escalera_d268.VACIA"),
                                             "escalera D-268: certificado de escalera ilegible"),
}

# Cada punto de fallo de `main()` y qué test lo mata. «p12:» = `test_mutacion_certificacion.CODIGO`/`PlanesMutados`;
# «Sxx» = MUTANTES de este módulo; «externo:» = módulo que mata el mutante (comprobado a mano: sin la línea, sus pruebas fallan).
REGISTRO = {
    "fails+=contract_key_failures(val)": "externo: test_validar_ejecucion_comprobaciones.ClavesDelContrato (línea de órdenes, una por clave)",
    "if not p.exists():fails.append(": "S01",
    "fails.append(str(exc))": "S02",
    "if sec[did].isna().any():fails.append(": "S03",
    "if sec[sid].isna().any():fails.append(": "S04",
    "if sec[sid].duplicated().any():fails.append(": "p12:D duplicados desactivado",
    "if k!=expected:fails.append(": "p12:E K desactivado",
    "if len(dist)!=expected:fails.append(": "S05",
    "fails.append(str(exc));section_pop=": "S09",
    "fails.append(str(exc));summary_pop=": "S08",
    "if not pop_col:fails.append(": "S07",
    "elif abs(section_pop-summary_pop)>0.5:fails.append(": "S06",
    "fails+=universe_failures(": "p12:H universo de secciones desactivado",
    "fails+=section_population_failures(": "p12:I población por sección desactivada",
    "fails+=baseline_failures(": "p12:J total y nº de secciones del contrato desactivados",
    "fails+=assignment_identity_failures(": "p12:K identidad M05→M06 desactivada",
    "except Exception as exc:fails.append(f'asignación M05 ilegible": "S14",
    "if disconnected:fails.append(": "p12:A contigüidad desactivada",
    "except CapExemptionError as exc:fails.append(": "S16",
    "except escalera_d268.EscaleraError as exc:fails.append(": "S17",
    "if below:fails.append(": "p12:C suelo desactivado",
    "if above:fails.append(": "p12:F techo desactivado",
    "fails.append(f'falta campo provincial": "S12",
    "if province_crossings:fails.append(": "p12:B provincia desactivada",
    "if got!=exp:fails.append(": "S11 (menos) y S18 (más): cada sentido mata una mutación direccional distinta",
    "fails.append(f'falta campo de disciplina municipal": "S13",
    "fails.append(str(exc));work[pop]=": "S10",
    "if municipality_violations:fails.append(": "p12:G máximo municipal relajado, L max_mixed del contrato; S15 mínimo",
}


def _puntos_de_fallo(fuente: str) -> list[str]:
    return [linea.strip() for linea in fuente.splitlines() if re.search(r"fails(\.append\(|\+=)", linea)]


def _clave_de(linea: str) -> str | None:
    if linea == "fails.append(str(exc))":
        return linea
    return next((k for k in REGISTRO if k != "fails.append(str(exc))" and k in linea), None)


class MutantesRestantes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fuente = RUTA.read_text(encoding="utf-8")

    def _salida(self, esc, modulo=None):
        try:
            rc, informe, salida = esc.validar(modulo)
        except Exception as exc:  # una copia mutada puede romperse en vez de fallar limpiamente: tampoco da el fallo
            return f"EXCEPCION {type(exc).__name__}: {exc}"
        texto = "\n".join(list((informe or {}).get("failures") or []) + [r for v in (informe or {}).get("municipality_violations") or [] for r in v["reasons"]])
        return texto + "\n" + salida

    def test_el_validador_real_da_cada_fallo_y_su_copia_mutada_no(self):
        for nombre, (escenario, parche, fragmento) in MUTANTES.items():
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                esc = escenario(td)
                self.assertIn(fragmento, self._salida(esc), f"{nombre}: el validador real no da «{fragmento}»")
                self.assertNotIn(fragmento, self._salida(esc, T.validador_mutado(self.fuente, parche)),
                                 f"{nombre}: la copia mutada sigue dando «{fragmento}»: la comprobación no se nota")

    def test_cada_mutante_es_una_sustitucion_distinta_sobre_un_texto_unico_del_codigo(self):
        parches = [parche for _, parche, _ in MUTANTES.values()]
        self.assertEqual(len(parches), len(set(parches)))
        for antiguo, _ in parches:
            self.assertEqual(self.fuente.count(antiguo), 1, antiguo)
        # S11 y S18 comparten punto a propósito (la comparación por provincia, en sentidos opuestos); ningún otro mutante repite punto.
        repetidos = {a for a, _ in parches if [x for x, _ in parches].count(a) > 1}
        self.assertEqual(repetidos, {"if got!=exp:fails.append"})


class RegistroExhaustivo(unittest.TestCase):
    def test_cada_punto_de_fallo_del_validador_consta_con_el_test_que_lo_mata(self):
        fuente = RUTA.read_text(encoding="utf-8")
        puntos = _puntos_de_fallo(fuente)
        self.assertGreaterEqual(len(puntos), 28, "el validador tiene menos puntos de fallo de los registrados: ¿se retiró una comprobación?")
        sin_test = [p for p in puntos if _clave_de(p) is None]
        self.assertEqual(sin_test, [], "comprobación nueva o cambiada del validador sin su test de mutación: añádela a MUTANTES y a REGISTRO")

    def test_todo_lo_registrado_sigue_en_el_codigo(self):
        puntos = _puntos_de_fallo(RUTA.read_text(encoding="utf-8"))
        usadas = {_clave_de(p) for p in puntos}
        self.assertEqual(sorted(set(REGISTRO) - usadas), [], "registro con un punto de fallo que ya no existe")

    def test_los_mutantes_de_este_modulo_y_de_p12_estan_en_el_registro(self):
        import test_mutacion_certificacion as P12
        nombres_p12 = {nombre for nombre, *_ in P12.CODIGO}
        for clave, test in REGISTRO.items():
            for referido in re.findall(r"p12:([^;]+)", test):
                self.assertIn(referido.strip().split(",")[0].strip(), nombres_p12, clave)
            for referido in re.findall(r"\bS\d\d\b", test):
                self.assertTrue(any(n.startswith(referido) for n in MUTANTES), f"{clave}: {referido} no existe")


if __name__ == "__main__":
    unittest.main()
