#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas del informe de licencias por producto: `licencias_fuentes.py informe` y `--estricto` (M-A1-06).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ COMPRUEBA: (1) con árboles sintéticos: un producto cuyas fuentes acreditan una regla sale «acreditada»; una fuente del Observatorio o una copia de Internet Archive lo dejan «secundaria»;
  una oficial sin regla, «sin acreditar»; el contraste de totales y una copia de descarga idéntica a la oficial no cuentan (pero si la copia difiere, sí); un manifiesto que solo trae el organismo
  toma la URL del catálogo; uno que no declara de dónde salen los resultados queda «sin clasificar»; varios ficheros del mismo proveedor salen en una fila. (2) `--estricto`: 0 sin fuentes
  dudosas, 1 si un producto publicable depende de una sin licencia acreditada (con una línea `::error::` por producto), 1 si un texto público no nombra una secundaria o archivada en uso o si un
  proveedor no está clasificado; un producto no publicable no lo hace fallar; sin `--estricto` el informe sale siempre con 0. (3) formato md y json, error 2 si falta el catálogo, la línea de órdenes
  antigua sigue funcionando. (4) en el repositorio: todo proveedor está clasificado (si se añade una fuente nueva hay que clasificarla), cada manifiesto autonómico tiene su producto, el estado de
  cada fuente sigue a las reglas de `licencias_fuentes.REGLAS`, los textos públicos nombran las fuentes secundarias y archivadas en uso y el README de los datos abiertos dice de qué fuente secundaria
  salen los votos anteriores a 2023 que lleva su paquete (qué elecciones son se cuenta aparte con `datos_abiertos_votos.paquete_votos()`, no con el informe). El `sources` de `datapackage.json` (`paquete_datos_abiertos`) nombra las mismas fuentes, por rol y proveedor, que las filas que el informe da al paquete.
  El paquete de datos abiertos
  sale «secundario» solo si lleva votos de elecciones anteriores; con una raíz que no es el repositorio real el informe avisa de que no lo evalúa. Ninguna prueba fija cifras del
  repositorio: lo que cambia con los datos se compara entre sí.
MOTIVO: sin el informe no había forma de saber qué producto depende de qué fuente sin licencia acreditada; y sin esta prueba los avisos legales podían volver a callar las fuentes secundarias (H-A1-02,
  auditoría del 17-12-2026).
