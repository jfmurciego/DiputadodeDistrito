"""T-491: medición de fallos repetidos (clasificación por catálogo y resumen por territorio).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Pruebas de la medición de fallos repetidos
FECHA: 2026-11-29
ESTADO: candidato
MOTIVO: T-491.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import unittest

from herramientas import medir_fallos_repetidos as m


def run(i, t, concl, dia, causas=(), wf="p00-campana.yml", dur_min=10, sha="a"):
    h = 8 + dur_min // 60
    mi = dur_min % 60
    return {"id": i, "workflow": wf, "concl": concl, "territorio": t, "causas": list(causas), "sha": sha,
            "creado": f"2026-11-{dia:02d}T08:00:00Z", "inicio": f"2026-11-{dia:02d}T08:00:00Z",
            "fin": f"2026-11-{dia:02d}T{h:02d}:{mi:02d}:00Z"}


class Clasificar(unittest.TestCase):
    def test_mensaje_del_catalogo(self):
        self.assertEqual(m.clasificar("Planificar", ["Resolver fases necesarias"],
                                      ["TERRITORIAL_READY_PAIR_INCOMPATIBLE: par de otro producto"]),
                         "par_incompatible")

    def test_familia_por_paso(self):
        self.assertEqual(m.clasificar("02 Generar distritos autonómicos / Generar y certificar distritos",
                                      ["Aplicar puerta de certificación territorial"], []),
                         "fam_puerta_certificacion_02")

    def test_mensaje_de_certificacion(self):
        self.assertEqual(m.clasificar("02 Generar", ["Aplicar puerta de certificación territorial"],
                                      ["Certificación territorial bloqueada: BLOCK"]),
                         "certificacion_territorial_bloqueada")

    def test_desconocido(self):
        self.assertEqual(m.clasificar("otro", ["paso"], ["algo nuevo"]), "sin_clasificar")


class Resumir(unittest.TestCase):
    def setUp(self):
        self.res = m.resumir([
            run(1, "nac01", "failure", 1, ["par_incompatible", "fam_encadenado"], sha="x"),
            run(2, "nac01", "failure", 2, ["par_incompatible"], sha="x"),
            run(3, "nac01", "success", 3),
            run(4, "nac02", "success", 1),
            run(5, "nac03", "failure", 1, ["fam_planificar"]),  # sin éxito: no cuenta para «a la primera»
            run(6, None, "success", 4),
            run(7, "nac02", "failure", 5, ["fam_gestor_e2e"], wf="gestor-campanas.yml"),  # no es una 00
        ])

    def test_a_la_primera_solo_00_con_exito(self):
        self.assertEqual((self.res["con_exito"], self.res["a_la_primera"], self.res["pct_a_la_primera"]), (2, 1, 50.0))

    def test_sin_territorio_se_cuenta_aparte(self):
        self.assertEqual(self.res["runs_00_sin_territorio"], 1)

    def test_minutos_fallidos(self):
        # 4 runs fallidos de 10 min de 7 runs de 10 min
        self.assertEqual((self.res["minutos_fallidos"], self.res["minutos_totales"]), (40, 70))

    def test_repetido_misma_causa(self):
        self.assertEqual(self.res["repetidos"],
                         [{"territorio": "nac01", "causa": "par_incompatible", "veces": 2, "mismo_head": 1}])

    def test_derivados_no_cuentan_como_causa(self):
        c = {x["causa"]: x for x in self.res["causas"]}
        self.assertNotIn("fam_encadenado", c)
        self.assertEqual(c["par_incompatible"]["derivados"], 1)

    def test_causas_ordenadas_por_minutos(self):
        c = {x["causa"]: x for x in self.res["causas"]}
        self.assertEqual((c["par_incompatible"]["runs"], c["par_incompatible"]["territorios"]), (2, 1))
        self.assertEqual(self.res["causas"][0]["causa"], "par_incompatible")

    def test_informe_menciona_metas(self):
        t = m.informe(self.res, "2026-11-01")
        self.assertIn("Meta: 90 %", t)
        self.assertIn("| nac01 | `par_incompatible` | 2 | 1 |", t)


if __name__ == "__main__":
    unittest.main()


class CampanaTitulosReales(unittest.TestCase):
    """Revisor de #1191: territorio e intentos de P00 Campaña salen del run-name real."""

    def test_territorio_del_run_name(self):
        t = "P00 Campaña · campaña · {} · legislatura vigente · Comprobar y lanzar"
        self.assertEqual(m.territorios_de_titulo(t.format("nac43")), "nac43")
        self.assertEqual(m.territorios_de_titulo(t.format("soria, huesca")), "huesca, soria")
        self.assertIsNone(m.territorios_de_titulo("P00 Campaña · campaña · prueba de humo"))

    def test_solo_cuentan_los_lanzamientos(self):
        self.assertTrue(m.es_intento_campana("P00 Campaña · campaña · nac43 · legislatura vigente · Comprobar y lanzar"))
        self.assertFalse(m.es_intento_campana("P00 Campaña · campaña · nac43 · legislatura vigente · Solo comprobar"))
        self.assertFalse(m.es_intento_campana("P00 Campaña · campaña · prueba de humo"))

    def test_resumir_reparte_varios_territorios(self):
        r = m.resumir([run(1, "huesca, soria", "success", 1), run(2, "soria", "success", 2)])
        self.assertEqual((r["con_exito"], r["a_la_primera"]), (2, 2))
