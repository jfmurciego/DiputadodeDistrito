#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de seguridad de bandit — `shell=True` fuera del motor y `urlopen` con el esquema acotado (M-A8-17)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Sin shell y sin `file:` en las URL
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: (1) `evaluar_oro.entrada_agente` con un comando `x; touch <marca>` no ejecuta el segundo comando (ni `echo hola; touch <marca>`:
  `;` es un argumento más) y un programa inexistente es un `RuntimeError`; los comandos versionados de los casos de oro no usan ningún
  metacaracter de shell; (2) ninguna llamada del motor lleva `shell=True` (AST); (3) `ddd_core.abrir_url_https` rechaza `file:`, `ftp:`,
  `data:` y las URL sin esquema ANTES de abrir nada y deja pasar `https`; (4) guardián por AST: el nº de llamadas a `urlopen` sin acotar por
  fichero no puede subir (los pendientes de migrar están en `PENDIENTES`; migrar uno obliga a bajar su cifra).
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A8-12) halló `shell=True` en `motor/herramientas/evaluar_oro.py` (B602) y 28 `urlopen` con el esquema sin
  acotar (B310). Los valores esperados son literales (la marca no existe, el texto `hola;` llega como argumento).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import ast
import functools
import json
import shlex
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
MOTOR = ROOT / "motor"
for ruta in (MOTOR, MOTOR / "herramientas"):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

import evaluar_oro as eo  # noqa: E402
from ddd_core.abrir_url_https import abrir_url_https, comprobar_esquema  # noqa: E402
from tests._sin_red import permite_red  # noqa: E402

AYUDANTE = "motor/ddd_core/abrir_url_https.py"
# Llamadas a `urlopen` que todavía no pasan por `abrir_url_https` (bandit B310). Baja al migrar; no puede subir.
PENDIENTES = {
    "motor/ddd_core/congreso_ign_historical_wms.py": 1,
    "motor/herramientas/adquirir_fuentes_oficiales.py": 2,
    "motor/herramientas/adquirir_siel_andalucia_2026.py": 1,
    "motor/herramientas/alias_boe_espejo.py": 1,
    "motor/herramientas/archivar_artefactos_r2.py": 1,
    "motor/herramientas/auditar_ine_andalucia_secciones_2025_2026.py": 1,
    "motor/herramientas/escanos_autonomicas.py": 1,
    "motor/herramientas/fuente_nazioenbehatokia.py": 1,
    "motor/herramientas/historico_campana.py": 1,
    "motor/herramientas/imagenes_distritos.py": 1,
    "motor/herramientas/inspeccionar_variaciones_callejero_f10.py": 1,
    "motor/herramientas/metricas_proceso.py": 2,
    "motor/herramientas/p10_desde_r2.py": 2,
    "motor/herramientas/p40_resolver.py": 1,
    "motor/herramientas/preparar_snapshot_electoral_oficial.py": 1,
    "motor/herramientas/probar_fuentes_oficiales.py": 1,
    "motor/herramientas/reagregacion_autonomicas.py": 1,
    "motor/herramientas/reagregar_votos_aut.py": 1,
    "motor/herramientas/recuperar_composicion_ine.py": 1,
    "motor/herramientas/subir_fuentes_r2.py": 2,
    "motor/herramientas/validar_poblacion_ine_2026_aragon.py": 1,
    "motor/herramientas/verificar_blobs_registro.py": 1,
    "motor/herramientas/verificar_bop_huelva_cortegana_2026.py": 1,
    "motor/herramientas/verificar_cambio_historico_ign.py": 1,
    "motor/herramientas/version_sitio.py": 1,
    "motor/herramientas/zenodo_deposito.py": 1,
}