"""
import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import licencias_fuentes as lf  # noqa: E402

# Una URL del INE que una regla acredita (el callejero) hace de «población» en los árboles sintéticos: con la tabla real del INE ningún producto puede salir acreditado.
POBLACION = "https://www.ine.es/prodyser/callejero/caj_esp/caj_esp_072023.zip"
INTERIOR_GENERAL = "https://infoelectoral.interior.gob.es/estaticos/docxl/apliextr/02202307_MESA.zip"
INTERIOR_MUNICIPAL = "https://infoelectoral.interior.gob.es/estaticos/docxl/apliextr/04202305_MESA.zip"
OBSERVATORIO = "https://nazioenbehatokia.eus/"
WAYBACK = "https://web.archive.org/web/20261023040608id_/https://datosabiertos.castillalamancha.es/x.csv"
GENCAT = "https://www.gencat.cat/eleccions/resultatsparlament2024/descarregues/epc_2024.csv"
ESPEJO = "https://raw.githubusercontent.com/alguien/repo/abc/epc_2024.csv"
XUNTA = "https://abertos.xunta.gal/es/catalogo/administracion-publica/-/dataset/0656/{}"
CREM = "https://econet.carm.es/web/crem/x/{}"
NOMBRES = ("Observatorio Electoral de las Naciones", "Wayback Machine")


def _escribir(raiz: Path, rel: str, contenido) -> None:
    ruta = raiz / rel
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido if isinstance(contenido, str) else json.dumps(contenido, ensure_ascii=False), encoding="utf-8")


def _producto(publicacion: str = "PUBLICABLE") -> list[dict]:
    return [{"producto": "M06", "eleccion": "2023-07-23", "vigente": True, "publicacion": publicacion}]


def arbol(raiz: Path, manifiestos: dict | None = None, textos: tuple = NOMBRES, publicacion: str = "PUBLICABLE",
          territorios: tuple = ("nac01",)) -> Path:
    """Repositorio mínimo: catálogo, índice de fuentes, manifiestos autonómicos (id → (elección, `fuentes`, otros campos)) y los dos textos públicos."""
    manifiestos = manifiestos or {}
    terr = {t: {"fuente_territorial": {"section_year": 2025}, "productos": _producto(publicacion)} for t in territorios}
    terr.update({a: {"fuente_territorial": {"section_year": 2024}, "productos": _producto(publicacion)} for a in manifiestos})
    _escribir(raiz, lf.CATALOGO, {
        "fuentes_oficiales": {"poblacion_por_sexo_y_edad": {"url": POBLACION}, "resultados_electorales": {
            "2023-07-23": {"url": INTERIOR_GENERAL}, "2023-05-28": {"url": INTERIOR_MUNICIPAL}}},
        "fuentes_secundarias": {"nazioenbehatokia": {"proveedor": "Observatorio Electoral de las Naciones", "url": OBSERVATORIO}},
        "territorios": terr})
    _escribir(raiz, lf.INDICE, lf.aplicar({"fuentes": {"a.zip": {"origen_url": INTERIOR_GENERAL}, "b.zip": {"origen_url": POBLACION},
                                                      "c.json": {"origen_url": OBSERVATORIO + "data/x.json"}}}))
    for aut, (eleccion, fuentes, extra) in manifiestos.items():
        _escribir(raiz, f"{lf.AUTONOMICAS}/{aut}/{eleccion}/MANIFEST.json",
                  {"territorio": aut, "eleccion": eleccion, "procedencia": "x", "fuentes": fuentes, **extra})
    cuerpo = "\n".join(textos)
    for rel in lf.TEXTOS:
        _escribir(raiz, rel, f"# Texto\n\n{cuerpo}\n")
    return raiz


def informe(raiz: Path, *args: str) -> tuple[int, str, str]:
    salida, error = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
        rc = lf.main(["informe", "--raiz", str(raiz), *args])
    return rc, salida.getvalue(), error.getvalue()


def producto(inf: dict, pid: str) -> dict:
    return next(p for p in inf["productos"] if p["id"] == pid)


def filas(prod: dict, rol: str) -> list[dict]:
    return [f for f in prod["fuentes"] if f["rol"] == rol]


class ConArbol(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name)

    def informe(self, **kw) -> dict:
        arbol(self.raiz, **kw)
        return lf.construir_informe(self.raiz)


class Estados(ConArbol):
    def test_mapas_con_fuentes_acreditadas_salen_acreditados(self):
        p = producto(self.informe(), "mapas_nacionales")
        self.assertEqual(p["estado"], lf.ACREDITADA)
        self.assertEqual({f["rol"] for f in p["fuentes"]}, {"población", "secciones", "resultados"})
        self.assertTrue(p["publicable"])

    def test_observatorio_deja_el_producto_secundario(self):
        inf = self.informe(manifiestos={"aut01": ("202605", {"observatorio": {"a.json": "0", "b.json": "1"}}, {})})
        p = producto(inf, "autonomicas_aut01_202605")
        (obs,) = filas(p, "resultados")
        self.assertEqual((obs["proveedor"], obs["clase"], obs["estado"], obs["ficheros"]),
                         ("Observatorio Electoral de las Naciones", lf.SECUNDARIA, lf.SECUNDARIA, 2))
        self.assertEqual(p["estado"], lf.SECUNDARIA)

    def test_la_seccion_historica_del_manifiesto_se_suma_a_la_del_catalogo(self):
        fuentes = {"observatorio": {"a.json": "0"}}
        sin = producto(self.informe(manifiestos={"aut01": ("202605", fuentes, {})}), "autonomicas_aut01_202605")
        con = producto(self.informe(manifiestos={"aut01": ("202605", fuentes, {"seccionado_historico": 2023})}), "autonomicas_aut01_202605")
        self.assertEqual([f["ficheros"] for f in filas(sin, "secciones")], [1])
        self.assertEqual([(f["ficheros"], f["estado"]) for f in filas(con, "secciones")], [(2, lf.ACREDITADA)])

    def test_copia_de_internet_archive_cuenta_como_secundaria(self):
        inf = self.informe(manifiestos={"aut01": ("202305", {"fuente": {"url": WAYBACK, "sha256": "0"}}, {})})
        (f,) = filas(producto(inf, "autonomicas_aut01_202305"), "resultados")
        self.assertEqual((f["clase"], f["estado"]), (lf.ARCHIVO, lf.SECUNDARIA))

    def test_oficial_sin_regla_queda_sin_acreditar_y_no_secundaria(self):
        inf = self.informe(manifiestos={"aut01": ("202405", {"oficial": {"epc.csv": {"url": GENCAT}}}, {})})
        p = producto(inf, "autonomicas_aut01_202405")
        (f,) = filas(p, "resultados")
        self.assertEqual((f["clase"], f["estado"]), (lf.OFICIAL, lf.SIN_ACREDITAR))
        self.assertEqual(p["estado"], lf.SIN_ACREDITAR)

    def test_la_peor_fuente_manda(self):
        fuentes = {"observatorio": {"a.json": "0"}, "fuente": {"url": GENCAT}}
        p = producto(self.informe(manifiestos={"aut01": ("202305", fuentes, {})}), "autonomicas_aut01_202305")
        self.assertEqual(p["estado"], lf.SECUNDARIA)  # secundaria pesa más que «sin acreditar»

    def test_acreditada_por_regla_en_un_manifiesto_oficial(self):
        inf = self.informe(manifiestos={"aut01": ("202402", {"oficial": {f"{n}.csv": {"url": XUNTA.format(n)} for n in "abcd"}}, {})})
        p = producto(inf, "autonomicas_aut01_202402")
        (f,) = filas(p, "resultados")
        self.assertEqual((f["proveedor"], f["estado"], f["ficheros"]), ("Xunta de Galicia", lf.ACREDITADA, 4))
        self.assertEqual(p["estado"], lf.ACREDITADA)

    def test_varios_ficheros_del_mismo_proveedor_salen_en_una_fila(self):
        fuentes = {f"sec{n}.{e}": {"url": CREM.format(f"sec{n}.{e}")} for n in (54, 55) for e in ("csv", "xls")}
        (f,) = filas(producto(self.informe(manifiestos={"aut01": ("202305", fuentes, {})}), "autonomicas_aut01_202305"), "resultados")
        self.assertEqual((f["ficheros"], f["clase"]), (4, lf.OFICIAL))


class PaqueteAbierto(ConArbol):
    """El paquete de datos abiertos lleva los resultados de 2023 y, en los territorios cuyo mapa es el mismo, votos de elecciones anteriores: esos parten del Observatorio."""
    OBSERVATORIO_NOMBRE = "Observatorio Electoral de las Naciones"

    def test_sin_votos_anteriores_el_paquete_sale_como_los_mapas(self):
        arbol(self.raiz)
        inf = lf.construir_informe(self.raiz, historicas=())
        paquete, mapas = producto(inf, "datos_abiertos_nacionales"), producto(inf, "mapas_nacionales")
        self.assertEqual((paquete["estado"], mapas["estado"]), (lf.ACREDITADA, lf.ACREDITADA))
        self.assertEqual(paquete["fuentes"], mapas["fuentes"])
        self.assertEqual(inf["avisos"], [])

    def test_con_votos_anteriores_el_paquete_es_secundario_y_los_mapas_no(self):
        arbol(self.raiz)
        inf = lf.construir_informe(self.raiz, historicas=["201904", "201911"])
        paquete = producto(inf, "datos_abiertos_nacionales")
        self.assertEqual((paquete["estado"], producto(inf, "mapas_nacionales")["estado"]), (lf.SECUNDARIA, lf.ACREDITADA))
        (obs,) = [f for f in paquete["fuentes"] if f["proveedor"] == self.OBSERVATORIO_NOMBRE]
        self.assertEqual((obs["rol"], obs["clase"], obs["depende"], obs["nota"]), ("resultados", lf.SECUNDARIA, True, "votos de 2019-04, 2019-11"))
        self.assertIn("votos por partido de 2019-04, 2019-11", paquete["titulo"])

    def test_el_paquete_con_votos_del_observatorio_obliga_a_nombrarlo_en_los_textos(self):
        arbol(self.raiz, textos=())
        sin = lf.construir_informe(self.raiz, historicas=())
        con = lf.construir_informe(self.raiz, historicas=["201911"])
        self.assertEqual(sin["textos"], [])
        self.assertEqual([(t["proveedor"], t["falta_en"]) for t in con["textos"]], [(self.OBSERVATORIO_NOMBRE, list(lf.TEXTOS))])

    def test_estricto_cita_el_paquete_y_el_observatorio(self):
        arbol(self.raiz)
        malos = lf.problemas_estrictos(lf.construir_informe(self.raiz, historicas=["201911"]))
        (linea,) = malos
        self.assertIn("Paquete de datos abiertos", linea)
        self.assertIn(self.OBSERVATORIO_NOMBRE, linea)
        self.assertEqual(lf.problemas_estrictos(lf.construir_informe(self.raiz, historicas=())), [])

    def test_el_observatorio_frena_al_paquete_y_no_a_los_mapas(self):
        arbol(self.raiz)
        bloqueo = next(b for b in lf.construir_informe(self.raiz, historicas=["201911"])["bloqueos"] if b["proveedor"] == self.OBSERVATORIO_NOMBRE)
        self.assertEqual((bloqueo["productos"], bloqueo["estado"]), (1, lf.SECUNDARIA))

    def test_sin_la_fuente_secundaria_en_el_catalogo_el_paquete_no_se_calla(self):
        arbol(self.raiz)
        ruta = self.raiz / lf.CATALOGO
        cat = json.loads(ruta.read_text(encoding="utf-8"))
        del cat["fuentes_secundarias"]
        _escribir(self.raiz, lf.CATALOGO, cat)
        inf = lf.construir_informe(self.raiz, historicas=["201911"])
        self.assertTrue(inf["sin_clasificar"])
        self.assertNotEqual(lf.problemas_estrictos(inf), [])

    def test_con_otra_raiz_el_informe_avisa_de_que_no_evalua_el_paquete(self):
        arbol(self.raiz)
        inf = lf.construir_informe(self.raiz)
        (aviso,) = inf["avisos"]
        self.assertIn("solo se evalúan en el repositorio real", aviso)
        self.assertIn("## Avisos", lf.a_markdown(inf))
        self.assertNotIn("## Avisos", lf.a_markdown(lf.construir_informe(self.raiz, historicas=())))
        rc, salida, _ = informe(self.raiz)
        self.assertEqual(rc, 0)
        self.assertIn("solo se evalúan en el repositorio real", salida)


class NoCuentan(ConArbol):
    def fuentes(self, igual: bool) -> dict:
        return {"fuente": {"url": INTERIOR_MUNICIPAL}, "espejo": {"epc.csv": {"url": ESPEJO, "igual_al_original": igual}},
                "cuadre_observatorio": {"url": OBSERVATORIO + "data/x.json", "cuadra": True}}

    def test_contraste_y_copia_identica_no_cambian_el_estado(self):
        p = producto(self.informe(manifiestos={"aut01": ("202305", self.fuentes(True), {})}), "autonomicas_aut01_202305")
        self.assertEqual(p["estado"], lf.ACREDITADA)
        (contraste,) = filas(p, "contraste")
        (copia,) = filas(p, "copia de descarga")
        self.assertFalse(contraste["depende"])
        self.assertFalse(copia["depende"])
        self.assertEqual(contraste["clase"], lf.SECUNDARIA)  # no cuenta, pero consta: los textos deben nombrarla

    def test_una_copia_distinta_de_la_oficial_si_cuenta(self):
        p = producto(self.informe(manifiestos={"aut01": ("202305", self.fuentes(False), {})}), "autonomicas_aut01_202305")
        (copia,) = filas(p, "copia de descarga")
        self.assertTrue(copia["depende"])
        self.assertEqual((copia["clase"], p["estado"]), (lf.ESPEJO, lf.SIN_ACREDITAR))

    def test_el_contraste_obliga_a_nombrar_al_observatorio_en_los_textos(self):
        inf = self.informe(manifiestos={"aut01": ("202305", self.fuentes(True), {})}, textos=())
        self.assertIn("Observatorio Electoral de las Naciones", {t["proveedor"] for t in inf["textos"]})


class Procedencia(ConArbol):
    def test_organismo_sin_url_toma_la_del_catalogo(self):
        fuente = {"organismo": "Ministerio del Interior (Infoelectoral)", "proceso": "04 Municipales 2023-05 (fichero por mesa)"}
        (f,) = filas(producto(self.informe(manifiestos={"aut01": ("202305", {"fuente": fuente}, {})}), "autonomicas_aut01_202305"), "resultados")
        self.assertEqual((f["url"], f["estado"], f["clase"]), (INTERIOR_MUNICIPAL, lf.ACREDITADA, lf.OFICIAL))

    def test_organismo_sin_url_ni_eleccion_en_el_catalogo_no_se_da_por_acreditado(self):
        fuente = {"organismo": "Ministerio del Interior (Infoelectoral)"}
        (f,) = filas(producto(self.informe(manifiestos={"aut01": ("199901", {"fuente": fuente}, {})}), "autonomicas_aut01_199901"), "resultados")
        self.assertEqual((f["url"], f["estado"], f["clase"]), (None, lf.SIN_ACREDITAR, lf.OFICIAL))

    def test_manifiesto_sin_resultados_declarados_queda_sin_clasificar(self):
        inf = self.informe(manifiestos={"aut01": ("202305", {"composicion": "0" * 64}, {})})
        (f,) = filas(producto(inf, "autonomicas_aut01_202305"), "resultados")
        self.assertEqual((f["clase"], f["estado"]), (lf.SIN_CLASIFICAR, lf.SIN_ACREDITAR))
        self.assertIn(f["proveedor"], inf["sin_clasificar"])

    def test_host_desconocido_queda_sin_clasificar_con_su_nombre(self):
        fuentes = {"fuente": {"url": "https://datos.ejemplo.test/x.csv"}}
        inf = self.informe(manifiestos={"aut01": ("202305", fuentes, {})})
        self.assertEqual(inf["sin_clasificar"], ["datos.ejemplo.test"])
        rc, _, error = informe(self.raiz, "--estricto")
        self.assertEqual(rc, 1)
        self.assertIn("proveedor sin clasificar: datos.ejemplo.test", error)

    def test_nombre_del_territorio_sale_de_la_tabla_maestra_y_sin_ella_se_usa_el_id(self):
        arbol(self.raiz, manifiestos={"aut01": ("202605", {"observatorio": {"a.json": "0"}}, {})})
        self.assertIn("(aut01)", producto(lf.construir_informe(self.raiz), "autonomicas_aut01_202605")["titulo"])
        _escribir(self.raiz, "motor/" + lf.NOTACION, "# comentario\ncodigo,ambito,nombre_es,id_interno\nAUT01,AUT,Andalucía,id_x\n")
        self.assertIn("Andalucía (aut01)", producto(lf.construir_informe(self.raiz), "autonomicas_aut01_202605")["titulo"])

    def test_el_titulo_de_los_mapas_cuenta_los_territorios_del_catalogo(self):
        inf = self.informe(territorios=("nac01", "nac02", "nac03"))
        titulo = producto(inf, "mapas_nacionales")["titulo"]
        self.assertIn("3 circunscripciones (nac01 a nac03)", titulo)


class Estricto(ConArbol):
    def test_sin_fuentes_dudosas_sale_con_0(self):
        arbol(self.raiz)
        rc, salida, error = informe(self.raiz, "--estricto")
        self.assertEqual((rc, error), (0, ""))
        self.assertIn("# Informe de licencias por producto", salida)

    def test_producto_publicable_con_secundaria_falla_y_dice_cual(self):
        arbol(self.raiz, manifiestos={"aut01": ("202605", {"observatorio": {"a.json": "0"}}, {})})
        rc, _, error = informe(self.raiz, "--estricto")
        self.assertEqual(rc, 1)
        lineas = [x for x in error.splitlines() if x.startswith("::error::")]
        self.assertEqual(len(lineas), 1)
        self.assertIn("(aut01)", lineas[0])
        self.assertIn("Observatorio Electoral de las Naciones (resultados): secundaria", lineas[0])

    def test_sin_estricto_el_informe_no_bloquea(self):
        arbol(self.raiz, manifiestos={"aut01": ("202605", {"observatorio": {"a.json": "0"}}, {})})
        rc, salida, error = informe(self.raiz)
        self.assertEqual((rc, error), (0, ""))
        self.assertIn("**secundaria**", salida)

    def test_producto_no_publicable_no_hace_fallar(self):
        arbol(self.raiz, manifiestos={"aut01": ("202605", {"observatorio": {"a.json": "0"}}, {})}, publicacion="BLOCKED")
        inf = lf.construir_informe(self.raiz)
        self.assertFalse(producto(inf, "autonomicas_aut01_202605")["publicable"])
        self.assertEqual(informe(self.raiz, "--estricto")[0], 0)
        self.assertEqual(inf["bloqueos"], [])

    def test_texto_que_no_nombra_la_secundaria_hace_fallar_y_nombrarla_lo_arregla(self):
        # el producto no depende de la secundaria (solo la usa para contrastar): se aísla el fallo de los textos
        arbol(self.raiz, manifiestos={"aut02": ("202305", {"fuente": {"url": INTERIOR_MUNICIPAL}}, {})}, textos=())
        self.assertEqual(informe(self.raiz, "--estricto")[0], 0)  # sin secundaria en uso no hay nada que nombrar
        arbol(self.raiz, manifiestos={"aut01": ("202405", {"fuente": {"url": INTERIOR_MUNICIPAL},
                                                           "cuadre_observatorio": {"url": OBSERVATORIO + "x.json"}}, {})}, textos=())
        rc, _, error = informe(self.raiz, "--estricto")
        self.assertEqual(rc, 1)
        for rel in lf.TEXTOS:
            self.assertIn(f"{rel} no nombra a Observatorio Electoral de las Naciones", error)
        arbol(self.raiz, manifiestos={"aut01": ("202405", {"fuente": {"url": INTERIOR_MUNICIPAL},
                                                           "cuadre_observatorio": {"url": OBSERVATORIO + "x.json"}}, {})},
              textos=("observatorio ELECTORAL de las naciones",))  # sin distinguir mayúsculas
        self.assertEqual(informe(self.raiz, "--estricto")[0], 0)

    def test_un_texto_basta_si_falta_en_el_otro_el_informe_lo_dice(self):
        arbol(self.raiz, manifiestos={"aut01": ("202405", {"fuente": {"url": INTERIOR_MUNICIPAL},
                                                           "cuadre_observatorio": {"url": OBSERVATORIO + "x.json"}}, {})})
        _escribir(self.raiz, lf.TEXTOS[1], "# Sin nombres\n")
        (t,) = lf.construir_informe(self.raiz)["textos"]
        self.assertEqual((t["nombrado_en"], t["falta_en"]), ([lf.TEXTOS[0]], [lf.TEXTOS[1]]))
        rc, salida, _ = informe(self.raiz)
        self.assertEqual(rc, 0)
        self.assertIn("**FALTA**", salida)

    def test_bloqueos_ordenados_por_productos_afectados(self):
        manifiestos = {a: ("202305", {"observatorio": {"a.json": "0"}}, {}) for a in ("aut01", "aut02")}
        manifiestos["aut03"] = ("202305", {"fuente": {"url": GENCAT}}, {})
        b = lf.construir_informe(arbol(self.raiz, manifiestos=manifiestos) and self.raiz)["bloqueos"]
        self.assertEqual([(x["proveedor"], x["productos"]) for x in b],
                         [("Observatorio Electoral de las Naciones", 2), ("Generalitat de Cataluña", 1)])


class Salida(ConArbol):
    def test_json_es_el_mismo_informe(self):
        arbol(self.raiz, manifiestos={"aut01": ("202605", {"observatorio": {"a.json": "0"}}, {})})
        rc, salida, _ = informe(self.raiz, "--formato", "json")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(salida), lf.construir_informe(self.raiz))

    def test_markdown_lleva_las_tres_tablas_y_las_fuentes_de_cada_producto(self):
        arbol(self.raiz, manifiestos={"aut01": ("202605", {"observatorio": {"a.json": "0"}}, {})})
        _, salida, _ = informe(self.raiz)
        for cabecera in ("| Producto | Publicable | Estado | Fuentes |", "| Fuente | Estado | Productos |",
                         "| Proveedor | Clase | Fuentes | Acreditadas | Sin acreditar |", "## Textos públicos"):
            self.assertIn(cabecera, salida)
        self.assertIn("Observatorio Electoral de las Naciones (resultados): secundaria", salida)

    def test_si_falta_el_catalogo_sale_con_2_y_lo_dice(self):
        rc, salida, error = informe(self.raiz)
        self.assertEqual((rc, salida), (2, ""))
        self.assertIn("::error::informe de licencias", error)

    def test_una_pieza_mal_formada_tampoco_se_traga(self):
        arbol(self.raiz)
        _escribir(self.raiz, lf.INDICE, "{no es json")
        self.assertEqual(informe(self.raiz)[0], 2)

    def test_la_linea_de_ordenes_antigua_sigue_igual(self):
        arbol(self.raiz)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            sintetico = lf.main(["--raiz", str(self.raiz), "--comprobar"])  # el árbol sintético no lleva las frases de acreditación
            repositorio = lf.main(["--comprobar"])
        self.assertEqual((sintetico, repositorio), (1, 0))


class EnElRepositorio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inf = lf.construir_informe(ROOT)

    def test_todo_proveedor_esta_clasificado(self):
        self.assertEqual(self.inf["sin_clasificar"], [], "fuente nueva: añade su proveedor a licencias_fuentes.PROVEEDORES con su clase")

    def test_cada_manifiesto_autonomico_tiene_su_producto(self):
        manifiestos = sorted((ROOT / lf.AUTONOMICAS).glob("*/*/MANIFEST.json"))
        self.assertTrue(manifiestos)
        autonomicos = [p for p in self.inf["productos"] if p["id"].startswith("autonomicas_")]
        self.assertEqual(len(autonomicos), len(manifiestos))
        self.assertEqual(self.inf["productos"][0]["id"], "mapas_nacionales")

    def test_todo_producto_declara_de_donde_salen_sus_resultados_y_su_poblacion(self):
        for p in self.inf["productos"]:
            roles = {f["rol"] for f in p["fuentes"] if f["depende"]}
            self.assertLessEqual({"población", "resultados"}, roles, p["titulo"])

    def test_el_estado_de_cada_fuente_sigue_a_las_reglas(self):
        for p in self.inf["productos"]:
            for f in p["fuentes"]:
                if f["url"]:
                    por_regla = lf.licencia_de(f["url"])["estado"] == lf.ACREDITADA
                    self.assertEqual(f["estado"] == lf.ACREDITADA, por_regla, f"{p['titulo']}: {f['url']}")

    def test_el_estado_de_un_producto_es_el_peor_de_sus_fuentes(self):
        orden = {lf.ACREDITADA: 0, lf.SIN_ACREDITAR: 1, lf.SECUNDARIA: 2}
        for p in self.inf["productos"]:
            esperado = max((f["estado"] for f in p["fuentes"] if f["depende"]), key=orden.get)
            self.assertEqual(p["estado"], esperado, p["titulo"])

    def test_el_resumen_cuadra_con_el_indice_y_con_los_productos(self):
        r = self.inf["resumen"]
        self.assertEqual(r["fuentes"], sum(d["fuentes"] for d in self.inf["proveedores"]))
        self.assertEqual(r["fuentes"], r["acreditadas"] + r["sin_acreditar"])
        self.assertEqual(r["productos"], len(self.inf["productos"]))
        self.assertEqual(r["acreditados"], sum(p["estado"] == lf.ACREDITADA for p in self.inf["productos"]))

    def test_los_textos_publicos_nombran_las_fuentes_secundarias_y_archivadas_en_uso(self):
        for t in self.inf["textos"]:
            self.assertEqual(t["falta_en"], [], f"{t['proveedor']}: nómbralo en esos textos (la orden `licencias_fuentes.py informe` lo lista)")

    def test_el_readme_de_abiertos_dice_la_verdad_sobre_sus_fuentes(self):
        """Las elecciones que lleva `votos/` se cuentan aparte (con el propio generador del paquete, no con el informe) y el README tiene que decir de dónde parten."""
        import datos_abiertos_votos as dav
        filas = csv.DictReader(io.StringIO(dav.paquete_votos()[dav.F_VOTOS]["datos"].decode("utf-8")))
        anteriores = sorted({f["eleccion"] for f in filas} - {dav.VIGENTE})
        paquete = producto(self.inf, "datos_abiertos_nacionales")
        no_oficiales = [f for f in paquete["fuentes"] if f["depende"] and f["clase"] != lf.OFICIAL]
        self.assertEqual(bool(no_oficiales), bool(anteriores), "el informe y el paquete discrepan en si hay votos de elecciones anteriores")
        readme = (ROOT / "datos/abiertos/README.md").read_text(encoding="utf-8")
        if anteriores:
            (fila,) = no_oficiales
            self.assertEqual(fila["nota"], "votos de " + ", ".join(f"{e[:4]}-{e[4:]}" for e in anteriores), "el informe lista las elecciones anteriores que lleva el paquete")
            anios = [e[:4] for e in anteriores]
            self.assertIn(f"{min(anios)} a {max(anios)}", readme, "el README dice qué años de votos lleva el paquete")
            self.assertIn("Observatorio Electoral de las Naciones", readme)
            self.assertNotIn("parte solo de fuentes oficiales", readme)
        # los mapas y los resultados de 2023 del paquete salen solo de fuentes oficiales
        self.assertEqual({f["clase"] for f in producto(self.inf, "mapas_nacionales")["fuentes"] if f["depende"]}, {lf.OFICIAL})
        self.assertEqual({f["proveedor"] for f in no_oficiales}, {"Observatorio Electoral de las Naciones"} if anteriores else set())

    def test_el_descriptor_del_paquete_nombra_las_mismas_fuentes_que_el_informe(self):
        """`sources` de `datapackage.json` y el informe dicen lo mismo del paquete: las mismas fuentes por rol y proveedor, la misma licencia acreditada o no y, en las secundarias, la misma nota."""
        import datos_abiertos_votos as dav
        import paquete_datos_abiertos as pq
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "votos").mkdir()
            (Path(t) / "votos" / dav.F_VOTOS).write_bytes(dav.paquete_votos()[dav.F_VOTOS]["datos"])
            fuentes = pq._licencias_fuentes(pq._elecciones_anteriores(Path(t)))
        filas = [f for f in producto(self.inf, "datos_abiertos_nacionales")["fuentes"] if f["depende"]]

        def clave(rol, url):
            return rol, urlsplit(url).netloc.removeprefix("www.")

        self.assertEqual(sorted(clave(f["rol"], f["url"]) for f in filas), sorted(clave(s["rol"], s["path"]) for s in fuentes),
                         "fuente nueva en el paquete: añádela a paquete_datos_abiertos._licencias_fuentes (y al revés)")
        for f in filas:
            (s,) = [s for s in fuentes if clave(s["rol"], s["path"]) == clave(f["rol"], f["url"])]
            self.assertEqual("acreditada_en" in s, f["estado"] == lf.ACREDITADA, f"{f['rol']} · {f['proveedor']}: el descriptor y el informe no coinciden en si la licencia consta")
            if f["clase"] != lf.OFICIAL:
                self.assertEqual(s["nota"], f["nota"], f["proveedor"])

    def test_en_el_repositorio_real_el_paquete_se_evalua(self):
        self.assertEqual(self.inf["avisos"], [])
        self.assertEqual(self.inf["productos"][0]["id"], "mapas_nacionales")
        self.assertEqual(self.inf["productos"][1]["id"], "datos_abiertos_nacionales")

    def test_las_marcas_de_los_proveedores_secundarios_estan_en_el_aviso_legal(self):
        aviso = (ROOT / lf.TEXTOS[0]).read_text(encoding="utf-8").lower()
        for nombre, clase, marca in lf.PROVEEDORES.values():
            if clase in (lf.SECUNDARIA, lf.ARCHIVO):
                self.assertTrue(marca, f"{nombre}: un proveedor secundario o archivado lleva marca")
                self.assertIn(marca.lower(), aviso, nombre)


if __name__ == "__main__":
    unittest.main()
