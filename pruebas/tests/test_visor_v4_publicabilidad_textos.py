# -*- coding: utf-8 -*-
"""M-A4CERT-01 / M-A6-07 (b): textos de publicabilidad del visor técnico y filtros de v3/v4 (la parte de la web de `test_estado_publicabilidad`).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: el visor técnico solo dice «autorizado para publicación según la política vigente» con `policy_evaluation` = COMPLETA y mapa promovido
  y certificado; la frase vive en un solo sitio (`TEXTOS_PUBLICABILIDAD`); humo del flujo real de carga de app.js (DOM y MapLibre simulados);
  los filtros de v3 y v4 siguen comparando con «PUBLICABLE».
MOTIVO 1.0.0: el visor traducía un literal PUBLICABLE a «autorizado según la política vigente», mientras la política dice que solo P01–P04 tienen código.
  Va en este módulo (nombre `test_visor_v4*`, descubierto por el job web) porque lee `web/visor/v4/`: solo stdlib, sin importar el motor.

Valores esperados: literales (estados, frases), nunca recalculados con el código que se prueba. Los casos con node se saltan sin node.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_JS = ROOT / "web/visor/app.js"
FILTROS_JS = (ROOT / "web/visor/v3/v3.js", ROOT / "web/visor/v4/mapa/explorar.js")
FRASE_AUTORIZADO = "autorizado para publicación según la política vigente"
CERTIFICADOS = ("CERTIFIED", "CERTIFIED_WITH_GOVERNED_EXCEPTIONS")


class FiltrosDelVisor(unittest.TestCase):
    def test_los_filtros_de_v3_y_v4_comparan_con_el_estado_promovido(self):
        """El filtro de v3 y v4 decide qué mapa se muestra: su literal tiene que ser el que emite el registro (PUBLICABLE)."""
        for js in FILTROS_JS:
            valores = set(re.findall(r'publication_status==="([A-Z_]+)"', js.read_text(encoding="utf-8")))
            self.assertEqual(valores, {"PUBLICABLE"}, js.name)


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


if __name__ == "__main__":
    unittest.main()
