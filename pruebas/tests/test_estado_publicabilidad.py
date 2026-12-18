# -*- coding: utf-8 -*-
"""M-A4CERT-01 / M-A6-07 (b): el estado de publicabilidad se deriva de la evidencia y el visor no afirma más de lo que el código verifica.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: `publication_status` ya no es un literal del registro (AST); `policy_evaluation` no llega a COMPLETA sin matriz P01–P09 + G01–G04
  firmada, completa y del mismo territorio y run; el visor técnico solo dice «autorizado para publicación según la política vigente» con COMPLETA;
  las 497 entradas del registro vivo se derivan al mismo estado que tienen y el campo nuevo es opcional (ausente = NO_EVALUADA);
  humo del flujo real de carga de app.js (DOM y MapLibre simulados).
MOTIVO 1.0.0: el visor traducía un literal PUBLICABLE a «autorizado según la política vigente», mientras la política dice que solo P01–P04 tienen código.

Valores esperados: literales (estados, frases) y los identificadores de documentacion/POLITICA_PUBLICABILIDAD.md (P01–P09, G01–G04),
nunca recalculados con el código que se prueba.
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from herramientas import registro_publicaciones_visor as reg

ROOT = Path(__file__).resolve().parents[2]
REGISTRO_PY = ROOT / "motor/herramientas/registro_publicaciones_visor.py"
REGISTRO_VIVO = ROOT / "motor/orchestracion/publicaciones_visor.json"
APP_JS = ROOT / "web/visor/app.js"
FILTROS_JS = (ROOT / "web/visor/v3/v3.js", ROOT / "web/visor/v4/mapa/explorar.js")
FRASE_AUTORIZADO = "autorizado para publicación según la política vigente"
CRITERIOS = ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08", "P09"]
GARANTIAS = ["G01", "G02", "G03", "G04"]
CERTIFICADOS = ("CERTIFIED", "CERTIFIED_WITH_GOVERNED_EXCEPTIONS")


def matriz(territorio="nac22", run="7", **cambios):
    """Matriz sintética completa y firmada (formato mínimo ddd.policy-matrix/1.0)."""
    m = {"schema": "ddd.policy-matrix/1.0", "territory_id": territorio, "run_id": run,
         "criterios": {c: "PASS" for c in CRITERIOS}, "garantias": {g: "PASS" for g in GARANTIAS},
         "firma": {"firmante": "Firmante de prueba", "fecha": "2026-12-18"}}
    m.update(cambios)
    return m


def descriptores(certificacion="CERTIFIED", matriz_politica=None, run="7", territorio="nac22"):
    meta = {"territory_id": territorio, "territory_label": "Huesca", "expected_districts": 2,
            "production_status": {"decision": "PASS"}}
    with mock.patch.object(reg, "production_metadata", return_value=meta), \
            mock.patch.object(reg, "read_json", return_value={"decision": "PASS"}), \
            mock.patch.object(reg, "certification_status", return_value=certificacion), \
            mock.patch.object(reg, "first", side_effect=lambda root, pattern: Path("x.zip")):
        return reg.production_descriptors(Path("."), run, matriz_politica=matriz_politica)


def registrables(descs):
    """Los descriptores con los campos que añade P40 al resolver el activo inmutable."""
    salida = []
    for d in descs:
        blob = ("a" if d["stage"] == "M06" else "b") * 40
        e = {k: v for k, v in d.items() if k not in ("local_source", "stage")}
        e.update(source_type="repository_blob", repository="o/r", blob_sha=blob,
                 immutable_location=f"github-git-blob://o/r/{blob}", sha256=blob + blob[:24])
        salida.append(e)
    return salida


class DerivacionDelEstado(unittest.TestCase):
    def test_sin_certificacion_tecnica_no_se_promueve_ni_se_evalua(self):
        for cert in (None, "BLOCKED", "NOT_CERTIFIED", "UNKNOWN"):
            d = reg.derivar_estado_publicabilidad(cert)
            self.assertEqual((d["publication_status"], d["policy_evaluation"]), ("BLOCKED", "NO_EVALUADA"), cert)

    def test_certificado_se_promueve_como_siempre_pero_la_politica_queda_parcial(self):
        for cert in CERTIFICADOS:
            d = reg.derivar_estado_publicabilidad(cert)
            self.assertEqual(d["publication_status"], "PUBLICABLE", cert)  # mismo valor que el literal anterior
            self.assertEqual(d["policy_evaluation"], "P01_P04_EVALUADOS", cert)
            self.assertIn("Sin matriz P01–P09 firmada", d["policy_evidence"])
            self.assertIn("P06–P09", d["policy_evidence"])
            self.assertNotIn("policy_matrix_sha256", d)
        self.assertIn("excepciones gobernadas", reg.derivar_estado_publicabilidad("CERTIFIED_WITH_GOVERNED_EXCEPTIONS")["policy_evidence"])
        self.assertNotIn("excepciones", reg.derivar_estado_publicabilidad("CERTIFIED")["policy_evidence"])

    def test_ensemble_completo_se_promueve_sin_evaluacion_de_politica(self):
        d = reg.derivar_estado_publicabilidad(ensemble_completo=True)
        self.assertEqual((d["publication_status"], d["policy_evaluation"]), ("PUBLICABLE", "NO_EVALUADA"))
        d = reg.derivar_estado_publicabilidad(ensemble_completo=False)
        self.assertEqual((d["publication_status"], d["policy_evaluation"]), ("BLOCKED", "NO_EVALUADA"))

    def test_evidencia_incompleta_de_p05_a_p09_no_es_completa(self):
        """(b) Sin matriz, o con una matriz a la que le faltan P05–P09 / G01–G04 o con algo que no es PASS, nunca COMPLETA."""
        incompletas = {
            "sin matriz": None,
            "faltan P05-P09": matriz(criterios={c: "PASS" for c in CRITERIOS[:4]}),
            "P05 sin evaluar": matriz(criterios={**{c: "PASS" for c in CRITERIOS}, "P05": "NOT_EVALUATED"}),
            "P07 no evaluable": matriz(criterios={**{c: "PASS" for c in CRITERIOS}, "P07": "NOT_EVALUABLE"}),
            "P09 FAIL": matriz(criterios={**{c: "PASS" for c in CRITERIOS}, "P09": "FAIL"}),
            "sin garantías": matriz(garantias={}),
            "G01 FAIL": matriz(garantias={**{g: "PASS" for g in GARANTIAS}, "G01": "FAIL"}),
        }
        for nombre, m in incompletas.items():
            d = reg.derivar_estado_publicabilidad("CERTIFIED", matriz=m, territory_id="nac22", run_id="7")
            self.assertEqual(d["policy_evaluation"], "P01_P04_EVALUADOS", nombre)
            self.assertNotIn("policy_matrix_sha256", d, nombre)
        d = reg.derivar_estado_publicabilidad("CERTIFIED", matriz=incompletas["faltan P05-P09"], territory_id="nac22", run_id="7")
        self.assertIn("P05, P06, P07, P08, P09", d["policy_evidence"])

    def test_matriz_sin_firma_de_otro_run_o_de_otro_territorio_no_vale(self):
        casos = {
            "sin firma": matriz(firma={}),
            "firma sin fecha válida": matriz(firma={"firmante": "A", "fecha": "2026-13-45"}),
            "firma sin firmante": matriz(firma={"firmante": " ", "fecha": "2026-12-18"}),
            "otro run": matriz(run="8"),
            "otro territorio": matriz(territorio="nac23"),
            "otro esquema": matriz(schema="otra/1.0"),
        }
        for nombre, m in casos.items():
            d = reg.derivar_estado_publicabilidad("CERTIFIED", matriz=m, territory_id="nac22", run_id="7")
            self.assertEqual(d["policy_evaluation"], "P01_P04_EVALUADOS", nombre)
        self.assertEqual(reg.derivar_estado_publicabilidad("CERTIFIED", matriz="completa", territory_id="nac22", run_id="7")["policy_evaluation"],
                         "P01_P04_EVALUADOS")

    def test_matriz_completa_y_firmada_sobre_certificacion_tecnica_da_completa(self):
        """(d)"""
        d = reg.derivar_estado_publicabilidad("CERTIFIED", matriz=matriz(), territory_id="nac22", run_id="7")
        self.assertEqual((d["publication_status"], d["policy_evaluation"]), ("PUBLICABLE", "COMPLETA"))
        self.assertRegex(d["policy_matrix_sha256"], r"^[0-9a-f]{64}$")
        self.assertIn("Firmante de prueba", d["policy_evidence"])
        self.assertIn("2026-12-18", d["policy_evidence"])
        # El digest liga la entrada a ESA matriz: cambia con el contenido y no con el orden de las claves.
        otra = matriz(firma={"firmante": "Otra persona", "fecha": "2026-12-18"})
        d2 = reg.derivar_estado_publicabilidad("CERTIFIED", matriz=otra, territory_id="nac22", run_id="7")
        self.assertNotEqual(d["policy_matrix_sha256"], d2["policy_matrix_sha256"])
        reordenada = dict(reversed(list(matriz().items())))
        d3 = reg.derivar_estado_publicabilidad("CERTIFIED", matriz=reordenada, territory_id="nac22", run_id="7")
        self.assertEqual(d["policy_matrix_sha256"], d3["policy_matrix_sha256"])

    def test_una_matriz_firmada_no_rescata_un_resultado_sin_certificacion_tecnica(self):
        d = reg.derivar_estado_publicabilidad("BLOCKED", matriz=matriz(), territory_id="nac22", run_id="7")
        self.assertEqual((d["publication_status"], d["policy_evaluation"]), ("BLOCKED", "NO_EVALUADA"))


class DescriptoresDeProduccion(unittest.TestCase):
    def test_el_descriptor_conserva_el_estado_de_siempre_y_anade_la_evaluacion(self):
        for cert in CERTIFICADOS:
            ds = descriptores(cert)
            self.assertEqual([d["kind"] for d in ds], ["canonical_m06", "canonical_m08"])
            for d in ds:
                self.assertEqual(d["publication_status"], "PUBLICABLE", cert)
                self.assertEqual(d["policy_evaluation"], "P01_P04_EVALUADOS", cert)
                self.assertTrue(d["policy_evidence"], cert)

    def test_la_compuerta_de_certificacion_del_m06_no_cambia(self):
        with self.assertRaisesRegex(ValueError, "No se promueve M06 no certificado"):
            descriptores("BLOCKED")

    def test_con_matriz_firmada_el_descriptor_es_completa_y_el_registro_la_admite(self):
        entradas = registrables(descriptores("CERTIFIED", matriz_politica=matriz()))
        self.assertEqual({e["policy_evaluation"] for e in entradas}, {"COMPLETA"})
        reg.validate_registry({"schema": reg.SCHEMA, "products": entradas, "ensembles": []})

    def test_la_matriz_de_otro_run_no_completa_el_descriptor(self):
        ds = descriptores("CERTIFIED", matriz_politica=matriz(run="8"), run="7")
        self.assertEqual({d["policy_evaluation"] for d in ds}, {"P01_P04_EVALUADOS"})

    def test_el_ensemble_lo_deriva_la_misma_funcion(self):
        with tempfile.TemporaryDirectory() as td:
            resumen = Path(td) / "site/data/summary.json"
            resumen.parent.mkdir(parents=True)
            resumen.write_text(json.dumps({"territory_id": "nac22", "complete": True, "candidate_count_expected": 3,
                                           "candidate_count_valid": 3}), encoding="utf-8")
            d = reg.ensemble_descriptor(Path(td), "tag-1")
        self.assertEqual((d["publication_status"], d["policy_evaluation"]), ("PUBLICABLE", "NO_EVALUADA"))


class ValidacionDelRegistro(unittest.TestCase):
    def _registro(self, **extra):
        e = registrables(descriptores("CERTIFIED"))[0]
        e.update(extra)
        return {"schema": reg.SCHEMA, "products": [e], "ensembles": []}

    def test_el_campo_es_opcional_y_su_ausencia_es_no_evaluada(self):
        e = registrables(descriptores("CERTIFIED"))[0]
        for k in ("policy_evaluation", "policy_evidence"):
            del e[k]
        reg.validate_registry({"schema": reg.SCHEMA, "products": [e], "ensembles": []})
        self.assertEqual(reg.policy_evaluation_de(e), "NO_EVALUADA")
        self.assertEqual(reg.policy_evaluation_de({**e, "policy_evaluation": "COMPLETA"}), "COMPLETA")

    def test_un_valor_desconocido_falla(self):
        with self.assertRaisesRegex(ValueError, "policy_evaluation"):
            reg.validate_registry(self._registro(policy_evaluation="AUTORIZADA"))

    def test_completa_sin_el_sha256_de_la_matriz_falla(self):
        with self.assertRaisesRegex(ValueError, "policy_matrix_sha256"):
            reg.validate_registry(self._registro(policy_evaluation="COMPLETA"))
        reg.validate_registry(self._registro(policy_evaluation="COMPLETA", policy_matrix_sha256="c" * 64))

    def test_registro_vivo_valida_y_su_estado_coincide_con_la_derivacion(self):
        """M-A6-07 aceptación: para cada producto del registro vigente, derivar desde su certificación da el estado que ya tiene."""
        registro = reg.load_registry(REGISTRO_VIVO)  # valida con las reglas nuevas: las entradas antiguas no traen el campo
        productos = registro["products"]
        self.assertGreater(len(productos), 0)
        derivados = 0
        for e in productos:
            if e["kind"] in reg.HISTORICO_KINDS:  # otro productor (T-599); su estado lo valida _validate_historico
                continue
            d = reg.derivar_estado_publicabilidad(e.get("certification_status"))
            self.assertEqual(d["publication_status"], e["publication_status"], e["id"])
            if e["publication_status"] == "PUBLICABLE":  # valores literales de la certificación técnica, independientes del módulo
                self.assertIn(e["certification_status"], ("CERTIFIED", "CERTIFIED_WITH_GOVERNED_EXCEPTIONS"), e["id"])
            self.assertEqual(reg.policy_evaluation_de(e), e.get("policy_evaluation", "NO_EVALUADA"))
            derivados += 1
        self.assertGreater(derivados, 0)


class SinLiteralEnElRegistro(unittest.TestCase):
    def test_publicable_solo_aparece_en_la_derivadora_y_en_las_tablas_de_valores(self):
        """(a) Estático (AST): ningún literal con PUBLICABLE fuera de `derivar_estado_publicabilidad` y de `PUBLICATION_STATUS_VALORES`."""
        arbol = ast.parse(REGISTRO_PY.read_text(encoding="utf-8"))
        padre = {hijo: nodo for nodo in ast.walk(arbol) for hijo in ast.iter_child_nodes(nodo)}
        docstrings = {nodo.body[0].value for nodo in ast.walk(arbol)
                      if isinstance(nodo, (ast.Module, ast.FunctionDef, ast.ClassDef)) and nodo.body
                      and isinstance(nodo.body[0], ast.Expr) and isinstance(nodo.body[0].value, ast.Constant)}
        fuera, dentro = [], 0
        for nodo in ast.walk(arbol):
            if not (isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and "PUBLICABLE" in nodo.value) or nodo in docstrings:
                continue
            ancestro, permitido = nodo, False
            while ancestro in padre:
                ancestro = padre[ancestro]
                if isinstance(ancestro, ast.FunctionDef) and ancestro.name == "derivar_estado_publicabilidad":
                    permitido = True
                if isinstance(ancestro, ast.Assign) and isinstance(padre.get(ancestro), ast.Module) \
                        and [t.id for t in ancestro.targets if isinstance(t, ast.Name)] == ["PUBLICATION_STATUS_VALORES"]:
                    permitido = True
            if permitido:
                dentro += 1
            else:
                fuera.append(nodo.lineno)
        self.assertEqual(fuera, [], f"literal PUBLICABLE fuera de la derivadora y de las tablas, líneas {fuera}")
        self.assertEqual(dentro, 2, "el test no debe quedar vacío: uno en la tabla y uno en la función")

    def test_los_visores_que_filtran_comparan_con_el_estado_promovido_que_emite_el_registro(self):
        """El filtro de v3 y v4 decide qué mapa se muestra: su literal tiene que ser el que emite la derivación."""
        self.assertEqual(reg.ESTADO_PROMOVIDO, "PUBLICABLE")
        for js in FILTROS_JS:
            valores = set(re.findall(r'publication_status==="([A-Z_]+)"', js.read_text(encoding="utf-8")))
            self.assertEqual(valores, {"PUBLICABLE"}, js.name)
        self.assertEqual(reg.derivar_estado_publicabilidad("CERTIFIED")["publication_status"], "PUBLICABLE")


# Arnés de humo: ejecuta el app.js real con un DOM y un MapLibre simulados y llama a `loadResult` (el flujo que pinta el resumen y el texto de uso).
ARNES_CARGA = """
"use strict";
const vm=require("node:vm"),SRC=__SRC__,CASOS=__CASOS__,els={};
const stub=()=>{const st={};const p=new Proxy(function(){},{get:(t,k)=>{if(k in st)return st[k];if(k==="querySelectorAll")return()=>[];
  if(k==="closest")return()=>null;if(k==="classList")return{add(){},remove(){},toggle(){}};if(k==="style"||k==="dataset")return st[k]={};return()=>p},
  set:(t,k,v)=>{st[k]=v;return true},apply:()=>p});return p};
