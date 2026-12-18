"""T-599 PR 3a (diseño T-395 §3, §6): kinds `historico_m06` / `historico_m08` en el registro de publicaciones del visor.

Valores esperados literales (fechas, ids, kinds); las fechas se contrastan además con el texto del BOE de cada elección.
"""
import hashlib
import json
import unittest
from pathlib import Path

from herramientas import registro_publicaciones_visor as reg

ROOT = Path(__file__).resolve().parents[2]
SHA_A, SHA_B, SHA_C = "a" * 64, "b" * 64, "c" * 64


def _blob(*partes):
    return hashlib.sha1("|".join(partes).encode()).hexdigest()  # un activo distinto por entrada (el registro rechaza repetidos)


def _entrada(kind="historico_m08", run="1001", provincia="nac22", eleccion="2019-11", fecha="2019-11-10", sha=SHA_A, **extra):
    stage = "M08" if kind == "historico_m08" else "M06"
    blob = _blob(kind, run, provincia, eleccion)
    e = {
        "id": f"h{stage.lower()}-{provincia}_h{eleccion.replace('-', '_')}-{run}",
        "kind": kind, "asset_type": "electoral_product" if stage == "M08" else "territorial_product", "stage": stage,
        "source_type": "repository_blob", "blob_sha": blob, "repository": "o/r",
        "immutable_location": f"github-git-blob://o/r/{blob}", "sha256": sha,
        "territory_id": provincia, "historico_id": f"{provincia}_h{eleccion.replace('-', '_')}",
        "fuente": "historico_epoca", "run_id": run, "election_date": fecha,
        "election_id": f"generales_{provincia}_{fecha}", "expected_districts": 3,
        "label": f"{stage} · histórico {fecha} · run {run}", "publication_status": "PUBLICABLE",
        "datos_epoca": {"seccionado": "2020", "padron": "2020", "k_oficial": 3},
        "semaforo": "verde", "aviso_epoca": None,
    }
    if stage == "M08":
        e["puerta"] = {"estado": "PASS", "m07": "PASS", "sha256": SHA_C}
        e["linaje"] = {"m06_sha256": SHA_B}
    e.update(extra)
    return e


def _par(run="1001", provincia="nac22", eleccion="2019-11", fecha="2019-11-10"):
    m06 = _entrada("historico_m06", run, provincia, eleccion, fecha, sha=SHA_B)
    m08 = _entrada("historico_m08", run, provincia, eleccion, fecha, sha=SHA_A)
    return [m06, m08]


def _registro(*entradas):
    return {"schema": reg.SCHEMA, "products": [e for lote in entradas for e in (lote if isinstance(lote, list) else [lote])], "ensembles": []}


class Fechas(unittest.TestCase):
    # D8 (T-395): valores literales y contraste con el texto del BOE de cada elección (fuente independiente del código).
    LITERALES = {"2011-11": "2011-11-20", "2015-12": "2015-12-20", "2016-06": "2016-06-26", "2019-04": "2019-04-28", "2019-11": "2019-11-10"}
    EN_EL_BOE = {"2011-11": "20 de noviembre de 2011", "2015-12": "20 de diciembre de 2015", "2016-06": "26 de junio de 2016",
                 "2019-04": "28 de abril de 2019", "2019-11": "10-11-2019"}

    def test_tabla_literal(self):
        self.assertEqual(reg.ELECCIONES_HISTORICO, self.LITERALES)

    def test_cada_fecha_figura_en_el_boe_de_su_eleccion(self):
        for eleccion, texto in self.EN_EL_BOE.items():
            f = ROOT / f"motor/configuracion/resultados_oficiales_congreso_{eleccion.replace('-', '_')}.json"
            with self.subTest(eleccion=eleccion):
                self.assertIn(texto, json.loads(f.read_text(encoding="utf-8"))["fuente"])


