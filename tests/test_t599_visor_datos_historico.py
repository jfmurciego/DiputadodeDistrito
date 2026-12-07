"""T-599 PR 3b (diseño T-395 §5 C12 y C15): el histórico por época llega al sitio y a los resultados ligeros sin tocar lo vigente.

Valores esperados literales (rutas, filas CSV); el GeoJSON de entrada es sintético con la forma del M06/M08.
"""
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from herramientas import preparar_visor_ejecucion as pve
from herramientas import resultados_ligeros as rl

ROOT = Path(__file__).resolve().parents[1]


def _zip_geojson(nombre, features):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(nombre, json.dumps({"type": "FeatureCollection", "features": features}))
    return b.getvalue()


def _m08(n=3):
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]},
              "properties": {"district_id": i + 1, "district_pop": 1000 + i, "total_votes": 500 + i,
                             "winner_party": "PSOE" if i % 2 == 0 else "PP", "winner_votes": 300 + i, "winner_share": 0.6}}
             for i in range(n)]
    return _zip_geojson("m08.geojson", feats)


def _entrada(kind, run, eleccion="2019-11", fecha="2019-11-10", provincia="nac22", sha="a" * 64, **extra):
    e = {"id": f"{kind}-{run}", "kind": kind, "territory_id": provincia, "run_id": run, "sha256": sha, "blob_sha": f"{run:0>40}",
         "expected_districts": 3, "election_date": fecha, "label": f"{kind} {run}", "publication_status": "PUBLICABLE"}
    e.update(extra)
    return e


class SitioHistorico(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.tmp = Path(self._t.name)
        self.site = self.tmp / "site"
        self.mat = self.tmp / "mat"

    def _materializar(self, entry, contenido):
        d = self.mat / entry["id"]
        d.mkdir(parents=True)
        (d / "asset").write_bytes(contenido)

    def test_historico_va_a_su_propia_ruta_de_epoca(self):
        res = []
        for kind, stage in (("historico_m06", "m06"), ("historico_m08", "m08")):
            e = _entrada(kind, "1001")
            self._materializar(e, _m08())
            pve.add_registered_product(e, ROOT, self.mat, self.site, res)
            self.assertEqual(res[-1]["viewer_path"], f"data/results/epoca/2019-11/nac22/1001/{stage}.geojson")
            self.assertEqual(res[-1]["observed_districts"], 3)
            self.assertTrue((self.site / res[-1]["viewer_path"]).is_file())

    def test_lo_vigente_conserva_su_ruta(self):
        res = []
        e = _entrada("canonical_m08", "500", fecha="2023-07-23", canonical=True)
        self._materializar(e, _m08())
        pve.add_registered_product(e, ROOT, self.mat, self.site, res)
        self.assertEqual(res[0]["viewer_path"], "data/results/nac22/500/m08.geojson")

    def test_distritos_distintos_de_los_esperados_se_rechazan(self):
        e = _entrada("historico_m08", "1001", expected_districts=4)
        self._materializar(e, _m08(3))
        with self.assertRaisesRegex(ValueError, "distritos observados 3 != 4"):
            pve.add_registered_product(e, ROOT, self.mat, self.site, [])

    def test_elecciones_distintas_de_la_misma_provincia_no_se_pisan(self):
        res = []
        for eleccion, fecha in (("2019-11", "2019-11-10"), ("2019-04", "2019-04-28")):
            e = _entrada("historico_m08", "1001", eleccion=eleccion, fecha=fecha, id=f"h-{eleccion}")
            self._materializar(e, _m08())
            pve.add_registered_product(e, ROOT, self.mat, self.site, res)
        self.assertEqual(sorted(r["viewer_path"] for r in res),
                         ["data/results/epoca/2019-04/nac22/1001/m08.geojson", "data/results/epoca/2019-11/nac22/1001/m08.geojson"])

    def test_el_historico_se_ordena_detras_de_lo_vigente(self):
        items = [{"kind": k, "territory_id": "nac22", "label": k} for k in
                 ("historico_m06", "historico_m08", "static", "canonical_m06", "canonical_m08")]
        orden = [i["kind"] for i in pve._decorate_and_sort(items, ROOT)]
        self.assertEqual(orden, ["canonical_m08", "canonical_m06", "static", "historico_m08", "historico_m06"])


class ResultadosLigerosHistorico(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.tmp = Path(self._t.name)
        self.m08 = self.tmp / "m08"
        self.m08.mkdir()
        zips = {"500": _m08(3), "9999": _m08(3), "9000": _m08(3)}
        for run, datos in zips.items():
            (self.m08 / f"nac22_{run}.zip").write_bytes(datos)
        sha = lambda r: hashlib.sha256(zips[r]).hexdigest()  # noqa: E731
        self.registro = self.tmp / "registro.json"
        self.registro.write_text(json.dumps({"schema": "ddd.viewer-publication-registry/2.0", "ensembles": [], "products": [
            _entrada("canonical_m08", "500", fecha="2023-07-23", sha=sha("500"), canonical=True),
            _entrada("historico_m08", "9000", sha=sha("9000")),
            _entrada("historico_m08", "9999", sha=sha("9999")),
        ]}), encoding="utf-8")

    def test_la_salida_de_epoca_es_propia(self):
        self.assertEqual(rl.salida_de("2019-11-10", kind="historico_m08"), rl.SALIDA / "epoca" / "2019-11")
        self.assertEqual(rl.salida_de("2023-07-23"), rl.SALIDA)  # lo vigente, igual que antes

    def test_historico_escribe_el_run_mayor_de_su_eleccion(self):
        salida = self.tmp / "epoca" / "2019-11"
        man = rl.generar(salida, self.registro, m08_dir=self.m08, eleccion="2019-11-10", kind="historico_m08")
        self.assertEqual(man["territorios"]["nac22"]["run_id"], "9999")
        self.assertEqual(man["origen"], "motor/orchestracion/publicaciones_visor.json (historico_m08)")
        filas = (salida / "nac22.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(filas[0], "distrito,poblacion,votos_totales,ganador,votos_ganador,porcentaje_ganador")
        self.assertEqual(filas[1], "1,1000,500,PSOE,300,60.0000")
        self.assertEqual(len(filas), 4)

    def test_lo_vigente_no_ve_el_historico(self):
        salida = self.tmp / "vigente"
        man = rl.generar(salida, self.registro, m08_dir=self.m08)  # elección por defecto, kind canónico
        self.assertEqual(man["territorios"]["nac22"]["run_id"], "500")
        self.assertEqual(man["origen"], "motor/orchestracion/publicaciones_visor.json (canonical_m08)")

    def test_eleccion_historica_sin_entradas_falla_cerrado(self):
        with self.assertRaisesRegex(ValueError, "RESULTADOS_SIN_ENTRADAS"):
            rl.generar(self.tmp / "x", self.registro, m08_dir=self.m08, eleccion="2016-06-26", kind="historico_m08")

    def test_sha256_alterado_se_rechaza(self):
        (self.m08 / "nac22_9999.zip").write_bytes(_m08(2))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            rl.generar(self.tmp / "y", self.registro, m08_dir=self.m08, eleccion="2019-11-10", kind="historico_m08")


if __name__ == "__main__":
    unittest.main()
