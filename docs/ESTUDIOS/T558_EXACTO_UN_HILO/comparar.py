#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: estudio T-558 (exacto de Deslinde con un solo hilo) — comparación de variantes
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Comparación con 4 hilos
FECHA: 2026-11-29
ESTADO: estudio (no cambia el motor ni lanza nada)
CAMBIOS: 1.1.0 — columna mapa_T507 (huella_plan del ganador frente a la de T-507) y filas con error. 1.0.0 — fichero nuevo.
MOTIVO: D-219 (T-558): comparar la clave D8, el mapa y el tiempo con un hilo frente a 4 hilos (T-519, T-507).
ANTERIOR: 1.0.0
USO: comparar.py <salida.csv> <T-507 RESULTADOS.json> <variante>=<RESULTADOS.json> [...]
Por territorio y variante: ejecuciones, valores distintos (composición, huella_resultado, etapas con cota), ganador,
clave D8, estado del exacto, etapa que no cierra, reloj medio y la clave frente a la del ganador de T-507."""
import csv
import json
import sys


def clave(k):
    return tuple(round(x, 6) if isinstance(x, float) else x for x in k[:5])


def main(salida, t507, *variantes):
    t507 = [r for r in json.load(open(t507, encoding="utf-8")) if r.get("kb")]
    ref = {r["t"]: clave(r["kb"]) for r in t507}
    plan = {r["t"]: r["kb"][5] for r in t507 if len(r["kb"]) > 5}
    filas = []
    for v in variantes:
        nombre, ruta = v.split("=", 1)
        todos = json.load(open(ruta, encoding="utf-8"))
        for r in todos:
            if "error" in r:
                filas.append({"territorio": r["territorio"], "variante": f"{nombre} ({r['condicion']})",
                              "ejecuciones": 0, "ganador": f"ERROR rc={r.get('rc')}", "reloj_medio_s": r.get("reloj_s")})
        datos = [r for r in todos if "error" not in r]
        for t in sorted({r["territorio"] for r in datos}):
            rs = [r for r in datos if r["territorio"] == t]
            claves = sorted({clave(r["clave_d8"]) for r in rs})
            abierta = sorted({next((f"{e[0]} {e[1]}" for e in (r["exacto_etapas"] or []) if e[1] != "OPTIMAL"
                                    and e[1] != "CONSTANTE"), "todas cierran") for r in rs})
            k = claves[0]
            frente = "—" if t not in ref else ("iguala" if all(c == ref[t] for c in claves) else
                                               " / ".join("mejora" if c < ref[t] else "iguala" if c == ref[t]
                                                          else "empeora" for c in claves))
            filas.append({"territorio": t, "variante": nombre, "ejecuciones": len(rs),
                          "composiciones": len({r["composicion_sha256"] for r in rs}),
                          "huellas_resultado": len({r["huella_resultado"] for r in rs}),
                          "etapas_con_cota": len({json.dumps(r["exacto_etapas"]) for r in rs}),
                          "ganador": "/".join(sorted({r["ganador"] for r in rs})),
                          "clave_d8": " | ".join(f"{c[0]} · {c[1]:.4f} · {c[2]} · {c[3]:.3f} · {c[4]:.4f}" for c in claves),
                          "exacto": "/".join(sorted({str(r["exacto_estado"]) for r in rs})),
                          "etapa_abierta": " / ".join(abierta),
                          "reloj_medio_s": round(sum(r.get("reloj_s", 0) for r in rs) / len(rs)),
                          "frente_T507": frente,
                          "mapa_T507": "—" if t not in plan else "/".join(sorted(
                              {"mismo" if r["ganador_huella_plan"] == plan[t] else "otro" for r in rs})), "composicion": "/".join(sorted({r["composicion_sha256"][:12] for r in rs}))})
    with open(salida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(max(filas, key=len)), restval="")
        w.writeheader()
        w.writerows(filas)
    for f in filas:
        print(",".join(str(x) for x in f.values()))


if __name__ == "__main__":
    main(*sys.argv[1:])
