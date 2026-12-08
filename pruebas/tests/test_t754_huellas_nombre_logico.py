# -*- coding: utf-8 -*-
"""Huellas por nombre lógico (T-754, D-295): idénticas byte a byte a las de antes y estables al mover carpetas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.0
NOMBRE DE VERSIÓN: Puerta de identidad de huellas · raíz del motor
FECHA: 2026-12-08
ESTADO: candidato
CAMBIOS: 1.3.0 (T-762 4/4): en el mapa de hoy `legacy` vive en archivo/legacy (`../archivo/legacy`).
  1.2.0 (T-762, D-293 fase 3): en el mapa de hoy `tests` vive en pruebas/tests (`../pruebas/tests`).
  1.1.0 (T-754 paso 2): las huellas se calculan sobre la RAÍZ DEL MOTOR (motor/ si existe; si no, la del
  repositorio), antes y después de la mudanza. La copia en otra disposición imita la del paso 2 (lo de dentro del
  motor en otro sitio y operacion/legacy/tests fuera, con `../`); rutas_logicas 1.1.0 falla cerrado (prefijo sin
  mapear, cruce lógico/físico, destino con `..` en medio). ddd_motor2.produccion.huella_motor del árbol vivo = capa
  motor2 lógica (condición (a)).
  1.0.0: fichero nuevo.
MOTIVO: T-754 paso 1: el cálculo por nombre lógico (herramientas/rutas_logicas.py) no puede cambiar ninguna huella. Las
  funciones REF_* son copia congelada de las fórmulas por ruta de huella_checkpoint_m05 1.1.0, huella_checkpoint_motor
  1.5.0 y reanudacion 1.0.0 (la capa motor2 de referencia es ddd_motor2.produccion.huella_motor, que no cambia). Si un
  solo territorio difiere, la PR no se fusiona. Además, con una copia del repositorio en otra disposición y el mapa
  ajustado, las huellas son las mismas (el mecanismo del paso 2).
ANTERIOR: archivo/legacy/tests/test_t754_huellas_nombre_logico_v1.2.0_20261208.py
ANTERIOR (1.2.0): archivo/legacy/tests/test_t754_huellas_nombre_logico_v1.1.0_20261208.py
ANTERIOR (1.1.0): archivo/legacy/tests/test_t754_huellas_nombre_logico_v1.0.0_20261207.py
"""
from __future__ import annotations

import ast
import functools
import hashlib
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

import sys  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
RAIZ = REPO / "motor" if (REPO / "motor" / "herramientas").is_dir() else REPO  # raíz del motor (antes y después de mover)
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from herramientas import huella_checkpoint_m05 as m05  # noqa: E402
from herramientas import huella_checkpoint_motor as motor  # noqa: E402
from herramientas import reanudacion  # noqa: E402
from herramientas import rutas_logicas  # noqa: E402

# Los 71 territorios de la legislatura (nac01-52, aut01-19), todos sus contratos versionados.
TERRITORIOS = [f"nac{i:02d}" for i in range(1, 53)] + [f"aut{i:02d}" for i in range(1, 20)]
FUENTES = "0" * 64


def _contratos(t: str) -> list[Path]:
    return sorted((RAIZ / "territorios" / t / "config").glob(f"{t}_*.yaml"))


# ----------------------------------------------------------------- referencia congelada (fórmulas por RUTA)
def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_RUTA_LITERAL = re.compile(r"""["']ddd_core["']\s*\)?\s*/\s*["'](\w+\.py)["']|["']ddd_core/(\w+\.py)["']""")


