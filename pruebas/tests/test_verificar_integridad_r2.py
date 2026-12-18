#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de la verificación de integridad de R2 (M-A9GOB-06)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `verificar_integridad_r2.py` baja en streaming lo que los índices dicen que R2 guarda, recalcula el sha256 y sale con rc≠0 ante un objeto corrupto,
  ausente o con bytes distintos; no da por bueno lo que no pudo leer; elige una muestra semanal rotatoria que en un ciclo cubre todo; lista la única copia.
  S3 simulado (un objeto en memoria) y, para el cliente real, una CLI `aws` falsa en un directorio temporal: sin red, sin credenciales, sin R2.
VALORES ESPERADOS: sha256 con `printf … | sha256sum`; la cifra de única copia (196 objetos, 5.893.715.096 bytes) sale de la clasificación de T-760
  (`clasificacion_r2_20261212.csv`, filas `m06_unica`) y del texto de `ORDEN_Y_CICLO_DE_VIDA.md` («196 objetos, 5,894 GB»), no de este código.
"""
from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import verificar_integridad_r2 as vi  # noqa: E402

SHA_HOLA = "b221d9dbb083a7f33428d7c2a3c3198ae925614d70210e28716ccaa7cd4ddb79"        # printf 'hola' | sha256sum
SHA_HOLA_MUNDO = "0b894166d3336435c800bea36ff21b29eaa801a52f584c006c49289a0dcf6e2f"  # printf 'hola mundo' | sha256sum
SHA_HOLE = "39ee4551970726c324df4ea3bf0760fe4ff35252340bfba7b1d4564454f9ccce"        # printf 'hole' | sha256sum (un byte distinto de «hola»)
K1, K2 = "interno/estados/nacionales/prueba-uno/ultimo/minimo-m06.zip", "fuentes/ine/prueba-dos.zip"
INVENTARIO = ROOT / vi.INVENTARIO_VERSIONADO


def montar(tmp: Path, artefactos=None, fuentes=None, dv=None, almacen=None) -> Path:
    docs = {vi.ARCHIVO_R2: {"schema": "ddd.archivo-r2/1.0", "artefactos": artefactos or {}},
            vi.FUENTES_R2: {"schema": "ddd-fuentes-r2/1.0", "fuentes": fuentes or {}},
            vi.DOBLE_VUELTA: dv or {"schema": "ddd.doble-vuelta-publicada/1.0"},
            vi.ALMACEN_M06: {"schema": "ddd.almacen-m06-r2/1.0", "objetos": almacen or {}}}
    for rel, doc in docs.items():
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp / rel).write_text(json.dumps(doc), encoding="utf-8")
    return tmp


class S3Falso:
    """R2 en memoria. `fallos[clave] = n`: las n primeras lecturas fallan con ErrorLectura. Solo tiene lectura y listado."""

    def __init__(self, objetos: dict[str, bytes], trozo: int = 3, fallos: dict[str, int] | None = None):
        self.objetos, self.trozo, self.fallos, self.lecturas = dict(objetos), trozo, dict(fallos or {}), []

    def leer(self, clave):
        self.lecturas.append(clave)
        if self.fallos.get(clave, 0) > 0:
            self.fallos[clave] -= 1
            raise vi.ErrorLectura("conexión cortada")
        if clave not in self.objetos:
            raise vi.ObjetoAusente(clave)
        datos = self.objetos[clave]
        for i in range(0, len(datos), self.trozo):
            yield datos[i:i + self.trozo]

    def listar(self):
        return [{"clave": k, "bytes": len(v), "mod": "2026-12-12T00:00:00+00:00", "etag": "e"} for k, v in sorted(self.objetos.items())]


def correr(argv, **kw):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = vi.main(argv, dormir=lambda s: None, **kw)
    return rc, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.td, ignore_errors=True))
        self.informe = self.td / "informe.json"

    def art(self, **extra):
        return {K1: {"sha256": SHA_HOLA, "tamano_bytes": 4}, K2: {"sha256": SHA_HOLA_MUNDO, "tamano_bytes": 10}, **extra}

    def verificar(self, s3, artefactos=None, **kw):
        root = montar(self.td, artefactos=artefactos or self.art(), **kw)
        rc, out, err = correr(["--modo", "completo", "--hilos", "1", "--informe", str(self.informe)], cliente=s3, root=root)
        return rc, out + err, json.loads(self.informe.read_text(encoding="utf-8"))


class Veredicto(Base):
    def test_todo_integro_sale_0(self):
        rc, _, r = self.verificar(S3Falso({K1: b"hola", K2: b"hola mundo"}))
        self.assertEqual((rc, r["ok"], r["bytes_leidos"], r["corruptos"], r["ausentes"]), (0, 2, 14, [], []))

    def test_objeto_corrupto_con_el_mismo_tamano_sale_1(self):
        # «hole» pesa lo mismo que «hola»: solo el sha256 lo delata (el ETag o el tamaño del P74 no)
        rc, log, r = self.verificar(S3Falso({K1: b"hole", K2: b"hola mundo"}))
        self.assertEqual(rc, 1)
        self.assertEqual([(f["clave"], f["sha256_esperado"], f["sha256_calculado"]) for f in r["corruptos"]], [(K1, SHA_HOLA, SHA_HOLE)])
        self.assertIn(f"::error::INTEGRIDAD_R2_CORRUPTO {K1}", log)

    def test_objeto_ausente_sale_1(self):
        rc, log, r = self.verificar(S3Falso({K2: b"hola mundo"}))
        self.assertEqual((rc, [f["clave"] for f in r["ausentes"]]), (1, [K1]))
        self.assertIn(f"::error::INTEGRIDAD_R2_AUSENTE {K1}", log)

    def test_bytes_distintos_con_sha256_igual_sale_1(self):
        rc, log, r = self.verificar(S3Falso({K1: b"hola", K2: b"hola mundo"}), artefactos=self.art(**{K1: {"sha256": SHA_HOLA, "tamano_bytes": 99}}))
        self.assertEqual((rc, [(f["bytes_esperados"], f["bytes_leidos"]) for f in r["tamano_distinto"]]), (1, [(99, 4)]))
        self.assertIn("INTEGRIDAD_R2_TAMANO", log)

    def test_lo_que_no_se_pudo_leer_nunca_sale_0(self):
        rc, log, r = self.verificar(S3Falso({K1: b"hola", K2: b"hola mundo"}, fallos={K1: 99}))
        self.assertEqual((rc, r["ok"], [f["clave"] for f in r["errores_lectura"]]), (3, 1, [K1]))
        self.assertIn("INTEGRIDAD_R2_SIN_LEER", log)

    def test_un_corte_pasajero_se_reintenta_y_pasa(self):
        s3 = S3Falso({K1: b"hola", K2: b"hola mundo"}, fallos={K1: 2})
        rc, _, r = self.verificar(s3)
        self.assertEqual((rc, r["ok"], s3.lecturas.count(K1)), (0, 2, 3))

    def test_un_fallo_inesperado_del_cliente_no_es_un_falso_correcto(self):
        class Roto(S3Falso):
            def leer(self, clave):
                raise ValueError("respuesta que nadie esperaba")
                yield b""

        rc, log, r = self.verificar(Roto({}))
        self.assertEqual((rc, r["ok"], len(r["errores_lectura"])), (3, 0, 2))
        self.assertIn("ValueError: respuesta que nadie esperaba", log)

    def test_el_fallo_con_evidencia_manda_sobre_el_que_no_se_pudo_leer(self):
        rc, _, r = self.verificar(S3Falso({K1: b"hole"}, fallos={K2: 99}))
        self.assertEqual((rc, len(r["corruptos"]), len(r["errores_lectura"])), (1, 1, 1))

    def test_el_hash_se_acumula_con_trozos_de_un_byte(self):
        rc, _, r = self.verificar(S3Falso({K1: b"hola", K2: b"hola mundo"}, trozo=1))
        self.assertEqual((rc, r["ok"]), (0, 2))

    def test_la_entrada_del_indice_sin_sha256_falla(self):
        rc, log, r = self.verificar(S3Falso({K1: b"hola"}), artefactos={K1: {"sha256": SHA_HOLA, "tamano_bytes": 4}, K2: {"tamano_bytes": 10}})
        self.assertEqual((rc, [f["clave"] for f in r["indice_invalido"]]), (1, [K2]))
        self.assertIn("INTEGRIDAD_R2_INDICE", log)

    def test_dos_indices_con_sha256_distinto_para_la_misma_clave_fallan(self):
        fuentes = {"x.zip": {"clave": K1, "sha256": SHA_HOLA_MUNDO, "bytes": None}}
        rc, log, r = self.verificar(S3Falso({K1: b"hola", K2: b"hola mundo"}), fuentes=fuentes)
        self.assertEqual((rc, r["contradicciones"][0]["clave"]), (1, K1))
        self.assertIn("INTEGRIDAD_R2_CONTRADICCION", log)

    def test_fuente_sin_clave_no_se_espera_en_r2_y_el_informe_doble_vuelta_si(self):
        fuentes = {"pendiente.zip": {"clave": None, "sha256": SHA_HOLA, "bytes": None}, "ok.zip": {"clave": K2, "sha256": SHA_HOLA_MUNDO, "bytes": None}}
        dv = {"informe_clave": "interno/doble-vuelta/prueba.json", "informe_sha256": SHA_HOLA, "autonomicas": {"informe_clave": "interno/doble-vuelta/aut.json", "informe_sha256": SHA_HOLE}}
        esperados, invalidos, contra = vi.cargar_esperados(montar(self.td, artefactos={K1: {"sha256": SHA_HOLA, "tamano_bytes": 4}}, fuentes=fuentes, dv=dv))
        self.assertEqual(sorted(esperados), sorted([K1, K2, "interno/doble-vuelta/prueba.json", "interno/doble-vuelta/aut.json"]))
        self.assertEqual((invalidos, contra), ([], []))

    def test_sin_credenciales_sale_2_y_no_toca_nada(self):
        montar(self.td)
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(subprocess, "Popen", side_effect=AssertionError("no debe lanzar procesos")):
            rc, _, err = correr(["--modo", "completo"], root=self.td)
        self.assertEqual(rc, 2)
        self.assertIn("INTEGRIDAD_R2_SIN_CREDENCIALES", err)
        self.assertNotIn("AKIA", err)

    def test_indice_ilegible_sale_2(self):
        montar(self.td)
        (self.td / vi.ARCHIVO_R2).write_text("{no es json", encoding="utf-8")
        rc, _, err = correr(["--modo", "completo"], cliente=S3Falso({}), root=self.td)
        self.assertEqual(rc, 2)
        self.assertIn("INTEGRIDAD_R2_INDICE_ILEGIBLE", err)


class Seleccion(unittest.TestCase):
    CLAVES = [f"interno/estados/nacionales/prueba-{i:03d}/ultimo/minimo-m06.zip" for i in range(200)]
    ESP = [{"clave": c, "sha256": SHA_HOLA, "bytes": 4, "origen": "archivo_r2.json"} for c in CLAVES]

    def semanas(self, lunes: date, n: int = 4):
        return [{e["clave"] for e in vi.seleccionar(self.ESP, "muestra", lunes + timedelta(weeks=i))} for i in range(n)]

    def comprobar_ciclo(self, partes):
        self.assertTrue(all(partes), "una semana sin objetos")
        self.assertEqual(sum(len(p) for p in partes), len(self.CLAVES), "una clave en dos semanas del ciclo")
        self.assertEqual(set().union(*partes), set(self.CLAVES), "queda algo sin ver en el ciclo")

    def test_cuatro_semanas_seguidas_cubren_todo_sin_repetir(self):
        self.comprobar_ciclo(self.semanas(date(2026, 12, 7)))

    def test_la_rotacion_sigue_al_cambiar_de_ano(self):
        self.comprobar_ciclo(self.semanas(date(2026, 12, 21)))  # 21-12, 28-12, 4-1, 11-1
        self.comprobar_ciclo(self.semanas(date(2027, 12, 20)))

    def test_cualquier_dia_de_la_semana_da_la_misma_muestra(self):
        self.assertEqual(self.semanas(date(2026, 12, 14), 1), self.semanas(date(2026, 12, 18), 1))

    def test_una_clave_nueva_no_mueve_las_demas(self):
        antes = {e["clave"] for e in vi.seleccionar(self.ESP, "muestra", date(2026, 12, 14))}
        nueva = {"clave": "interno/estados/nacionales/prueba-999/ultimo/minimo-m06.zip", "sha256": SHA_HOLA, "bytes": 4, "origen": "archivo_r2.json"}
        despues = {e["clave"] for e in vi.seleccionar([*self.ESP, nueva], "muestra", date(2026, 12, 14))}
        self.assertEqual(antes, despues - {nueva["clave"]})

    def test_auto_es_completo_del_1_al_7_y_muestra_el_resto(self):
        self.assertEqual([vi.modo_efectivo("auto", date(2026, 12, d)) for d in (1, 7, 8, 18)], ["completo", "completo", "muestra", "muestra"])
        self.assertEqual(vi.modo_efectivo("auto", date(2027, 1, 4)), "completo")
        self.assertEqual(len(vi.seleccionar(self.ESP, "auto", date(2026, 12, 7))), 200)
        self.assertLess(len(vi.seleccionar(self.ESP, "auto", date(2026, 12, 14))), 200)


class UnicaCopia(Base):
    def test_cifra_del_inventario_versionado_de_t760(self):
        root = montar(self.td)  # almacén vacío: ningún objeto de arc-p/m06/ tiene copia en Release
        rc, out, _ = correr(["--simular", "--inventario", str(INVENTARIO), "--fecha", "2026-12-18"], root=root)
        self.assertEqual(rc, 0)
        self.assertIn("ÚNICA COPIA (arc-p/m06/ sin copia en Release): 196 objetos, 5.893.715.096 bytes (5,894 GB).", out)
        self.assertEqual(sum(1 for linea in out.splitlines() if linea.startswith("  ") and "arc-p/m06/" in linea), 196)

    def test_una_copia_en_release_del_mismo_tamano_deja_de_ser_unica(self):
        clave = "arc-p/m06/ddd-audit-46776024414-campaign-46776024414-1--01--nac43_185d0e21bbea.zip"  # 4.143 bytes en el inventario
        inv = vi.ClienteInventario(INVENTARIO).listar()
        con = vi.unica_copia(inv, {"objetos": {clave: {"bytes": 4143, "sha256": SHA_HOLA}}})
        self.assertEqual((con["objetos"], con["bytes"]), (195, 5893715096 - 4143))
        otro_tamano = vi.unica_copia(inv, {"objetos": {clave: {"bytes": 4142, "sha256": SHA_HOLA}}})
        sin_sha = vi.unica_copia(inv, {"objetos": {clave: {"bytes": 4143}}})
        self.assertEqual((otro_tamano["objetos"], sin_sha["objetos"]), (196, 196))

    def test_simular_no_abre_r2_ni_lanza_procesos(self):
        root = montar(self.td, artefactos=self.art())
        with mock.patch.object(subprocess, "Popen", side_effect=AssertionError("red")), mock.patch.object(subprocess, "run", side_effect=AssertionError("red")):
            rc, out, _ = correr(["--simular", "--inventario", str(INVENTARIO), "--fecha", "2026-12-18"], root=root)
        self.assertEqual(rc, 0)
        self.assertIn("2 objetos esperados", out)
        self.assertIn(f"  - {K1}", out)  # el inventario de T-760 no la tiene: la simulación lo dice

    def test_el_listado_real_alimenta_la_unica_copia_del_informe(self):
        s3 = S3Falso({K1: b"hola", K2: b"hola mundo", "arc-p/m06/x.zip": b"unico"})
        rc, out, r = self.verificar(s3)
        self.assertEqual((rc, r["unica_copia"]["objetos"], r["unica_copia"]["bytes"]), (0, 1, 5))
        self.assertEqual(r["unica_copia"]["claves"], [{"clave": "arc-p/m06/x.zip", "bytes": 5}])


class IndicesVivos(unittest.TestCase):
    def test_los_indices_del_repositorio_se_pueden_verificar(self):
        esperados, invalidos, contradicciones = vi.cargar_esperados(ROOT)
        self.assertEqual((invalidos, contradicciones), ([], []))
        self.assertGreater(len(esperados), 0)
        for e in esperados.values():
            self.assertRegex(e["sha256"], r"^[0-9a-f]{64}$", e["clave"])
            self.assertTrue(e["bytes"] is None or e["bytes"] >= 0, e["clave"])
        self.assertNotIn("", esperados)


AWS_FALSO = """#!/bin/sh
echo "$@" >> "$AWS_REGISTRO"
case "$*" in
  *"s3api list-objects-v2"*) cat "$AWS_LISTADO" ;;
  *"s3 cp s3://cubo/ausente.bin -"*) echo 'fatal error: An error occurred (404) when calling the HeadObject operation: Key "ausente.bin" does not exist' >&2; exit 1 ;;
  *"s3 cp s3://cubo/roto.bin -"*) echo 'Could not connect to the endpoint URL' >&2; exit 255 ;;
  *"s3 cp s3://cubo/lento.bin -"*) sleep 20 ;;
  *"s3 cp s3://cubo/"*" -"*) f="$AWS_OBJETOS/$(echo "$*" | sed 's|.*s3://cubo/\\([^ ]*\\) -.*|\\1|')"; cat "$f" ;;
  *) echo "orden no prevista: $*" >&2; exit 64 ;;