class EntradaValida(unittest.TestCase):
    def test_el_par_valido_se_acepta(self):
        reg.validate_registry(_registro(_par()))

    def test_las_cinco_elecciones_se_aceptan(self):
        for eleccion, fecha in Fechas.LITERALES.items():
            with self.subTest(eleccion=eleccion):
                reg.validate_registry(_registro(_par(eleccion=eleccion, fecha=fecha)))

    def test_ambar_exige_aviso_visible(self):
        for aviso, ok in (("Población estimada en parte", True), (None, False), ("", False)):
            m06, m08 = _par()
            for e in (m06, m08):
                e["semaforo"], e["aviso_epoca"] = "ambar", aviso
            with self.subTest(aviso=aviso):
                if ok:
                    reg.validate_registry(_registro(m06, m08))
                else:
                    with self.assertRaisesRegex(ValueError, "aviso_epoca"):
                        reg.validate_registry(_registro(m06, m08))

    def test_rechazos_por_campo(self):
        casos = {
            "sin historico_id": ({"historico_id": None}, "historico_id"),
            "historico_id de otra elección": ({"historico_id": "nac22_h2019_04"}, "historico_id"),
            "historico_id de otra provincia": ({"historico_id": "nac01_h2019_11"}, "historico_id"),
            "fecha fuera de la tabla": ({"election_date": "2019-11-11", "election_id": "g_2019-11-11"}, "election_date"),
            "sin fecha": ({"election_date": None, "election_id": None}, "election_date"),
            "canonical presente": ({"canonical": True}, "canonical"),
            "k oficial distinto": ({"datos_epoca": {"seccionado": "2020", "padron": "2020", "k_oficial": 2}}, "k_oficial"),
            "fuente distinta": ({"fuente": "otra"}, "fuente"),
            "semáforo rojo": ({"semaforo": "rojo"}, "semaforo"),
            "no publicable": ({"publication_status": "BLOQUEADO"}, "publication_status"),
            "sin label": ({"label": None}, "label"),
        }
        for nombre, (cambio, texto) in casos.items():
            with self.subTest(nombre):
                m06, m08 = _par()
                m08.update(cambio)
                with self.assertRaisesRegex(ValueError, texto):
                    reg.validate_registry(_registro(m06, m08))

    def test_puerta_no_pass_se_rechaza(self):
        m06, m08 = _par()
        m08["puerta"]["estado"] = "FAIL"
        with self.assertRaisesRegex(ValueError, "puerta"):
            reg.validate_registry(_registro(m06, m08))

    def test_el_id_historico_debe_existir_en_su_contrato(self):
        m06, m08 = _par(provincia="nac99")
        with self.assertRaisesRegex(ValueError, "historico_id"):
            reg.validate_registry(_registro(m06, m08))


class Par(unittest.TestCase):
    def test_m08_sin_m06_se_rechaza(self):
        with self.assertRaisesRegex(ValueError, "PAR_HISTORICO_INCOMPLETO"):
            reg.validate_registry(_registro(_par()[1]))

    def test_m06_sin_m08_se_rechaza(self):
        with self.assertRaisesRegex(ValueError, "PAR_HISTORICO_INCOMPLETO"):
            reg.validate_registry(_registro(_par()[0]))

    def test_runs_distintos_no_forman_par(self):
        m06 = _par(run="1001")[0]
        m08 = _par(run="1002")[1]
        with self.assertRaisesRegex(ValueError, "PAR_HISTORICO_INCOMPLETO"):
            reg.validate_registry(_registro(m06, m08))

    def test_linaje_de_otro_m06_se_rechaza(self):
        m06, m08 = _par()
        m08["linaje"]["m06_sha256"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "PAR_HISTORICO_INCOMPLETO"):
            reg.validate_registry(_registro(m06, m08))

    def test_un_m06_vigente_de_2023_no_sirve_de_par_historico(self):
        m08 = _par()[1]
        vigente = {"id": "m06-nac22-9", "kind": "canonical_m06", "asset_type": "territorial_product", "source_type": "repository_blob",
                   "blob_sha": "3" * 40, "repository": "o/r", "immutable_location": f"github-git-blob://o/r/{'3' * 40}",
                   "sha256": SHA_B, "territory_id": "nac22", "run_id": "1001", "canonical": True}
        with self.assertRaisesRegex(ValueError, "PAR_HISTORICO_INCOMPLETO"):
            reg.validate_registry(_registro(vigente, m08))

    def test_republicar_es_otro_par_con_run_mayor(self):
        r = _registro(_par(run="1001"), _par(run="1010"))
        reg.validate_registry(r)
        v = reg.historico_vigente(r, "2019-11", "historico_m08")
        self.assertEqual({k: e["run_id"] for k, e in v.items()}, {"nac22": "1010"})


