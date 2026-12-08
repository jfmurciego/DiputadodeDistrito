import json, sys  # uso, dentro del paquete: python pintar_provincia.py nac01 > nac01.svg (solo biblioteca estándar)
g = json.load(open(f"{sys.argv[1]}/distritos.geojson"))
anillos = lambda f: [a for p in ([f["geometry"]["coordinates"]] if f["geometry"]["type"] == "Polygon" else f["geometry"]["coordinates"]) for a in p]
xs, ys = zip(*[q for f in g["features"] for a in anillos(f) for q in a])
k = 800 / (max(xs) - min(xs))
ruta = lambda a: "M" + "L".join(f"{(x - min(xs)) * k:.1f},{(max(ys) - y) * k:.1f}" for x, y in a) + "Z"
print(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 {(max(ys) - min(ys)) * k:.0f}">')
for f in g["features"]: print(f'<path d="{" ".join(map(ruta, anillos(f)))}" fill="hsl({f["properties"]["distrito"] * 67 % 360},60%,65%)" stroke="#333"/>')
print("</svg>")
