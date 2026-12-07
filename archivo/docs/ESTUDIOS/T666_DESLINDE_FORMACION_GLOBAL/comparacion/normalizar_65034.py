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
import hashlib
datos = ("\ufeff" + out.getvalue()).encode("utf-8")  # con BOM, como el CSV del INE
info = zipfile.ZipInfo("65034.csv", date_time=(2025, 1, 1, 0, 0, 0))  # fecha fija: zip reproducible byte a byte
info.compress_type = zipfile.ZIP_DEFLATED
with zipfile.ZipFile(sys.argv[2], "w") as z:
    z.writestr(info, datos)
print(f"filas {n}, vacías omitidas {vacias}, csv_sha256 {hashlib.sha256(datos).hexdigest()}, "
      f"zip_sha256 {hashlib.sha256(open(sys.argv[2], 'rb').read()).hexdigest()}")