class Aislamiento(unittest.TestCase):
    def _vigente(self):
        base = {"source_type": "repository_blob", "repository": "o/r", "territory_id": "nac22", "run_id": "500", "canonical": True}
        m06 = dict(base, id="m06-nac22-500", kind="canonical_m06", asset_type="territorial_product", blob_sha="4" * 40,
                   immutable_location=f"github-git-blob://o/r/{'4' * 40}", sha256="e" * 64)
        m08 = dict(base, id="m08-nac22-500", kind="canonical_m08", asset_type="electoral_product", blob_sha="5" * 40,
                   immutable_location=f"github-git-blob://o/r/{'5' * 40}", sha256="f" * 64)
        return [m06, m08]

    def test_coexisten_con_lo_vigente_sin_pisarse(self):
        r = _registro(self._vigente(), _par(run="9999"))  # run mayor que el vigente
        reg.validate_registry(r)
        self.assertEqual({e["kind"] for e in r["products"]}, {"canonical_m06", "canonical_m08", "historico_m06", "historico_m08"})
        cand = reg.make_candidate(_registro(self._vigente()), _par(run="9999"))
        self.assertEqual(len(cand["products"]), 4)

    def test_check_pairs_y_vigente_ignoran_el_historico(self):
        vig = self._vigente()
        reg.check_pairs(_registro(vig, _par(run="9999")), vig)  # solo mira los kinds canónicos
        solo = {e["territory_id"]: e["run_id"] for e in _registro(vig)["products"] if e["kind"] == "canonical_m08"}
        con = {e["territory_id"]: e["run_id"] for e in _registro(vig, _par(run="9999"))["products"] if e["kind"] == "canonical_m08"}
        self.assertEqual(solo, con)

    def test_un_historico_no_puede_ser_canonico(self):
        self.assertNotIn("historico_m06", reg.CANONICAL_KINDS)
        self.assertNotIn("historico_m08", reg.CANONICAL_KINDS)
        self.assertIn("historico_m08", reg.PRODUCT_KINDS)

    def test_dos_elecciones_de_la_misma_provincia_conviven(self):
        r = _registro(_par(eleccion="2019-11", fecha="2019-11-10"), _par(eleccion="2019-04", fecha="2019-04-28"))
        reg.validate_registry(r)


class ConsumidoresDeKinds(unittest.TestCase):
    """T-395 §6.5: los lectores del registro que filtran por kind no ven `historico_*`; si aparece uno nuevo, hay que revisarlo y declararlo aquí."""
    REVISADOS = [
        'motor/herramientas/archivar_artefactos_r2.py',
        'motor/herramientas/catalogo_procedencia.py',
        'motor/herramientas/composicion_m06.py',
        'motor/herramientas/espejo_registro_productos.py',
        'motor/herramientas/evaluar_publicacion_visor.py',
        'motor/herramientas/g10_materializar_checkpoints.py',
        'motor/herramientas/g10_public_product_manifest.py',
        'motor/herramientas/generar_datos_abiertos.py',
        'motor/herramientas/generar_estado_operativo.py',
        'motor/herramientas/generar_hemiciclo.py',
        'motor/herramientas/generar_nombres_comunidades_nacional.py',
        'motor/herramientas/historico_autonomico.py',
        'motor/herramientas/inventario_ids_no_canonicos.py',
        'motor/herramientas/legislatura_vigente.py',
        'motor/herramientas/linaje_m06_m08.py',
        'motor/herramientas/matriz_reconstruccion.py',  # M-A9GOB-13: solo cuenta los `canonical_m06` por run (blob_sha); no elige vigentes ni toca `historico_*`
        'motor/herramientas/p40_resolver.py',  # M-A6-11: `consistencia` lee TODOS los productos (id y sha256) sin filtrar por kind (los `historico_*` también); solo lectura
        'motor/herramientas/p50_resolver.py',
        'motor/herramientas/p70_resolver.py',
        'motor/herramientas/p75_doble_vuelta_r2.py',
        'motor/herramientas/preparar_visor_ejecucion.py',
        'motor/herramientas/publicar_doble_vuelta.py',
        'motor/herramientas/reagregacion_autonomicas.py',
        'motor/herramientas/registro_publicaciones_visor.py',
        'motor/herramientas/resultados_ligeros.py',
        'motor/herramientas/resultados_partidos.py',
        'motor/herramientas/verificar_blobs_registro.py',  # M-A6-10: lee TODOS los productos sin filtrar por kind (los `historico_*` también); solo lectura
    ]

    def test_no_hay_lectores_nuevos_sin_revisar(self):
        import re
        patron = re.compile(r'canonical_m08|vigente_por_eleccion|PRODUCTION_KINDS|get\("products"|\["products"\]')
        hallados = sorted(
            str(f.relative_to(ROOT)) for d in ("motor/herramientas", "motor/ddd_core") for f in (ROOT / d).rglob("*.py")
            if patron.search(f.read_text(encoding="utf-8", errors="replace")))
        self.assertEqual(hallados, self.REVISADOS)


if __name__ == "__main__":
    unittest.main()
