#!/usr/bin/env python3
"""Genera un único HTML autónomo del visor v2 (vista previa privada, T-109). VERSIÓN 1.0.1 · FECHA: 2026-12-08
CAMBIOS: 1.0.1 (T-762 2/4): el visor v2 vive en web/visor/v2: la raíz es parents[3] y V, la carpeta del propio script.
ANTERIOR: legacy/visor/v2/construir_vista_previa_v1.0.0_20261208.py
Uso: python web/visor/v2/construir_vista_previa.py [salida.html]   (por defecto visor_v2_vista_previa.html)
Incrusta CSS, JS, geometría y web/textos.md; MapLibre (vendor local, T-310) también se incrusta: sin internet salvo teselas."""
import pathlib, re, sys
R = pathlib.Path(__file__).resolve().parents[3]  # T-762: raíz del repositorio (web/visor/v2/ está tres carpetas por debajo)
V = pathlib.Path(__file__).resolve().parent
leer = lambda p: p.read_text(encoding="utf-8")
h = leer(V / "index.html")
h = h.replace('<link href="v2.css" rel="stylesheet">', "<style>" + leer(V / "v2.css") + "</style>")
datos = {f: leer(V / "datos" / f).replace("</", "<\\/") for f in ("provincias.json", "comunidades.json")}
js = leer(V / "v2.js")
js = js.replace('fetch("datos/provincias.json").then(r=>r.json())', "Promise.resolve(JSON.parse(document.getElementById('d-prov').textContent))")
js = js.replace('fetch("datos/comunidades.json").then(r=>r.json())', "Promise.resolve(JSON.parse(document.getElementById('d-ccaa').textContent))")
js = js.replace('fetch(TEXTOS_URL).then(r=>r.ok?r.text():"")', "Promise.resolve(document.getElementById('d-textos').textContent)")
md = leer(R / "web" / "textos.md").replace("</", "<\\/")
h = h.replace('<script src="v2.js" data-textos="../../web/textos.md"></script>',
    f'<script type="text/plain" id="d-prov">{datos["provincias.json"]}</script>'
    f'<script type="text/plain" id="d-ccaa">{datos["comunidades.json"]}</script>'
    f'<script type="text/plain" id="d-textos">{md}</script><script>{js}</script>')
h = h.replace('src="../nacional/"', 'src="https://jfmurciego.github.io/DiputadodeDistrito/nacional/"').replace('href="../nacional/"', 'href="https://jfmurciego.github.io/DiputadodeDistrito/nacional/" target="_blank" rel="noreferrer"')
ML = V / "vendor" / "maplibre-gl" / "5.7.0"
h = re.sub(r'<link href="vendor/maplibre-gl/5\.7\.0/maplibre-gl\.css"[^>]*>', lambda m: "<style>" + leer(ML / "maplibre-gl.css") + "</style>", h)
h = re.sub(r'<script src="vendor/maplibre-gl/5\.7\.0/maplibre-gl\.js"[^>]*></script>', lambda m: "<script>" + leer(ML / "maplibre-gl.js").replace("</script", "<\\/script") + "</script>", h)
salida = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "visor_v2_vista_previa.html")
salida.write_text(h, encoding="utf-8")
print(salida, len(h) // 1024, "KB")
