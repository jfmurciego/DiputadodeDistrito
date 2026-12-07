# -*- coding: utf-8 -*-
"""Huellas por nombre lógico (T-754, D-295): idénticas byte a byte a las de antes y estables al mover carpetas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Puerta de identidad de huellas
FECHA: 2026-12-07
ESTADO: candidato
CAMBIOS: fichero nuevo.
MOTIVO: T-754 paso 1: el cálculo por nombre lógico (herramientas/rutas_logicas.py) no puede cambiar ninguna huella. Las
  funciones REF_* son copia congelada de las fórmulas por ruta de huella_checkpoint_m05 1.1.0, huella_checkpoint_motor
  1.5.0 y reanudacion 1.0.0 (la capa motor2 de referencia es ddd_motor2.produccion.huella_motor, que no cambia). Si un
  solo territorio difiere, la PR no se fusiona. Además, con una copia del repositorio en otra disposición y el mapa
  ajustado, las huellas son las mismas (el mecanismo del paso 2).
ANTERIOR: ninguna (fichero nuevo)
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

RAIZ = Path(__file__).resolve().parents[1]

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
    entorno = sha_f(root / "operacion/requirements.lock")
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

    def test_mapa_de_hoy_es_identidad(self):
        self.assertTrue(all(k == v for k, v in rutas_logicas.MAPA.items()), rutas_logicas.MAPA)

    def test_huellas_m05_y_motor_71_territorios(self):
        contratos = [c for t in TERRITORIOS for c in _contratos(t)]
        self.assertGreaterEqual(len({c.parent.parent.name for c in contratos}), 71)
        for c in contratos:
            with self.subTest(contrato=c.name):
                self.assertEqual(_texto(m05.build_fingerprint(params=c, root_dir=RAIZ)), _texto(REF_m05(c, RAIZ)))
                self.assertEqual(_texto(motor.build_fingerprint(params=c, root_dir=RAIZ, motor="m05")),
                                 _texto(REF_motor(c, RAIZ, "m05")))

    def test_huella_motor2(self):
        from ddd_motor2.produccion import huella_motor
        self.assertEqual(_texto(motor.huella_motor2(RAIZ)), _texto(huella_motor(root=RAIZ)))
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


# Disposición de prueba del paso 2: carpetas del motor en otro sitio (orchestracion y datos quedan: ddd_motor2/vigente.py
# los lee por ruta literal y es código hasheado).
MOVIDO = {"modulos": "motor/modulos", "ddd_core": "motor/nucleo", "ddd_motor2": "motor/motor2",
          "paquetes": "lib/paquetes", "configuracion": "conf/configuracion", "territorios": "conf/territorios"}
COPIAR = ("modulos", "ddd_core", "ddd_motor2", "paquetes/deslinde/src", "configuracion", "datos/movilidad",
          "datos/composicion", "orchestracion/publicaciones_visor.json", "operacion/requirements.lock")


class MismaHuellaTrasMover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="ddd-t754-")
        cls.dst = Path(cls.tmp.name)
        ign = shutil.ignore_patterns("__pycache__")
        rels = list(COPIAR) + [p.relative_to(RAIZ).as_posix() for p in RAIZ.glob("docs/ESTUDIOS/T64_*/comarcas_agrarias.csv")]
        rels += [f"territorios/{t}/config" for t in ("nac01", "aut01")]
        for rel in rels:
            origen = RAIZ / rel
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
        self.assertTrue((self.dst / "motor/nucleo/config.py").is_file())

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
        self.assertEqual(rutas_logicas.fisica("ddd_core/config.py", MOVIDO), "motor/nucleo/config.py")
        self.assertEqual(rutas_logicas.logico("motor/nucleo/config.py", MOVIDO), "ddd_core/config.py")
        self.assertEqual(rutas_logicas.fisica("datos/composicion/x.csv", MOVIDO), "datos/composicion/x.csv")
        self.assertEqual(rutas_logicas.fisica("ddd_core/x.py"), "ddd_core/x.py")
        rutas_logicas.comprobar_mapa(MOVIDO)

    def test_prefijo_mas_largo(self):
        mapa = {"pa": "web/pa", "pa/v2": "archivo/v2"}
        self.assertEqual(rutas_logicas.fisica("pa/v2/a.js", mapa), "archivo/v2/a.js")
        self.assertEqual(rutas_logicas.fisica("pa/v4/a.js", mapa), "web/pa/v4/a.js")

    def test_mapas_invalidos(self):
        for mapa in ({"a": "x", "b": "x"}, {"a": "x", "b": "x/b2"}):
            with self.subTest(mapa=mapa), self.assertRaises(ValueError):
                rutas_logicas.comprobar_mapa(mapa)
        for mala in ("/abs/x", "../x"):
            with self.subTest(ruta=mala), self.assertRaises(ValueError):
                rutas_logicas.fisica(mala)

    def test_el_mapa_no_entra_en_ninguna_huella(self):
        c = _contratos("nac01")[-1]
        nombres = set(motor.build_fingerprint(params=c, root_dir=RAIZ, motor="motor2")["m04"]["engine_files"])
        nombres |= set(m05.engine_files(RAIZ)) | set(motor.huella_motor2(RAIZ)["engine_files"])
        for e in reanudacion.ETAPAS:
            nombres |= set(reanudacion.ficheros_etapa(RAIZ, e))
        self.assertNotIn("herramientas/rutas_logicas.py", nombres)


if __name__ == "__main__":
    unittest.main()