def _ref_deps(path: Path, root: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    found: set[str] = set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        tree = ast.Module(body=[], type_ignores=[])
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        for name in names:
            parts = name.split(".")
            if parts[0] == "ddd_core" and len(parts) >= 2 and (root / f"ddd_core/{parts[1]}.py").is_file():
                found.add(f"ddd_core/{parts[1]}.py")
    for m in _RUTA_LITERAL.finditer(text):
        rel = f"ddd_core/{m.group(1) or m.group(2)}"
        if (root / rel).is_file():
            found.add(rel)
    return found


@functools.lru_cache(maxsize=None)  # la referencia se calcula una vez por árbol (el árbol no cambia durante la prueba)
def REF_engine_files(root: Path, entry: str = "modulos/05_optimizar_distritos.py") -> tuple[str, ...]:
    root = Path(root).resolve()
    seen, pending = {entry}, [entry]
    while pending:
        for dep in _ref_deps(root / pending.pop(), root):
            if dep not in seen:
                seen.add(dep)
                pending.append(dep)
    return (entry, *sorted(seen - {entry}))


def _cj(d) -> bytes:
    return json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def REF_m05(params: Path, root: Path) -> dict:
    root = root.resolve()
    cfg = yaml.safe_load(params.read_text(encoding="utf-8")) or {}
    cm = (cfg.get("modulos") or {}).get("modulo_05_optimizar_distritos") or cfg.get("step5_optimize_swaps") or {}
    payload = {"schema": "ddd.m05-checkpoint-compatibility/1.0",
               "engine_files": {r: _sha((root / r).read_bytes()) for r in REF_engine_files(root)},
               "m05_config_sha256": _sha(_cj(cm))}
    payload["fingerprint"] = _sha(_cj(payload))
    return payload


def _cd(d) -> bytes:
    return json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")


def REF_motor(params: Path, root: Path, motor_: str) -> dict:
    root = root.resolve()
    cfg = yaml.safe_load(params.read_text(encoding="utf-8")) or {}
    tid = (cfg.get("meta") or {}).get("territory_id")
    contrato = {"territory_id": tid, "territory_contract": cfg.get("territory_contract") or {},
                "validation": cfg.get("validation") or {},
                "modulo_04_generar_semillas": (cfg.get("modulos") or {}).get("modulo_04_generar_semillas") or {}}
    rels = [r for r in motor.M04_FICHEROS_FIJOS if (root / r).is_file()]
    rels += sorted(p.relative_to(root).as_posix() for p in root.glob("ddd_core/m04_*.py") if p.is_file())
    rels += sorted(p.relative_to(root).as_posix() for p in root.glob("paquetes/deslinde/src/deslinde/reglas/*.py")
                   if p.is_file())
    pol = root / "configuracion/politica_generacion_territorial_2025.yaml"
    lim = None
    if tid and pol.is_file():
        lim = (((yaml.safe_load(pol.read_text(encoding="utf-8")) or {}).get("territories") or {}).get(tid) or {}
               ).get("population_limits")
    m04 = {"engine_files": {r: _sha((root / r).read_bytes()) for r in rels}, "contract_sha256": _sha(_cd(contrato)),
           "policy_population_limits_sha256": _sha(_cd(lim))}
    m04["fingerprint"] = _sha(_cd(m04))
    c5 = REF_m05(params, root)
    payload = {"schema": "ddd.checkpoint-engine/1.0", "territory_id": tid, "m04": m04,
               "m05": {"fingerprint": c5["fingerprint"], "engine_files": c5["engine_files"],
                       "m05_config_sha256": c5["m05_config_sha256"]}}
    if motor_ == "motor2":
        from ddd_motor2.produccion import huella_motor
        payload["motor"] = "motor2"
        payload["motor2"] = huella_motor(root=root)
        payload["fingerprint"] = _sha(_cd({"m04": m04["fingerprint"], "m05": c5["fingerprint"],
                                           "motor2": payload["motor2"]["fingerprint"]}))
        return payload
    payload["fingerprint"] = _sha(_cd({"m04": m04["fingerprint"], "m05": c5["fingerprint"]}))
    return payload


def REF_plan(root: Path, t: str, edicion: str) -> dict:
    """reanudacion 1.0.0 por ruta (los ayudantes puros indice/identidad/clave/parametros_completos no cambian)."""
    from ddd_motor2.produccion import huella_motor
    r = reanudacion
    sha_f = lambda p: _sha(p.read_bytes())  # noqa: E731
    rel_c = f"territorios/{t}/config/{t}_{edicion}.yaml"
    contrato = r.identidad({rel_c: sha_f(root / rel_c)})
    entorno = sha_f(rutas_logicas.ruta(root, "operacion/requirements.lock"))  # fuera de la raíz del motor desde el paso 2
    parametros = r.parametros_completos(None)
    previa, etapas = "", []
    for etapa in r.ETAPAS:
        fs = set(REF_engine_files(root, r.ETAPAS[etapa]))
        for patron in r.DINAMICOS.get(etapa, ()):
            fs.update(p.relative_to(root).as_posix() for p in root.glob(patron) if p.is_file())
        lineas = {rel: sha_f(root / rel) for rel in sorted(fs)}
        lineas["@contrato"], lineas["@previa"] = contrato, previa
        lineas["@parametros"] = _sha(_cj(parametros.get(etapa) or {}))
        if etapa == "M05" and parametros[etapa].get("motor") == "motor2":
            lineas["@motor2"] = huella_motor(root=root, territorio=t)["fingerprint"]
        if etapa == "M01":
            lineas["@fuentes"], lineas["@entorno"] = FUENTES, entorno
        h = r.identidad(lineas)
        etapas.append((etapa, r.clave(t, edicion, contrato, etapa, h), h))
        previa = h
    return {"contrato": contrato, "entorno": entorno, "etapas": etapas}


def _texto(d: dict) -> str:  # como lo escribe p20 (compatibility/*.json)
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


# ----------------------------------------------------------------- pruebas
class IdentidadByteAByte(unittest.TestCase):
    """Con el mapa de hoy (identidad), cada huella de los 71 territorios es la de antes, byte a byte."""

    def test_mapa_de_hoy(self):
        """Dentro de la raíz del motor, identidad; fuera (paso 2: motor/), solo operacion, legacy y tests, con `../`."""
        fuera = {"operacion", "legacy", "tests"}
        self.assertTrue(all(v == k for k, v in rutas_logicas.MAPA.items() if k not in fuera), rutas_logicas.MAPA)
        esperado = "../{}" if RAIZ != REPO else "{}"
        destino = {"tests": "pruebas/tests", "legacy": "archivo/legacy"}  # T-762
        self.assertEqual({k: rutas_logicas.MAPA[k] for k in fuera}, {k: esperado.format(destino.get(k, k)) for k in fuera})

    def test_huellas_m05_y_motor_71_territorios(self):
        contratos = [c for t in TERRITORIOS for c in _contratos(t)]
        self.assertGreaterEqual(len({c.parent.parent.name for c in contratos}), 71)
        for c in contratos:
            with self.subTest(contrato=c.name):
                self.assertEqual(_texto(m05.build_fingerprint(params=c, root_dir=RAIZ)), _texto(REF_m05(c, RAIZ)))
                self.assertEqual(_texto(motor.build_fingerprint(params=c, root_dir=RAIZ, motor="m05")),
                                 _texto(REF_motor(c, RAIZ, "m05")))

    def test_huella_motor2(self):
        from ddd_motor2.produccion import ROOT as ROOT_P30, huella_motor
        self.assertEqual(ROOT_P30.resolve(), RAIZ.resolve())  # produccion.py ve la misma raíz del motor
        self.assertEqual(_texto(motor.huella_motor2(RAIZ)), _texto(huella_motor(root=RAIZ)))
        self.assertEqual(_texto(motor.huella_motor2(RAIZ)), _texto(huella_motor()))  # la de `produccion huella`

    def test_p30_motor2_71_territorios(self):
        """Condición (a): la huella que escribe P30.json (produccion.py:276, huella_motor(territorio=t), por ruta) es la
        capa motor2 lógica de cada territorio en el árbol real."""
        from ddd_motor2.produccion import huella_motor
        for t in TERRITORIOS:
            with self.subTest(territorio=t):
                self.assertEqual(_texto(huella_motor(territorio=t)), _texto(motor.huella_motor2(RAIZ, territorio=t)))
        c = _contratos("nac01")[-1]
        self.assertEqual(_texto(motor.build_fingerprint(params=c, root_dir=RAIZ, motor="motor2")),
                         _texto(REF_motor(c, RAIZ, "motor2")))

    def test_reanudacion_71_territorios(self):
        for t in TERRITORIOS:
            for c in _contratos(t):
                edicion = c.stem.rsplit("_", 1)[1]
                with self.subTest(territorio=t, edicion=edicion):
                    plan = reanudacion.plan(RAIZ, t, edicion, reanudacion.AlmacenMemoria(), fuentes=FUENTES)
                    ref = REF_plan(RAIZ, t, edicion)
                    self.assertEqual((plan["huella_contrato"], plan["entorno"]), (ref["contrato"], ref["entorno"]))
                    self.assertEqual([(e["etapa"], e["clave"], e["huella"]) for e in plan["etapas"]], ref["etapas"])


# Disposición de prueba (como el paso 2, y más): la raíz del motor es <tmp>/a/motor; dentro, varias carpetas en otro sitio
# (orchestracion y datos/composicion quedan: ddd_motor2/vigente.py los lee por ruta literal y es código hasheado);
# fuera de la raíz, operacion/legacy/tests con `../`.
MOVIDO = {**{k: k for k in rutas_logicas.MAPA},
          "modulos": "m/modulos", "ddd_core": "m/nucleo", "ddd_motor2": "m/motor2", "paquetes": "lib/paquetes",
          "configuracion": "conf/configuracion", "territorios": "conf/territorios", "datos/movilidad": "mov",
          "docs/ESTUDIOS/T64_comarcas_partidos": "t64", "operacion": "../../b/operacion", "legacy": "../legacy",
          "tests": "../../tests"}
COPIAR = ("modulos", "ddd_core", "ddd_motor2", "paquetes/deslinde/src", "configuracion", "datos/movilidad",
          "datos/composicion", "orchestracion/publicaciones_visor.json", "operacion/requirements.lock",
          "docs/ESTUDIOS/T64_comarcas_partidos/comarcas_agrarias.csv")


class MismaHuellaTrasMover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="ddd-t754-")
        cls.dst = Path(cls.tmp.name) / "a" / "motor"
        ign = shutil.ignore_patterns("__pycache__")
        rels = list(COPIAR) + [f"territorios/{t}/config" for t in ("nac01", "aut01")]
        for rel in rels:
            origen = rutas_logicas.ruta(RAIZ, rel)
            if not origen.exists():
                continue
            destino = cls.dst / rutas_logicas.fisica(rel, MOVIDO)
            destino.parent.mkdir(parents=True, exist_ok=True)
            (shutil.copytree(origen, destino, ignore=ign) if origen.is_dir() else shutil.copyfile(origen, destino))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _con_mapa(self):
        return mock.patch.dict(rutas_logicas.MAPA, MOVIDO)

    def test_la_disposicion_cambia_de_verdad(self):
        self.assertFalse((self.dst / "ddd_core").exists())
        self.assertTrue((self.dst / "m/nucleo/config.py").is_file())
        self.assertTrue((self.dst / "../../b/operacion/requirements.lock").is_file())

    def test_m05_motor_y_motor2(self):
        for t in ("nac01", "aut01"):
            c = _contratos(t)[-1]
            antes = [_texto(m05.build_fingerprint(params=c, root_dir=RAIZ)),
                     _texto(motor.build_fingerprint(params=c, root_dir=RAIZ, motor="m05")),
                     _texto(motor.huella_motor2(RAIZ, territorio=t))]
            c_movido = self.dst / rutas_logicas.fisica(c.relative_to(RAIZ).as_posix(), MOVIDO)
            with self._con_mapa():
                despues = [_texto(m05.build_fingerprint(params=c_movido, root_dir=self.dst)),
                           _texto(motor.build_fingerprint(params=c_movido, root_dir=self.dst, motor="m05")),
                           _texto(motor.huella_motor2(self.dst, territorio=t))]
            self.assertEqual(despues, antes, t)

    def test_reanudacion(self):
        for t in ("nac01", "aut01"):
            edicion = _contratos(t)[-1].stem.rsplit("_", 1)[1]
            antes = reanudacion.plan(RAIZ, t, edicion, reanudacion.AlmacenMemoria(), fuentes=FUENTES)
            with self._con_mapa():
                despues = reanudacion.plan(self.dst, t, edicion, reanudacion.AlmacenMemoria(), fuentes=FUENTES)
            self.assertEqual(despues, antes, t)

    def test_comparar_checkpoint_guardado(self):
        c = _contratos("nac01")[-1]
        guardada = json.loads(_texto(motor.build_fingerprint(params=c, root_dir=RAIZ, motor="m05")))
        with self._con_mapa():
            actual = motor.build_fingerprint(params=self.dst / rutas_logicas.fisica(c.relative_to(RAIZ).as_posix(), MOVIDO),
                                             root_dir=self.dst, motor="m05")
        for etapa in (4, 5, 6):
            self.assertEqual(motor.comparar(guardada, actual, etapa)["status"], motor.MATCH)


