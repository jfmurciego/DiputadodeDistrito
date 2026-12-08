"""T-599 PR 1 (diseño T-393 §2, §6): ids `<t>_hAAAA_MM` del histórico por época en `ddd_core.territorio_ids`.

Valores esperados literales (ids y fechas), no recalculados con el código bajo prueba.
"""
import unittest

from ddd_core import territorio_ids as ti


class IdsHistorico(unittest.TestCase):
    def test_base_y_eleccion(self):
        self.assertEqual(ti.base_y_eleccion("nac22_h2019_11"), ("nac22", "2019-11"))
        self.assertEqual(ti.base_y_eleccion("nac01_h2011_11"), ("nac01", "2011-11"))
        self.assertEqual(ti.base_y_eleccion("nac22"), ("nac22", None))  # un id vigente no tiene elección

    def test_es_historico(self):
        self.assertTrue(ti.es_historico("nac22_h2019_11"))
        self.assertFalse(ti.es_historico("nac22"))
        self.assertFalse(ti.es_historico("nac22_h2019"))

    def test_resolver_id_devuelve_el_id_propio(self):
        for x in ("nac22_h2019_11", "nac52_h2015_12", "nac01_h2016_06", "nac01_h2019_04", "nac01_h2011_11"):
            self.assertEqual(ti.resolver_id(x), x)

    def test_formas_invalidas_fallan_cerrado(self):
        malos = (
            "NAC22_h2019_11",      # mayúsculas: la forma es en minúsculas
            "nac22_h2019-11",      # separador
            "nac22_h2019_1",       # mes de una cifra
            "nac22_h19_11",        # año de dos cifras
            "nac22_h2019_11_x",    # cola
            "aut01_h2019_11",      # el histórico es solo del Congreso
            "congreso_huesca_h2019_11",
        )
        for x in malos:
            with self.subTest(x=x), self.assertRaises(ti.IdTerritorioDesconocido):
                ti.resolver_id(x)

    def test_elecciones_sin_contrato_o_provincia_inexistente(self):
        for x in ("nac22_h2023_07",   # 2023 no es histórico (lo cubre el flujo vigente)
                  "nac22_h2010_01",   # sin contrato
                  "nac99_h2019_11"):  # provincia que no existe
            with self.subTest(x=x), self.assertRaises(ti.IdTerritorioDesconocido):
                ti.resolver_id(x)

    def test_territorio_es_el_de_la_provincia(self):
        t = ti.territorio("nac22_h2019_11")
        self.assertEqual((t.codigo, t.nombre_es, t.ambito), ("NAC22", "Huesca", "NAC"))
        self.assertEqual(ti.ambito("nac22_h2019_11"), "NAC")
        self.assertTrue(ti.es_nacional("nac22_h2019_11"))

    def test_etiqueta_lleva_la_eleccion(self):
        self.assertEqual(ti.etiqueta("nac22_h2019_11"), "NAC22 · Huesca (2019-11)")
        self.assertEqual(ti.etiqueta("nac22"), "NAC22 · Huesca")  # lo vigente no cambia

    def test_no_es_el_mismo_territorio_que_el_vigente(self):
        self.assertFalse(ti.mismo_territorio("nac22_h2019_11", "nac22"))
        self.assertFalse(ti.mismo_territorio("nac22_h2019_11", "nac22_h2019_04"))
        self.assertTrue(ti.mismo_territorio("nac22_h2019_11", "nac22_h2019_11"))

    def test_variantes_solo_el_id_propio(self):
        self.assertEqual(ti.variantes("nac22_h2019_11"), ("nac22_h2019_11",))

    def test_carpeta_es_la_de_la_provincia(self):
        self.assertEqual(ti.carpeta_de(".", "nac22_h2019_11"), ti.carpeta_de(".", "nac22"))

    def test_lo_vigente_no_cambia(self):
        self.assertEqual(ti.resolver_id("NAC22"), "nac22")
        self.assertEqual(len(ti.variantes("nac22")), 2)  # el nuevo y el viejo, como en 1.1.0
        self.assertEqual(ti.resolver_id(ti.variantes("nac22")[1]), "nac22")
        self.assertEqual(len(ti.ids_nuevos("NAC")), 52)
        self.assertEqual(ti.ids_nuevos("NAC")[0], "nac01")
        with self.assertRaises(ti.IdTerritorioDesconocido):
            ti.resolver_id("nac22_x")


class VigentesSinCambio(unittest.TestCase):
    """Los ids vigentes se resuelven como siempre: exhaustivo sobre los ids del catálogo vivo y sobre cada fila de la tabla maestra,
    con el esperado leído de motor/configuracion/notacion_territorial.csv (fuente independiente del resolutor)."""

    @classmethod
    def setUpClass(cls):
        import csv
        from pathlib import Path
        import yaml
        raiz = Path(__file__).resolve().parents[2]
        lineas = [l for l in (raiz / "motor/configuracion/notacion_territorial.csv").read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
        cls.tabla = list(csv.DictReader(lineas))
        filas = yaml.safe_load((raiz / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))["territories"]
        cls.ids = [str(f["territory_id"]) for f in filas]
        cls.codigos = {r["codigo"].lower() for r in cls.tabla}

    def test_hay_ids_y_ninguno_es_historico(self):
        self.assertGreater(len(self.ids), 100)
        self.assertEqual([i for i in self.ids if ti.es_historico(i)], [])

    def test_cada_id_del_catalogo_vivo_se_resuelve_como_siempre(self):
        for x in self.ids:
            with self.subTest(id=x):
                if x.startswith("congreso350_"):  # variante 350 (D-76): no se migra y se devuelve tal cual
                    self.assertEqual((ti.resolver_id(x), ti.ambito(x), ti.variantes(x)), (x, "NAC350", (x,)))
                else:
                    self.assertIn(x, self.codigos)
                    self.assertEqual(ti.resolver_id(x), x)
                self.assertTrue(ti.mismo_territorio(x, x))

    def test_cada_fila_de_la_tabla_maestra(self):
        self.assertEqual(len(self.tabla), len({r["codigo"] for r in self.tabla}))
        for r in self.tabla:
            nuevo, viejo, codigo = r["codigo"].lower(), r["id_interno"].strip(), r["codigo"].strip()
            for x in (nuevo, codigo, viejo):
                with self.subTest(fila=nuevo, x=x):
                    self.assertEqual(ti.resolver_id(x), nuevo)
                    self.assertEqual(ti.ambito(x), r["ambito"].strip())
                    self.assertEqual(ti.etiqueta(x), f"{codigo} · {r['nombre_es'].strip()}")
                    self.assertEqual((ti.variantes(x)[0], set(ti.variantes(x))), (x, {x, nuevo, viejo}))
                    self.assertTrue(ti.mismo_territorio(x, nuevo))


if __name__ == "__main__":
    unittest.main()