esac
"""


class ClienteAwsReal(Base):
    """El cliente real contra una CLI `aws` falsa: comprueba streaming, 404, errores, tiempo y que solo se lee."""

    def setUp(self):
        super().setUp()
        self.bin = self.td / "bin"
        self.bin.mkdir()
        aws = self.bin / "aws"
        aws.write_text(AWS_FALSO, encoding="utf-8")
        aws.chmod(aws.stat().st_mode | stat.S_IXUSR)
        self.objetos = self.td / "objetos"
        self.objetos.mkdir()
        self.registro = self.td / "registro.txt"
        self.registro.write_text("", encoding="utf-8")
        self.listado = self.td / "listado.json"
        self.listado.write_text("[]", encoding="utf-8")
        self.env = {"PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}", "AWS_REGISTRO": str(self.registro), "AWS_LISTADO": str(self.listado),
                    "AWS_OBJETOS": str(self.objetos), "R2_BUCKET": "cubo", "R2_ACCOUNT_ID": "cuenta"}
        parche = mock.patch.dict(os.environ, self.env)
        parche.start()
        self.addCleanup(parche.stop)

    def test_lee_en_trozos_de_1_mib_sin_cargar_el_objeto_entero(self):
        (self.objetos / "grande.bin").write_bytes(b"a" * (2 * 1024 * 1024 + 512 * 1024))
        trozos = [len(t) for t in vi.ClienteAws("cubo", "cuenta").leer("grande.bin")]
        self.assertEqual(trozos, [1048576, 1048576, 524288])

    def test_404_es_objeto_ausente_y_otro_error_es_error_de_lectura(self):
        c = vi.ClienteAws("cubo", "cuenta")
        with self.assertRaises(vi.ObjetoAusente):
            list(c.leer("ausente.bin"))
        with self.assertRaises(vi.ErrorLectura) as cm:
            list(c.leer("roto.bin"))
        self.assertIn("rc=255", str(cm.exception))

    def test_tiempo_agotado_mata_la_descarga(self):
        t0 = time.monotonic()
        with self.assertRaises(vi.ErrorLectura) as cm:
            list(vi.ClienteAws("cubo", "cuenta", tope_s=0.3).leer("lento.bin"))
        self.assertIn("tiempo agotado", str(cm.exception))
        self.assertLess(time.monotonic() - t0, 10)

    def test_sin_la_cli_aws_es_error_de_lectura_no_un_falso_correcto(self):
        with mock.patch.dict(os.environ, {"PATH": str(self.td / "vacio")}), self.assertRaises(vi.ErrorLectura) as cm:
            list(vi.ClienteAws("cubo", "cuenta").leer("x.bin"))
        self.assertIn("AWS_SIN_CLI", str(cm.exception))

    def test_de_extremo_a_extremo_un_objeto_corrupto_sale_1_y_solo_se_lee(self):
        (self.objetos / "bueno.bin").write_bytes(b"hola")
        (self.objetos / "corrupto.bin").write_bytes(b"hole")
        (self.objetos / "unico.bin").write_bytes(b"u")
        self.listado.write_text(json.dumps([
            {"Key": "bueno.bin", "Size": 4, "ETag": "\"a\"", "LastModified": "2026-12-12T00:00:00+00:00"},
            {"Key": "corrupto.bin", "Size": 4, "ETag": "\"b\"", "LastModified": "2026-12-12T00:00:00+00:00"},
            {"Key": "arc-p/m06/unico.bin", "Size": 1, "ETag": "\"c\"", "LastModified": "2026-12-12T00:00:00+00:00"}]), encoding="utf-8")
        root = montar(self.td, artefactos={"bueno.bin": {"sha256": SHA_HOLA, "tamano_bytes": 4}, "corrupto.bin": {"sha256": SHA_HOLA, "tamano_bytes": 4}})
        rc, out, err = correr(["--modo", "completo", "--hilos", "1", "--informe", str(self.informe)], root=root)
        r = json.loads(self.informe.read_text(encoding="utf-8"))
        self.assertEqual((rc, r["ok"], [f["clave"] for f in r["corruptos"]], r["unica_copia"]["objetos"]), (1, 1, ["corrupto.bin"], 1))
        ordenes = [linea.split() for linea in self.registro.read_text(encoding="utf-8").splitlines()]
        for o in ordenes:
            self.assertTrue(o[:3] == ["s3", "cp", o[2]] and o[3] == "-" or o[:2] == ["s3api", "list-objects-v2"], f"orden que no es de solo lectura: {o}")
        self.assertFalse({"put-object", "rm", "mv", "sync", "delete-object", "copy-object"} & {p for o in ordenes for p in o})


if __name__ == "__main__":
    unittest.main()
