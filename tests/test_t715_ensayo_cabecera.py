# -*- coding: utf-8 -*-
"""T-715: ensayo de la cabecera combinada de P20 dentro de la cadena de campaña, con varios territorios en la misma P00.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Condición del Planificador (03-12): el trabajo combinado `resolve` («P20 Preparar contrato y tramo») corre ENTERO, paso a
paso como el runner (tests/_t715.ejecutar_trabajo: `env`, `if`, `${{ … }}`, salidas y `steps.*.outcome`), en las dos
llamadas de la cadena con su `with:` real de p00-cadena.yml (`acreditar`, ranura 00; `p20`, ranura 01), en tres
territorios de la misma P00 con los tres estados de T-698 (habilitado de antes, pendiente y sin preparar), con P11 y P24
reales entre las dos llamadas (EscenarioLote de T-698). El mismo recorrido se repite con los cuatro trabajos de la 1.0.12
(tests/_t715.deshacer, con los `if` de job y `needs`) y se exige lo mismo paso a paso: qué corre, cómo acaba, sus
mensajes de error, las salidas que lee el motor y los artefactos que sube.
Sustituidos (servicios que la CI no tiene), los mismos en las dos versiones: «Instalar/Verificar entorno geoespacial»
(pip desde la red), «Resolver paquete territorial preparado» (baja el ZIP por REST; lo prueba tests.test_t625_p20_bytes_paquete)
y «Admitir contrato antes de cualquier cálculo» (exige un contrato de producción completo; el de la fixture es mínimo).
Hallazgo (igual en la 1.0.12): en la ruta «generar», «Resolver territorio, edición y recorrido necesario» lee el catálogo de
main, no el de la campaña; un territorio sin producto previo y no habilitado en main (pendiente o sin preparar) se para
ahí («No existe opción generation única»). El ensayo lo fija para que un cambio de comportamiento no pase sin verse.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from tests import _t715
from tests.test_pre_m04_evidence_pipeline import SHA_A
from tests.test_t690_ensayo_campana import CAMPANA, EDICION, RUN, WF
from tests.test_t698_habilitacion_campana import EscenarioLote, contrato_de

ROOT = Path(__file__).resolve().parents[1]
TERRITORIOS = {"nac28": "habilitado_anterior", "nac43": "pendiente", "nac51": "sin_preparar"}
SUSTITUIDOS = ("Instalar entorno geoespacial para selección de fuentes", "Verificar entorno geoespacial para selección de fuentes",
               "Resolver paquete territorial preparado", "Admitir contrato antes de cualquier cálculo")
VIEJOS = ("interfaz", "resolver_interfaz", "entrada", "resolve")
NEEDS = {"interfaz": (), "resolver_interfaz": ("interfaz",), "entrada": ("resolver_interfaz",), "resolve": ("entrada",)}
CATALOGO = "Resolver territorio, edición y recorrido necesario"


def _cargar(nombre):
    return yaml.safe_load((WF / nombre).read_text(encoding="utf-8"))


def _entradas_por_defecto(p20):
    on = p20.get("on") or p20.get(True)
    return {k: ("" if v.get("default") is None else v["default"]) for k, v in on["workflow_call"]["inputs"].items()}


def _otros(t: str, paquete: str) -> dict:
    """Las salidas del plan y de P11/puerta 01 de la cadena que usan los `with:` de `acreditar` y `p20`."""
    return {"needs.plan.outputs.contract_path": contrato_de(t), "needs.plan.outputs.territory_id": t,
            "needs.plan.outputs.territory_name": t, "needs.plan.outputs.edition": EDICION,
            "needs.plan.outputs.modo_p20": "Ejecutar desde el principio", "needs.plan.outputs.acreditar": "true",
            "needs.plan.outputs.ns": f"campaign-{RUN}-1--01--{t}", "needs.p11.outputs.artifact_name": paquete,
            "needs.puerta_01.outputs.artifact_name": paquete, "needs.puerta_01.outputs.artifact_digest": f"sha256:{SHA_A}",
            "inputs.campana": CAMPANA}


class Ensayo:
    """Una P00 de campaña con TERRITORIOS; `version` = «1.0.13» (trabajo combinado) o «1.0.12» (los cuatro de antes)."""

    def __init__(self, base: Path, version: str, mutar=None):
        self.e = EscenarioLote(base, TERRITORIOS)
        self.version = version
        actual = _cargar("p20-distritos.yml")
        self.p20 = actual if version == "1.0.13" else _t715.deshacer("p20-distritos", actual)
        if mutar:
            mutar(self.p20)
        self.cadena = _cargar("p00-cadena.yml")["jobs"]
        self.n = 0

    def _checkout(self, nombre: str) -> Path:
        self.n += 1
        co = self.e.checkout(f"{self.version}-{self.n}-{nombre}")
        for d in ("herramientas", "ddd_core"):  # copia, no enlace: las herramientas exigen el contrato bajo su raíz
            (co / d).unlink()
            shutil.copytree(ROOT / d, co / d, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "procedimiento.sh", co / "procedimiento.sh")
        shutil.copy(ROOT / "configuracion/notacion_territorial.csv", co / "configuracion/notacion_territorial.csv")
        with (co / ".git/info/exclude").open("a", encoding="utf-8") as f:
            f.write("/procedimiento.sh\n/decision.json\n/configuracion/notacion_territorial.csv\n")
        return co

    def _acciones(self, co: Path):
        e = self.e

        def checkout(paso, con):
            if con.get("ref", e.source_ref) != e.source_ref:
                raise AssertionError(f"checkout de {con.get('ref')!r} y no del commit de la campaña")

        def subir(paso, con):
            origen = co / con["path"]
            if not origen.exists():
                if con.get("if-no-files-found") == "error":
                    raise FileNotFoundError(f"upload-artifact {con['name']}: no existe {con['path']}")
                return
            e.subir_artefacto(con["name"], {origen.name: origen})

        def bajar(paso, con):
            lista = json.loads((e.artefactos / "artifacts.json").read_text(encoding="utf-8"))["artifacts"]
            hit = next(x for x in lista if x["name"] == con["name"])
            shutil.copytree(e.artefactos / hit["dir"], co / con["path"], dirs_exist_ok=True)

        return {"actions/checkout": checkout, "actions/upload-artifact": subir, "actions/download-artifact": bajar}

    def _entorno(self, co: Path, nombre: str) -> dict:
        e = self.e
        return dict(os.environ, PATH=f"{e.bin}{os.pathsep}{os.environ.get('PATH', '')}", PYTHONPATH=str(co),
                    RUNNER_TEMP=str(e.temp(f"{self.version}-{self.n}-{nombre}")), GITHUB_REF_NAME="main",
                    GITHUB_REPOSITORY="propietario/ddd", GITHUB_RUN_ID=RUN, GITHUB_RUN_ATTEMPT="1",
                    GITHUB_SHA=e.source_ref, GH_FALSO_DIR=str(e.artefactos), GH_TOKEN="x", ALMACEN=f"dir:{e.almacen}",
                    GITHUB_STEP_SUMMARY=str(e.base / "resumen.md"))

    def _sustitutos(self, co: Path, t: str, entradas: dict) -> dict:
        def entorno(ctx):
            return {}

        def paquete(ctx):
            return {"run_id": entradas["source_package_run_id"], "artifact_name": entradas["source_package_artifact_name"],
                    "artifact_sha256": entradas["source_package_artifact_sha256"]}

        def admitir(ctx):  # lo que resolver_ejecucion_territorial escribe para un contrato de producción admitido
            params = ctx.sustituir("${{ steps.entrada.outputs.params }}" if self.version == "1.0.13"
                                   else "${{ needs.entrada.outputs.params }}")
            d = {"decision": "ADMITTED", "params": params, "territory_id": t, "production_authorization": "AUTHORIZED",
                 "cache_dir": f"territorios/{t}/.cache/ddd/preparacion/{t}_2025",
                 "runs_dir": f"territorios/{t}/resultados/ejecuciones/production-{RUN}-1"}
            (co / "decision.json").write_text(json.dumps(d), encoding="utf-8")
            return {**{k: d[k] for k in ("params", "territory_id", "cache_dir", "runs_dir", "production_authorization")},
                    "run_id": f"production-{RUN}-1"}

        return {SUSTITUIDOS[0]: entorno, SUSTITUIDOS[1]: entorno, SUSTITUIDOS[2]: paquete, SUSTITUIDOS[3]: admitir}

    def llamar(self, t: str, llamada: str, paquete: str) -> dict:
        """Una llamada de la cadena a P20, solo la cabecera. Devuelve pasos (clave, outcome, texto), salidas y motivo."""
        cctx = _t715.Contexto({}, {"run_id": RUN, "sha": "0" * 40}, _otros(t, paquete))
        con = {k: (v if isinstance(v, bool) else cctx.sustituir(v)) for k, v in self.cadena[llamada]["with"].items()}
        entradas = {**_entradas_por_defecto(self.p20), **con, "source_ref": self.e.source_ref}
        github = {"run_id": RUN, "run_attempt": "1", "sha": self.e.source_ref, "token": "x"}
        if self.version == "1.0.13":
            job = self.p20["jobs"]["resolve"]
            ctx = _t715.Contexto(entradas, github)
            if not ctx.condicion(job["if"]):
                return {"pasos": [], "salidas": {}, "motivo": ""}
            co = self._checkout(f"{llamada}-{t}")
            reg = _t715.ejecutar_trabajo(job, ctx, co, self._entorno(co, llamada), self._acciones(co),
                                         self._sustitutos(co, t, entradas), co / ".git")
            motivo = next((txt for i, _, o, txt in reg if i == "motivo" and o == "success"), "")
            pasos = [(c, o, txt) for i, c, o, txt in reg if i not in ("motivo", "checkout")]
            salidas = {}
            if not ctx.fallo:
                s = _t715.salidas_de_trabajo(job, ctx)
                salidas = {**{k: v for k, v in s.items() if not k.startswith("entrada_")},
                           **{f"entrada.{k[len('entrada_'):]}": v for k, v in s.items() if k.startswith("entrada_")}}
            return {"pasos": pasos, "salidas": salidas, "motivo": motivo}
        resultados, outs, pasos = {}, {}, []
        for j in VIEJOS:
            job = self.p20["jobs"][j]
            otros = {f"needs.{n}.result": resultados[n] for n in NEEDS[j]}
            otros.update({f"needs.{n}.outputs.{k}": v for n in NEEDS[j] for k, v in outs.get(n, {}).items()})
            ctx = _t715.Contexto(entradas, github, otros)
            ctx.fallo = any(resultados[n] != "success" for n in NEEDS[j])  # `success()` implícito del job
            if not ctx.condicion(job.get("if")):
                resultados[j] = "skipped"
                continue
            ctx.fallo = False
            co = self._checkout(f"{llamada}-{t}-{j}")
            reg = _t715.ejecutar_trabajo(job, ctx, co, self._entorno(co, llamada), self._acciones(co),
                                         self._sustitutos(co, t, entradas), co / ".git")
            pasos += [(c, o, txt) for i, c, o, txt in reg if not c.startswith("actions/checkout")]
            resultados[j] = "failure" if ctx.fallo else "success"
            outs[j] = _t715.salidas_de_trabajo(job, ctx)
        salidas = {}
        if resultados["resolve"] == "success":
            salidas = {**outs["resolve"], **{f"entrada.{k}": v for k, v in outs["entrada"].items()}}
        return {"pasos": pasos, "salidas": salidas, "motivo": ""}


def _normal(texto: str, e: EscenarioLote) -> str:
    """Quita lo que cambia entre dos escenarios: el commit de la campaña y las rutas temporales."""
    texto = texto.replace(e.source_ref, "<SOURCE_REF>").replace(str(e.base), "<BASE>")
    return re.sub(r"<BASE>/1\.0\.1[23]-\d+-[^/\s'\"\\]+", "<CO>", texto)


def recorrer(base: Path, version: str, mutar=None) -> dict:
    """La P00 de campaña con los tres territorios: acreditar → P11 y P24 reales → p20, por territorio."""
    ens = Ensayo(base, version, mutar)
    e, res = ens.e, {}
    for t in TERRITORIOS:
        paquete = f"ddd-source-package-{t}-2025-{RUN}"
        marca = e.base / f"paquete-{t}.json"
        marca.write_text(json.dumps({"territory_id": t}), encoding="utf-8")
        e.subir_artefacto(paquete, {"manifest.json": marca}, SHA_A)
        res[f"{t}/acreditar"] = ens.llamar(t, "acreditar", paquete)
        res[f"{t}/p24"] = e.cadena(t)  # P11 registrar, P11 PENDING y P24 «acreditar» de T-698, reales
        res[f"{t}/p20"] = ens.llamar(t, "p20", paquete)
    res["artefactos"] = sorted(a["name"] for a in json.loads((e.artefactos / "artifacts.json").read_text())["artifacts"])
    return json.loads(_normal(json.dumps(res, ensure_ascii=False), e))


@unittest.skipUnless(shutil.which("git") and shutil.which("bash") and shutil.which("jq"), "git, bash y jq necesarios")
class CabeceraEnLaCadena(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        base = Path(cls._td.name)
        (base / "n").mkdir()
        (base / "v").mkdir()
        cls.nueva = recorrer(base / "n", "1.0.13")
        cls.vieja = recorrer(base / "v", "1.0.12")

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_mismo_recorrido_que_la_1_0_12(self):
        """Paso a paso (qué corre, cómo acaba y su salida), salidas que lee el motor y artefactos: iguales."""
        self.assertEqual(list(self.nueva), list(self.vieja))
        for k, v in self.vieja.items():
            with self.subTest(k):
                n = self.nueva[k]
                if isinstance(v, dict):
                    self.assertEqual([(c, o) for c, o, _ in n["pasos"] if o != "skipped"],
                                     [(c, o) for c, o, _ in v["pasos"] if o != "skipped"])
                    self.assertEqual({c: txt for c, o, txt in n["pasos"] if o == "failure"},
                                     {c: txt for c, o, txt in v["pasos"] if o == "failure"})
                    self.assertEqual(n["salidas"], v["salidas"])
                else:
                    self.assertEqual(n, v)

    def test_control_negativo_una_condicion_cambiada_se_ve(self):
        """Si la «Publicar decisión de reanudación» corriera también en «acreditar» (if `always()` sin la ruta), cambia."""
        def mutar(doc):
            next(s for s in doc["jobs"]["resolve"]["steps"] if s.get("id") == "publicar_reanudacion")["if"] = "${{ always() }}"
        (Path(self._td.name) / "m").mkdir()
        mutada = recorrer(Path(self._td.name) / "m", "1.0.13", mutar)
        self.assertNotEqual([(c, o) for c, o, _ in mutada["nac28/acreditar"]["pasos"] if o != "skipped"],
                            [(c, o) for c, o, _ in self.vieja["nac28/acreditar"]["pasos"] if o != "skipped"])

    def test_acreditar_pasa_en_los_tres_estados(self):
        for t in TERRITORIOS:
            r = self.nueva[f"{t}/acreditar"]
            self.assertEqual([c for c, o, _ in r["pasos"] if o == "failure"], [], t)
            self.assertEqual(r["salidas"]["entrada.artifact_namespace"], f"campaign-{RUN}-1--00--{t}")
            self.assertEqual(r["salidas"]["entrada.preflight_only"], "true")
            self.assertEqual(r["salidas"]["territory_id"], t)
            self.assertEqual(self.nueva[f"{t}/p24"], f"ddd-generation-preflight-{t}-{RUN}")

    def test_generar_habilitado_corre_entero_y_la_puerta_habilita(self):
        r = self.nueva["nac28/p20"]
        self.assertEqual([c for c, o, _ in r["pasos"] if o == "failure"], [])
        # Los 17 pasos menos la descarga del código, PyYAML (solo el botón) y el M04 derivado (sin checkpoint): 14 corren.
        self.assertEqual([c for c, o, _ in r["pasos"] if o == "skipped"],
                         ["python -m pip install --disable-pip-version-check PyYAML==6.0.2", "Publicar checkpoint M04 derivado"])
        self.assertEqual(sum(1 for _, o, _ in r["pasos"] if o == "success"), 14)
        puerta = next(txt for c, o, txt in r["pasos"] if c == "Validar puerta efectiva antes de Formación inicial")
        self.assertIn('"route": "validated_pre_m04_topology"', puerta)
        self.assertEqual(r["salidas"]["entrada.artifact_namespace"], f"campaign-{RUN}-1--01--nac28")
        self.assertEqual(r["salidas"]["entrada.preflight_only"], "false")
        self.assertEqual(r["salidas"]["from_stage"], "M01")
        self.assertEqual(r["motivo"], "")

    def test_generar_sin_habilitar_en_main_para_en_el_catalogo_con_su_codigo(self):
        """Hallazgo (igual en la 1.0.12): el paso del catálogo lee main. El fallo deja su mensaje y P20_FALLO_CATALOGO."""
        for t in ("nac43", "nac51"):
            r = self.nueva[f"{t}/p20"]
            fallos = {c: txt for c, o, txt in r["pasos"] if o == "failure"}
            self.assertEqual(list(fallos), [CATALOGO], t)
            self.assertIn(f"No existe opción generation única para territorio='{t}'", fallos[CATALOGO])
            self.assertIn("::error title=P20 Preparar contrato y reanudación::P20_FALLO_CATALOGO", r["motivo"], t)

    def test_nombres_de_artefacto_unicos_en_la_p00(self):
        nombres = self.nueva["artefactos"]
        self.assertEqual(sorted(n for n in set(nombres) if nombres.count(n) > 1), [])
        for t in TERRITORIOS:
            self.assertIn(f"ddd-decision-{RUN}-campaign-{RUN}-1--00--{t}", nombres)


if __name__ == "__main__":
    unittest.main()