const document={querySelector:s=>els[s]||(els[s]=stub()),createElement:()=>stub(),addEventListener(){}};
class Map{addControl(){}on(){}getLayer(){return false}removeLayer(){}getSource(){return false}removeSource(){}addSource(){}addLayer(){}fitBounds(){}
  queryRenderedFeatures(){return[]}getCanvas(){return{style:{}}}}
class LngLatBounds{extend(){return this}isEmpty(){return false}}
const maplibregl={Map,NavigationControl:class{},Popup:class{setLngLat(){return this}setHTML(){return this}addTo(){return this}},LngLatBounds};
const fc=n=>({type:"FeatureCollection",features:Array.from({length:n},(_,i)=>({type:"Feature",properties:{district_id:i,population:100,relative_deviation:0.01},
  geometry:{type:"Polygon",coordinates:[[[0,0],[1,0],[1,1],[0,0]]]}}))});
const ctx=vm.createContext({document,maplibregl,console,fetch:async()=>({ok:true,json:async()=>fc(2)}),URL,Intl,Math,Number,String,Object,Array,JSON,Promise});
vm.runInContext(SRC,ctx);
(async()=>{const salida=[];for(const c of CASOS){
  ctx.__r=[{id:"t",label:"M06 prueba",kind:"canonical_m06",territory_id:"nac22",territory_label:"Huesca",viewer_path:"x.geojson",expected_districts:2,
    technical_status:"PASS",geometric_status:"PASS",...c}];
  vm.runInContext("RESULTS=__r",ctx);await vm.runInContext('loadResult("t")',ctx);
  salida.push({uso:els["#use-status"].textContent,estado:els["#status"].textContent,resumen:String(els["#summary"].innerHTML).replace(/<[^>]+>/g," ").replace(/\\s+/g," ").trim()});}
  console.log(JSON.stringify(salida));})();
