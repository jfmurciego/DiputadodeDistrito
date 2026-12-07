#!/usr/bin/env python3
"""VERSIÓN: 1.0.0 · FECHA: 2026-11-29 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
T-482 · medición (solo lectura) del callejero del censo electoral del INE frente a las composiciones sección→distrito.

Uso: python -I medir_callejero.py CALLEJERO.zip DIR_COMPOSICION  (p. ej. caj_esp_072023.zip y datos/composicion).
Formato de TRAM (posiciones, 0-based; mismas en 2023 y 2026, comprobadas): CUSEC [0:10]; tipo de numeración [47]; desde [48:52]
y hasta [53:57] (con calificador en 52 y 57); código de vía [160:165]. VIAS: municipio+vía [0:10], tipo [26:31], nombre [31:71].
Escribe un JSON con las cifras a stdout. No escribe ficheros ni usa red.
"""
import collections, csv, glob, gzip, json, sys, zipfile

zip_ruta, comp_dir = sys.argv[1], sys.argv[2]
z = zipfile.ZipFile(zip_ruta)
nombre = lambda pref: next(n for n in z.namelist() if pref in n.rsplit('/', 1)[-1][:6])
# 2023: P01t/P01v (nacional); 2026: TRAM./VIAS. (nacional). Se detecta por prefijo.
def fichero(*prefs):
    for n in z.namelist():
        b = n.rsplit('/', 1)[-1]
        if any(b.startswith(p) for p in prefs):
            return n
    raise SystemExit('falta ' + str(prefs))
f_tram, f_vias = fichero('P01t', 'TRAM'), fichero('P01v', 'VIAS')

dist = {}
for f in glob.glob(comp_dir + '/congreso_*.csv'):
    prov = f.rsplit('congreso_', 1)[1][:-4]
    for r in csv.DictReader(open(f, encoding='utf-8')):
        dist[r['seccion'].zfill(10)] = (prov, int(r['distrito']))

vias = {}
with z.open(f_vias) as fh:
    for l in fh:
        l = l.rstrip(b'\r\n')
        vias[(l[0:5], l[5:10])] = (l[26:31].decode('latin-1').strip(), l[31:71].decode('latin-1').strip())

tramos = collections.defaultdict(list)   # (mun, via) -> [(tipo, desde, hasta, cusec)]
cp_secc = collections.defaultdict(set)    # código postal -> secciones
tipos = collections.Counter(); n = 0; sin_via = 0
with z.open(f_tram) as fh:
    for l in fh:
        n += 1
        cus = l[0:10].decode(); mun = l[0:5]; via = l[160:165]
        tipos[chr(l[47])] += 1
        cp_secc[l[42:47].decode()].add(cus)
        if via.strip() in (b'', b'00000'):
            sin_via += 1; continue
        d, h = l[48:52].decode().strip(), l[53:57].decode().strip()
        tramos[(mun, via)].append((chr(l[47]), int(d or 0), int(h or 9999), cus))

secc_callejero = {t[3] for v in tramos.values() for t in v}
muni_callejero = {k[0] for k in tramos}
ambig_seccion = ambig_distrito = vias_sin_distrito = 0
for k, v in tramos.items():
    secs = {t[3] for t in v}
    ds = {dist[s] for s in secs if s in dist}
    if not ds: vias_sin_distrito += 1
    if len(secs) > 1: ambig_seccion += 1
    if len(ds) > 1: ambig_distrito += 1
# solapes: dos tramos de la misma vía, misma paridad (tipo), rangos que se pisan y secciones distintas
solapes = 0
for v in tramos.values():
    por_tipo = collections.defaultdict(list)
    for t in v: por_tipo[t[0]].append(t)
    for lst in por_tipo.values():
        lst.sort(key=lambda t: (t[1], t[2]))
        for a, b in zip(lst, lst[1:]):
            if b[1] <= a[2] and a[3] != b[3]: solapes += 1

