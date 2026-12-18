#!/usr/bin/env python3
"""Matriz de reconstrucción y plan de continuidad (auditoría 18-12: M-A9GOB-13).

PROYECTO: Diputado de Distrito
PRUEBA: la matriz se calcula sin red desde los inventarios, cuenta copias por dominio de fallo y falla si un producto no reconstruible tiene menos de 2.
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Matriz de reconstrucción: copias por dominio y fallo con una sola copia
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo.
MOTIVO: M-A9GOB-13 (el archivo no decía cuántas copias independientes tiene cada producto ni qué se pierde si cae GitHub o R2). Los casos exactos usan
  inventarios sintéticos escritos aquí con valores literales; con los inventarios reales solo se comprueban invariantes (nunca una cifra fotografiada, porque los
  robots añaden objetos a `archivo_r2.json` y al registro).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import contextlib
import io
import json
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import matriz_reconstruccion as mr  # noqa: E402

SHA = {c: c * 64 for c in "abcdef0123456789"}
CONTENIDO_WEB = b"hola\n"
SHA_WEB = "133ee989293f92736301280c6f14c89d521200c17dcdcecca30cd20705332d44"  # valor externo: printf 'hola\n' | sha256sum


def _escribir(raiz: Path, rel: str, contenido) -> None:
    p = raiz / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(contenido, bytes):
        p.write_bytes(contenido)
    elif isinstance(contenido, str):
        p.write_text(contenido, encoding="utf-8")
    else:
        p.write_text(json.dumps(contenido), encoding="utf-8")


def montar(raiz: Path, tag_zenodo: bool = True) -> None:
    """Inventarios mínimos con respuesta conocida (las comprobaciones de cada familia están en los tests)."""
    _escribir(raiz, "CITATION.cff", "cff-version: 1.2.0\n")
    _escribir(raiz, mr.INV_REGISTRO, {"products": [
        {"id": "m06-a", "kind": "canonical_m06", "run_id": "1111111111", "blob_sha": "1" * 40, "sha256": SHA["a"]},   # git + R2 (el run está en el listado)
        {"id": "m06-b", "kind": "canonical_m06", "run_id": "2222222222", "blob_sha": "2" * 40, "sha256": SHA["b"]},   # solo git
        {"id": "m06-c", "kind": "canonical_m06", "run_id": "3333333333", "sha256": SHA["c"]},                          # sin blob, pero con release en GitHub
        {"id": "m06-d", "kind": "canonical_m06", "run_id": "4444444444", "sha256": SHA["d"]},                          # sin ninguna copia
        {"id": "m08-e", "kind": "canonical_m08", "run_id": "5555555555", "blob_sha": "4" * 40, "sha256": SHA["e"]},   # otra familia: no cuenta
    ]})
    _escribir(raiz, mr.INV_ALMACEN_M06, {"objetos": {"arc-p/m06/x.zip": {"run_id": "3333333333", "sha256": SHA["c"], "bytes": 5}}})
    _escribir(raiz, mr.INV_RESULTADOS, {"territorios": {"t1": {"blob_sha": "5" * 40, "sha256_csv": SHA["e"]},
                                                         "t2": {"blob_sha": "6" * 40, "sha256_csv": SHA["f"]}}})
    _escribir(raiz, mr.INV_P10, "territorio,edicion,package_sha256,clave_origen,clave_destino\n"
              f"nacA,2025,{SHA['0']},arc-e/paquetes-p10/{SHA['0']}.zip,fuentes/por-territorio/x/a.zip\n"      # en el listado y en el release
              f"nacB,2025,{SHA['1']},arc-e/paquetes-p10/{SHA['1']}.zip,fuentes/por-territorio/x/b.zip\n"      # fuera del listado
              f"nacC,2025,{SHA['7']},arc-e/paquetes-p10/{SHA['7']}.zip,fuentes/por-territorio/x/c.zip\n")     # solo en el listado
    _escribir(raiz, mr.HERRAMIENTA_REFERENCIA, 'TAG = "t"\nREFERENCIA = {"nacA": "A"}\n')
    _escribir(raiz, mr.INV_LISTADO_R2, "clave,bytes,tamano_legible,ultima_modificacion,etag\n"
              "arc-e/f1,10,10 B,2026-12-01T00:00:00+00:00,e1\n"
              "arc-e/f2,20,20 B,2026-12-01T00:00:00+00:00,e2\n"
              f"arc-e/paquetes-p10/{SHA['0']}.zip,1,1 B,2026-12-01T00:00:00+00:00,e3\n"
              f"arc-e/paquetes-p10/{SHA['7']}.zip,1,1 B,2026-12-01T00:00:00+00:00,e4\n"
              "arc-p/m06/ddd-audit-1111111111-campaign-1111111111-1--01--nac01_abc.zip,1,1 B,2026-12-01T00:00:00+00:00,e5\n"
              "a/1.zip,100,100 B,2026-12-01T00:00:00+00:00,e6\n")
    _escribir(raiz, mr.INV_FUENTES, {"fuentes": {
        "f1.zip": {"clave": "arc-e/f1", "sha256": SHA["2"], "bytes": 10, "origen_url": "https://x/f1", "estado": "en R2"},      # r2 + repo + origen
        "f2.zip": {"clave": "arc-e/f2", "sha256": SHA["3"], "bytes": 20, "origen_url": "https://x/f2", "estado": "pendiente de subir"},  # «pendiente», pero en el listado: r2 + origen
        "f3.zip": {"clave": None, "sha256": SHA["4"], "bytes": None, "origen_url": "https://x/f3", "release": "fuente-f3"},   # release + origen
        "f4.zip": {"clave": "arc-e/f4", "sha256": SHA["5"], "bytes": 40, "origen_url": "https://x/f4"},                        # fuera del listado: repo + origen
        "f5.zip": {"clave": "arc-e/f5", "sha256": SHA["6"], "bytes": 50, "origen_url": "https://x/f5", "estado": "pendiente"},  # fuera del listado: solo origen
    }})
    _escribir(raiz, mr.INV_ENTRADAS, f"{SHA['2']}  inputs/f1.zip\n{SHA['5']}  inputs/f4.zip\n")
    _escribir(raiz, mr.INV_DOI, {"versiones": [
        {"version": "1.0.0", "tag": "mapas-v1.0.0" if tag_zenodo else "", "entorno": "Zenodo",
         "paquetes": [{"territorio": "t1", "sha256": SHA["6"]}, {"territorio": "t2", "sha256": SHA["7"]}]},
        {"version": "1.1.0", "tag": "mapas-v1.1.0", "entorno": "prueba", "paquetes": [{"territorio": "t1", "sha256": SHA["8"]}]},
    ]})
    _escribir(raiz, mr.INV_ARCHIVO, {"artefactos": {
        "a/1.zip": {"sha256": SHA["9"], "tamano_bytes": 100, "archivado_en": "2026-12-01T00:00:00Z", "url": "r2://bucket/a/1.zip"},   # en el listado
        "a/2.zip": {"sha256": SHA["a"], "tamano_bytes": 200, "archivado_en": "2026-12-15T00:00:00Z", "url": "r2://bucket/a/2.zip"},   # posterior al listado: lo declara el inventario
        "a/3.zip": {"sha256": SHA["b"], "tamano_bytes": 300, "archivado_en": "2026-11-01T00:00:00Z", "url": "r2://bucket/a/3.zip"}}})  # anterior y ausente: sin copia
    _escribir(raiz, "web/a.txt", CONTENIDO_WEB)


def por_id(matriz: dict) -> dict:
    return {f["id"]: f for f in matriz["familias"]}


class MatrizSintetica(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name)
        montar(self.raiz)
        self.m = mr.construir_matriz(self.raiz)
        self.f = por_id(self.m)

    def test_web_mide_bytes_y_huella_de_cada_fichero(self):
        objs, _ = mr._web(self.raiz)                                          # también cuenta el registro de DOI (`mr.INV_DOI`), que el montaje escribe dentro de web/
        self.assertEqual([o for o in objs if o["id"] == "web/a.txt"], [{"id": "web/a.txt", "sha256": SHA_WEB, "bytes": 5, "dominios": ["github"]}])
        self.assertEqual({o["id"] for o in objs}, {"web/a.txt", mr.INV_DOI})
        self.assertEqual(self.f["web"]["con_sha256"], 2)

    def test_mapas_m06_cuenta_copias_por_dominio(self):
        f = self.f["mapas_m06"]
        self.assertEqual((f["objetos"], f["con_sha256"]), (4, 4))            # el M08 no entra
        self.assertEqual(f["por_dominio"], {"github": 3, "r2": 1, "zenodo": 0, "fuente_oficial": 0})   # a (blob), b (blob), c (release); r2 solo a
        self.assertEqual(f["copias"], {"0": 1, "1": 2, "2": 1, "3+": 0})
        self.assertEqual(f["menos_de_2_copias"], 3)

    def test_paquetes_p10_cuenta_r2_solo_si_esta_en_el_listado_y_suma_el_release(self):
        f = self.f["paquetes_p10"]
        self.assertEqual(f["por_dominio"]["r2"], 2)                          # nacA y nacC; nacB no figura en el listado
        self.assertEqual(f["por_dominio"]["github"], 1)                      # solo nacA, por REFERENCIA
        self.assertEqual(f["copias"], {"0": 1, "1": 1, "2": 1, "3+": 0})

    def test_fuentes_cuenta_r2_por_el_listado_y_no_por_el_estado(self):
        f = self.f["fuentes"]
        self.assertEqual(f["por_dominio"], {"github": 3, "r2": 2, "zenodo": 0, "fuente_oficial": 5})  # github: f1 y f4 (MANIFEST) y f3 (release); r2: f1 y f2
        self.assertEqual(f["copias"], {"0": 0, "1": 1, "2": 3, "3+": 1})      # f5 «pendiente» y fuera del listado: solo el origen
        self.assertEqual((f["bytes_registrados"], f["sin_bytes"]), (120, 1))
        self.assertTrue(f["reconstruible"])

    def test_paquetes_zenodo_ignora_el_sandbox_y_exige_tag_para_la_segunda_copia(self):
        f = self.f["paquetes_zenodo"]
        self.assertEqual((f["objetos"], f["menos_de_2_copias"]), (2, 0))     # la versión «prueba» no cuenta
        con_tag = self.f["paquetes_zenodo"]
        self.assertEqual(con_tag["por_dominio"]["zenodo"], 2)
        with tempfile.TemporaryDirectory() as t2:
            montar(Path(t2), tag_zenodo=False)
            sin_tag = por_id(mr.construir_matriz(t2))["paquetes_zenodo"]
            self.assertEqual(sin_tag["menos_de_2_copias"], 2)

    def test_archivo_ejecuciones_solo_r2_por_el_listado_o_por_fecha_posterior(self):
        f = self.f["archivo_ejecuciones"]
        self.assertEqual((f["objetos"], f["bytes_registrados"], f["menos_de_2_copias"]), (3, 600, 3))
        self.assertEqual((f["por_dominio"]["r2"], f["copias"]["0"]), (2, 1))       # a/3.zip: anterior al listado y ausente

    def test_escenarios_literales(self):
        esc = {e["id"]: {x["familia"]: x for x in e["familias"]} for e in self.m["escenarios"]}
        # GitHub cae: m06 sobreviven solo los de R2 (1 de 3), resultados y código se pierden, web (rehacer desde el repo) tampoco
        g = esc["github_cae"]
        self.assertEqual((g["mapas_m06"]["sobreviven"], g["mapas_m06"]["irrecuperables"]), (1, 3))
        self.assertEqual(g["resultados"]["irrecuperables"], 2)
        self.assertEqual(g["codigo"]["irrecuperables"], 1)
        self.assertEqual(g["web"]["irrecuperables"], 2)
        self.assertEqual((g["fuentes"]["sobreviven"], g["fuentes"]["irrecuperables"]), (5, 0))   # todas tienen origen público
        self.assertEqual(g["paquetes_p10"]["irrecuperables"], 1)              # nacB no tiene copia en ningún sitio
        self.assertEqual(g["archivo_ejecuciones"]["irrecuperables"], 1)       # a/3.zip
        # R2 cae: p10 sobrevive solo nacA (release); el archivo entero se pierde
        r = esc["r2_cae"]
        self.assertEqual((r["paquetes_p10"]["sobreviven"], r["paquetes_p10"]["irrecuperables"]), (1, 2))
        self.assertEqual(r["mapas_m06"]["irrecuperables"], 1)                 # m06-d no tiene copia inventariada: se pierde en cualquier escenario
        self.assertEqual((r["archivo_ejecuciones"]["irrecuperables"], r["archivo_ejecuciones"]["irrecuperables_bytes"]), (3, 600))
        self.assertEqual(r["web"]["irrecuperables"], 0)
        # Cuenta comprometida: GitHub y R2 a la vez; Zenodo sobrevive
        c = esc["cuenta_comprometida"]
        self.assertEqual(c["paquetes_zenodo"]["irrecuperables"], 0)
        self.assertEqual((c["paquetes_p10"]["irrecuperables"], c["mapas_m06"]["irrecuperables"]), (3, 4))
        self.assertEqual(c["fuentes"]["irrecuperables"], 0)                   # todas tienen origen público y son reconstruibles
        totales = {e["id"]: e["irrecuperables"] for e in self.m["escenarios"]}
        # github: código 1 + p10 1 + m06 3 + resultados 2 + web 2 + archivo 1; r2: p10 2 + m06 1 + archivo 3;
        # cuenta: código 1 + p10 3 + m06 4 + resultados 2 + web 2 + archivo 3
        self.assertEqual(totales, {"github_cae": 1 + 1 + 3 + 2 + 2 + 1, "r2_cae": 2 + 1 + 3, "cuenta_comprometida": 1 + 3 + 4 + 2 + 2 + 3})

    def test_la_matriz_es_determinista(self):
        self.assertEqual(json.dumps(mr.construir_matriz(self.raiz), sort_keys=True), json.dumps(self.m, sort_keys=True))


class FalloConUnaSolaCopia(unittest.TestCase):
    def test_un_producto_no_reconstruible_con_una_copia_falla(self):
        with tempfile.TemporaryDirectory() as t:
            montar(Path(t), tag_zenodo=False)                                 # paquetes_zenodo: 2 paquetes con una sola copia y sin deuda declarada
            errores = mr.verificar(mr.construir_matriz(t))
        self.assertEqual(len(errores), 1, errores)
        self.assertTrue(errores[0].startswith("MATRIZ_UNA_SOLA_COPIA paquetes_zenodo: 2 de 2"), errores)

    def test_con_dos_copias_pasa_y_la_deuda_declarada_no_falla(self):
        with tempfile.TemporaryDirectory() as t:
            montar(Path(t))
            m = mr.construir_matriz(t)
        self.assertEqual(mr.verificar(m), [])
        self.assertGreater(por_id(m)["mapas_m06"]["menos_de_2_copias"], 0)    # hay objetos con una copia, pero la familia está declarada

    def test_una_familia_que_deja_de_estar_declarada_falla(self):
        with tempfile.TemporaryDirectory() as t:
            montar(Path(t))
            with mock.patch.object(mr, "DEUDA_DECLARADA", frozenset(mr.DEUDA_DECLARADA - {"resultados"})):
                errores = mr.verificar(mr.construir_matriz(t))
        self.assertEqual([e.split(":")[0] for e in errores], ["MATRIZ_UNA_SOLA_COPIA resultados"])

    def test_inventario_ausente_falla_en_vez_de_pasar_en_silencio(self):
        with tempfile.TemporaryDirectory() as t:
            montar(Path(t))
            (Path(t) / mr.INV_ARCHIVO).unlink()
            errores = mr.verificar(mr.construir_matriz(t))
        self.assertEqual(errores, [f"MATRIZ_INVENTARIO_VACIO archivo_ejecuciones: sin objetos en {mr.INV_ARCHIVO}"])

    def test_dos_objetos_del_mismo_dominio_son_una_sola_copia(self):
        self.assertEqual(mr._obj("x", None, None, ["github", "github"])["dominios"], ["github"])


class InventariosReales(unittest.TestCase):
    def test_los_inventarios_versionados_no_tienen_fallos_y_no_usan_red(self):
        def sin_red(*a, **k):
            raise AssertionError("la matriz no puede abrir sockets")
        with mock.patch.object(socket.socket, "connect", sin_red), mock.patch.object(socket, "create_connection", sin_red):
            m = mr.construir_matriz(ROOT)
            otra = mr.construir_matriz(ROOT)
        self.assertEqual(json.dumps(m, sort_keys=True), json.dumps(otra, sort_keys=True))
        self.assertEqual(mr.verificar(m), [])
        self.assertEqual([f["id"] for f in m["familias"]], list(mr.FAMILIAS))
        for f in m["familias"]:
            self.assertGreater(f["objetos"], 0, f["id"])

    def test_los_productos_del_encargo_estan_en_la_matriz(self):
        ids = {f["id"] for f in mr.construir_matriz(ROOT)["familias"]}
        # mapas M06, paquetes P10, fuentes, web y resultados (los cinco que pide la auditoría) más código, Zenodo y archivo
        self.assertTrue({"mapas_m06", "paquetes_p10", "fuentes", "web", "resultados"} <= ids)

    def test_la_cli_comprobar_sale_con_cero(self):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            rc = mr.main(["--raiz", str(ROOT), "--comprobar"])
        self.assertEqual((rc, salida.getvalue().strip()), (0, "matriz de reconstrucción: OK"))


class DocumentoContinuidad(unittest.TestCase):
    def setUp(self):
        self.texto = (ROOT / "documentacion/CONTINUIDAD_ARCHIVO.md").read_text(encoding="utf-8")

    def test_el_bloque_generado_nombra_las_mismas_familias_escenarios_y_pasos(self):
        ini, fin = self.texto.index("<!-- matriz:inicio -->"), self.texto.index("<!-- matriz:fin -->")
        bloque = self.texto[ini:fin]
        m = mr.construir_matriz(ROOT)
        for f in m["familias"]:
            self.assertIn(f"`{f['id']}` · {f['nombre']}", bloque)
        for e in m["escenarios"]:
            self.assertIn(f"| {e['nombre']} |", bloque)
        for n, nombre, _ in m["orden"]:
            self.assertIn(f"{n}. **{nombre}.**", bloque)

    def test_los_tres_escenarios_y_los_pasos_futuros_estan_en_el_documento(self):
        for nombre in ("GitHub cae", "R2 cae", "Cuenta comprometida"):
            self.assertIn(f"| {nombre} |", self.texto.split("## Escenarios y objetivos de recuperación")[1])
        futuros = self.texto.split("## Pasos futuros (no implementados)")[1]
        self.assertIn("Software Heritage", futuros)
        self.assertIn("Zenodo", futuros)

    def test_la_deuda_declarada_del_documento_es_la_de_la_herramienta(self):
        deuda = self.texto.split("## Deuda declarada")[1].split("## Pasos futuros")[0]
        for ident in mr.DEUDA_DECLARADA:
            self.assertIn(f"`{ident}`", deuda)
        for ident in mr.FAMILIAS:
            if ident not in mr.DEUDA_DECLARADA:
                self.assertNotIn(f"`{ident}`", deuda)


if __name__ == "__main__":
    unittest.main()