"""


@unittest.skipUnless(shutil.which("node"), "sin node")
class TextosDelVisor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = APP_JS.read_text(encoding="utf-8")
        inicio, fin = "/* TEXTOS_PUBLICABILIDAD:inicio", "/* TEXTOS_PUBLICABILIDAD:fin */"
        assert cls.app.count(inicio) == 1 and cls.app.count(fin) == 1, "app.js debe delimitar sus frases de publicabilidad"
        cls.bloque = cls.app[cls.app.index(inicio):cls.app.index(fin) + len(fin)]

    def _en_node(self, casos):
        programa = self.bloque + f"""
const CASOS={json.dumps(casos)};
console.log(JSON.stringify(CASOS.map(c=>{{const evaluacion=evaluacionPolitica(c.spec);
  return {{evaluacion,uso:textoUsoResultado({{technicalBlocked:!!c.bloqueado,certified:c.certification!=="NOT_CERTIFIED",certification:c.certification,
  publication:c.spec.publication_status||"BLOCKED",evaluacion}}),fila:TEXTOS_PUBLICABILIDAD.evaluacion[evaluacion]}}}})));
"""
        r = subprocess.run(["node", "-"], input=programa, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_sin_evaluacion_completa_el_visor_no_dice_autorizado(self):
        """(c) Mientras policy_evaluation ≠ COMPLETA (incluido un registro antiguo sin el campo) no sale la frase de autorización."""
        for cert in CERTIFICADOS:
            for valor in (None, "NO_EVALUADA", "P01_P04_EVALUADOS", "AUTORIZADA", 7):
                spec = {"publication_status": "PUBLICABLE"}
                if valor is not None:
                    spec["policy_evaluation"] = valor
                (r,) = self._en_node([{"spec": spec, "certification": cert}])
                self.assertNotIn(FRASE_AUTORIZADO, r["uso"], f"{cert}/{valor}")
                self.assertIn("Certificado técnicamente", r["uso"])
                self.assertIn("criterios de publicabilidad P01–P09", r["uso"])
                self.assertIn(r["fila"], ("no consta", "parcial"))
        (legado,) = self._en_node([{"spec": {"publication_status": "PUBLICABLE"}, "certification": "CERTIFIED"}])
        self.assertEqual(legado["evaluacion"], "NO_EVALUADA")
        self.assertTrue(legado["uso"].endswith("P01–P09: no consta."), legado["uso"])
        (parcial,) = self._en_node([{"spec": {"publication_status": "PUBLICABLE", "policy_evaluation": "P01_P04_EVALUADOS"},
                                     "certification": "CERTIFIED"}])
        self.assertEqual(parcial["uso"], "Certificado técnicamente: reglas de población y conectividad cumplidas. "
                                         "Evaluación de los criterios de publicabilidad P01–P09: parcial.")

    def test_con_evaluacion_completa_y_promovido_si_sale_la_frase(self):
        (r,) = self._en_node([{"spec": {"publication_status": "PUBLICABLE", "policy_evaluation": "COMPLETA"}, "certification": "CERTIFIED"}])
        self.assertEqual(r["uso"], "Resultado autorizado para publicación según la política vigente.")
        # COMPLETA no vale sin promoción ni con certificación técnica ausente o bloqueada.
        for caso in ({"spec": {"publication_status": "BLOCKED", "policy_evaluation": "COMPLETA"}, "certification": "CERTIFIED"},
                     {"spec": {"publication_status": "PUBLICABLE", "policy_evaluation": "COMPLETA"}, "certification": "NOT_CERTIFIED"},
                     {"spec": {"publication_status": "PUBLICABLE", "policy_evaluation": "COMPLETA"}, "certification": "CERTIFIED", "bloqueado": True}):
            (r,) = self._en_node([caso])
            self.assertNotIn(FRASE_AUTORIZADO, r["uso"], caso)

    def test_los_mensajes_tecnicos_anteriores_no_cambian(self):
        (a, b, c) = self._en_node([
            {"spec": {"publication_status": "PUBLICABLE"}, "certification": "BLOCKED", "bloqueado": True},
            {"spec": {"publication_status": "PUBLICABLE"}, "certification": "NOT_CERTIFIED"},
            {"spec": {"publication_status": "BLOCKED"}, "certification": "CERTIFIED"}])
        self.assertEqual(a["uso"], "Este resultado no supera las puertas de certificación técnica.")
        self.assertEqual(b["uso"], "No consta una certificación técnica consolidada para este resultado.")
        self.assertEqual(c["uso"], "Resultado técnicamente certificado; la certificación no implica autorización política o electoral de publicación.")

    def test_el_flujo_real_de_carga_pinta_el_resumen_y_el_texto_de_uso(self):
        """Humo sobre `loadResult` (app.js real, DOM y MapLibre simulados): el resumen ya no dice «Publicabilidad política: PUBLICABLE»."""
        base = {"certification_status": "CERTIFIED", "publication_status": "PUBLICABLE"}
        casos = [base,
                 {**base, "certification_status": "CERTIFIED_WITH_GOVERNED_EXCEPTIONS", "policy_evaluation": "P01_P04_EVALUADOS"},
                 {**base, "policy_evaluation": "COMPLETA"},
                 {**base, "certification_status": "BLOCKED"}]
        programa = ARNES_CARGA.replace("__SRC__", json.dumps(self.app)).replace("__CASOS__", json.dumps(casos))
        r = subprocess.run(["node", "-"], input=programa, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        antiguo, parcial, completa, bloqueado = json.loads(r.stdout)
        self.assertEqual(antiguo["uso"], "Certificado técnicamente: reglas de población y conectividad cumplidas. "
                                         "Evaluación de los criterios de publicabilidad P01–P09: no consta.")
        self.assertTrue(parcial["uso"].startswith("Certificado técnicamente con excepciones gobernadas"), parcial["uso"])
        self.assertTrue(parcial["uso"].endswith("P01–P09: parcial."), parcial["uso"])
        self.assertEqual(completa["uso"], "Resultado autorizado para publicación según la política vigente.")
        self.assertEqual(bloqueado["uso"], "Este resultado no supera las puertas de certificación técnica.")
        for caso, esperado in ((antiguo, "no consta"), (parcial, "parcial"), (completa, "completa")):
            self.assertIn(f"Evaluación de publicabilidad P01–P09 {esperado}", caso["resumen"])
            self.assertNotIn("PUBLICABLE", caso["resumen"])
            self.assertNotIn("Publicabilidad política", caso["resumen"])

    def test_la_frase_vive_en_un_solo_sitio_y_el_resumen_ya_no_afirma_publicabilidad_politica(self):
        total = {p: p.read_text(encoding="utf-8").count(FRASE_AUTORIZADO)
                 for p in sorted((ROOT / "web/visor").rglob("*")) if p.suffix in (".js", ".html") and "vendor" not in p.parts}
        self.assertEqual({p.relative_to(ROOT).as_posix(): n for p, n in total.items() if n}, {"web/visor/app.js": 1})
        self.assertIn("useStatus.textContent=textoUsoResultado(", self.app)
        self.assertNotIn("Publicabilidad política", self.app)
        self.assertNotIn('publication==="PUBLICABLE"?"', self.app)


class LineaDeComandos(unittest.TestCase):
    def _ejecutar(self, td, *extra):
        salida = Path(td) / "descriptores.json"
        argv = ["registro", "describe-production", "--production-root", td, "--run-id", "7", *extra, "--output", str(salida)]
        with mock.patch.object(reg, "production_descriptors", return_value=[{"id": "x"}]) as pd, mock.patch.object(sys, "argv", argv):
            reg.main()
        return pd

    def test_policy_matrix_se_lee_y_llega_a_production_descriptors(self):
        with tempfile.TemporaryDirectory() as td:
            ruta = Path(td) / "matriz.json"
            ruta.write_text(json.dumps(matriz()), encoding="utf-8")
            self.assertEqual(self._ejecutar(td, "--policy-matrix", str(ruta)).call_args.args[-1], matriz())

    def test_sin_policy_matrix_no_hay_matriz(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(self._ejecutar(td).call_args.args[-1])

    def test_una_matriz_pedida_y_ausente_falla_en_vez_de_degradar_en_silencio(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileNotFoundError):
                self._ejecutar(td, "--policy-matrix", str(Path(td) / "no_existe.json"))


if __name__ == "__main__":
    unittest.main()