class Mapa(unittest.TestCase):
    def test_ida_y_vuelta(self):
        self.assertEqual(rutas_logicas.fisica("ddd_core/config.py", MOVIDO), "m/nucleo/config.py")
        self.assertEqual(rutas_logicas.logico("m/nucleo/config.py", MOVIDO), "ddd_core/config.py")
        self.assertEqual(rutas_logicas.fisica("datos/composicion/x.csv", MOVIDO), "datos/composicion/x.csv")
        self.assertEqual(rutas_logicas.fisica("operacion/requirements.lock", MOVIDO), "../../b/operacion/requirements.lock")
        self.assertEqual(rutas_logicas.logico("../../b/operacion/x", MOVIDO), "operacion/x")
        self.assertEqual(sorted(rutas_logicas.glob_logico(RAIZ, "docs/ESTUDIOS/T64_*/comarcas_agrarias.csv")),
                         ["docs/ESTUDIOS/T64_comarcas_partidos/comarcas_agrarias.csv"])
        rutas_logicas.comprobar_mapa(MOVIDO)

    def test_prefijo_mas_largo(self):
        mapa = {"pa": "web/pa", "pa/v2": "archivo/v2"}
        self.assertEqual(rutas_logicas.fisica("pa/v2/a.js", mapa), "archivo/v2/a.js")
        self.assertEqual(rutas_logicas.fisica("pa/v4/a.js", mapa), "web/pa/v4/a.js")

    def test_mapas_invalidos(self):
        for mapa in ({"a": "x", "b": "x"}, {"a": "x", "b": "x/b2"}, {"a": "b", "b": "c"}, {"a": "x/../y"}, {}):
            with self.subTest(mapa=mapa), self.assertRaises(ValueError):
                rutas_logicas.comprobar_mapa(mapa)
        for mala in ("/abs/x", "../x", "a/../b", "no_mapeada/x.py", "datos/otra/x.csv", "docs/x.md"):
            with self.subTest(ruta=mala), self.assertRaises(ValueError):
                rutas_logicas.fisica(mala)
        with self.assertRaises(ValueError):
            rutas_logicas.glob_logico(RAIZ, "no_mapeada/*.py")
        with self.assertRaises(ValueError):
            rutas_logicas.logico("fuera/x.py")

    def test_el_mapa_no_entra_en_ninguna_huella(self):
        c = _contratos("nac01")[-1]
        nombres = set(motor.build_fingerprint(params=c, root_dir=RAIZ, motor="motor2")["m04"]["engine_files"])
        nombres |= set(m05.engine_files(RAIZ)) | set(motor.huella_motor2(RAIZ)["engine_files"])
        for e in reanudacion.ETAPAS:
            nombres |= set(reanudacion.ficheros_etapa(RAIZ, e))
        self.assertNotIn("herramientas/rutas_logicas.py", nombres)


if __name__ == "__main__":
    unittest.main()
