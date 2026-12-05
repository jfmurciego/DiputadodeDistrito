"""T-599 PR 1 (diseño T-393 §2, §6): ids `<t>_hAAAA_MM` del histórico por época en `ddd_core.territorio_ids`.

Valores esperados literales (ids y fechas), no recalculados con el código bajo prueba.
"""
import sys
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


class VigentesIgualQueEn110(unittest.TestCase):
    """Los ids vigentes se resuelven exactamente como con la 1.1.0 (copia en legacy/): exhaustivo sobre los ids del catálogo vivo."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        from pathlib import Path
        import yaml
        raiz = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location("ti_110", raiz / "legacy/ddd_core/territorio_ids_v1.1.0_20261112.py")
        cls.viejo = importlib.util.module_from_spec(spec)
        sys.modules["ti_110"] = cls.viejo  # los dataclass lo necesitan
        spec.loader.exec_module(cls.viejo)
        cls.viejo.TABLA_MAESTRA = raiz / "configuracion/notacion_territorial.csv"  # su ROOT apunta a legacy/
        cls.addClassCleanup(sys.modules.pop, "ti_110", None)
        filas = yaml.safe_load((raiz / "configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))["territories"]
        cls.ids = [str(f["territory_id"]) for f in filas]

    def test_hay_ids_y_ninguno_es_historico(self):
        self.assertGreater(len(self.ids), 100)
        self.assertEqual([i for i in self.ids if ti.es_historico(i)], [])

    def test_mismas_respuestas_que_la_1_1_0(self):
        v = self.viejo
        for x in self.ids:
            with self.subTest(id=x):
                for nombre in ("resolver_id", "ambito", "es_nacional", "variantes"):
                    self.assertEqual(getattr(ti, nombre)(x), getattr(v, nombre)(x), nombre)
                for nombre in ("etiqueta", "notacion", "codigo_semilla", "id_legacy"):
                    try:
                        esperado = getattr(v, nombre)(x)
                    except Exception as exc:  # los congreso350_* no están en la tabla maestra: lanzan en las dos versiones
                        with self.assertRaises(Exception) as nuevo:
                            getattr(ti, nombre)(x)
                        self.assertEqual(type(nuevo.exception).__name__, type(exc).__name__)
                    else:
                        self.assertEqual(getattr(ti, nombre)(x), esperado, nombre)
                self.assertEqual(ti.mismo_territorio(x, x), v.mismo_territorio(x, x))

    def test_los_ids_viejos_y_los_codigos_tambien(self):
        v = self.viejo
        for t in v.tabla().values():
            for x in (t.id, t.codigo, t.id_legacy):
                with self.subTest(x=x):
                    self.assertEqual(ti.resolver_id(x), v.resolver_id(x))
                    self.assertEqual(ti.ambito(x), v.ambito(x))
                    self.assertEqual(ti.variantes(x), v.variantes(x))


if __name__ == "__main__":
    unittest.main()
