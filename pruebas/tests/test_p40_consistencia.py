#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de la guardia de consistencia sitio-registro-R2 del resolutor de P40 (M-A6-11)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
FUNCIÓN: con el registro de main retrasado respecto a lo público (sitio o índice de R2) el resolutor sale con 46; con el registro al día pasa (0); un sitio por detrás del registro pasa
  (lo repara «Solo el sitio»); lo público ilegible, un `viewer-results.json` sin `results` o con filas sin `id`/`sha256`, o un índice de R2 que no corresponde a su fichero sale con 47.
  La lectura se inyecta (sin red) salvo en `LeerHttpLocal` y `ConsistenciaPorHttp`, que ejercitan `leer_http` de verdad contra un `http.server` en un puerto efímero de 127.0.0.1
  (200, 404, 500, 403, conexión rechazada, respuesta cortada y respuesta que no es HTTP). Con el registro versionado real (todos sus productos) y un sitio construido a partir de él:
  `test_p40_consistencia_vivo.py` (lee `motor/orchestracion/publicaciones_visor.json`, estado vivo de los robots: solo con DDD_ESTADO_VIVO=1).
"""
from __future__ import annotations

import contextlib
import hashlib
import http.server
import io
import json
import re
import socket
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import p40_resolver as r  # noqa: E402

WEB = "https://web.ejemplo.test"
ACTUAL = "https://datos.ejemplo.test/web/actual/actual.json"
SHA = {c: c * 64 for c in "abcd"}


def viewer(productos: dict[str, str], extra: list | None = None) -> bytes:
    filas = [{"id": i, "sha256": s, "kind": "canonical_m08", "viewer_path": f"data/results/{i}.geojson"} for i, s in productos.items()]
    return json.dumps({"schema": "ddd.viewer-results/1.1", "results": filas + (extra or [])}).encode()


def registro(productos: dict[str, str]) -> dict:
    return {"schema": "ddd.viewer-publication-registry/2.0", "products": [{"id": i, "sha256": s} for i, s in productos.items()], "ensembles": []}


def red(sitio: dict[str, str] | None, r2: dict[str, str] | None = None, *, indice_sha: str | None = None, caida: set | None = None):
    """Lector falso: lo que sirven Pages y R2 (None = 404 en esa ruta) y las rutas que fallan con OSError."""
    paginas: dict[str, bytes | None] = {f"{WEB}/version.json": None if sitio is None else json.dumps({"run": "900", "intento": "1"}).encode(),
                                        f"{WEB}/data/viewer-results.json": None if sitio is None else viewer(sitio)}
    if r2 is None:
        paginas[ACTUAL] = None
    else:
        v = viewer(r2)
        paginas[ACTUAL] = json.dumps({"p40_run": "900", "comunes": {"ficheros": {"data/viewer-results.json": indice_sha or hashlib.sha256(v).hexdigest()}}}).encode()
        paginas["https://datos.ejemplo.test/web/actual/data/viewer-results.json"] = v

    def leer(url: str):
        if url in (caida or set()):
            raise OSError(f"corte de red en {url}")
        return paginas[url]
    return leer


def ejecutar(argv: list[str], leer) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = r.main(argv, leer)
    return rc, out.getvalue(), err.getvalue()


class Guardia(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.dir = Path(self._t.name)
        self.al_dia = {"p1": SHA["a"], "p2": SHA["b"]}
        self.reg = self._reg(self.al_dia)

    def tearDown(self):
        self._t.cleanup()

    def _reg(self, productos: dict[str, str]) -> str:
        f = self.dir / "registro.json"
        f.write_text(json.dumps(registro(productos)), encoding="utf-8")
        return str(f)

    def correr(self, leer, *extra: str):
        return ejecutar(["consistencia", "--url", WEB, "--r2-actual", ACTUAL, "--registro", self.reg, *extra], leer)

    def test_registro_al_dia_pasa(self):
        rc, out, err = self.correr(red(self.al_dia, self.al_dia))
        self.assertEqual((rc, err), (0, ""))
        info = json.loads(out)
        self.assertEqual((info["sitio"]["estado"], info["r2"]["estado"], info["productos_registro"]), ("AL_DIA", "AL_DIA", 2))
        self.assertEqual(info["sitio"]["run"], "900.1")

    def test_registro_retrasado_respecto_al_sitio_sale_con_46(self):
        # el sitio ya trae p3 (desplegado) y el registro de main no lo tiene: la persistencia (salida 48) no terminó
        rc, out, err = self.correr(red({**self.al_dia, "p3": SHA["c"]}, self.al_dia))
        self.assertEqual(rc, 46)
        self.assertEqual(out, "")
        self.assertIn("::error::P40_REGISTRO_RETRASADO: el sitio público trae 1 producto(s)", err)
        self.assertIn("p3", err)
        self.assertIn("salida 48", err)

    def test_mismo_id_con_otro_sha256_tambien_es_retraso(self):
        rc, _, err = self.correr(red({"p1": SHA["a"], "p2": SHA["d"]}, self.al_dia))
        self.assertEqual(rc, 46)
        self.assertIn("p2", err)

    def test_r2_por_delante_del_registro_sale_con_46(self):
        rc, _, err = self.correr(red(self.al_dia, {**self.al_dia, "p4": SHA["d"]}))
        self.assertEqual(rc, 46)
        self.assertIn("el índice de R2 trae 1 producto(s)", err)

    def test_sitio_por_detras_del_registro_pasa_y_se_declara(self):
        # el registro tiene p2 y el sitio aún no: es lo que «Solo el sitio» repara, no se bloquea
        rc, out, _ = self.correr(red({"p1": SHA["a"]}, {"p1": SHA["a"]}))
        self.assertEqual(rc, 0)
        info = json.loads(out)
        self.assertEqual((info["sitio"]["estado"], info["sitio"]["sin_publicar"], info["r2"]["estado"]), ("POR_DETRAS", 1, "POR_DETRAS"))

    def test_sin_publicacion_previa_o_sin_indice_de_r2_pasa(self):
        rc, out, _ = self.correr(red(None, None))
        self.assertEqual(rc, 0)
        info = json.loads(out)
        self.assertEqual((info["sitio"]["estado"], info["r2"]), ("SIN_PUBLICACION", {"estado": "SIN_INDICE"}))

    def test_sin_r2_no_lo_mira(self):
        rc, out, _ = ejecutar(["consistencia", "--url", WEB, "--sin-r2", "--registro", self.reg], red(self.al_dia, {**self.al_dia, "p4": SHA["d"]}))
        self.assertEqual((rc, json.loads(out)["r2"]), (0, None))

    def test_lo_publico_que_no_se_puede_leer_falla_cerrado_con_47(self):
        for caida in ({f"{WEB}/version.json"}, {f"{WEB}/data/viewer-results.json"}, {ACTUAL}):
            rc, _, err = self.correr(red(self.al_dia, self.al_dia, caida=caida))
            self.assertEqual(rc, 47, caida)
            self.assertIn("P40_PUBLICO_SIN_COMPROBAR: no se pudo leer", err)

    def test_sitio_con_version_pero_sin_viewer_results_o_json_roto_es_47(self):
        paginas = {f"{WEB}/version.json": b'{"run": "9", "intento": "1"}', f"{WEB}/data/viewer-results.json": None}
        rc, _, err = self.correr(lambda u: paginas[u])
        self.assertEqual(rc, 47)
        self.assertIn("no data/viewer-results.json", err)
        paginas[f"{WEB}/data/viewer-results.json"] = b"{no es json"
        rc, _, err = self.correr(lambda u: paginas[u])
        self.assertEqual(rc, 47)
        self.assertIn("no es JSON", err)

    def test_indice_de_r2_que_no_corresponde_a_su_fichero_es_47(self):
        rc, _, err = self.correr(red(self.al_dia, self.al_dia, indice_sha="0" * 64))
        self.assertEqual(rc, 47)
        self.assertIn("el índice de R2", err)
        self.assertIn("no corresponde a su data/viewer-results.json", err)

    def test_registro_ilegible_es_47_y_no_pasa_en_silencio(self):
        self.reg = str(self.dir / "no_existe.json")
        rc, _, err = self.correr(red(self.al_dia, self.al_dia))
        self.assertEqual(rc, 47)
        self.assertIn("registro o datos.json ilegibles", err)

    def test_la_direccion_de_r2_sale_por_defecto_de_datos_json_del_visor(self):
        (self.dir / r.DATOS_ACTUAL).parent.mkdir(parents=True)  # la ruta del `datos.json` del visor, la misma que lee la herramienta
        (self.dir / r.DATOS_ACTUAL).write_text(json.dumps({"actual": ACTUAL}), encoding="utf-8")
        rc, out, _ = ejecutar(["consistencia", "--url", WEB, "--root", str(self.dir), "--registro", self.reg], red(self.al_dia, {**self.al_dia, "p4": SHA["d"]}))
        self.assertEqual(rc, 46)  # miró R2 sin que se le diera la dirección
        self.assertEqual(out, "")

    def test_los_candidatos_de_ensemble_sin_sha256_no_cuentan(self):
        leer = red(self.al_dia, self.al_dia)
        paginas_sitio = viewer(self.al_dia, [{"id": "cand-1", "kind": "ensemble_candidate", "ensemble_asset_sha256": SHA["c"]}])
        rc, _, _ = self.correr(lambda u: paginas_sitio if u == f"{WEB}/data/viewer-results.json" else leer(u))
        self.assertEqual(rc, 0)

    def test_viewer_results_sin_la_lista_results_es_47_y_no_al_dia(self):
        # R7: antes, sin la clave `results` salía 0 con 0 productos comprobados («al día» sin haber mirado nada)
        for cuerpo in (b'{"schema": "ddd.viewer-results/1.1"}', b'{"results": {"p1": "x"}}', b'{"results": null}'):
            paginas = red(self.al_dia, self.al_dia)
            sitio = lambda u, c=cuerpo, p=paginas: c if u == f"{WEB}/data/viewer-results.json" else p(u)  # noqa: E731
            rc, out, err = self.correr(sitio)
            self.assertEqual((rc, out), (47, ""), cuerpo)
            self.assertIn("P40_PUBLICO_SIN_COMPROBAR: data/viewer-results.json público no trae la lista `results`", err)
        # lo mismo en el fichero que cuelga del índice de R2 (con el sha256 del índice bien, para que el 47 no venga de «no corresponde a su fichero»)
        cuerpo = b'{"schema": "x"}'
        paginas = red(self.al_dia, self.al_dia, indice_sha=hashlib.sha256(cuerpo).hexdigest())
        rc, _, err = self.correr(lambda u: cuerpo if u.endswith("/web/actual/data/viewer-results.json") else paginas(u))
        self.assertEqual(rc, 47)
        self.assertIn("data/viewer-results.json de R2 no trae la lista `results`", err)

    def test_filas_de_producto_sin_id_o_sin_sha256_son_47_y_no_0_productos_comprobados(self):
        malas = ([{"id": "p1", "kind": "canonical_m08"}, {"id": "p2", "kind": "canonical_m08"}],  # todas sin sha256: antes 0 comprobados y rc 0
                 [{"id": "p1", "sha256": SHA["a"]}, {"id": "p2", "sha256": ""}],
                 [{"kind": "canonical_m08", "sha256": SHA["a"]}],  # sin id
                 [{"id": "p1", "sha256": SHA["a"]}, "p2"])  # una fila que ni es un objeto
        for filas in malas:
            paginas = red(self.al_dia, self.al_dia)
            cuerpo = json.dumps({"results": filas}).encode()
            rc, out, err = self.correr(lambda u, c=cuerpo, p=paginas: c if u == f"{WEB}/data/viewer-results.json" else p(u))
            self.assertEqual((rc, out), (47, ""), filas)
            self.assertIn("sin `id` o sin `sha256` que no son candidatos de ensemble", err)

    def test_actual_json_404_es_aun_no_publicado_y_no_un_fallo(self):
        # `actual.json` 404 = R2 aún sin índice (primera publicación de la fase de R2, que es opcional): rc 0, `SIN_INDICE`. Es lo único que se toma por «aún no publicado».
        rc, out, _ = self.correr(red(self.al_dia, None))
        self.assertEqual(rc, 0)
        info = json.loads(out)
        self.assertEqual((info["sitio"]["estado"], info["r2"]), ("AL_DIA", {"estado": "SIN_INDICE"}))
        # a diferencia de un 500, un 403 o un corte en `actual.json`: eso es «no se pudo comprobar» (47)
        rc, _, err = self.correr(red(self.al_dia, self.al_dia, caida={ACTUAL}))
        self.assertEqual(rc, 47)
        self.assertIn(ACTUAL, err)

    def test_las_salidas_nuevas_no_chocan_con_las_del_workflow(self):
        usadas = {int(n) for n in re.findall(r"\bexit (\d+)\b", (ROOT / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8"))}
        self.assertEqual((r.RC_REGISTRO_RETRASADO, r.RC_PUBLICO_SIN_COMPROBAR), (46, 47))
        self.assertFalse({46, 47} & usadas, usadas)


class _Servidor:
    """`http.server` en un puerto efímero de 127.0.0.1. `paginas`: ruta -> (estado, cuerpo) | "cortada" (anuncia 500 bytes y envía 7: IncompleteRead) | "basura" (no es HTTP: BadStatusLine).
    Lo no declarado es 404. Solo loopback: lo admite el bloqueo de red de la suite (`_sin_red.py`)."""

    def __init__(self, paginas: dict):
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                pag = paginas.get(self.path.split("?")[0], (404, b""))
                if pag == "cortada":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", "500")
                    self.end_headers()
                    self.wfile.write(b'{"run":')
                    self.wfile.flush()
                    self.close_connection = True
                    return
                if pag == "basura":
                    self.wfile.write(b"NO ES HTTP\r\n\r\n")
                    self.close_connection = True
                    return
                estado, cuerpo = pag
                self.send_response(estado)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.httpd.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.hilo = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)  # el cierre no espera el medio segundo por defecto
        self.hilo.start()

    def cerrar(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.hilo.join(5)


def _url_cerrada() -> str:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    puerto = s.getsockname()[1]
    s.close()  # nadie escucha ya en ese puerto: la conexión será rechazada
    return f"http://127.0.0.1:{puerto}"


class _ConServidorLocal(unittest.TestCase):
    """Sin proxy (un `https_proxy` del entorno no debe desviar las peticiones a 127.0.0.1) y con el servidor cerrado al terminar."""

    def setUp(self):
        self._opener = urllib.request._opener
        urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({})))
        self.addCleanup(urllib.request.install_opener, self._opener)
        self.servidores: list[_Servidor] = []
        self.addCleanup(lambda: [s.cerrar() for s in self.servidores])

    def servir(self, paginas: dict) -> str:
        s = _Servidor(paginas)
        self.servidores.append(s)
        return s.url


class LeerHttpLocal(_ConServidorLocal):
    """`leer_http` de verdad, sin lector inyectado: 200 con cuerpo, 404 = «no existe» (None) y todo lo demás lanza OSError («no se pudo comprobar»)."""

    def test_200_devuelve_el_cuerpo_y_pide_sin_cache(self):
        base = self.servir({"/ok.json": (200, b'{"x": 1}')})
        self.assertEqual(r.leer_http(f"{base}/ok.json", 5), b'{"x": 1}')

    def test_404_es_no_existe(self):
        base = self.servir({})
        self.assertIsNone(r.leer_http(f"{base}/falta.json", 5))

    def test_500_y_403_no_son_no_existe_sino_oserror(self):
        base = self.servir({"/e500": (500, b"fallo"), "/e403": (403, b"prohibido"), "/e503": (503, b"")})
        for ruta, codigo in (("/e500", "500"), ("/e403", "403"), ("/e503", "503")):
            with self.assertRaises(OSError, msg=ruta) as cm:
                r.leer_http(f"{base}{ruta}", 5)
            self.assertIn(f"HTTP {codigo}", str(cm.exception))

    def test_conexion_rechazada_es_oserror(self):
        with self.assertRaises(OSError):
            r.leer_http(f"{_url_cerrada()}/x.json", 5)

    def test_respuesta_cortada_es_oserror_y_no_un_traceback(self):
        # R7: `http.client.IncompleteRead` no es un OSError: salía de `leer_http` tal cual (traceback y rc 1)
        base = self.servir({"/cortada": "cortada"})
        with self.assertRaises(OSError) as cm:
            r.leer_http(f"{base}/cortada", 5)
        self.assertIn("IncompleteRead", str(cm.exception))

    def test_respuesta_que_no_es_http_es_oserror(self):
        base = self.servir({"/basura": "basura"})
        with self.assertRaises(OSError) as cm:
            r.leer_http(f"{base}/basura", 5)
        self.assertIn("BadStatusLine", str(cm.exception))


class ConsistenciaPorHttp(_ConServidorLocal):
    """El subcomando entero (`main`, con `leer_http` por defecto) contra un servidor local: 0, 46 y 47 como en el workflow."""

    def setUp(self):
        super().setUp()
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.dir = Path(self._t.name)
        self.al_dia = {"p1": SHA["a"], "p2": SHA["b"]}
        (self.dir / "registro.json").write_text(json.dumps(registro(self.al_dia)), encoding="utf-8")

    def sitio(self, **cambios) -> dict:
        paginas = {"/version.json": (200, b'{"run": "900", "intento": "1"}'), "/data/viewer-results.json": (200, viewer(self.al_dia))}
        paginas.update(cambios)
        return paginas

    def correr(self, paginas: dict, *extra: str):
        base = self.servir(paginas)
        return ejecutar(["consistencia", "--url", base, "--registro", str(self.dir / "registro.json"), *(extra or ("--sin-r2",))], r.leer_http)

    def test_registro_al_dia_pasa(self):
        rc, out, err = self.correr(self.sitio())
        self.assertEqual((rc, err), (0, ""))
        self.assertEqual(json.loads(out)["sitio"]["estado"], "AL_DIA")

    def test_sitio_con_un_producto_que_el_registro_no_tiene_sale_con_46(self):
        rc, _, err = self.correr(self.sitio(**{"/data/viewer-results.json": (200, viewer({**self.al_dia, "p3": SHA["c"]}))}))
        self.assertEqual(rc, 46)
        self.assertIn("P40_REGISTRO_RETRASADO", err)

    def test_un_error_http_que_no_es_404_nunca_se_toma_por_primera_publicacion(self):
        # el mutante «HTTP no-404 devuelve None» daría 0 (SIN_PUBLICACION) en el primer caso: la guardia se abriría con el sitio caído
        for estado in (500, 403):
            rc, out, err = self.correr(self.sitio(**{"/version.json": (estado, b"")}))
            self.assertEqual((rc, out), (47, ""), estado)
            self.assertIn(f"HTTP {estado}", err)
            rc, _, err = self.correr(self.sitio(**{"/data/viewer-results.json": (estado, b"")}))
            self.assertEqual(rc, 47, estado)

    def test_sin_version_json_es_la_primera_publicacion_y_pasa(self):
        rc, out, _ = self.correr({})  # todo 404
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["sitio"]["estado"], "SIN_PUBLICACION")

    def test_respuestas_cortadas_o_que_no_son_http_salen_con_47_y_no_con_traceback(self):
        for modo in ("cortada", "basura"):
            for ruta in ("/version.json", "/data/viewer-results.json"):
                rc, out, err = self.correr(self.sitio(**{ruta: modo}))
                self.assertEqual((rc, out), (47, ""), (modo, ruta))
                self.assertIn("P40_PUBLICO_SIN_COMPROBAR: no se pudo leer", err)

    def test_sitio_caido_o_puerto_cerrado_sale_con_47(self):
        rc, _, err = ejecutar(["consistencia", "--url", _url_cerrada(), "--registro", str(self.dir / "registro.json"), "--sin-r2"], r.leer_http)
        self.assertEqual(rc, 47)
        self.assertIn("P40_PUBLICO_SIN_COMPROBAR", err)

    def test_r2_actual_json_404_pasa_y_500_o_403_salen_con_47(self):
        base_r2 = "/web/actual"
        for estado in (500, 403):
            paginas = self.sitio(**{f"{base_r2}/actual.json": (estado, b"")})
            base = self.servir(paginas)
            rc, _, err = ejecutar(["consistencia", "--url", base, "--r2-actual", f"{base}{base_r2}/actual.json", "--registro", str(self.dir / "registro.json")], r.leer_http)
            self.assertEqual(rc, 47, estado)
            self.assertIn(f"HTTP {estado}", err)
        base = self.servir(self.sitio())  # sin `actual.json`: 404, R2 aún sin índice
        rc, out, _ = ejecutar(["consistencia", "--url", base, "--r2-actual", f"{base}{base_r2}/actual.json", "--registro", str(self.dir / "registro.json")], r.leer_http)
        self.assertEqual((rc, json.loads(out)["r2"]), (0, {"estado": "SIN_INDICE"}))


if __name__ == "__main__":
    unittest.main()
