#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
Componente: certificado de la escalera D-268 (peldaños ②, ③ y ④) entre M04, M05, M06 y el validador
VERSIÓN: 1.0.0
FECHA: 2026-12-03
ESTADO: candidato (T-687)
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: única regla común que leen M05, M06 y el validador de ejecución para aceptar una relajación de la escalera
  D-268 de Deslinde. M04 (ddd_core/m04_formacion_global.py 1.4.0) escribe el certificado junto a su salida
  (`*_m04_certificado_escalera.json`) cuando la formación global solo llega a un plan subiendo los peldaños ②, ③ o ④.
REGLAS:
  - Una relajación solo vale con el certificado, con su clase, su peldaño y las unidades (municipios) del núcleo, y
    solo para esas unidades:
      ② indivisible sobre el techo: el distrito que contiene el municipio queda sin techo y el municipio sin R-MUN-MIN;
      ③ el municipio se puede partir (R-MUN-MAX);
      ④ el municipio admite dos distritos mixtos (R-MUN-MIXTOS).
  - El certificado va ligado al plan de la salida M04 que lo acompaña (sha256 de los pares sección → distrito; el
    fichero puede reescribirse después sin cambiar el plan, p. ej. al normalizar ddd_unit_id). Sin certificado no se relaja nada (rojo,
    como hoy). Un certificado mal formado, de otro peldaño (① no entra: lo cubren las exenciones del contrato) o ligado
    a otra salida es EscaleraError: falla cerrado, nunca se ignora en silencio.
  - No es una dispensa genérica: contra el plan M04 que acompaña, cada unidad nombrada debe existir y necesitar de
    verdad su relajación (② su distrito pasa del techo; ③ el municipio ocupa más distritos que su máximo; ④ tiene más
    distritos mixtos que el máximo del contrato). Si no, EscaleraError.
  - Frontera de confianza: el repositorio y la caché del run. El certificado no va firmado; lo protegen la huella del
    plan y estas comprobaciones.
MOTIVO (T-687, D-268): con la escalera, Deslinde da planes válidos con relajaciones certificadas (Cádiz con techo
  1,15: ③ y ④ en Puerto Real); M05, M06 y el validador no los aceptaban y M04 tenía que parar.