@functools.lru_cache(maxsize=None)
def arbol_python():
    """(ruta, AST) de cada .py de `motor/` que nombra `urlopen` o `shell`; el resto no puede contener ninguna de las dos llamadas.

    Se parsea una sola vez para las tres pruebas que lo recorren (leer el texto es barato; parsear los ~1.000 ficheros no).
    """
    salida = []
    for p in sorted(MOTOR.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        texto = p.read_text(encoding="utf-8")
        if "urlopen" in texto or "shell" in texto:
            salida.append((p, ast.parse(texto, filename=str(p))))
    return tuple(salida)


def caso_revision(comando):
    return {"id": "PRUEBA-01", "tipo": "revision",
            "entrada": {"comando": comando, "modo": "diff_original", "sha_desde": "0" * 40, "sha_candidato": "1" * 40, "ficheros": ["x"]}}


class ComandoDeOroSinShell(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        self.marca = self.raiz / "p"

    def test_segundo_comando_tras_punto_y_coma_no_se_ejecuta(self):
        with self.assertRaisesRegex(RuntimeError, "PRUEBA-01: comando no ejecutable"):
            eo.entrada_agente(caso_revision(f"x; touch {self.marca}"), raiz=self.raiz)
        self.assertFalse(self.marca.exists())

    def test_metacaracteres_son_argumentos_del_primer_programa(self):
        texto = eo.entrada_agente(caso_revision(f"echo hola; touch {self.marca}"), raiz=self.raiz)
        self.assertIn(f"hola; touch {self.marca}", texto)  # echo imprimió sus argumentos: el `;` no separó comandos
        self.assertFalse(self.marca.exists())

    def test_comillas_sin_cerrar_es_runtime_error(self):
        with self.assertRaises(RuntimeError):
            eo.entrada_agente(caso_revision("echo 'sin cerrar"), raiz=self.raiz)

    def test_los_comandos_versionados_no_usan_metacaracteres_de_shell(self):
        revisiones = 0
        for f in sorted((ROOT / "pruebas/evals/oro/casos").glob("*.json")):
            caso = json.loads(f.read_text(encoding="utf-8"))
            if caso.get("tipo") != "revision":
                continue
            revisiones += 1
            comando = caso["entrada"]["comando"]
            self.assertEqual(" ".join(shlex.split(comando)), comando, f.name)  # sin comillas, escapes ni sustituciones
            self.assertFalse(set(comando) & set(";&|<>$`\\(){}*?[]~!\"'"), f.name)
        self.assertGreater(revisiones, 0)

    def test_ninguna_llamada_del_motor_usa_shell_true(self):
        for p, arbol in arbol_python():
            for n in ast.walk(arbol):
                if isinstance(n, ast.Call):
                    for kw in n.keywords:
                        malo = kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                        self.assertFalse(malo, f"{p.relative_to(ROOT)}:{n.lineno}: shell=True")


class AbrirUrlHttps(unittest.TestCase):
    def test_rechaza_esquemas_que_no_son_https_antes_de_abrir(self):
        with mock.patch("urllib.request.urlopen") as abrir:
            for url in ("file:///etc/hostname", "FILE:///etc/hostname", "ftp://host/x", "data:text/plain,hola", "http://host/x",
                        "//host/x", "/etc/hostname", ""):
                with self.assertRaises(ValueError, msg=url):
                    abrir_url_https(url)
            with self.assertRaises(ValueError):
                abrir_url_https(urllib.request.Request("file:///etc/hostname"))
            abrir.assert_not_called()

    def test_deja_pasar_https_con_url_o_peticion(self):
        with mock.patch("urllib.request.urlopen", return_value="respuesta") as abrir:
            self.assertEqual(abrir_url_https("https://www.ine.es/x", timeout=30), "respuesta")
            req = urllib.request.Request("HTTPS://www.boe.es/y", headers={"User-Agent": "t"})
            self.assertEqual(abrir_url_https(req, timeout=5, data=b"d"), "respuesta")
        self.assertEqual(abrir.call_args_list, [mock.call("https://www.ine.es/x", timeout=30), mock.call(req, timeout=5, data=b"d")])

    def test_esquemas_ampliados_solo_si_se_piden(self):
        self.assertEqual(comprobar_esquema("http://host/x", esquemas=("http", "https")), "http://host/x")
        with self.assertRaises(ValueError):
            comprobar_esquema("file:///x", esquemas=("http", "https"))

    @permite_red("control: urlopen a un fichero local con file:, no sale a la red")
    def test_control_urlopen_a_secas_si_lee_un_fichero_local(self):
        with tempfile.TemporaryDirectory() as td:
            fichero = Path(td) / "secreto.txt"
            fichero.write_text("contenido local", encoding="utf-8")
            with urllib.request.urlopen(fichero.as_uri()) as r:  # noqa: S310 - es justo lo que el ayudante impide
                self.assertEqual(r.read(), b"contenido local")
            with self.assertRaises(ValueError):
                abrir_url_https(fichero.as_uri())


class GuardianUrlopen(unittest.TestCase):
    @staticmethod
    def llamadas():
        cuenta = {}
        for p, arbol in arbol_python():
            n = sum(1 for nodo in ast.walk(arbol) if isinstance(nodo, ast.Call)
                    and getattr(nodo.func, "attr", getattr(nodo.func, "id", None)) == "urlopen")
            if n:
                cuenta[p.relative_to(ROOT).as_posix()] = n
        return cuenta

    def test_no_aparece_ningun_urlopen_sin_acotar_nuevo(self):
        cuenta = self.llamadas()
        self.assertEqual(cuenta.pop(AYUDANTE, 0), 1, "el ayudante hace la única llamada acotada")
        mal = {f: n for f, n in cuenta.items() if n > PENDIENTES.get(f, 0)}
        self.assertEqual(mal, {}, "urlopen sin acotar: usa ddd_core.abrir_url_https.abrir_url_https")

    def test_pendientes_no_lista_ficheros_ya_migrados(self):
        cuenta = self.llamadas()
        migrados = {f: n for f, n in PENDIENTES.items() if cuenta.get(f, 0) < n}
        self.assertEqual(migrados, {}, "baja la cifra de PENDIENTES (o quita el fichero) al migrar")


if __name__ == "__main__":
    unittest.main()
