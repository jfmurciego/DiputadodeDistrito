#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas de las excepciones al suelo de población en los datos abiertos (M-A4CERT-13).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ COMPRUEBA: (1) `excepciones_publicas.declaradas` lee del contrato las exenciones del suelo con la fecha y el autor de cada decisión y falla
  cerrado si falta alguno; (2) `bloque` atribuye cada distrito sin suelo del producto M06 a la exención del contrato que lo explica (municipio en
  `municipality_codes`, partición en `hard_partition`), deja constancia de la exención que ningún distrito usa y falla cerrado ante un distrito
  sin suelo que ningún contrato explica; (3) los textos públicos (aviso de la ficha, línea del índice, sección del README) dicen lo que los datos
  dicen, sin afirmar de más y con el HTML escapado; (4) con un territorio sintético, `generar` escribe el bloque de INDEX.json, el aviso solo en
  la ficha del distrito exento, la línea del índice y la sección del README, reutiliza el territorio si el contrato no cambia y lo regenera si
  cambia la decisión, y `comprobar` detecta un INDEX, una ficha o un README que no siguen al contrato; (5) con el paquete real: todo territorio
  nacional cuyo contrato declara exenciones aparece en INDEX.json con su bloque, con su fila en el README y con el aviso en la ficha de cada
  distrito exento, y ninguno sin exenciones lleva bloque.
MOTIVO: sin estas pruebas un cambio del contrato (una exención nueva) o del generador dejaría distritos por debajo del suelo en los datos abiertos
  sin ningún aviso, que es lo que H-A4CERT-13 de la auditoría del 17-12-2026 encontró.