"""
from __future__ import annotations

import hashlib
import json
import math
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping

VERSION = "1.0.0"
ESQUEMA = "ddd-certificado-escalera/1"
SUFIJO = "_m04_certificado_escalera.json"
# clase del certificado previo que justifica cada peldaño (Deslinde formacion._siguiente_peldano)
CLASES_POR_PELDANO = {2: frozenset({"indivisible_sobre_techo", "global"}),
                      3: frozenset({"global"}),
                      4: frozenset({"global"})}


class EscaleraError(ValueError):
    """Certificado de escalera no admitido (fail-closed)."""


def municipio(valor: Any) -> str:
    """Código INE del municipio, con o sin sufijo de partición («11028» o «11028:11-C01»)."""
    return str(valor).strip().split(":")[0]


def ruta_certificado(salida_m04: str | Path) -> Path:
    p = Path(str(salida_m04))
    nombre = p.name
    for fin in ("_m04_semillas.geojson.zip", "_m04_semillas.geojson"):
        if nombre.endswith(fin):
            return p.with_name(nombre[: -len(fin)] + SUFIJO)
    return p.with_name(nombre + ".certificado_escalera.json")


def _paso4(cfg: Mapping[str, Any] | None) -> Mapping[str, Any]:
    mods = (cfg or {}).get("modulos") or {}
    s4 = mods.get("modulo_04_generar_semillas") or (cfg or {}).get("step4_seed_districts") or {}
    return s4 if isinstance(s4, Mapping) else {}


def salida_m04(cfg: Mapping[str, Any] | None) -> Path | None:
    out = _paso4(cfg).get("out_geojson")
    return Path(str(out)) if out else None


def huella_plan(ruta: str | Path, id_field: str, district_field: str = "district_id") -> str:
    """sha256 de los pares (sección, distrito) ordenados de un GeoJSON (o un zip con un GeoJSON)."""
    p = Path(str(ruta))
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            nombre = next(n for n in z.namelist() if n.lower().endswith((".geojson", ".json")) and not n.endswith("/"))
            datos = json.loads(z.read(nombre).decode("utf-8"))
    else:
        datos = json.loads(p.read_text(encoding="utf-8"))
    pares = []
    for f in datos.get("features", []):
        pr = f.get("properties") or {}
        if pr.get(id_field) is None or pr.get(district_field) is None:
            raise EscaleraError(f"salida M04 sin {id_field} o {district_field} en alguna sección")
        pares.append([str(pr[id_field]), int(pr[district_field])])
    return hashlib.sha256(json.dumps(sorted(pares), separators=(",", ":")).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Relajaciones:
    """Municipios con relajación certificada, por peldaño. Vacía = las reglas de hoy."""
    techo: frozenset[str] = frozenset()  # ②
    partir: frozenset[str] = frozenset()  # ③
    mixtos: frozenset[str] = frozenset()  # ④
    certificado: Mapping[str, Any] = field(default_factory=dict)

    @property
    def vacia(self) -> bool:
        return not (self.techo or self.partir or self.mixtos)

    def distrito_sin_techo(self, municipios: Iterable[Any]) -> bool:
        """② el distrito que contiene un municipio certificado queda sin techo."""
        return bool(self.techo) and any(municipio(m) in self.techo for m in municipios)

    def techo_distrito(self, cap: float, municipios: Iterable[Any]) -> float:
        return math.inf if self.distrito_sin_techo(municipios) else cap

    def sin_minimo(self, m: Any) -> bool:  # ② R-MUN-MIN
        return municipio(m) in self.techo

    def sin_maximo(self, m: Any) -> bool:  # ③ R-MUN-MAX
        return municipio(m) in self.partir

    def max_mixtos(self, m: Any, base: int = 1) -> int:  # ④ R-MUN-MIXTOS
        return max(int(base), 2) if municipio(m) in self.mixtos else int(base)

    def resumen(self) -> dict:
        return {"version": VERSION, "esquema": ESQUEMA, "peldaño_2_techo": sorted(self.techo),
                "peldaño_3_partir": sorted(self.partir), "peldaño_4_mixtos": sorted(self.mixtos)}


VACIA = Relajaciones()


def construir(escalera: Iterable[Mapping[str, Any]], salida: str | Path, id_field: str, *, territorio: str = "",
              deslinde: Mapping[str, Any] | None = None, cfg: Mapping[str, Any] | None = None) -> dict:
    """Certificado a partir de los peldaños de Deslinde (informe.escalera) y la salida M04 escrita."""
    rel = []
    for u in escalera:
        previo = u.get("certificado_previo") or {}
        rel.append({"peldaño": int(u["peldaño"]), "clase": previo.get("clase"), "provincia": u.get("provincia"),
                    "unidades": [str(u["unidad"])], "nombre": u.get("nombre"), "certificado_previo": dict(previo)})
    cert = {"schema": ESQUEMA, "version": VERSION, "territorio": territorio, "deslinde": dict(deslinde or {}),
            "salida_m04": {"fichero": Path(str(salida)).name, "id_field": id_field,
                           "plan_sha256": huella_plan(salida, id_field)}, "relajaciones": rel}
    validar(cert, salida if cfg is not None else None, cfg)
    return cert


def _features(ruta: Path) -> list:
    if ruta.suffix.lower() == ".zip":
        with zipfile.ZipFile(ruta) as z:
            nombre = next(n for n in z.namelist() if n.lower().endswith((".geojson", ".json")) and not n.endswith("/"))
            return json.loads(z.read(nombre).decode("utf-8")).get("features", [])
    return json.loads(ruta.read_text(encoding="utf-8")).get("features", [])


def comprobar_plan(rel: "Relajaciones", salida: str | Path, cfg: Mapping[str, Any]) -> None:
    """Cada unidad nombrada existe en el plan M04 y necesita de verdad su relajación; si no, EscaleraError."""
    from ddd_core.config import hard_limits  # noqa: PLC0415

    s4 = _paso4(cfg)
    idf = str((rel.certificado.get("salida_m04") or {}).get("id_field") or s4.get("id_field") or "")
    munf = str(s4.get("municipality_field") or "CUMUN")
    grafo = s4.get("in_graph_json") or ((cfg.get("modulos") or {}).get("modulo_03_construir_grafo") or {}).get(
        "out_graph_json")
    if not grafo or not Path(str(grafo)).is_file():
        raise EscaleraError("sin el grafo M03 no se puede comprobar el certificado contra el plan")
    pop = {str(n["id"]): int(n.get("pop", 0)) for n in json.loads(Path(str(grafo)).read_text(encoding="utf-8"))["nodes"]}
    dist_pop, dist_muns, mun_dists, mun_pop = {}, {}, {}, {}
    for f in _features(Path(str(salida))):
        pr = f.get("properties") or {}
        sid, d = str(pr.get(idf)), int(pr.get("district_id"))
        if munf not in pr:
            raise EscaleraError(f"salida M04 sin el campo de municipio {munf!r}")
        m, p = municipio(pr[munf]), pop.get(sid, 0)
        dist_pop[d] = dist_pop.get(d, 0) + p
        dist_muns.setdefault(d, set()).add(m)
        mun_dists.setdefault(m, set()).add(d)
        mun_pop[m] = mun_pop.get(m, 0) + p
    if not dist_pop:
        raise EscaleraError("salida M04 vacía")
    target, _, cap, _ = hard_limits(dict(cfg), k=len(dist_pop), total_pop=sum(dist_pop.values()))
    base_mixtos = int(((cfg.get("validation") or {}).get("max_mixed_districts_per_split_municipality") or 1))
    for n, us in ((2, rel.techo), (3, rel.partir), (4, rel.mixtos)):
        for m in sorted(us):
            if m not in mun_dists:
                raise EscaleraError(f"peldaño {n}: la unidad {m} no está en el plan M04")
            ds = mun_dists[m]
            if n == 2 and not any(dist_pop[d] > cap for d in ds):
                raise EscaleraError(f"peldaño 2: el distrito de {m} no pasa del techo ({cap:.1f}); no hay qué eximir")
            if n == 3 and len(ds) <= max(1, math.ceil(mun_pop[m] / target)):
                raise EscaleraError(f"peldaño 3: {m} no ocupa más distritos que su máximo; no hay qué eximir")
            if n == 4 and sum(1 for d in ds if len(dist_muns[d]) > 1) <= base_mixtos:
                raise EscaleraError(f"peldaño 4: {m} no tiene más de {base_mixtos} distrito(s) mixto(s); no hay qué eximir")


def validar(cert: Any, salida: str | Path | None = None, cfg: Mapping[str, Any] | None = None) -> Relajaciones:
    """Comprueba el certificado y da sus relajaciones. Con `salida`: que va ligado a ese plan M04; con `salida` y `cfg`,
    además, que cada unidad nombrada existe en el plan y necesita su relajación (comprobar_plan)."""
    if not isinstance(cert, Mapping) or cert.get("schema") != ESQUEMA:
        raise EscaleraError(f"certificado de escalera con esquema {getattr(cert, 'get', lambda _: None)('schema')!r}; "
                            f"se esperaba {ESQUEMA}")
    rel = cert.get("relajaciones")
    if not isinstance(rel, list) or not rel:
        raise EscaleraError("certificado de escalera sin relajaciones")
    por = {2: set(), 3: set(), 4: set()}
    for i, r in enumerate(rel):
        if not isinstance(r, Mapping):
            raise EscaleraError(f"relajación {i}: no es un objeto")
        try:
            n = int(r.get("peldaño"))
        except (TypeError, ValueError) as exc:
            raise EscaleraError(f"relajación {i}: peldaño {r.get('peldaño')!r}") from exc
        if n not in CLASES_POR_PELDANO:
            raise EscaleraError(f"relajación {i}: peldaño {n} fuera de ②–④")
        if r.get("clase") not in CLASES_POR_PELDANO[n]:
            raise EscaleraError(f"relajación {i}: la clase {r.get('clase')!r} no justifica el peldaño {n}")
        previo = r.get("certificado_previo")
        if not isinstance(previo, Mapping) or previo.get("clase") != r.get("clase"):
            raise EscaleraError(f"relajación {i}: falta el certificado previo de clase {r.get('clase')!r}")
        us = r.get("unidades")
        if not isinstance(us, list) or not us or any(not str(x).strip() for x in us):
            raise EscaleraError(f"relajación {i}: sin unidades del núcleo")
        por[n] |= {municipio(x) for x in us}
    ligada = cert.get("salida_m04") or {}
    if salida is not None:
        if not Path(str(salida)).is_file():
            raise EscaleraError(f"certificado de escalera sin la salida M04 a la que va ligado: {salida}")
        if not ligada.get("id_field") or ligada.get("plan_sha256") != huella_plan(salida, str(ligada["id_field"])):
            raise EscaleraError("certificado de escalera ligado a otro plan M04 (huella sección → distrito distinta)")
    rel = Relajaciones(frozenset(por[2]), frozenset(por[3]), frozenset(por[4]), dict(cert))
    if salida is not None and cfg is not None:
        comprobar_plan(rel, salida, cfg)
    return rel


def cargar(cfg: Mapping[str, Any] | None) -> Relajaciones:
    """Relajaciones del certificado que acompaña a la salida M04 del contrato; vacía si no hay certificado."""
    out = salida_m04(cfg)
    if out is None:
        return VACIA
    ruta = ruta_certificado(out)
    if not ruta.is_file():
        return VACIA
    try:
        cert = json.loads(ruta.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise EscaleraError(f"certificado de escalera ilegible: {ruta.name}") from exc
    return validar(cert, out, cfg)
