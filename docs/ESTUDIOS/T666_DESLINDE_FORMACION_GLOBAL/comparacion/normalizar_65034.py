"""Estudio T-666, montaje C: CSV 65034 normalizado como describe T-521a (separador ';', id de 10 caracteres,
periodo 2025 / Total / Todas las edades, sin filas vacías). Uso: python normalizar_65034.py <entrada.zip> <salida.zip>"""
import csv, io, sys, zipfile

with zipfile.ZipFile(sys.argv[1]) as z:
    raw = z.read("65034.csv").decode("utf-8-sig")
rd = csv.reader(io.StringIO(raw), delimiter="\t")
hdr = next(rd)
i = {h: k for k, h in enumerate(hdr)}
out = io.StringIO()
w = csv.writer(out, delimiter=";", lineterminator="\n")
w.writerow(hdr)
n = vacias = 0
for r in rd:
    if len(r) < len(hdr) or r[i["Periodo"]] != "2025" or r[i["Sexo"]] != "Total" \
            or r[i["Edad"]] != "Todas las edades" or not r[i["Secciones"]].strip():
        continue
    if not r[i["Total"]].strip():
        vacias += 1
        continue
    r[i["Secciones"]] = r[i["Secciones"]].strip()[:10]
    w.writerow(r)
    n += 1
with zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("65034.csv", ("﻿" + out.getvalue()).encode("utf-8"))
print(f"filas {n}, vacías omitidas {vacias}")  # 36554 y 338 con el 65034 de inputs/partes
