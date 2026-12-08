#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-709: la descarga de P40 usa el producto archivado en R2 cuando el run caducó en Actions; si no está, PARA con P40_PRODUCTO_CADUCADO.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.3
CAMBIOS: 1.0.3 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t709_p40_respaldo_r2_v1.0.2_20261207.py
NOMBRE DE VERSIÓN: Respaldo de R2 de P40 Publicación
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR (1.0.2): archivo/legacy/tests/test_t709_p40_respaldo_r2_v1.0.1_20261204.py
CAMBIOS 1.0.2: T-598b (P40 1.14.0): la rama «completa» baja por el envoltorio de T-721 (`python3 -m herramientas.descargar_artefacto`):
  la copia aislada de herramientas incluye `descargar_artefacto.py` y `localizar_artefacto_durable.py`, y `bin/` un `python3` real.
CAMBIOS 1.0.1: T-717: la copia aislada de herramientas incluye `aws_r2.py`, que `fuente_r2.py` importa.
MOTIVO: P40 de Ceuta y Melilla (run 47074766323, job 144143867886): LOTE_RECHAZADO; los runs vigentes de aut18 y aut19 (43755466122 y 43755885850)
  habían caducado (404) y la descarga no miraba R2. Los valores esperados (run, clave del paquete, código de parada) son literales del fallo real y
  del criterio del Planificador; el paquete de R2 es sintético (la nube no baja R2) y su sha256 se declara en el manifiesto simulado.
  `ReproduceElFalloReal` ejecuta el paso REAL del workflow bajo `bash -eo pipefail`: con el texto de la 1.11.1 (`pruebas/tests/_t709.texto`) da el fallo
  del run real; con el actual, no.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
from tests import _t709  # noqa: E402