# índice candidato: por provincia, {municipio:{vía:[tipo,nombre,distrito] | [tipo,nombre,[[par,desde,hasta,distrito]...]]}}
por_prov = collections.defaultdict(dict)
for (mun, via), v in tramos.items():
    ds = {dist.get(t[3], (None, None)) for t in v}
    nm = vias.get((mun, via), ('', ''))
    if len({d for d in ds}) == 1:
        e = [nm[0], nm[1], list(ds)[0][1]]
    else:
        e = [nm[0], nm[1], [[t[0], t[1], t[2], dist.get(t[3], (0, 0))[1]] for t in sorted(v)]]
    por_prov[mun[:2].decode()].setdefault(mun.decode(), {})[via.decode()] = e
tam = {p: len(gzip.compress(json.dumps(x, ensure_ascii=False, separators=(',', ':')).encode(), 9)) for p, x in por_prov.items()}
mun_tam = [len(gzip.compress(json.dumps(m, ensure_ascii=False, separators=(',', ':')).encode(), 9)) for p in por_prov.values() for m in p.values()]
try:
    import brotli
    br = sum(len(brotli.compress(json.dumps(x, ensure_ascii=False, separators=(',', ':')).encode())) for x in por_prov.values())
except ImportError:
    br = None
mayor = max(tam, key=tam.get)
mun_dist = collections.defaultdict(set)
for sec, d in dist.items(): mun_dist[sec[:5]].add(d)
multi = {m for m, d in mun_dist.items() if len(d) > 1}
tam_multi = {m: len(gzip.compress(json.dumps(por_prov[m[:2]].get(m, {}), ensure_ascii=False, separators=(',', ':')).encode(), 9)) for m in multi}
vias_multi = sum(len(por_prov[m[:2]].get(m, {})) for m in multi)
ausentes = sorted(set(dist) - secc_callejero)
cp_dist = {cp: {dist[s] for s in ss if s in dist} for cp, ss in cp_secc.items()}
cp_unico = sum(1 for d in cp_dist.values() if len(d) == 1); cp_multi = sum(1 for d in cp_dist.values() if len(d) > 1)
distr_total = len({d for d in dist.values()})
cp_en_prov = collections.Counter()

print(json.dumps({
    'zip': zip_ruta.rsplit('/', 1)[-1], 'registros_tram': n, 'tramos_sin_via_codigo(pseudovias)': sin_via,
    'tipos_numeracion': dict(tipos), 'vias_con_tramos': len(tramos), 'municipios_con_vias': len(muni_callejero),
    'secciones_en_callejero': len(secc_callejero), 'secciones_en_composicion_congreso': len(dist),
    'secciones_composicion_ausentes_del_callejero': len(set(dist) - secc_callejero),
    'secciones_callejero_ausentes_de_composicion': len(secc_callejero - set(dist)),
    'vias_en_mas_de_una_seccion': ambig_seccion, 'vias_en_mas_de_un_distrito': ambig_distrito, 'vias_sin_distrito': vias_sin_distrito,
    'solapes_misma_paridad_secciones_distintas': solapes,
    'secciones_ausentes_final_999': sum(1 for a in ausentes if a[7:] == '999' or a[5:7] == '99'), 'secciones_ausentes_ejemplos': ausentes[:6],
    'codigos_postales': len(cp_dist), 'cp_con_un_solo_distrito': cp_unico, 'cp_con_varios_distritos': cp_multi,
    'distritos_en_composicion': distr_total,
    'municipios_total': len(mun_dist), 'municipios_en_varios_distritos': len(multi), 'fichero_gzip_solo_esos_municipios_B': sum(tam_multi.values()),
    'mayor_de_esos_B': max(tam_multi.values()), 'vias_en_esos_municipios': vias_multi,
    'indice_gzip_total_B': sum(tam.values()), 'indice_brotli_total_B': br, 'indice_gzip_provincia_mayor': [mayor, tam[mayor]],
    'indice_gzip_municipio_max_B': max(mun_tam), 'indice_gzip_municipio_mediana_B': sorted(mun_tam)[len(mun_tam) // 2], 'n_municipios_indice': len(mun_tam),
}, ensure_ascii=False, indent=1))