"""
import contextlib
import datetime
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import excepciones_publicas as ep  # noqa: E402
import generar_datos_abiertos as da  # noqa: E402
import resultados_ligeros as rl  # noqa: E402

T = "nac22"  # id nuevo de la tabla maestra (el generador filtra por el ámbito NAC del resolutor)
CONTRATOS = ROOT / "motor/territorios"
ABIERTOS = ROOT / "datos/abiertos"
DECISION = {"decided_at": "2026-11-01", "decided_by": "propietario", "reason": "motivo", "evidence": "evidencia"}


def contrato(**validation):
    return {"validation": validation, "territory_contract": {}}


def prop(i, pob=100, suelo=90.0, codigos="A", ratio=1.0, particion="X"):
    return {"district_id": i, "district_pop": pob, "population_floor": suelo, "population_target_ratio": ratio,
            "municipality_codes": codigos, "hard_partition": particion}


def bloque_de_ejemplo(**cambios):
    """Bloque `excepciones` de un territorio con el distrito público 2 exento por el municipio 08073."""
    blq = {"circunscripcion": "Murcia", "suelo_poblacion": 101456.785, "contrato": ep.ruta_contrato("nac30"),
           "exenciones": [{"tipo": "municipio", "codigo": "08073", "nombre": "Cornellá de Llobregat", "decidida_el": "2026-11-02",
                           "decidida_por": "propietario",
                           "distritos": [{"distrito": 2, "poblacion": 36684, "ratio_media": 0.3073}]}]}
    blq["exenciones"][0].update(cambios)
    return blq


class Declaradas(unittest.TestCase):
    def test_sin_exenciones_no_declara_nada(self):
        for cfg in (None, {}, contrato(), {"validation": None, "territory_contract": None}):
            self.assertEqual(ep.declaradas(cfg, "x"), [])

    def test_municipios_y_particiones_con_su_decision(self):
        cfg = contrato(population_floor_exempt_municipalities=["08073"],
                       population_floor_exempt_decisions={"08073": dict(DECISION)},
                       population_floor_exempt_partitions=["07-G01", "07-C02"],
                       population_floor_exempt_partition_decisions={
                           "07-C02": {**DECISION, "decided_at": "2026-10-31"}, "07-G01": {**DECISION, "decided_by": "regla: componente pequeño"}})
        cfg["territory_contract"] = {"population_floor_exempt_partitions": ["07-C02"]}  # repetida en el contrato: no se duplica
        self.assertEqual(
            [(d["tipo"], d["codigo"], d["decidida_el"], d["decidida_por"]) for d in ep.declaradas(cfg, "x")],
            [("municipio", "08073", "2026-11-01", "propietario"), ("particion", "07-C02", "2026-10-31", "propietario"),
             ("particion", "07-G01", "2026-11-01", "regla: componente pequeño")])

    def test_una_particion_solo_en_el_contrato_territorial_tambien_cuenta(self):
        cfg = contrato(population_floor_exempt_partition_decisions={"35-G01": dict(DECISION)})
        cfg["territory_contract"] = {"population_floor_exempt_partitions": ["35-G01"]}
        self.assertEqual([(d["tipo"], d["codigo"]) for d in ep.declaradas(cfg, "x")], [("particion", "35-G01")])

    def test_la_fecha_sin_comillas_de_yaml_vale(self):
        cfg = yaml.safe_load("validation:\n  population_floor_exempt_municipalities: ['08073']\n"
                             "  population_floor_exempt_decisions:\n    '08073': {decided_at: 2026-11-01, decided_by: propietario}\n")
        self.assertIsInstance(cfg["validation"]["population_floor_exempt_decisions"]["08073"]["decided_at"], datetime.date)
        self.assertEqual(ep.declaradas(cfg, "x")[0]["decidida_el"], "2026-11-01")

    def test_una_exencion_sin_decision_completa_falla_cerrado(self):
        casos = {
            "sin decisión": {},
            "decisión que no es un objeto": {"08073": "propietario"},
            "sin fecha": {"08073": {"decided_by": "propietario"}},
            "fecha con otro formato": {"08073": {"decided_at": "1-11-2026", "decided_by": "propietario"}},
            "sin autor": {"08073": {"decided_at": "2026-11-01"}},
            "autor en blanco": {"08073": {"decided_at": "2026-11-01", "decided_by": "  "}},
            "mapa de decisiones que no es un objeto": ["08073"],
        }
        for nombre, decisiones in casos.items():
            with self.subTest(nombre):
                cfg = contrato(population_floor_exempt_municipalities=["08073"], population_floor_exempt_decisions=decisiones)
                with self.assertRaisesRegex(ep.ErrorExcepciones, "EXCEPCION_SIN_DECISION nac08"):
                    ep.declaradas(cfg, "nac08")

    def test_contrato_ausente_o_ilegible_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ep.ErrorExcepciones, "CONTRATO_AUSENTE nac01"):
                ep.declaradas_de(Path(d), "nac01")
            (Path(d) / "nac01/config").mkdir(parents=True)
            (Path(d) / "nac01/config/nac01_2025.yaml").write_text("- una lista\n", encoding="utf-8")
            with self.assertRaisesRegex(ep.ErrorExcepciones, "CONTRATO_ILEGIBLE nac01"):
                ep.declaradas_de(Path(d), "nac01")


class Bloque(unittest.TestCase):
    def decl(self, tipo, codigo):
        return {"tipo": tipo, "codigo": codigo, "decidida_el": "2026-11-01", "decidida_por": "propietario"}

    def test_sin_exenciones_ni_distritos_exentos_no_hay_bloque(self):
        self.assertIsNone(ep.bloque("nac01", [], [prop(0), prop(1)], "Álava"))

    def test_el_distrito_sin_suelo_se_atribuye_al_municipio_exento(self):
        props = [prop(0, codigos="A"), prop(1, pob=60, suelo=0.0, codigos="08073", ratio=0.612345), prop(2, codigos="C")]
        blq = ep.bloque("nac08", [self.decl("municipio", "08073")], props, "Barcelona", {"08073": "Cornellá de Llobregat"})
        self.assertEqual(blq["suelo_poblacion"], 90.0)
        self.assertEqual(blq["contrato"], "motor/territorios/nac08/config/nac08_2025.yaml")
        self.assertEqual(blq["exenciones"], [{
            "tipo": "municipio", "codigo": "08073", "nombre": "Cornellá de Llobregat", "decidida_el": "2026-11-01",
            "decidida_por": "propietario", "distritos": [{"distrito": 2, "poblacion": 60, "ratio_media": 0.6123}]}])

    def test_sin_nombre_conocido_el_municipio_sale_solo_con_su_codigo(self):
        props = [prop(0), prop(1, suelo=0.0, codigos="08073")]
        self.assertNotIn("nombre", ep.bloque("nac08", [self.decl("municipio", "08073")], props, "Barcelona", {})["exenciones"][0])

    def test_los_codigos_con_particion_y_varios_municipios_se_leen(self):
        props = [prop(0), prop(1, pob=70, suelo=0.0, codigos="36004 | 36008 | 36026", particion="36"),
                 prop(2, pob=65, suelo=0.0, codigos="07002:07-C02 | 07015:07-C02", particion="07-C02")]
        decl = [self.decl("municipio", "36008"), self.decl("municipio", "07015"), self.decl("particion", "07-C02")]
        blq = ep.bloque("nac36", decl, props, "Pontevedra")
        self.assertEqual([[d["distrito"] for d in e["distritos"]] for e in blq["exenciones"]], [[2], [3], [3]])

    def test_solo_los_municipios_llevan_nombre(self):
        props = [prop(0), prop(1, suelo=0.0, codigos="36008", particion="07-C02")]
        blq = ep.bloque("nac36", [self.decl("municipio", "36008"), self.decl("particion", "07-C02")], props,
                        "Pontevedra", {"36008": "Cangas", "07-C02": "no es un municipio"})
        self.assertEqual([e.get("nombre") for e in blq["exenciones"]], ["Cangas", None])

    def test_si_todos_los_distritos_estan_exentos_no_se_publica_un_suelo(self):
        blq = ep.bloque("nac01", [self.decl("municipio", "A")], [prop(0, suelo=0.0, codigos="A")], "Álava")
        self.assertIsNone(blq["suelo_poblacion"])

    def test_un_municipio_no_se_confunde_con_otro_cuyo_codigo_lo_contiene(self):
        props = [prop(0), prop(1, suelo=0.0, codigos="108073 | 08073x")]
        with self.assertRaisesRegex(ep.ErrorExcepciones, "DISTRITO_EXENTO_SIN_DECISION"):
            ep.bloque("nac08", [self.decl("municipio", "08073")], props, "Barcelona")

    def test_una_exencion_que_ningun_distrito_usa_consta_sin_distritos(self):
        props = [prop(0), prop(1, suelo=0.0, codigos="35012")]
        blq = ep.bloque("nac35", [self.decl("municipio", "35012"), self.decl("particion", "35-G01")], props, "Las Palmas")
        self.assertEqual([(e["codigo"], len(e["distritos"])) for e in blq["exenciones"]], [("35012", 1), ("35-G01", 0)])

    def test_un_distrito_sin_suelo_que_ningun_contrato_explica_falla_cerrado(self):
        props = [prop(0), prop(1, suelo=0.0, codigos="99999")]
        with self.assertRaisesRegex(ep.ErrorExcepciones, "DISTRITO_EXENTO_SIN_DECISION nac01.*no declara ninguna exención"):
            ep.bloque("nac01", [], props, "Álava")
        with self.assertRaisesRegex(ep.ErrorExcepciones, "DISTRITO_EXENTO_SIN_DECISION nac01.*ninguna exención del contrato lo explica"):
            ep.bloque("nac01", [self.decl("municipio", "08073")], props, "Álava")

    def test_los_distritos_se_numeran_de_1_a_k(self):
        blq = ep.bloque("nac01", [self.decl("municipio", "A")], [prop(0, suelo=0.0, codigos="A"), prop(1, suelo=0.0, codigos="A")], "Álava")
        self.assertEqual([d["distrito"] for d in blq["exenciones"][0]["distritos"]], [1, 2])

    def test_sin_ratio_en_el_producto_el_distrito_no_lo_lleva(self):
        p = prop(0, suelo=0.0, codigos="A")
        del p["population_target_ratio"]
        self.assertNotIn("ratio_media", ep.bloque("nac01", [self.decl("municipio", "A")], [p], "Álava")["exenciones"][0]["distritos"][0])

    def test_las_firmas_del_contrato_y_del_bloque_coinciden(self):
        decl = [self.decl("municipio", "08073"), self.decl("particion", "07-C02")]
        blq = ep.bloque("nac08", decl, [prop(0), prop(1, suelo=0.0, codigos="08073")], "Barcelona")
        self.assertEqual(ep.firma_bloque(blq), ep.firma_declaradas(decl))
        self.assertEqual(ep.firma_bloque(None), [])
        for campo, valor in (("decidida_el", "2026-11-02"), ("decidida_por", "otra persona"), ("codigo", "08074"), ("tipo", "particion")):
            with self.subTest(campo):
                self.assertNotEqual(ep.firma_bloque(blq), ep.firma_declaradas([{**decl[0], campo: valor}, decl[1]]))

    def test_nombres_municipios_el_toponimo_espanol_manda_sobre_el_del_ine(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(ep.nombres_municipios(Path(d)), {})
            (Path(d) / "municipios_ine_2025.csv").write_text("codigo_ine,nombre_ine,poblacion_2025\n08073,Cornellà de Llobregat,1\n11031,San Fernando,2\n",
                                                             encoding="utf-8")
            (Path(d) / "toponimos_es.csv").write_text("codigo_ine,nombre_ine,nombre_es\n08073,Cornellà de Llobregat,Cornellá de Llobregat\n", encoding="utf-8")
            self.assertEqual(ep.nombres_municipios(Path(d)), {"08073": "Cornellá de Llobregat", "11031": "San Fernando"})


class Textos(unittest.TestCase):
    def test_aviso_de_la_ficha_del_distrito_exento(self):
        aviso = ep.aviso_html(bloque_de_ejemplo(), 2)
        for texto in (ep.MARCA, "Excepción al suelo de población", "36.684 habitantes", "el 0,31 de la media de los distritos del mapa",
                      "101.456,785 habitantes por distrito y este distrito queda por debajo", "decisión del propietario del proyecto (2 de noviembre de 2026)",
                      "el municipio 08073 (Cornellá de Llobregat)", "motor/territorios/nac30/config/nac30_2025.yaml", 'href="../INDEX.json"'):
            self.assertIn(texto, aviso)
        self.assertTrue(aviso.endswith("</p>\n"))

    def test_sin_suelo_publicado_el_aviso_no_habla_del_suelo(self):
        blq = bloque_de_ejemplo()
        blq["suelo_poblacion"] = None
        aviso = ep.aviso_html(blq, 2)
        self.assertIn("36.684 habitantes", aviso)
        self.assertNotIn("El suelo de población de este mapa", aviso)
        self.assertIn("Queda exento del suelo por decisión", aviso)

    def test_el_aviso_no_dice_por_debajo_si_el_distrito_no_lo_esta(self):
        blq = bloque_de_ejemplo()
        blq["exenciones"][0]["distritos"][0]["poblacion"] = 120000
        aviso = ep.aviso_html(blq, 2)
        self.assertIn("120.000 habitantes", aviso)
        self.assertIn("es de 101.456,785 habitantes por distrito.", aviso)
        self.assertNotIn("queda por debajo", aviso)

    def test_el_aviso_de_una_particion_no_nombra_municipios(self):
        aviso = ep.aviso_html(bloque_de_ejemplo(tipo="particion", codigo="07-C02", nombre="no debería salir"), 2)
        self.assertIn("la partición 07-C02,", aviso)
        self.assertNotIn("el municipio", aviso)

    def test_el_autor_que_no_es_el_propietario_se_cita_tal_cual(self):
        aviso = ep.aviso_html(bloque_de_ejemplo(decidida_por="regla: componente pequeño"), 2)
        self.assertIn("decisión (regla: componente pequeño) (2 de noviembre de 2026)", aviso)
        self.assertNotIn("del propietario", aviso)

    def test_el_aviso_se_escapa(self):
        aviso = ep.aviso_html(bloque_de_ejemplo(nombre="<script>alert(1)</script> & Cía"), 2)
        self.assertNotIn("<script>", aviso)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; Cía", aviso)

    def test_sin_distrito_exento_no_hay_aviso(self):
        self.assertEqual(ep.aviso_html(bloque_de_ejemplo(), 1), "")
        self.assertEqual(ep.aviso_html(None, 2), "")
        self.assertEqual(ep.aviso_indice(None), "")
        self.assertEqual(ep.aviso_indice(bloque_de_ejemplo(distritos=[])), "")

    def test_la_linea_del_indice_enlaza_cada_distrito_exento_una_vez(self):
        blq = bloque_de_ejemplo()
        blq["exenciones"].append({**blq["exenciones"][0], "codigo": "08074", "distritos": [
            {"distrito": 2, "poblacion": 1}, {"distrito": 10, "poblacion": 1}]})
        linea = ep.aviso_indice(blq)
        self.assertIn(ep.MARCA, linea)
        self.assertIn('<a href="distrito-2.html">2</a>, <a href="distrito-10.html">10</a>.', linea)
        self.assertEqual(linea.count('href="distrito-2.html"'), 1)

    def indice(self, **territorios):
        return {"territorios": {t: {"excepciones": {**b, "circunscripcion": c}} for t, (c, b) in territorios.items()}}

    def test_la_seccion_del_readme_lista_cada_exencion_aunque_no_tenga_distritos(self):
        vacia = bloque_de_ejemplo(codigo="35-G01", tipo="particion", distritos=[])
        texto = ep.seccion_readme(self.indice(nac30=("Murcia", bloque_de_ejemplo()), nac35=("Las Palmas", vacia)))
        self.assertTrue(texto.startswith("## Excepciones al suelo de población\n"))
        self.assertIn("| `nac30` | Murcia | el municipio 08073 (Cornellá de Llobregat) | 2 de noviembre de 2026 | propietario | 2 |", texto)
        self.assertIn("| `nac35` | Las Palmas | la partición 35-G01 | 2 de noviembre de 2026 | propietario | ninguno en este mapa |", texto)
        self.assertTrue(texto.endswith("\n\n"))

    def test_sin_exenciones_la_seccion_lo_dice(self):
        texto = ep.seccion_readme({"territorios": {"nac01": {"n_distritos": 3}}})
        self.assertIn("Ningún territorio de este paquete declara exenciones del suelo.", texto)
        self.assertNotIn("| Territorio |", texto)

    def test_una_barra_vertical_en_un_nombre_no_rompe_la_tabla(self):
        texto = ep.seccion_readme(self.indice(nac30=("Murcia", bloque_de_ejemplo(nombre="A|B"))))
        fila = next(f for f in texto.splitlines() if f.startswith("| `nac30`"))
        self.assertEqual(fila.count("|"), 7)


class Sintetico(unittest.TestCase):
    """Un territorio sintético con tres distritos, el segundo (interno 1, público 2) sin suelo."""

    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.addCleanup(self._d.cleanup)
        self.d = Path(self._d.name)
        self.m6 = self.zip_("x_m06.geojson", [{"properties": {
            "district_id": i, "district_pop": pob, "section_count": 5, "municipality_count": 1, "population_floor": suelo,
            "population_target_ratio": ratio, "municipality_codes": f"4200{i + 1}", "hard_partition": "42"}}
            for i, pob, suelo, ratio in ((0, 100, 90.0, 1.0), (1, 60, 0.0, 0.6), (2, 100, 90.0, 1.0))])
        m8 = self.zip_("x_m08.geojson", [{"properties": {"district_id": str(i), "district_pop": 100, "total_votes": 50, "winner_party": "PP",
                                                         "winner_votes": 20, "winner_share": 0.4}} for i in (0, 1, 2)])
        reg = {"products": [
            {"kind": "canonical_m06", "territory_id": T, "territory_label": "Congreso Soria", "run_id": "5", "blob_sha": "a" * 40,
             "sha256": rl.sha256(self.m6)},
            {"kind": "canonical_m08", "territory_id": T, "run_id": "5", "blob_sha": "b" * 40, "sha256": rl.sha256(m8)}]}
        self.reg = self.d / "reg.json"
        self.reg.write_text(json.dumps(reg))
        self.res = self.d / "res"
        rl.generar(self.res, self.reg, m08_dir=self.carpeta({T: m8}, "m8"))
        self.zips = self.carpeta({T: self.m6}, "m6")
        self.out = self.d / "out"
        self.contratos = self.d / "contratos"
        self.escribir_contrato(exento=True)
        self.distritos = self.d / "distritos"  # tabla INE sintética: el test no depende de los municipios reales
        self.distritos.mkdir()
        (self.distritos / "municipios_ine_2025.csv").write_text("codigo_ine,nombre_ine,poblacion_2025\n42002,Villa de Prueba,60\n", encoding="utf-8")

    @staticmethod
    def zip_(nombre, feats):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr(nombre, json.dumps({"features": feats}))
        return b.getvalue()

    def carpeta(self, zips, nombre):
        p = self.d / nombre
        p.mkdir()
        for t, z in zips.items():
            (p / f"{t}_5.zip").write_bytes(z)
        return p

    def escribir_contrato(self, exento, decision=None):
        val = {}
        if exento:
            val = {"population_floor_exempt_municipalities": ["42002"],
                   "population_floor_exempt_decisions": {"42002": decision or dict(DECISION)}}
        ruta = self.contratos / T / "config" / f"{T}_2025.yaml"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(yaml.safe_dump({"validation": val}), encoding="utf-8")

    def gen(self, zips=None):
        with contextlib.redirect_stderr(io.StringIO()):
            return da.generar(self.out, self.reg, self.res, m06_dir=zips or self.zips, contratos=self.contratos, distritos=self.distritos)

    def leer(self, ruta):
        return (self.out / ruta).read_text(encoding="utf-8")

    def test_el_bloque_el_aviso_la_linea_del_indice_y_el_readme(self):
        idx = self.gen()
        blq = idx["territorios"][T]["excepciones"]
        self.assertEqual(blq["suelo_poblacion"], 90.0)
        self.assertEqual(blq["contrato"], ep.ruta_contrato(T))
        self.assertEqual(blq["exenciones"], [{"tipo": "municipio", "codigo": "42002", "nombre": "Villa de Prueba", "decidida_el": "2026-11-01",
                                              "decidida_por": "propietario", "distritos": [{"distrito": 2, "poblacion": 60, "ratio_media": 0.6}]}])
        self.assertEqual(json.loads(self.leer("INDEX.json"))["territorios"][T]["excepciones"], blq)
        self.assertIn(ep.MARCA, self.leer(f"{T}/distrito-2.html"))
        self.assertIn("60 habitantes, el 0,60 de la media", self.leer(f"{T}/distrito-2.html"))
        self.assertIn("el municipio 42002 (Villa de Prueba)", self.leer(f"{T}/distrito-2.html"))
        for n in (1, 3):
            self.assertNotIn("excepcion", self.leer(f"{T}/distrito-{n}.html"))
        self.assertIn('<a href="distrito-2.html">2</a>', self.leer(f"{T}/index.html").split("<ul>")[0])
        self.assertIn(f"| `{T}` | Soria | el municipio 42002 (Villa de Prueba) | 1 de noviembre de 2026 | propietario | 2 |", self.leer("README.md"))
        self.assertEqual(da.comprobar(self.out, self.reg, self.contratos), [])

    def test_sin_tabla_de_nombres_el_municipio_sale_solo_con_su_codigo(self):
        (self.distritos / "municipios_ine_2025.csv").unlink()
        self.assertNotIn("nombre", self.gen()["territorios"][T]["excepciones"]["exenciones"][0])
        self.assertIn("el municipio 42002,", self.leer(f"{T}/distrito-2.html"))

    def test_sin_exenciones_nada_cambia_en_el_territorio(self):
        self.escribir_contrato(exento=False)
        # el producto sintético ya no trae ningún distrito sin suelo
        self.m6 = self.zip_("x_m06.geojson", [{"properties": {"district_id": i, "district_pop": 100, "section_count": 5, "municipality_count": 1,
                                                              "population_floor": 90.0}} for i in (0, 1, 2)])
        self.reescribir_producto()
        idx = self.gen()
        self.assertNotIn("excepciones", idx["territorios"][T])
        for n in (1, 2, 3):
            self.assertNotIn("excepcion", self.leer(f"{T}/distrito-{n}.html"))
        self.assertNotIn("excepcion", self.leer(f"{T}/index.html"))
        self.assertIn("Ningún territorio de este paquete declara exenciones del suelo.", self.leer("README.md"))
        self.assertEqual(da.comprobar(self.out, self.reg, self.contratos), [])

    def reescribir_producto(self):
        reg = json.loads(self.reg.read_text())
        reg["products"][0]["sha256"] = rl.sha256(self.m6)
        self.reg.write_text(json.dumps(reg))
        (self.zips / f"{T}_5.zip").write_bytes(self.m6)

    def test_con_el_contrato_igual_se_reutiliza_el_territorio_sin_bajar_el_producto(self):
        antes = self.gen()
        vacia = self.carpeta({}, "vacia")  # ni el producto ni red: si regenerara, el territorio se perdería
        self.assertEqual(self.gen(vacia), antes)

    def test_si_la_decision_cambia_el_territorio_se_regenera(self):
        self.gen()
        self.escribir_contrato(exento=True, decision={**DECISION, "decided_at": "2026-12-01"})
        self.assertTrue(any("no sigue al contrato" in e for e in da.comprobar(self.out, self.reg, self.contratos)))
        with self.assertRaisesRegex(ValueError, "DATOS_ABIERTOS_REDUCCION"):  # sin el producto no puede regenerar: no reutiliza lo viejo
            self.gen(self.carpeta({}, "vacia"))
        idx = self.gen()
        self.assertEqual(idx["territorios"][T]["excepciones"]["exenciones"][0]["decidida_el"], "2026-12-01")
        self.assertIn("1 de diciembre de 2026", self.leer(f"{T}/distrito-2.html"))
        self.assertEqual(da.comprobar(self.out, self.reg, self.contratos), [])

    def test_una_exencion_nueva_en_el_contrato_obliga_a_regenerar(self):
        self.escribir_contrato(exento=False)
        self.m6 = self.zip_("x_m06.geojson", [{"properties": {"district_id": i, "district_pop": 100, "section_count": 5, "municipality_count": 1,
                                                              "population_floor": 90.0, "municipality_codes": f"4200{i + 1}"}} for i in (0, 1, 2)])
        self.reescribir_producto()
        self.gen()
        self.escribir_contrato(exento=True)
        self.assertTrue(any("no sigue al contrato" in e for e in da.comprobar(self.out, self.reg, self.contratos)))

    def test_un_distrito_sin_suelo_que_el_contrato_no_explica_impide_generar(self):
        self.escribir_contrato(exento=False)
        with self.assertRaisesRegex(ep.ErrorExcepciones, "DISTRITO_EXENTO_SIN_DECISION"):
            self.gen()

    def test_una_exencion_sin_decision_impide_generar(self):
        self.escribir_contrato(exento=True, decision={"reason": "sin fecha ni autor"})
        with self.assertRaisesRegex(ep.ErrorExcepciones, "EXCEPCION_SIN_DECISION"):
            self.gen()

    def test_un_territorio_sin_contrato_impide_generar(self):
        (self.contratos / T / "config" / f"{T}_2025.yaml").unlink()
        with self.assertRaisesRegex(ep.ErrorExcepciones, "CONTRATO_AUSENTE"):
            self.gen()

    def test_comprobar_avisa_si_el_contrato_ya_no_esta(self):
        self.gen()
        (self.contratos / T / "config" / f"{T}_2025.yaml").unlink()
        errores = da.comprobar(self.out, self.reg, self.contratos)
        self.assertEqual(len(errores), 1)
        self.assertTrue(errores[0].startswith(f"{T}: CONTRATO_AUSENTE"), errores)

    def test_comprobar_detecta_una_ficha_sin_aviso(self):
        self.gen()
        ficha = self.out / T / "distrito-2.html"
        ficha.write_text(ficha.read_text(encoding="utf-8").replace(ep.MARCA, ""), encoding="utf-8")
        self.assertEqual([e for e in da.comprobar(self.out, self.reg, self.contratos)],
                         [f"{T}: la ficha del distrito 2 no lleva el aviso de excepción al suelo"])
        ficha.unlink()
        self.assertTrue(any("falta la ficha del distrito 2" in e for e in da.comprobar(self.out, self.reg, self.contratos)))

    def test_comprobar_detecta_un_readme_sin_la_seccion(self):
        self.gen()
        readme = self.out / "README.md"
        readme.write_text(readme.read_text(encoding="utf-8").replace("## Excepciones al suelo de población", "## Otra cosa"), encoding="utf-8")
        self.assertEqual(da.comprobar(self.out, self.reg, self.contratos),
                         ["README.md: falta la sección «Excepciones al suelo de población» o no sigue a INDEX.json"])

    def test_comprobar_detecta_un_distrito_que_no_existe_en_el_bloque(self):
        self.gen()
        idx = json.loads(self.leer("INDEX.json"))
        idx["territorios"][T]["excepciones"]["exenciones"][0]["distritos"][0]["distrito"] = 9
        (self.out / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        self.assertTrue(any("nombra el distrito 9, que no existe" in e for e in da.comprobar(self.out, self.reg, self.contratos)))


class PaqueteReal(unittest.TestCase):
    """El paquete versionado en `datos/abiertos/` frente a los contratos de verdad."""

    @classmethod
    def setUpClass(cls):
        cls.idx = json.loads((ABIERTOS / "INDEX.json").read_text(encoding="utf-8"))
        cls.readme = (ABIERTOS / "README.md").read_text(encoding="utf-8")

    def test_todo_territorio_con_exencion_aparece_con_aviso(self):
        for t, e in self.idx["territorios"].items():
            with self.subTest(t):
                decl = ep.declaradas_de(CONTRATOS, t)
                if not decl:
                    self.assertNotIn("excepciones", e, f"{t} no declara exenciones y lleva el bloque")
                    continue
                self.assertEqual(ep.firma_bloque(e.get("excepciones")), ep.firma_declaradas(decl),
                                 f"{t}: el bloque no sigue al contrato; regenera datos/abiertos/ (generar_datos_abiertos.py)")
                self.assertIn(f"| `{t}` |", self.readme)
                self.assertEqual(e["excepciones"]["contrato"], ep.ruta_contrato(t))
                self.assertTrue((ROOT / e["excepciones"]["contrato"]).is_file())
                for ex in e["excepciones"]["exenciones"]:
                    for d in ex["distritos"]:
                        self.assertTrue(1 <= d["distrito"] <= e["n_distritos"], f"{t}: distrito {d['distrito']} fuera de 1..K")
                        ficha = (ABIERTOS / t / f"distrito-{d['distrito']}.html").read_text(encoding="utf-8")
                        self.assertIn(ep.MARCA, ficha, f"{t}: la ficha del distrito {d['distrito']} no lleva el aviso")

    def test_todo_contrato_nacional_con_exencion_esta_en_el_paquete(self):
        for carpeta in sorted(CONTRATOS.glob("nac*")):
            if ep.declaradas_de(CONTRATOS, carpeta.name):
                self.assertIn(carpeta.name, self.idx["territorios"],
                              f"{carpeta.name} declara exenciones del suelo y no está en datos/abiertos/INDEX.json")

    def test_el_paquete_real_pasa_comprobar(self):
        self.assertEqual(da.comprobar(), [])


if __name__ == "__main__":
    unittest.main()
