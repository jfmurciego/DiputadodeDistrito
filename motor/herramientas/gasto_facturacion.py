#!/usr/bin/env python3
"""Gasto semanal real de GitHub Actions frente al tope de D-46 (T-759).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-15
ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: el control de gasto (D-46: 15.000 minutos de ejecución por semana, aviso al 70 %, sin corte automático) se
  estimaba; esta herramienta usa la facturación real de GitHub.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: lee el informe de uso de facturación (`gh api` REST, `/users/<u>/settings/billing/usage` u
  `/organizations/<o>/settings/billing/usage`, o un JSON exportado con `--json`), suma los minutos y los USD netos de
  Actions de la semana (lunes a domingo UTC que contiene `--fecha`, hoy por defecto) y da el % del tope.
  Con `--repo` solo cuenta ese repositorio. Con el tope y el umbral de `--tope-minutos` (15000) y `--aviso` (70).
Uso: python motor/herramientas/gasto_facturacion.py [--usuario U | --org O | --json F] [--fecha AAAA-MM-DD] [--repo R]
Salida: 0 bajo el aviso; 1 con «::warning» al llegar al aviso o «::error» al superar el tope (sin corte); 2 si no se
  pueden leer los datos (p. ej. 403 del token en la nube: exporta el informe desde Facturación y pásalo con --json).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date, datetime, timedelta

TOPE_MINUTOS = 15000
AVISO_PCT = 70.0


class ErrorEntrada(Exception):
    pass


def semana(dia: date) -> tuple[date, date]:
    ini = dia - timedelta(days=dia.weekday())
    return ini, ini + timedelta(days=6)


def leer_gh(ruta: str, ini: date, fin: date) -> dict:
    """Pide el informe de la semana por mes (la API filtra por año/mes/día)."""
    items: list = []
    mes = (ini.year, ini.month)
    meses = {mes, (fin.year, fin.month)}
    for año, m in sorted(meses):
        try:
            r = subprocess.run(
                ["gh", "api", f"{ruta}?year={año}&month={m}"],
                capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ErrorEntrada(f"no se puede ejecutar gh: {exc}") from exc
        if r.returncode != 0:
            msg = (r.stderr or r.stdout).strip().replace("\n", " ")[:300]
            raise ErrorEntrada(
                f"gh api {ruta} falló ({msg}). Con 403 el token no ve la facturación: "
                "exporta el informe de uso desde Facturación y pásalo con --json")
        try:
            items += json.loads(r.stdout).get("usageItems", [])
        except (ValueError, AttributeError) as exc:
            raise ErrorEntrada(f"respuesta de {ruta} no es JSON válido") from exc
    return {"usageItems": items}


def leer_json(ruta: str) -> dict:
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError) as exc:
        raise ErrorEntrada(f"no se puede leer {ruta}: {exc}") from exc
    if isinstance(datos, list):
        datos = {"usageItems": datos}
    if not isinstance(datos, dict) or not isinstance(datos.get("usageItems"), list):
        raise ErrorEntrada(f"{ruta}: falta la lista `usageItems`")
    return datos


def calcular(datos: dict, ini: date, fin: date, repo: str | None = None,
             tope: float = TOPE_MINUTOS, aviso: float = AVISO_PCT) -> dict:
    minutos = usd = 0.0
    n = 0
    for it in datos["usageItems"]:
        if not isinstance(it, dict) or str(it.get("product", "")).lower() != "actions":
            continue
        try:
            d = datetime.fromisoformat(str(it["date"]).replace("Z", "+00:00")).date()
        except (KeyError, ValueError) as exc:
            raise ErrorEntrada(f"línea sin fecha válida: {it!r}") from exc
        if not ini <= d <= fin:
            continue
        if repo and str(it.get("repositoryName", "")).split("/")[-1] != repo.split("/")[-1]:
            continue
        try:
            usd += float(it.get("netAmount", 0) or 0)
            if str(it.get("unitType", "")).lower().startswith("minute"):
                minutos += float(it.get("quantity", 0) or 0)
        except (TypeError, ValueError) as exc:
            raise ErrorEntrada(f"cantidad no numérica: {it!r}") from exc
        n += 1
    pct = 100.0 * minutos / tope
    estado = "tope" if minutos > tope else "aviso" if pct >= aviso else "ok"
    return {"desde": ini.isoformat(), "hasta": fin.isoformat(), "lineas": n,
            "minutos": round(minutos, 2), "usd_netos": round(usd, 2),
            "tope_minutos": tope, "porcentaje": round(pct, 1), "estado": estado}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group()
    g.add_argument("--usuario")
    g.add_argument("--org")
    g.add_argument("--json", dest="ruta_json")
    p.add_argument("--fecha", default=date.today().isoformat())
    p.add_argument("--repo")
    p.add_argument("--tope-minutos", type=float, default=TOPE_MINUTOS)
    p.add_argument("--aviso", type=float, default=AVISO_PCT)
    a = p.parse_args(argv)
    try:
        dia = date.fromisoformat(a.fecha)
        ini, fin = semana(dia)
        if a.ruta_json:
            datos = leer_json(a.ruta_json)
        elif a.org:
            datos = leer_gh(f"/organizations/{a.org}/settings/billing/usage", ini, fin)
        elif a.usuario:
            datos = leer_gh(f"/users/{a.usuario}/settings/billing/usage", ini, fin)
        else:
            raise ErrorEntrada("indica --usuario, --org o --json")
        r = calcular(datos, ini, fin, a.repo, a.tope_minutos, a.aviso)
    except (ErrorEntrada, ValueError) as exc:
        print(f"::error::{exc}")
        return 2
    print(json.dumps(r, ensure_ascii=False))
    if r["estado"] == "tope":
        print(f"::error::gasto semanal {r['minutos']} min = {r['porcentaje']} % del tope (D-46)")
        return 1
    if r["estado"] == "aviso":
        print(f"::warning::gasto semanal al {r['porcentaje']} % del tope (D-46)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