WF = ROOT / ".github" / "workflows" / "p40-publicacion.yml"
AUT18, AUT19 = "43755466122", "43755885850"  # run 47074766323: «no se pudo descargar»
ENV_R2 = {"R2_BUCKET": "cubo", "R2_ACCOUNT_ID": "cta", "AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "y"}


def _paquete(contiguedad: bool = True, params: bool = True) -> bytes:
    """Paquete mínimo sintético (`seleccionar_paquete`: production_status, manifest y `_m0X_*`; sin decision.json)."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("estado/aut18_m08_distritos_resultados.geojson.zip", b"geo")
        z.writestr("estado/production_status.json", '{"territory_id": "aut18", "params": "motor/territorios/aut18/config/aut18_2025.yaml"}' if params
                   else '{"territory_id": "aut18"}')
        z.writestr("estado/manifest.json", "{}")
        z.writestr("estado/aut18_m06_composicion_distritos.csv", "CUSEC_KEY,district_id,section_pop\n")  # M08 acumulativo: lleva el M06 (`incluye_m06_run`)
        if contiguedad:
            z.writestr("estado/aut18_m06_contiguedad_geometrica.json", "{}")
        z.writestr("MANIFEST_MINIMO.json", "{}")
    return b.getvalue()


def _pasos() -> dict:
    wf = yaml.safe_load(WF.read_text(encoding="utf-8"))
    pasos = {s.get("name"): s for j in wf["jobs"].values() for s in j.get("steps", [])}
    return pasos


def _heredoc(run: str, destino: str) -> str:
    """Contenido del heredoc `cat > <destino> <<'SH'` de un paso (ya sin la sangría del `run:`)."""
    marca = f"cat > {destino} <<'SH'\n"
    ini = run.index(marca) + len(marca)
    return run[ini:run.index("\nSH\n", ini) + 1]


def _a_motor(texto: str) -> str:
    """T-754: un texto congelado (árbol plano) con las rutas del motor movidas a motor/, para compararlo con el vigente."""
    return re.sub(r"(^|[^A-Za-z0-9_/.$-])(herramientas|territorios|configuracion|orchestracion|modulos|ddd_core|paquetes|inputs)/",
                  r"\1motor/\2/", texto, flags=re.M)


class _Entorno:
    """Directorio de trabajo simulado: copia del helper, `gh` y `aws` falsos, manifiesto de R2 y lote."""

    def __init__(self, test: unittest.TestCase, caducados: set[str], vivos_con_fallo: set[str] = frozenset(), en_r2: tuple[str, ...] = (AUT18, AUT19),
                 paquete: bytes | None = None):
        self.tmp = Path(tempfile.mkdtemp())
        test.addCleanup(shutil.rmtree, self.tmp, True)
        t = self.tmp
        for sub in ("motor/herramientas", "motor/orchestracion", ".ddd-publication", "bin", "motor/territorios"):
            (t / sub).mkdir(parents=True, exist_ok=True)
        for f in ("p40_respaldo_r2.py", "restaurar_estado_r2.py", "fuente_r2.py", "aws_r2.py",
                  "descargar_artefacto.py", "localizar_artefacto_durable.py"):  # T-598b: la rama «completa» baja por el envoltorio de T-721
            shutil.copy(ROOT / "motor/herramientas" / f, t / "motor/herramientas" / f)
        self.paquete = paquete or _paquete()
        sha = hashlib.sha256(self.paquete).hexdigest()
        arts = {}
        for run in en_r2:
            arts[f"aut18/{run}/ddd-minimo-{run}-M08.zip"] = {"run_id": run, "artefacto": f"ddd-minimo-{run}-M08", "sha256": sha,
                                                              "territorio": "aut18" if run == AUT18 else "aut19"}
        (t / "motor/orchestracion" / "archivo_r2.json").write_text(json.dumps({"artefactos": arts}), encoding="utf-8")
        for run, terr in ((AUT18, "aut18"), (AUT19, "aut19")):
            d = t / "motor/territorios" / terr / "evidencia" / "ejecuciones_completas"
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{run}.json").write_text("{}", encoding="utf-8")
        (t / "paquete.zip").write_bytes(self.paquete)
        self.log = t / "llamadas.log"
        self.log.write_text("", encoding="utf-8")
        (t / "caducados.txt").write_text("\n".join(sorted(caducados)), encoding="utf-8")
        (t / "vivos_con_fallo.txt").write_text("\n".join(sorted(vivos_con_fallo)), encoding="utf-8")
        gh = f'''#!/usr/bin/env bash
cd "{t}"
if [[ "$1" == api ]]; then  # artifacts de un run
  run="$(sed -E 's#.*/runs/([0-9]+)/artifacts.*#\\1#' <<<"$2")"
  echo "gh api $run" >> llamadas.log
  if grep -qx "$run" caducados.txt; then echo "gh: Not Found (HTTP 404)" >&2; exit 1; fi
  echo '{{"total_count":1,"artifacts":[{{"name":"ddd-audit","expired":false}}]}}'; exit 0
fi
if [[ "$1" == run && "$2" == download ]]; then
  run="$3"; dir=""; while [[ $# -gt 0 ]]; do [[ "$1" == --dir ]] && dir="$2"; shift; done
  echo "gh run download $run" >> llamadas.log
  if grep -qx "$run" caducados.txt || grep -qx "$run" vivos_con_fallo.txt; then echo "error fetching artifacts: HTTP 404: Not Found" >&2; exit 1; fi
  mkdir -p "$dir/ddd-state-$run-M08" "$dir/ddd-decision-$run"
  echo '{{"run_id": "'$run'"}}' > "$dir/ddd-state-$run-M08/production_status.json"; echo '{{}}' > "$dir/ddd-decision-$run/decision.json"
  echo '{{}}' > "$dir/ddd-state-$run-M08/manifest.json"; echo '{{}}' > "$dir/ddd-state-$run-M08/x_m06_contiguedad_geometrica.json"
  echo geo > "$dir/ddd-state-$run-M08/x_m08_distritos_resultados.geojson.zip"; exit 0
fi
exit 2
'''
        aws = f'''#!/usr/bin/env bash
echo "aws $*" >> "{t}/llamadas.log"
cp "{t}/paquete.zip" "$4"
'''
        for nombre, texto in (("gh", gh), ("aws", aws)):
            p = t / "bin" / nombre
            p.write_text(texto, encoding="utf-8")
            p.chmod(p.stat().st_mode | stat.S_IEXEC)
        os.symlink(sys.executable, t / "bin" / "python3")  # T-598b: el envoltorio de T-721 (en la imagen de CI `python3` no está en /usr/bin)

    def ejecutar(self, lote: list[str], antes: bool) -> subprocess.CompletedProcess:
        pasos = _pasos()
        run = pasos["Recuperar ejecución solicitada como fuente transitoria"]["run"]
        norm = pasos["Normalizar lote de ejecuciones solicitadas"]["run"]
        if antes:
            run = _t709.texto(run)
        prod = str(self.tmp / "production")
        (self.tmp / ".ddd-publication" / "run-ids.txt").write_text("\n".join(lote) + "\n", encoding="utf-8")
        (self.tmp / ".ddd-publication" / "lote.sh").write_text(_heredoc(norm, ".ddd-publication/lote.sh").replace("/tmp/production", prod), encoding="utf-8")
        script = self.tmp / "paso.sh"
        script.write_text(run.replace("/tmp/production", prod), encoding="utf-8")
        env = {**os.environ, **ENV_R2, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}", "GITHUB_REPOSITORY": "o/r"}
        return subprocess.run(["bash", "-eo", "pipefail", str(script)], cwd=self.tmp, env=env, capture_output=True, text=True)

    def llamadas(self) -> str:
        return self.log.read_text(encoding="utf-8")


class ReproduceElFalloReal(unittest.TestCase):
    def test_con_el_texto_anterior_aut18_y_aut19_dan_el_lote_rechazado_del_run_real(self):
        e = _Entorno(self, {AUT18, AUT19})
        p = e.ejecutar([AUT18, AUT19], antes=True)
        self.assertEqual(p.returncode, 43, p.stdout + p.stderr)
        self.assertIn(f"LOTE_RECHAZADO: el run {AUT18} no se pudo descargar", p.stderr + p.stdout)
        self.assertIn(f"LOTE_RECHAZADO: el run {AUT19} no se pudo descargar", p.stderr + p.stdout)

    def test_con_el_workflow_actual_se_restauran_de_r2(self):
        e = _Entorno(self, {AUT18, AUT19})
        p = e.ejecutar([AUT18, AUT19], antes=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for run in (AUT18, AUT19):
            base = e.tmp / "production" / run / f"ddd-state-{run}-M08"
            self.assertTrue((base / "aut18_m08_distritos_resultados.geojson.zip").is_file(), run)
            self.assertTrue((base / "production_status.json").is_file(), run)
            self.assertTrue((e.tmp / ".ddd-publication" / "descargas" / f"{run}.ok").is_file(), run)
        self.assertIn("modo=r2 estado=R2", p.stdout)

    def test_sin_copia_en_r2_para_con_p40_producto_caducado_territorio_y_run(self):
        e = _Entorno(self, {AUT18, AUT19}, en_r2=(AUT18,))  # aut19 sin ddd-minimo en R2
        p = e.ejecutar([AUT18, AUT19], antes=False)
        self.assertEqual(p.returncode, 43, p.stdout + p.stderr)
        salida = p.stdout + p.stderr
        self.assertIn(f"LOTE_RECHAZADO: P40_PRODUCTO_CADUCADO: aut19: el run {AUT19} caducó en Actions", salida)
        self.assertNotIn(f"P40_PRODUCTO_CADUCADO: aut18", salida)  # el que sí está en R2 no se rechaza
        self.assertNotIn("ARTEFACTO_CADUCADO_SIN_ARCHIVO", salida)

    def test_paquete_de_r2_sin_contiguedad_para_ese_territorio(self):
        e = _Entorno(self, {AUT18, AUT19}, paquete=_paquete(contiguedad=False))
        p = e.ejecutar([AUT18, AUT19], antes=False)
        self.assertEqual(p.returncode, 43, p.stdout + p.stderr)
        salida = p.stdout + p.stderr
        for run, t in ((AUT18, "aut18"), (AUT19, "aut19")):
            self.assertIn(f"LOTE_RECHAZADO: P40_PRODUCTO_CADUCADO: {t}: el run {run} caducó en Actions y el paquete de R2 no trae lo que leen los pasos siguientes", salida)

    def test_sin_decision_ni_params_en_el_estado_para_pero_con_params_basta(self):
        e = _Entorno(self, {AUT18}, paquete=_paquete(params=False))
        p = e.ejecutar([AUT18], antes=False)
        self.assertEqual(p.returncode, 43, p.stdout + p.stderr)
        self.assertIn("P40_PRODUCTO_CADUCADO: aut18", p.stdout + p.stderr)
        e2 = _Entorno(self, {AUT18}, paquete=_paquete(params=True))  # decision.json no está en R2 y no hace falta
        self.assertEqual(e2.ejecutar([AUT18], antes=False).returncode, 0)

    def test_run_no_caducado_con_descarga_fallida_conserva_el_error_de_siempre_y_no_toca_r2(self):
        e = _Entorno(self, set(), vivos_con_fallo={AUT18})
        p = e.ejecutar([AUT18], antes=False)
        self.assertEqual(p.returncode, 43, p.stdout + p.stderr)
        self.assertIn(f"LOTE_RECHAZADO: el run {AUT18} no se pudo descargar", p.stdout + p.stderr)
        self.assertNotIn("aws s3 cp", e.llamadas())

    def test_ensayo_con_el_lote_real_de_hoy_29_vivos_mas_aut18_y_aut19(self):
        vivos = [str(43800000000 + i) for i in range(29)]
        e = _Entorno(self, {AUT18, AUT19})
        lote = vivos + [AUT18, AUT19]
        self.assertEqual(len(lote), 31)
        p = e.ejecutar(lote, antes=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        oks = sorted(x.name for x in (e.tmp / ".ddd-publication" / "descargas").glob("*.ok"))
        self.assertEqual(oks, sorted(f"{r}.ok" for r in lote))
        self.assertEqual(e.llamadas().count("aws s3 cp"), 2)  # solo los dos caducados van a R2
        # y con el texto anterior el mismo lote entero se rechaza por esos dos
        e2 = _Entorno(self, {AUT18, AUT19})
        p2 = e2.ejecutar(lote, antes=True)
        self.assertEqual(p2.returncode, 43)


class Helper(unittest.TestCase):
    def setUp(self):
        import p40_respaldo_r2 as h
        self.h = h
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _man(self, run=AUT18, sha=None):
        datos = _paquete()
        m = self.tmp / "archivo_r2.json"
        m.write_text(json.dumps({"artefactos": {f"aut18/{run}/ddd-minimo-{run}-M08.zip": {
            "run_id": run, "artefacto": f"ddd-minimo-{run}-M08", "sha256": sha or hashlib.sha256(datos).hexdigest()}}}), encoding="utf-8")
        return m, datos

    def _cp(self, datos):
        def cp(origen, destino, extra=None):
            Path(destino).write_bytes(datos)
        return cp

    def test_caducado_se_decide_por_la_api(self):
        self.assertTrue(self.h.caducado("1", lambda r: (404, [])))
        self.assertTrue(self.h.caducado("1", lambda r: (410, [])))
        self.assertTrue(self.h.caducado("1", lambda r: (200, [{"expired": True}, {"expired": True}])))
        self.assertTrue(self.h.caducado("1", lambda r: (200, [])))
        self.assertFalse(self.h.caducado("1", lambda r: (200, [{"expired": True}, {"expired": False}])))
        self.assertFalse(self.h.caducado("1", lambda r: (0, [])))  # 5xx o red: no es una caducidad

    def test_sha256_distinto_para_y_no_deja_nada(self):
        m, datos = self._man(sha="0" * 64)
        with unittest.mock.patch.dict("os.environ", ENV_R2):
            rc = self.h.respaldar(AUT18, self.tmp / "d", root=self.tmp, consulta=lambda r: (404, []), cp=self._cp(datos), manifiesto=m)
        self.assertEqual(rc, 44)
        self.assertFalse(list((self.tmp / "d").rglob("*.zip")) if (self.tmp / "d").exists() else [])

    def test_no_caducado_sale_75(self):
        m, datos = self._man()
        rc = self.h.respaldar(AUT18, self.tmp / "d", root=self.tmp, consulta=lambda r: (200, [{"expired": False}]), cp=self._cp(datos), manifiesto=m)
        self.assertEqual(rc, 75)


class UnaSolaLista(unittest.TestCase):
    """`lista_completa` (la misma con Actions y con R2) es lo que de verdad leen los pasos siguientes: ni falta ni sobra.

    Los patrones salen del CÓDIGO de los lectores reales (no de una lista escrita a mano): si un lector empieza a leer un fichero nuevo del run,
    o la lista pide uno que nadie lee, el test falla. Excluido a propósito: `composicion_m06.py` («Validar descriptores») lee
    `*composicion_distritos.csv`, pero solo para los descriptores `canonical_m06` (el M06 que se publica) y, si falta, falla por sí mismo con
    `COMPOSICION_NO_RECUPERADA` (rc 44 → `LOTE_RECHAZADO` con el territorio), igual con Actions que con R2: no es silencioso y la lista no lo
    duplica (`test_composicion_queda_fuera_con_su_propio_fallo`)."""

    LECTORES = (
        ("evaluar_publicacion_visor.py", ("generated_identity", "reused_origin_run")),
        ("preparar_visor_ejecucion.py", ("production_metadata",)),
        ("registro_publicaciones_visor.py", ("production_descriptors",)),
    )

    @staticmethod
    def _funcion(src: str, nombre: str) -> str:
        import ast
        for n in ast.walk(ast.parse(src)):
            if isinstance(n, ast.FunctionDef) and n.name == nombre:
                return ast.get_source_segment(src, n)
        raise AssertionError(f"sin la función {nombre}")

    @classmethod
    def leidos(cls, fuentes: dict[str, str] | None = None) -> set[str]:
        """Ficheros que los lectores piden a la raíz del run: `first(<raíz>, "nombre")` y los patrones de producto de `production_descriptors`."""
        import re
        out: set[str] = set()
        for fichero, funciones in cls.LECTORES:
            src = (fuentes or {}).get(fichero) or (ROOT / "motor/herramientas" / fichero).read_text(encoding="utf-8")
            for f in funciones:
                cuerpo = cls._funcion(src, f)
                out |= set(re.findall(r"_?first\(\s*(?:production_root|root),\s*\"([^\"]+)\"", cuerpo))
                out |= set(re.findall(r"\"(\*_m0[68]_[^\"]+\.zip)\"", cuerpo))
        return out

    @staticmethod
    def en_lista(run_paso: str) -> set[str]:
        import re
        ini = run_paso.index("lista_completa() {")
        lista = run_paso[ini:run_paso.index("\n}\n", ini)]
        return set(re.findall(r"completa '?([A-Za-z0-9_*.]+)'?", lista)) | set(re.findall(r"-name '([^']+)'", lista))

    @staticmethod
    def _norm(s: set[str]) -> set[str]:
        return {x.replace("_m06_contiguedad", "_contiguedad") for x in s}  # el paso pide el patrón ancho; describe-production lee `*_m06_…`

    def _paso(self) -> str:
        return _pasos()["Recuperar ejecución solicitada como fuente transitoria"]["run"]

    def test_lo_que_leen_los_pasos_es_la_lista_ni_mas_ni_menos(self):
        leidos = self.leidos()
        self.assertTrue(leidos >= {"production_status.json", "decision.json", "manifest.json", "*_m06_contiguedad_geometrica.json"}, leidos)
        self.assertEqual(self._norm(self.en_lista(self._paso())), self._norm(leidos))

    def test_un_lector_que_lee_un_fichero_nuevo_rompe_la_igualdad(self):  # mutación sobre el código del lector
        fuente = (ROOT / "motor/herramientas" / "registro_publicaciones_visor.py").read_text(encoding="utf-8")
        mutada = fuente.replace('    metadata = production_metadata(production_root)\n',
                                '    metadata = production_metadata(production_root)\n    extra = first(production_root, "nuevo_fichero.json")\n', 1)
        self.assertNotEqual(mutada, fuente)
        leidos = self.leidos({"registro_publicaciones_visor.py": mutada})
        self.assertIn("nuevo_fichero.json", leidos)
        self.assertNotEqual(self._norm(self.en_lista(self._paso())), self._norm(leidos))

    def test_un_fichero_de_mas_en_la_lista_rompe_la_igualdad(self):  # mutación sobre el workflow
        paso = self._paso().replace("completa manifest.json &&", "completa manifest.json && completa sobra.json &&", 1)
        self.assertIn("sobra.json", self.en_lista(paso))
        self.assertNotEqual(self._norm(self.en_lista(paso)), self._norm(self.leidos()))

    def test_composicion_queda_fuera_con_su_propio_fallo(self):
        src = (ROOT / "motor/herramientas" / "composicion_m06.py").read_text(encoding="utf-8")
        self.assertIn('d.get("kind") == "canonical_m06"', src)  # solo los descriptores del M06 que se publica
        self.assertIn("COMPOSICION_NO_RECUPERADA", src)
        self.assertIn("return 44 if r[\"no_recuperados\"] else 0", src)  # el paso «Validar descriptores» rechaza el lote con el territorio

    def test_el_helper_de_r2_no_tiene_lista_propia(self):
        src = (ROOT / "motor/herramientas" / "p40_respaldo_r2.py").read_text(encoding="utf-8")
        for nombre in ("production_status.json", "decision.json", "contiguedad", "manifest.json", "composicion"):
            self.assertNotIn(nombre, src.split('"""', 2)[2], nombre)  # fuera de la cabecera


class Cabeceras(unittest.TestCase):
    def test_el_workflow_nombra_el_helper_y_el_codigo_de_parada(self):
        t = WF.read_text(encoding="utf-8")
        self.assertIn("motor/herramientas/p40_respaldo_r2.py", t)
        self.assertIn("P40_PRODUCTO_CADUCADO", t)
        self.assertRegex(t, r"# VERSIÓN: 1\.1[2-9]\.")  # T-677: 1.12.0 o posterior

    def test_deshacer_devuelve_el_texto_de_la_1_11_1_sin_depender_de_legacy(self):
        fix = ROOT / "pruebas/tests" / "fixtures" / "t709" / "paso_descarga_p40_1.11.1.sh"  # `run:` del paso en la 1.11.1 (PROCEDENCIA.md)
        antes = fix.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(antes.encode()).hexdigest(), "6ac18b98be0f3222d99c890c622bbf0ffb150e84ef3dc8146586d97ea4f61984")
        ahora = _pasos()["Recuperar ejecución solicitada como fuente transitoria"]["run"]
        self.assertNotEqual(ahora, antes)  # control negativo: el paso actual no es el viejo
        self.assertEqual(_t709.texto(ahora), _a_motor(antes))  # T-754: la 1.11.1 con las rutas del motor en motor/
        self.assertEqual(_t709.texto(antes), antes)  # idempotente


import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()
