"""PROYECTO: Diputado de Distrito
PRUEBA: T-598b, ensayo de una campaña con todos los territorios de la tabla maestra en UNA sola run (revisión de #1205).
VERSIÓN: 1.0.1
FECHA: 2026-12-05
ANTERIOR: archivo/legacy/tests/test_t598b_ensayo_campana_v1.0.0_20261204.py (fichero nuevo)
CAMBIOS: 1.0.1 (T-739): la CLI simulada entiende `s3api copy-object` (lo que usa ahora `producto_r2.py conservar`). 1.0.0: fichero nuevo.
MOTIVO: revisión del Coordinador de #1205 (bloqueante 2): las rutas nuevas de R2 no se estrenan en real sin un ensayo con el
  número real de territorios en una run (claves sin colisión, volumen y tiempo acotados).
QUÉ HACE (sin red ni claves):
  1. Nombres: de los YAML REALES (P10 p11/p12, P20 por sus dos rutas de la cadena, P30, las cuatro puertas y el `conservar`
     de la P00) saca cada `producto_r2.py subir|conservar` y calcula su clave con las expresiones reales (evaluador de
     `pruebas/tests/test_t690_ensayo_campana.py`) para los N territorios de `ddd_core.territorio_ids.ids_nuevos()` en la misma run.
     Ninguna clave se repite entre territorios ni dentro de uno; las claves fijas que alcanza la cadena son solo las previstas.
  2. Una run con los N: la herramienta real (`motor/herramientas/producto_r2.py`, en proceso) sube cada producto del camino de
     éxito, conserva el M06 y la auditoría de cada territorio en `arc-p/m06/` y P40 los baja con la identidad del manifiesto.
     El transporte de R2 es un bucket en disco con el formato de la `aws` de prueba de `test_t598b_producto_r2` (solo cambia
     la CLI por una función: mismas órdenes, mismos códigos). Cuenta objetos, bytes de índice y llamadas a R2 por operación.
  3. Claves fijas: autosiembra del snapshot de EleccionesDB con los N a la vez (peor intercalado: todos lo ven ausente) y
     «la última» de imágenes con poda (≤ 2 copias pasada la hora).
  4. Muestra con los bloques `run:` reales bajo `bash -eo pipefail` (primero, medio y último): `conservar` de la P00 y la
     descarga de una campaña en P40, sobre el mismo bucket y con la `aws` de prueba.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
sys.path.insert(0, str(ROOT))

from ddd_core import territorio_ids as ti  # noqa: E402
from herramientas import producto_ci_r2 as pci  # noqa: E402
from herramientas import producto_r2 as pr  # noqa: E402
from tests import _t598b  # noqa: E402
from tests.test_t598b_producto_r2 import FAKE_AWS, _bloque  # noqa: E402
from tests.test_t690_ensayo_campana import nombre_yaml  # noqa: E402  (evaluador de las expresiones de nombres)

RUN = "47000000001"
EDICION = "2025"
TOPE_S = 240  # tiempo máximo del ensayo con los N territorios (en CI ~1 min)


@lru_cache(maxsize=None)
def _doc(nombre: str) -> dict:
    if nombre == "_reutilizable-puerta-validacion":  # T-655: acción compuesta, en forma de workflow con un job `validar`
        accion = yaml.safe_load((WF.parent / "actions/puerta-validacion/action.yml").read_text(encoding="utf-8"))
        return {"jobs": {"validar": {"steps": accion["runs"]["steps"]}}}
    return yaml.safe_load((WF / f"{nombre}.yml").read_text(encoding="utf-8"))


def _territorios() -> list[str]:
    return ti.ids_nuevos()


def ns(t: str, hueco: str = "01") -> str:
    """Espacio de campaña de la cadena (`plan.outputs.ns` y el de «acreditar»): run, intento 1, hueco y territorio."""
    return f"campaign-{RUN}-1--{hueco}--{t}"


def _fases() -> list[str]:
    cadena = _doc("p00-cadena")
    return [s["with"]["phase"] for j in cadena["jobs"].values() for s in j.get("steps") or []
            if "puerta-validacion" in str(s.get("uses", ""))]  # T-655: la puerta es un paso con la acción compuesta


# Jobs de cada llamada de la cadena (p00-cadena.yml): `acreditar` es preflight_only (hasta pre-M04, hueco 00); `p20` es la
# ruta «generar» (M01-M06, auditoría; hueco 01); P10 una vez por tipo; P30 y las puertas con el hueco 01.
RUTAS = {
    ("p10-fuentes", "p11"): ("01", ["p11_territoriales"]),
    ("p10-fuentes", "p12"): ("01", ["p12_electorales"]),
    ("p20-distritos", "acreditar"): ("00", ["resolve", "official_sources", "m01", "m02", "m03", "internal_units",
                                           "pre_m04_evidence", "pre_m04_diagnostic"]),
    ("p20-distritos", "p20"): ("01", ["resolver_interfaz", "resolve", "official_sources", "m01", "m02", "m03",
                                     "internal_units", "m04", "m05", "m06", "auditoria"]),
    ("p30-resultados-electorales", "p30"): ("01", ["incorporar"]),
}


def _orden(run: str) -> str:
    m = re.search(r"producto_r2\.py (subir|conservar|bajar|existe)", run)
    return m.group(1) if m else ""


@lru_cache(maxsize=None)
def _subidas(workflow: str, jobs: tuple) -> tuple:
    return tuple(_subidas_sin_cache(workflow, list(jobs)))


def subidas(workflow: str, jobs: list[str]) -> list[dict]:
    return [dict(x) for x in _subidas(workflow, tuple(jobs))]


def _subidas_sin_cache(workflow: str, jobs: list[str]) -> list[dict]:
    """Cada paso de esos jobs que sube con producto_r2.py: plantilla del nombre (o el `--fijo`), `if` y STAGE del job."""
    doc = _doc(workflow)
    out = []
    for jn in jobs:
        job = doc["jobs"][jn]
        stage = (job.get("env") or {}).get("STAGE", "")
        for s in job.get("steps") or []:
            run = str(s.get("run", ""))
            if _orden(run) != "subir" and "producto_r2.py subir" not in run:
                continue
            cond = str(s.get("if") or "")
            etapas = re.findall(r"env\.STAGE == '(M0\d)'", cond)
            if etapas and stage not in etapas:  # el paso compartido (`*module_steps`) solo corre en esas etapas
                continue
            fijo = re.search(r"--fijo (\S+)", run)
            env = s.get("env") or {}
            out.append({"workflow": workflow, "job": jn, "paso": s.get("name"), "stage": stage, "if": cond,
                        "fallo": "failure()" in cond, "fijo": fijo.group(1) if fijo else None,
                        "plantilla": None if fijo else env.get("PRODUCTO"), "ruta": env.get("PRODUCTO_RUTA", "")})
    return out


def contexto(t: str, hueco: str, stage: str = "", fase: str = "") -> dict:
    n = ns(t, hueco)
    return {"github.run_id": RUN, "needs.p11_resolver.outputs.territory_id": t, "needs.p11_resolver.outputs.edition": EDICION,
            "needs.p12_resolver.outputs.territory_id": t, "needs.p12_resolver.outputs.edition": EDICION,
            "needs.resolve.outputs.territory_id": t, "needs.entrada.outputs.artifact_namespace": n,
            "inputs.artifact_namespace": n, "env.ARTIFACT_NAMESPACE": n, "env.STAGE": stage, "inputs.phase": fase,
            "needs.plan.outputs.ns": n, "needs.plan.outputs.territory_id": t, "needs.plan.outputs.edition": EDICION}


# Pasos que suben el mismo nombre que otro de la misma ruta pero nunca en la misma run: (job, paso) → (job, paso) y motivo.
EXCLUYENTES = {
    ("resolver_interfaz", "Publicar checkpoint M04 derivado"): (
        ("m04", "Guardar ddd-state en R2 (T-598b)"),
        "con checkpoint derivado, seleccionar_checkpoint_productivo da from_stage M05 y el job m04 (from_num <= 4) no corre"),
}


def productos_de(t: str) -> list[dict]:
    """Todos los productos con nombre que la cadena sube para `t` en la run (incluidos los diagnósticos de fallo)."""
    out = []
    for (w, ruta), (hueco, jobs) in RUTAS.items():
        for s in subidas(w, jobs):
            if s["plantilla"]:
                out.append({**s, "ruta_cadena": ruta, "nombre": nombre_yaml(s["plantilla"], contexto(t, hueco, s["stage"]))})
    for fase in _fases():
        for s in subidas("_reutilizable-puerta-validacion", ["validar"]):
            out.append({**s, "ruta_cadena": f"puerta {fase}", "nombre": nombre_yaml(s["plantilla"], contexto(t, "01", fase=fase))})
    return out


def fijos_de_la_cadena() -> set[str]:
    return {s["fijo"] for (w, _), (_, jobs) in RUTAS.items() for s in subidas(w, jobs) if s["fijo"]}


# ---- R2 en disco con el formato de la `aws` de prueba (b/<clave> y b/<clave>.meta): la herramienta real, sin subprocesos ----
class R2EnDisco:
    def __init__(self, bucket: Path):
        self.b = bucket
        self.llamadas: Counter = Counter()
        self.escrituras: Counter = Counter()  # clave → veces que se escribió
        self.contenidos: dict[str, set] = {}  # clave → sha256 distintos escritos

    def _local(self, k: str) -> Path:
        return self.b / k

    def _poner(self, k: str, datos: bytes, meta: dict | None) -> None:
        p = self._local(k)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_bytes(datos)
        os.replace(tmp, p)
        m = Path(str(p) + ".meta")
        if meta is not None:
            m.write_text(json.dumps(meta))
        self.escrituras[k] += 1
        self.contenidos.setdefault(k, set()).add(hashlib.sha256(datos).hexdigest())

    def __call__(self, args, cfg, *, check: bool = True):
        self.llamadas[" ".join(args[:2])] += 1
        rc, out, err = self._orden(list(args))
        p = subprocess.CompletedProcess(["aws", *args], rc, out, err)
        if check and rc != 0:
            raise pci.ProductoError(1, f"PRODUCTO_R2_FALLO: aws {' '.join(args[:2])} rc={rc}: {err.strip()[:300]}")
        return p

    def _orden(self, a: list[str]):
        no = (1, "", "An error occurred (404) when calling the HeadObject operation: Not Found\n")
        if a[:2] == ["s3", "cp"]:
            src, dst = a[2], a[3]
            meta = None
            if "--metadata" in a:
                meta = dict(x.split("=", 1) for x in a[a.index("--metadata") + 1].split(","))
            if src.startswith("s3://"):
                ks = src.split("/", 3)[3]
                if not self._local(ks).exists():
                    return no
                datos = self._local(ks).read_bytes()
                if dst.startswith("s3://"):
                    mo = Path(str(self._local(ks)) + ".meta")
                    self._poner(dst.split("/", 3)[3], datos, json.loads(mo.read_text()) if mo.exists() else {})
                else:
                    Path(dst).write_bytes(datos)
            else:
                self._poner(dst.split("/", 3)[3], Path(src).read_bytes(), meta)
            return 0, "", ""
        if a[:2] == ["s3api", "copy-object"]:  # T-739: `conservar` copia en una parte con los metadatos explícitos
            ks = a[a.index("--copy-source") + 1].split("/", 1)[1]
            if not self._local(ks).exists():
                return 254, "", no[2]
            self._poner(a[a.index("--key") + 1], self._local(ks).read_bytes(), json.loads(a[a.index("--metadata") + 1]))
            return 0, "", ""
        if a[:2] == ["s3api", "head-object"]:
            p = self._local(a[a.index("--key") + 1])
            if not p.exists():
                return 254, "", no[2]
            m = Path(str(p) + ".meta")
            return 0, json.dumps({"ContentLength": p.stat().st_size, "Metadata": json.loads(m.read_text()) if m.exists() else {}}), ""
        if a[:2] == ["s3api", "list-objects-v2"]:
            pre = a[a.index("--prefix") + 1]
            qs = sorted(q for q in self.b.rglob("*") if q.is_file() and not q.name.endswith((".meta", ".tmp"))
                        and str(q.relative_to(self.b)).startswith(pre))
            if "[Key,LastModified]" in a[a.index("--query") + 1]:
                filas = [[str(q.relative_to(self.b)), dt.datetime.fromtimestamp(q.stat().st_mtime, dt.timezone.utc).isoformat()]
                         for q in qs]
            else:
                filas = [str(q.relative_to(self.b)) for q in qs]
            return 0, json.dumps(filas or None), ""
        if a[:2] == ["s3", "rm"]:
            k = a[2].split("/", 3)[3]
            for x in (self._local(k), Path(str(self._local(k)) + ".meta")):
                if x.exists():
                    x.unlink()
            return 0, "", ""
        return 3, "", "orden aws no prevista: " + " ".join(a)

    def objetos(self, prefijo: str = "") -> list[Path]:
        return sorted(q for q in self.b.rglob("*") if q.is_file() and not q.name.endswith((".meta", ".tmp"))
                      and str(q.relative_to(self.b)).startswith(prefijo))

    def envejecer(self, prefijo: str, horas: float) -> None:
        for q in self.objetos(prefijo):
            t = q.stat().st_mtime - horas * 3600
            os.utime(q, (t, t))


def _territorio_de(d: Path) -> str:
    """El territorio que lleva un producto bajado (directorio con territorio.txt o un solo producto.json)."""
    if (d / "territorio.txt").exists():
        return (d / "territorio.txt").read_text(encoding="utf-8")
    return json.loads((d / "producto.json").read_text(encoding="utf-8"))["territorio"]


class Ensayo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.r2 = R2EnDisco(self.tmp / "bucket")
        (self.tmp / "bucket").mkdir()
        env = {"AWS_ACCESS_KEY_ID": "k", "AWS_SECRET_ACCESS_KEY": "s", "R2_ACCOUNT_ID": "a", "R2_BUCKET": "b",
               "GITHUB_RUN_ID": RUN, "GITHUB_OUTPUT": os.devnull, "GITHUB_REPOSITORY": "o/r"}
        p = mock.patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        os.environ.pop("GITHUB_STEP_SUMMARY", None)
        q = mock.patch.object(pr, "_aws", self.r2)
        q.start()
        self.addCleanup(q.stop)

    def pr(self, *argv: str) -> tuple[int, str]:
        salida, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(err):
            rc = pr.main(list(argv))
        return rc, salida.getvalue() + err.getvalue()

    def contenido(self, t: str, nombre: str, fichero: bool = False) -> Path:
        d = self.tmp / "src" / hashlib.sha1(nombre.encode()).hexdigest()
        d.mkdir(parents=True, exist_ok=True)
        (d / "territorio.txt").write_text(t, encoding="utf-8")
        (d / "producto.txt").write_text(nombre, encoding="utf-8")
        if fichero:  # `--dir <fichero>` (la evidencia de la puerta, la decisión…)
            f = d / "producto.json"
            f.write_text(json.dumps({"territorio": t, "producto": nombre}), encoding="utf-8")
            return f
        return d


class Nombres(unittest.TestCase):
    """1. Las claves de la campaña, de los YAML reales, para los N territorios de la tabla maestra en la misma run."""

    def test_los_n_territorios_no_comparten_ninguna_clave(self):
        territorios = _territorios()
        self.assertTrue(any(t.startswith("nac") for t in territorios) and any(t.startswith("aut") for t in territorios))
        todas: dict[str, str] = {}
        for t in territorios:
            prods = productos_de(t)
            self.assertGreater(len(prods), 20, t)  # la cadena entera (P10, P20 por dos rutas, P30 y cuatro puertas)
            for (j1, p1), ((j2, p2), _motivo) in EXCLUYENTES.items():
                a = [p["nombre"] for p in prods if (p["job"], p["paso"]) == (j1, p1)]
                b = [p["nombre"] for p in prods if (p["job"], p["paso"]) == (j2, p2) and p["ruta_cadena"] == "p20"]
                self.assertEqual(a, b, f"{t}: el par excluyente {j1}/{j2} ya no comparte nombre: revisar EXCLUYENTES")
            prods = [p for p in prods if (p["job"], p["paso"]) not in EXCLUYENTES]
            nombres = [p["nombre"] for p in prods]
            repetidos = sorted(n for n, c in Counter(nombres).items() if c > 1)
            self.assertEqual(repetidos, [], f"{t}: nombres repetidos dentro del territorio")
            for n in nombres:
                self.assertIn(t, n.replace(ns(t, "00"), t).replace(ns(t), t), f"{t}: {n} no lleva el territorio ni su espacio")
                self.assertNotIn(n, todas, f"{n} lo suben {todas.get(n)} y {t}")
                todas[n] = t
                pr.clave(RUN, n)  # nombre válido como clave de R2
        por_territorio = len([p for p in productos_de(territorios[0]) if (p["job"], p["paso"]) not in EXCLUYENTES])
        self.assertEqual(len(todas), por_territorio * len(territorios))

    def test_el_par_excluyente_lo_es_en_el_yaml(self):
        p20 = _doc("p20-distritos")["jobs"]
        self.assertIn("fromJSON(needs.resolve.outputs.from_num) <= 4", p20["m04"]["if"])
        paso = next(s for s in p20["resolver_interfaz"]["steps"] if s.get("name") == "Publicar checkpoint M04 derivado")
        self.assertIn("derived_checkpoint == 'true'", paso["if"])
        from herramientas import seleccionar_checkpoint_productivo as sc
        texto = Path(sc.__file__).read_text(encoding="utf-8")
        self.assertRegex(texto, r'(?s)"requires_derivation":\s*True,.{0,120}?"from_stage":\s*"M05"')

    def test_las_claves_fijas_de_la_cadena_son_solo_las_previstas(self):
        self.assertEqual(fijos_de_la_cadena(), {"ddd-eleccionesdb-snapshot"})  # un solo snapshot, el mismo para todos
        p14 = _doc("p10-fuentes")["jobs"]["p14_imagenes"]
        self.assertIn("!inputs.campana", p14["if"])  # «la última» de imágenes no corre en campaña

    def test_conservar_de_la_p00_da_claves_por_territorio(self):
        paso = next(s for s in _doc("p00-cadena")["jobs"]["conservar"]["steps"] if "producto_r2.py conservar" in str(s.get("run")))
        claves = set()
        for t in _territorios():
            c = contexto(t, "01")
            estado = nombre_yaml(paso["env"]["ESTADO"], c)
            self.assertEqual(estado, f"ddd-state-{RUN}-M06-{ns(t)}")
            claves.add(pr.clave_conservada(estado, "0" * 64))
        self.assertEqual(len(claves), len(_territorios()))


class UnaRunConTodos(Ensayo):
    """2. La run con los N: subir todo lo del camino de éxito, conservar y bajar como P40, con la herramienta real."""

    def test_campana_completa_en_una_run(self):
        territorios = _territorios()
        t0 = time.monotonic()
        identidades: dict[tuple[str, str], str] = {}
        exito = {t: [p for p in productos_de(t) if not p["fallo"] and (p["job"], p["paso"]) not in EXCLUYENTES] for t in territorios}
        for t in territorios:
            for p in exito[t]:
                origen = self.contenido(t, p["nombre"], fichero=p["ruta"].endswith(".json"))
                rc, log = self.pr("subir", "--nombre", p["nombre"], "--dir", str(origen), "--si-vacio", "error")
                self.assertEqual(rc, 0, log)
                identidades[(t, p["nombre"])] = pr.identidad(origen.parent if origen.is_file() else origen,
                                                             [origen.name] if origen.is_file() else None)
        t_subir = time.monotonic() - t0
        n_prod = sum(len(v) for v in exito.values())
        # Cada producto, una vez: tar + índice; ninguna clave se escribió dos veces ni con dos contenidos.
        terr = self.r2.objetos(f"ci-productos/territorial/{RUN}/")
        self.assertEqual(len(terr), 2 * n_prod)
        self.assertEqual([k for k, n in self.r2.escrituras.items() if n > 1], [])
        self.assertEqual(self.r2.llamadas["s3api head-object"], 2 * n_prod)  # antes (¿ya estaba?) y después (comprobar)
        self.assertEqual(self.r2.llamadas["s3 cp"], 2 * n_prod)
        indices = [q for q in terr if q.name.endswith(".indice")]
        self.assertTrue(all(q.stat().st_size < 4096 for q in indices))  # el índice es una línea por fichero

        # Reintento del mismo job (mismo contenido): no reescribe nada.
        t = territorios[0]
        p = exito[t][0]
        antes = dict(self.r2.escrituras)
        rc, log = self.pr("subir", "--nombre", p["nombre"], "--dir", str(self.contenido(t, p["nombre"], p["ruta"].endswith(".json"))))
        self.assertEqual(rc, 0, log)
        self.assertIn("ya estaba", log)
        self.assertEqual(dict(self.r2.escrituras), antes)

        # Conservar (job `conservar` de la P00): estado M06 y auditoría de cada territorio en arc-p/m06/ con su manifiesto.
        for t in territorios:
            rc, log = self.pr("conservar", "--run", RUN, "--estado", f"ddd-state-{RUN}-M06-{ns(t)}",
                              "--auditoria", f"ddd-audit-{RUN}-{ns(t)}", "--territorio", t, "--edicion", EDICION)
            self.assertEqual(rc, 0, log)
        arc = self.r2.objetos("arc-p/m06/")
        self.assertEqual(len(arc), 5 * len(territorios))  # 2 tar + 2 índices + 1 manifiesto

        # P40: los cinco productos de cada territorio con la identidad del manifiesto (M06 y M08); nada cruzado.
        for t in territorios:
            for n in (f"ddd-state-{RUN}-M06-{ns(t)}", f"ddd-audit-{RUN}-{ns(t)}", f"ddd-decision-{RUN}-{ns(t)}",
                      f"ddd-audit-electoral-{RUN}-{ns(t)}", f"ddd-state-{RUN}-M08-{ns(t)}"):
                ident = identidades[(t, n)] if "-M06-" in n or "-M08-" in n else ""
                dest = self.tmp / "p40" / t / n
                rc, log = self.pr("bajar", "--run", RUN, "--nombre", n, "--identidad", ident, "--destino", str(dest))
                self.assertEqual(rc, 0, log)
                self.assertEqual(_territorio_de(dest), t)
        # Control negativo: la identidad de otro territorio no vale (45).
        a, b = territorios[0], territorios[-1]
        rc, _ = self.pr("bajar", "--run", RUN, "--nombre", f"ddd-state-{RUN}-M06-{ns(a)}",
                        "--identidad", identidades[(b, f"ddd-state-{RUN}-M06-{ns(b)}")], "--destino", str(self.tmp / "x"))
        self.assertEqual(rc, pr.DISTINTA)

        total = time.monotonic() - t0
        print(f"\nENSAYO_T598B territorios={len(territorios)} productos={n_prod} objetos_run={len(terr)} "
              f"objetos_arc={len(arc)} llamadas_r2={sum(self.r2.llamadas.values())} subir_s={t_subir:.1f} total_s={total:.1f}",
              file=sys.stderr)
        self.assertLess(total, TOPE_S)


class Volumen(unittest.TestCase):
    """El volumen real que pasa de Actions a R2: tamaños medidos en una campaña (fixture con su fuente) por los nombres de la
    cadena. T-598b no añade bytes (mismos productos, mismos nombres), pero en R2 no caducan: la retención es una decisión."""
    FIX = ROOT / "pruebas/tests" / "fixtures" / "t598b" / "volumen_run_47272988089.json"

    def test_proyeccion_de_una_campana_con_los_n(self):
        fix = json.loads(self.FIX.read_text(encoding="utf-8"))
        run, t = fix["run"], fix["territorio"]
        medidos = {n.replace(run, RUN): b for n, b in fix["bytes"].items()}
        cadena = {p["nombre"]: p for p in productos_de(t) if (p["job"], p["paso"]) not in EXCLUYENTES}
        # Todo lo medido es un producto de la cadena (nada fuera de los YAML), y toda subida territorial de éxito tiene medida.
        self.assertEqual(sorted(set(medidos) - set(cadena)), [])
        territorial = [n for n, p in cadena.items() if not p["fallo"] and p["workflow"] in ("p20-distritos",)
                       and p["job"] not in ("resolver_interfaz", "pre_m04_diagnostic")]
        self.assertEqual(sorted(n for n in territorial if n not in medidos), [])
        por_territorio = sum(medidos.values())
        self.assertEqual(por_territorio, sum(fix["bytes"].values()))
        estados = sum(b for n, b in medidos.items() if n.startswith("ddd-state-"))
        paquetes = [b for n, b in medidos.items() if "ddd-source-package" in n]
        self.assertEqual(len(paquetes), 3)  # P10 y las dos rutas de P20 guardan el mismo paquete de fuentes
        n = len(_territorios())
        print(f"\nVOLUMEN_T598B por_territorio_GB={por_territorio / 1e9:.2f} estados_GB={estados / 1e9:.2f} "
              f"paquete_x3_GB={sum(paquetes) / 1e9:.2f} campana_{n}_GB={por_territorio * n / 1e9:.0f} "
              f"(sin poda de ci-productos/territorial/; en Actions caducaba a los 14-90 días)", file=sys.stderr)
        self.assertGreater(estados / por_territorio, 0.7)  # los estados M01-M06 (cada uno con el paquete dentro) son el grueso


class ClavesFijas(Ensayo):
    """3. Lo que se lee sin conocer el run: un único snapshot para todos; «la última» de imágenes con poda."""

    def _snapshot(self) -> Path:
        d = self.tmp / "snapshot"
        d.mkdir(exist_ok=True)
        (d / "ddd-eleccionesdb-snapshot.sqlite").write_bytes(b"SQLite format 3\x00" + b"x" * 1000)
        (d / "ddd-eleccionesdb-snapshot.json").write_text('{"sha256": "s", "retrieved_at": "2026-12-01"}')
        return d

    def test_autosiembra_con_todos_los_territorios_a_la_vez(self):
        territorios = _territorios()
        # Peor intercalado: todos los P12 miran R2 antes de que ninguno siembre (44) y todos traen el snapshot de Actions.
        for t in territorios:
            rc, _ = self.pr("bajar", "--fijo", "ddd-eleccionesdb-snapshot", "--destino", str(self.tmp / "s" / t))
            self.assertEqual(rc, pr.AUSENTE)
        d = self._snapshot()
        for t in territorios:
            rc, log = self.pr("subir", "--fijo", "ddd-eleccionesdb-snapshot", "--base", str(d),
                              "ddd-eleccionesdb-snapshot.sqlite", "ddd-eleccionesdb-snapshot.json", "--si-vacio", "error")
            self.assertEqual(rc, 0, log)
        copias = [q for q in self.r2.objetos("ci-productos/fijos/ddd-eleccionesdb-snapshot/") if q.name.endswith(".tar.gz")]
        self.assertEqual(len(copias), 1)  # inmutable por identidad: los N escriben la misma clave una sola vez
        self.assertEqual(self.r2.escrituras[str(copias[0].relative_to(self.r2.b))], 1)
        # La siguiente campaña: todos leen de R2 (ninguna lectura de Actions).
        for t in territorios:
            rc, log = self.pr("bajar", "--fijo", "ddd-eleccionesdb-snapshot", "--destino", str(self.tmp / "s2" / t))
            self.assertEqual(rc, 0, log)

    def test_la_ultima_de_imagenes_queda_en_dos_copias(self):
        pre = "ci-productos/fijos/imagenes-distritos-ultimo/"
        for i in range(6):
            d = self.tmp / f"img{i}"
            d.mkdir()
            (d / "hoja.png").write_bytes(b"png" + bytes([i]) * 100)
            self.r2.envejecer(pre, 2)  # cada run de P14, dos horas después de la anterior
            rc, log = self.pr("subir", "--fijo", "imagenes-distritos-ultimo", "--dir", str(d))
            self.assertEqual(rc, 0, log)
            self.assertLessEqual(len([q for q in self.r2.objetos(pre) if q.name.endswith(".tar.gz")]), 2)
            rc, log = self.pr("bajar", "--fijo", "imagenes-distritos-ultimo", "--destino", str(self.tmp / f"b{i}"))
            self.assertEqual(rc, 0, log)
            self.assertEqual((self.tmp / f"b{i}" / "hoja.png").read_bytes(), b"png" + bytes([i]) * 100)
        # Dentro de la hora no se poda (otra escritura en curso podría ser la que apunta el puntero): se acumulan. La primera
        # escritura rápida aún poda la copia de más de una hora que no es la anterior: quedan la 6.ª y las tres rápidas.
        for i in range(3):
            d = self.tmp / f"rapida{i}"
            d.mkdir()
            (d / "hoja.png").write_bytes(b"rapida" + bytes([i]))
            self.assertEqual(self.pr("subir", "--fijo", "imagenes-distritos-ultimo", "--dir", str(d))[0], 0)
        self.assertEqual(len([q for q in self.r2.objetos(pre) if q.name.endswith(".tar.gz")]), 4)
        self.r2.envejecer(pre, 2)
        d = self.tmp / "tarde"
        d.mkdir()
        (d / "hoja.png").write_bytes(b"tarde")
        self.assertEqual(self.pr("subir", "--fijo", "imagenes-distritos-ultimo", "--dir", str(d))[0], 0)
        self.assertLessEqual(len([q for q in self.r2.objetos(pre) if q.name.endswith(".tar.gz")]), 2)


class MuestraConPasosReales(Ensayo):
    """4. Primero, medio y último: el `conservar` de la P00 y la descarga de una campaña en P40, con los `run:` reales."""

    def setUp(self):
        super().setUp()
        binp = self.tmp / "bin"
        binp.mkdir()
        (binp / "aws").write_text(FAKE_AWS, encoding="utf-8")
        (binp / "aws").chmod(0o755)
        (binp / "gh").write_text("#!/bin/bash\necho \"gh $*\" >> \"$LLAMADAS_GH\"; exit 1\n", encoding="utf-8")
        (binp / "gh").chmod(0o755)
        self.env_bash = dict(os.environ, PATH=f"{binp}:{os.environ['PATH']}", FAKE_BUCKET=str(self.r2.b),
                             LLAMADAS_GH=str(self.tmp / "gh.log"), GITHUB_SHA="c" * 40, DDD_AWS_ESPERAS_S="0")

    def _bash(self, guion: str, cwd: Path, **extra) -> subprocess.CompletedProcess:
        return subprocess.run(["bash", "-eo", "pipefail", "-c", _t598b.con_ruta_absoluta(guion)], cwd=cwd,
                              env=dict(self.env_bash, **extra), capture_output=True, text=True)

    def test_conservar_y_p40_reales_en_una_muestra(self):
        todos = _territorios()
        muestra = [todos[0], todos[len(todos) // 2], todos[-1]]
        paso = next(s for s in _doc("p00-cadena")["jobs"]["conservar"]["steps"] if "producto_r2.py conservar" in str(s.get("run")))
        p40 = next(p["run"] for j in _doc("p40-publicacion")["jobs"].values() for p in j.get("steps") or []
                   if "descargar_run.sh <<'SH'" in str(p.get("run", "")))
        bloque = _bloque(p40, "desde_r2() {", '"$m06 en R2 no utilizable (rc $rc_m06) para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1\n  fi')
        for t in muestra:
            idents = {}
            for n in (f"ddd-state-{RUN}-M06-{ns(t)}", f"ddd-audit-{RUN}-{ns(t)}", f"ddd-decision-{RUN}-{ns(t)}",
                      f"ddd-audit-electoral-{RUN}-{ns(t)}", f"ddd-state-{RUN}-M08-{ns(t)}"):
                d = self.contenido(t, n)
                self.assertEqual(self.pr("subir", "--nombre", n, "--dir", str(d))[0], 0)
                idents[n] = pr.identidad(d)
            c = contexto(t, "01")
            env_paso = {k: nombre_yaml(str(v), c) for k, v in paso["env"].items() if k in ("ESTADO", "AUDITORIA", "TERRITORIO", "EDICION")}
            r = self._bash(paso["run"], self.tmp, GITHUB_RUN_ID=RUN, **env_paso)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertIn(f"arc-p/m06/ddd-state-{RUN}-M06-{ns(t)}_", r.stdout)
            trabajo = self.tmp / f"p40-{t}"
            (trabajo / ".ddd-publication" / "descargas").mkdir(parents=True)
            man = trabajo / "man.json"
            man.write_text(json.dumps({"phases": [{"artifact": n, "artifact_digest": f"sha256:{i}"} for n, i in idents.items()
                                                  if "-M06-" in n or "-M08-" in n]}))
            pre = f'run={RUN}; ns={ns(t)}; k={RUN}-{ns(t)}; root=r; man={man}; pats=(--pattern x)\n'
            r = self._bash(pre + bloque, trabajo)
            fallo = trabajo / ".ddd-publication" / "descargas" / f"{RUN}-{ns(t)}.fallo"
            self.assertEqual(r.returncode, 0, r.stderr + (fallo.read_text() if fallo.exists() else ""))
            for n in idents:
                self.assertEqual(_territorio_de(trabajo / "r" / n), t)
        self.assertFalse((self.tmp / "gh.log").exists(), "P40 no debe ir a Actions con todo en R2")


if __name__ == "__main__":
    unittest.main()
