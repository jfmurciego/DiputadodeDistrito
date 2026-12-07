#!/usr/bin/env python3
"""Inventario de ejecuciones de Actions para la ola 1 de borrado (T-585, D-235).

VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo.

Solo LEE la API REST (no borra ni lanza nada); recorre todas las ejecuciones
(`actions/runs`) porque `actions/workflows` no lista los procesos retirados. Una fila por proceso de Actions:
nombre visible, fichero, estado, número de ejecuciones y fecha de la última.

Criterio de la ola 1 (DISENO.md §B4): ejecuciones de los procesos RETIRADOS, es decir,
los que la API marca «deleted» o cuyo fichero ya no está en `.github/workflows/` de
`main` (incluye el fantasma «Pruebas de la Plataforma»). Los procesos activos que la
ola 2 retirará más tarde se listan aparte y NO cuentan en el total de la ola 1.

Uso (desde la raíz del repositorio, con `gh` autenticado):
    python archivo/docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/inventario_ola1.py [repo] [salida_dir]
Salida: INVENTARIO_OLA1.csv e INVENTARIO_OLA1.md en `salida_dir` (por defecto, junto al guion).
"""
import csv
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = sys.argv[1] if len(sys.argv) > 1 else "jfmurciego/DiputadodeDistrito"
SALIDA = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent
RAIZ = Path(__file__).resolve().parents[4]
# Procesos activos que la ola 2 retirará (DISENO.md §E2/§E4); solo se marcan, no suman.
OLA2 = {
    "ejecucion-completa-proyecto.yml", "gestor-campanas.yml",
    "preparacion-legislatura-vigente.yml", "activacion-por-eleccion.yml",
}


def api(ruta, jq=None, intentos=6):
    """GET REST con reintentos: la API corta algunos lotes largos."""
    for n in range(intentos):
        orden = ["gh", "api", ruta] + (["--jq", jq] if jq else [])
        r = subprocess.run(orden, capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            try:
                return json.loads(r.stdout)
            except json.JSONDecodeError:
                pass
        time.sleep(2 ** n)
    raise SystemExit(f"fallo persistente en {ruta}: {r.stderr.strip()[:200]}")


def workflows():
    pagina, todos = 1, []
    while True:
        lote = api(f"repos/{REPO}/actions/workflows?per_page=100&page={pagina}")
        todos += lote["workflows"]
        if len(todos) >= lote["total_count"] or not lote["workflows"]:
            return todos
        pagina += 1


def recorrer_ejecuciones():
    """Recorre TODAS las ejecuciones del repositorio (la lista de workflows no incluye
    los retirados que GitHub aún guarda). Devuelve {workflow_id: datos} y el total que
    declara la API. Las ejecuciones se deduplican por id: si entran nuevas durante el
    recorrido, las páginas se desplazan."""
    vistas, por_wf, pagina, declarado = set(), {}, 1, 0
    jq = ('{t: .total_count, r: [.workflow_runs[] | {id, workflow_id, name, '
          'path: (.path | split("@")[0]), created_at}]}')
    while True:
        lote = api(f"repos/{REPO}/actions/runs?per_page=100&page={pagina}", jq)
        declarado = lote["t"]
        if not lote["r"]:
            return por_wf, declarado, len(vistas)
        for e in lote["r"]:
            if e["id"] in vistas:
                continue
            vistas.add(e["id"])
            d = por_wf.setdefault(e["workflow_id"], {
                "nombre": e["name"], "path": e["path"], "n": 0, "ultima": e["created_at"][:10]})
            d["n"] += 1
            d["ultima"] = max(d["ultima"], e["created_at"][:10])
        pagina += 1


def main():
    en_main = {p.name for p in (RAIZ / ".github/workflows").glob("*.y*ml")}
    por_wf, declarado, leidas = recorrer_ejecuciones()
    listados = {w["id"]: w for w in workflows()}
    filas = []
    for wid, d in por_wf.items():
        fichero = Path(d["path"]).name
        w = listados.get(wid)
        # Los «dynamic/…» (Dependabot, Pages) los gestiona GitHub: sin fichero, siguen activos (D-159).
        retirado = (not d["path"].startswith("dynamic/")
                    and (w is None or w["state"] == "deleted" or fichero not in en_main))
        filas.append({
            "nombre_visible": w["name"] if w else d["nombre"], "fichero": fichero,
            "estado": "retirado" if retirado else "activo",
            "ejecuciones": d["n"], "ultima": d["ultima"],
            "ola": "1" if retirado else ("2 (no cuenta)" if fichero in OLA2 else ""),
        })
    # Procesos activos sin ninguna ejecución (también son una fila).
    for wid, w in listados.items():
        if wid not in por_wf and w["state"] != "deleted":
            fichero = Path(w["path"]).name
            filas.append({"nombre_visible": w["name"], "fichero": fichero,
                          "estado": "activo" if (fichero in en_main or w["path"].startswith("dynamic/")) else "retirado",
                          "ejecuciones": 0, "ultima": "", "ola": ""})
    filas.sort(key=lambda f: (f["estado"] != "activo", -f["ejecuciones"], f["fichero"]))
    total_repo = declarado
    ola1 = [f for f in filas if f["estado"] == "retirado"]
    n1 = sum(f["ejecuciones"] for f in ola1)
    ola2 = sum(f["ejecuciones"] for f in filas if f["fichero"] in OLA2 and f["estado"] == "activo")
    suma = sum(f["ejecuciones"] for f in filas)
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    SALIDA.mkdir(parents=True, exist_ok=True)
    campos = ["nombre_visible", "fichero", "estado", "ejecuciones", "ultima", "ola"]
    with open(SALIDA / "INVENTARIO_OLA1.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)

    md = [
        "# T-585 · Inventario de ejecuciones de Actions para la ola 1 de borrado", "",
        f"Generado el {ahora} con `inventario_ola1.py` (solo lectura de la API REST de `{REPO}`).", "",
        "## Total de la primera tanda (ola 1)", "",
        f"**{n1:,} ejecuciones** de **{len(ola1)} procesos retirados**".replace(",", "."),
        "(los que no figuran como workflow vivo —estado «deleted» o fichero ausente de `main`—, incluido el fantasma",
        "«Pruebas de la Plataforma»). Criterio: DISENO.md §B4. No toca ningún proceso activo ni los internos de GitHub (`dynamic/…`: Dependabot, Pages).", "",
        f"- Ejecuciones de procesos activos que la ola 2 retirará (no cuentan aquí): {ola2:,}.".replace(",", "."),
        f"- Ejecuciones leídas: {leidas:,}; suma por proceso: {suma:,}; total declarado por la API (`actions/runs`): {total_repo:,}"
        f" ({'coinciden' if suma == total_repo else 'NO coinciden: entraron ejecuciones nuevas durante la lectura'}).".replace(",", "."),
        "- Contraste con el diseño: ≈12.515 (7.506 + 5.009).", "",
        "## Procesos",  "",
        "| Nombre visible | Fichero | Estado | Ejecuciones | Última | Ola |", "|---|---|---|---:|---|---|",
    ]
    for f in filas:
        md.append("| {nombre_visible} | `{fichero}` | {estado} | {ejecuciones} | {ultima} | {ola} |".format(**f))
    md += ["", "Reproducir: `python archivo/docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/inventario_ola1.py`.", ""]
    (SALIDA / "INVENTARIO_OLA1.md").write_text("\n".join(md), encoding="utf-8")
    print(f"ola1={n1} procesos_retirados={len(ola1)} ola2={ola2} suma={suma} repo={total_repo}")


if __name__ == "__main__":
    main()
