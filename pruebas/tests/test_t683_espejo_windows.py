# VERSIÓN: 1.1.2
# CAMBIOS: 1.1.2 (re-revisión de #1288): la provincia bajada del INE para comparar con un asset ya subido sin manifiesto se valida (respuesta incompleta que el INE sigue dando = para). 1.1.1 (revisión de #1288): el test de mayúsculas mira también los nombres USADOS (no solo los asignados) y el asset ya subido sin MANIFIESTO publicado se compara o para. 1.1.0 (T-683c): -Edicion (2023, 2024, 2025), release/colección/assets por edición, padrón solo con 2025 y pasada completa, URL de las tres ediciones, variables de PowerShell que solo difieren en mayúsculas (no distingue) y el MANIFIESTO con dos espacios de ConvertTo-Json. 1.0.0 (revisión de #1249: patrones de completitud probados contra respuestas simuladas; token sin CRLF, prueba de cabecera previa): fichero nuevo (T-683): comprobaciones estáticas del guion de Windows y su equivalencia con el del Mac (PowerShell no está en la nube: no se ejecuta aquí).
# ANTERIOR: archivo/legacy/tests/test_t683_espejo_windows_v1.1.1_20261203.py
"""T-683: espejo_windows.ps1 declara lo mismo que espejo_mac.sh (release, URL, assets, esquema del manifiesto) y respeta las reglas de Windows del propietario."""
import json
import re
import unittest
from pathlib import Path

from herramientas import espejo_ine_ogc as esp

DIR = Path(__file__).resolve().parents[2] / "archivo" / "docs" / "ESTUDIOS" / "T683_ESPEJO_INE"
PS1 = (DIR / "espejo_windows.ps1").read_text(encoding="utf-8")
SH = (DIR / "espejo_mac.sh").read_text(encoding="utf-8")
CODIGO = re.sub(r"(?m)(^|\s)#[^\n]*", "", re.sub(r"(?s)<#.*?#>", "", PS1))  # sin la cabecera ni los comentarios
INDICE = json.loads((Path(__file__).resolve().parents[2] / "motor/orchestracion" / "espejo_ine_ogc_secciones.json").read_text(encoding="utf-8"))


def constante_ps(nombre):
    return re.search(r"(?m)^\$" + nombre + r" = '([^']*)'", PS1).group(1)


def constante_sh(nombre):
    return re.search(r'(?m)^' + nombre + r'="([^"]*)"', SH).group(1)


class GuionWindows(unittest.TestCase):
    def test_mismas_constantes_que_el_del_mac_y_el_indice(self):
        for nombre in ("REPO", "URL_PADRON", "ASSET_PADRON"):
            self.assertEqual(constante_ps(nombre), constante_sh(nombre), nombre)
        self.assertEqual(constante_ps("REPO"), INDICE["repositorio"])
        self.assertEqual(constante_ps("ASSET_PADRON"), INDICE["piezas"][-1]["asset"])
        # release y colección dependen de la edición, igual que en el Mac
        self.assertEqual(re.search(r'(?m)^\$TAG = "([^"]*)"', PS1).group(1), "fuente-ine-ogc-secciones-$Edicion")
        self.assertEqual(constante_sh("TAG"), "fuente-ine-ogc-secciones-$EDICION")
        ogc_ps = re.search(r'(?m)^\$OGC = "([^"]*)"', PS1).group(1)
        self.assertEqual(ogc_ps.replace("${Edicion}", "${EDICION}"), constante_sh("OGC"))
        for e in esp.ediciones(INDICE):
            self.assertEqual(e["release_tag"], f"fuente-ine-ogc-secciones-{e['edicion']}")

    def test_url_de_reproduce_las_52_url_de_cada_edicion_del_indice(self):
        plantilla = re.search(r'function Url-De\(\[string\]\$cpro\) \{\s*"([^"]*)"', PS1).group(1)
        ogc = re.search(r'(?m)^\$OGC = "([^"]*)"', PS1).group(1)
        for e in esp.ediciones(INDICE):
            for pieza in e["piezas"][:52]:
                url = plantilla.replace("${OGC}", ogc.replace("${Edicion}", str(e["edicion"]))).replace("${cpro}", pieza["cpro"])
                self.assertEqual(url, pieza["url"])

    def test_edicion_es_un_parametro_validado_con_las_ediciones_de_la_tabla(self):
        m = re.search(r"\[ValidateSet\(([^)]*)\)\]\[int\]\$Edicion = 2025", PS1)
        self.assertIsNotNone(m)
        self.assertEqual(sorted(int(x) for x in m.group(1).split(",")), sorted(esp.ediciones_de_guion(esp.cobertura())))

    def test_el_padron_solo_va_con_la_edicion_2025_y_en_pasada_completa(self):
        self.assertIn("$conPadron = ($Edicion -eq 2025) -and (-not $parcial)", CODIGO)
        self.assertRegex(CODIGO, r"if \(\$conPadron\) \{\s*\$gz")
        self.assertIn("edicion = $Edicion;", CODIGO)
        self.assertIn('"secciones_${Edicion}_${cpro}.geojson"', PS1)

    @staticmethod
    def _nombres_de_variables(codigo):
        """Todos los nombres de variable que aparecen (asignados, parámetros y USADOS, también dentro de cadenas y de ${…}), sin las automáticas ni los prefijos de ámbito."""
        sin_comentarios = re.sub(r"(?m)(^|\s)#[^\n]*", "", codigo)
        usados = set(re.findall(r"\$(?:script:|env:)?\{?([A-Za-z_]\w*)", sin_comentarios))
        return usados - {"_", "true", "false", "null", "args", "input", "PSItem", "Error", "LASTEXITCODE", "matches", "MyInvocation", "env"}

    def test_powershell_no_distingue_mayusculas_en_las_variables(self):
        # $Rel y $rel, $TAG y $tag… son la misma variable en PowerShell (en zsh no): ningún nombre, asignado O usado, puede aparecer con dos grafías que solo difieran en mayúsculas
        nombres = self._nombres_de_variables(CODIGO)
        self.assertGreater(len(nombres), 80)
        por_minuscula = {}
        for n in nombres:
            por_minuscula.setdefault(n.lower(), set()).add(n)
        self.assertEqual({k: v for k, v in por_minuscula.items() if len(v) > 1}, {})
        # el detector detecta lo que debe: una variable asignada con una grafía y usada con otra
        falso = self._nombres_de_variables("$Edicion = 1\nWrite-Host \"edicion $edicion ${EDICION}\"\n")
        self.assertEqual(sorted(falso), ["EDICION", "Edicion", "edicion"])
        self.assertEqual(len({n.lower() for n in falso}), 1)

    def test_asset_ya_subido_sin_manifiesto_se_compara_con_el_ine_o_para(self):
        cuerpo = CODIGO[CODIGO.index("\ntry {"):]
        sin_manifiesto = cuerpo.index("if ($null -eq $script:Publicado) {", cuerpo.index("$d = Del-Release $asset"))
        self.assertLess(cuerpo.index("$d = Del-Release $asset"), sin_manifiesto)
        self.assertLess(sin_manifiesto, cuerpo.index('Write-Host "${cpro} ya estaba en el release"'))
        trozo = cuerpo[sin_manifiesto:cuerpo.index('Write-Host "${cpro} ya estaba en el release"')]
        for pieza in ("Bajar-Url $url $vivo", "browser_download_url", "Igual-Salvo-TimeStamp $vivo $delRelease", "ASSET_SIN_MANIFIESTO_DISTINTO"):
            self.assertIn(pieza, trozo)
        # la respuesta del INE se valida (la misma Valida-Provincia) ANTES de compararla con el release
        self.assertLess(trozo.index("Bajar-Url $url $vivo"), trozo.index("Valida-Provincia $vivo $cpro"))
        self.assertLess(trozo.index("Valida-Provincia $vivo $cpro"), trozo.index("Igual-Salvo-TimeStamp $vivo $delRelease"))
        self.assertIn("ESPEJO_NO_VALIDO CPRO=${cpro}: $motivoVivo", trozo)
        # el padrón (dinámico) no se puede comparar: para con su motivo
        self.assertRegex(cuerpo, r"\$d = Del-Release \$ASSET_PADRON\s*if \(\$null -eq \$script:Publicado\) \{ throw 'ERROR: ASSET_SIN_MANIFIESTO_PADRON")

    def test_la_comparacion_con_el_manifiesto_publicado_usa_la_huella_y_no_el_texto(self):
        # ConvertTo-Json de PowerShell 5.1 escribe «"sha256":  "…"» con DOS espacios: el guion lo parsea (ConvertFrom-Json) y compara la huella, nunca el texto
        self.assertIn("ConvertFrom-Json", CODIGO)
        self.assertIn("$script:Publicado[[string]$p.asset] = [string]$p.sha256", CODIGO)
        self.assertIn("$script:Publicado[$asset] -ne $sha", CODIGO)
        self.assertNotRegex(CODIGO, r'"sha256":\s')

    def test_assets_y_manifiesto_como_el_del_mac(self):
        self.assertIn('"secciones_${Edicion}_${cpro}.geojson"', PS1)
        self.assertIn("secciones_${EDICION}_$cpro.geojson", SH)
        for campo in ("cpro", "asset", "url", "sha256", "bytes", "compresion", "contenido_sha256", "contenido_bytes"):
            self.assertIn(campo + " =", PS1)
            self.assertIn('"' + campo + '"', SH)
        self.assertIn("MANIFIESTO.json", PS1)
        for codigo in ("NO_DETERMINISTA", "ESPEJO_NO_VALIDO", "ESPEJO_ES_HTML", "ASSET_DISTINTO_DEL_MANIFIESTO"):
            self.assertIn(codigo, PS1)
            self.assertIn(codigo, SH)

    def test_reglas_de_windows(self):
        self.assertTrue(PS1.isascii(), "PowerShell 5.1 sin BOM lee como ANSI: solo ASCII")
        self.assertNotRegex(CODIGO, r"(?mi)^\s*(&\s*)?curl\s")  # nunca el alias de Invoke-WebRequest
        self.assertNotRegex(CODIGO, r"(?i)'curl'|\"curl\"")
        self.assertIn("curl.exe", CODIGO)
        self.assertIn("Get-FileHash", CODIGO)
        self.assertNotRegex(CODIGO, r"(?i)\bwsl\b")
        self.assertNotRegex(CODIGO, r"(?i)Invoke-WebRequest|Invoke-RestMethod|\biwr\b|\birm\b")  # las descargas van por curl.exe
        self.assertIn("Buscar-Gh", CODIGO)

    def test_el_token_no_se_imprime_ni_va_en_argumentos_ni_lleva_salto_de_linea(self):
        self.assertNotRegex(CODIGO, r"Write-(Host|Output|Verbose|Debug).*Token")
        self.assertRegex(CODIGO, r"function Curl-Autenticado")
        # el token solo entra por la entrada estandar de curl.exe, con un StreamWriter ASCII (sin BOM) y sin WriteLine (el pipe de PowerShell añadiría CRLF)
        self.assertEqual(len(re.findall(r"Bearer", CODIGO)), 1)
        self.assertIn('$sw.Write("Authorization: Bearer $($script:Token)")', CODIGO)
        self.assertIn("Text.ASCIIEncoding", CODIGO)
        self.assertNotIn(".WriteLine(", CODIGO)
        self.assertNotRegex(CODIGO, r"\|\s*&\s*\$?['\"]?curl")  # nada de «$cab | curl.exe»
        for linea in CODIGO.splitlines():
            if "-H @-" in linea:
                self.assertNotIn("Token", linea, "el token no puede ir en los argumentos")
        self.assertNotRegex(CODIGO, r"Set-Content|Out-File|\$env:GH_TOKEN|Start-Transcript")

    def test_la_cabecera_se_prueba_antes_de_bajar_nada(self):
        cuerpo = CODIGO[CODIGO.index("\ntry {"):]
        sonda = cuerpo.index("api.github.com/user")
        self.assertLess(sonda, cuerpo.index("Bajar-Url $url"))
        self.assertLess(sonda, cuerpo.index("Bajar-Url $URL_PADRON"))
        self.assertIn("-fsS -o NUL -H @-", cuerpo)

    def test_comandos_nativos_envueltos_y_sin_comillas_dentro_de_argumentos(self):
        self.assertIn("function Invoke-Nativo", PS1)
        self.assertIn("$LASTEXITCODE", PS1)
        self.assertNotIn("--jq '", PS1)  # en PS 5.1 las comillas dentro de un argumento nativo se pierden
        self.assertNotRegex(PS1, r"\$ErrorActionPreference\s*=\s*'Stop'\s*\n\s*&\s*gh")

    def test_sintaxis_equilibrada_y_try_catch_con_pila(self):
        sin_texto = re.sub(r"'[^'\n]*'|\"[^\"\n]*\"", "", CODIGO)
        for a, b in (("{", "}"), ("(", ")"), ("[", "]")):
            self.assertEqual(sin_texto.count(a), sin_texto.count(b), a + b)
        self.assertIn("ScriptStackTrace", PS1)
        self.assertIn("GetType().FullName", PS1)
        self.assertIn("exit 1", PS1)

    def test_completitud_de_la_respuesta(self):
        # tras la prueba de nac08 (18.568 bytes): paginada o con numberMatched/numberReturned distintos de lo recibido = no se espeja
        for pieza in ("rel\"\\s*:\\s*\"next", "numberMatched", "numberReturned", "ESPEJO_INCOMPLETO"):
            self.assertIn(pieza, PS1)

    # --- respuestas simuladas contra los patrones EXTRAÍDOS del guion (PowerShell no corre en la nube: se ejercitan las expresiones regulares y la lógica de decisión) ---
    def _patrones(self):
        cuerpo = re.search(r"function Valida-Provincia.*?\nfunction Gzip-Fichero", CODIGO, re.S).group(0)
        pat = {}
        for nombre, clave in (("fc", "FeatureCollection"), ("next", "next"), ("matched", "numberMatched"), ("returned", "numberReturned"), ("cpro", "CPRO")):
            pat[nombre] = re.search(r"'(\"[^']*" + clave + r"[^']*)'", cuerpo).group(1)
        pat["feature"] = re.search(r"'(\"type\"\\s\*:\\s\*\"Feature\")'", cuerpo).group(1)
        return pat, cuerpo

    def _valida(self, texto, cpro):
        pat, _ = self._patrones()
        t = texto.strip()
        if not t or t[0] != "{" or t[-1] != "}":
            return "no empieza por {"
        if t.count("{") != t.count("}") or t.count("[") != t.count("]"):
            return "JSON cortado"
        if not re.search(pat["fc"], t):
            return "no es un FeatureCollection"
        feats = len(re.findall(pat["feature"], t))
        if feats == 0:
            return "sin ninguna Feature"
        if re.search(pat["next"], t):
            return "ESPEJO_INCOMPLETO paginada"
        mm = re.search(pat["matched"], t)
        if mm and int(mm.group(1)) != feats:
            return "ESPEJO_INCOMPLETO numberMatched"
        mr = re.search(pat["returned"], t)
        if mr and int(mr.group(1)) != feats:
            return "ESPEJO_INCOMPLETO numberReturned"
        cps = {m.lstrip("0") for m in re.findall(pat["cpro"], t)}
        if cps != {cpro.lstrip("0")}:
            return "CPRO distintas"
        return None

    @staticmethod
    def _geojson(cpro, n, puntos=60, **extra):
        # polígono de relleno para dar tamaño realista a cada sección
        ring = [[2.0 + i * 0.0001, 41.0 + (i % 7) * 0.0001] for i in range(puntos)]
        feats = [{"type": "Feature", "properties": {"CPRO": cpro, "CUSEC": f"{cpro}0010{i:04d}"}, "geometry": {"type": "Polygon", "coordinates": [ring]}} for i in range(n)]
        return json.dumps({"type": "FeatureCollection", **extra, "features": feats})

    def test_las_regex_extraidas_del_guion_distinguen_una_respuesta_completa_de_una_parcial(self):
        completa = self._geojson("08", 5, numberMatched=5, numberReturned=5)
        self.assertIsNone(self._valida(completa, "08"))
        self.assertIsNone(self._valida(self._geojson("08", 5), "08"))  # sin numberMatched: pasa (el guion avisa)
        # con rel=next (paginada)
        self.assertEqual(self._valida(self._geojson("08", 10, links=[{"rel": "next", "href": "x?startIndex=10"}]), "08"), "ESPEJO_INCOMPLETO paginada")
        # numberMatched distinto de lo recibido, sin enlace next
        self.assertEqual(self._valida(self._geojson("08", 10, numberMatched=3660, numberReturned=10), "08"), "ESPEJO_INCOMPLETO numberMatched")
        self.assertEqual(self._valida(self._geojson("08", 3, numberReturned=10), "08"), "ESPEJO_INCOMPLETO numberReturned")

    def test_forma_plausible_de_los_18568_bytes_de_nac08(self):
        # RECONSTRUCCIÓN (no es la respuesta real): 10 secciones de la primera página, numberMatched del padrón de Barcelona (3660) y enlace rel=next
        texto = self._geojson("08", 10, puntos=90, numberMatched=3660, numberReturned=10, links=[{"rel": "next", "href": "x"}])
        self.assertTrue(17500 < len(texto) < 19500, len(texto))
        self.assertEqual(self._valida(texto, "08"), "ESPEJO_INCOMPLETO paginada")
        sin_next = self._geojson("08", 10, puntos=90, numberMatched=3660, numberReturned=10)
        self.assertEqual(self._valida(sin_next, "08"), "ESPEJO_INCOMPLETO numberMatched")

    def test_xml_de_excepcion_json_cortado_y_provincia_equivocada_paran(self):
        self.assertEqual(self._valida("<?xml version='1.0'?><ServiceExceptionReport/>", "08"), "no empieza por {")
        self.assertEqual(self._valida(self._geojson("08", 5)[:-20], "08"), "no empieza por {")
        self.assertEqual(self._valida(self._geojson("08", 5)[:-1] + "  ", "08"), "no empieza por {")
        self.assertEqual(self._valida(self._geojson("77", 5, numberMatched=5), "08"), "CPRO distintas")

    def test_la_logica_de_decision_del_guion_es_la_emulada(self):
        _, cuerpo = self._patrones()
        orden = [cuerpo.index(x) for x in ("FeatureCollection", "$feats -eq 0", "rel", "numberMatched", "numberReturned", "CPRO")]
        self.assertEqual(orden, sorted(orden))
        self.assertIn("[long]$mm.Groups[1].Value -ne $feats", cuerpo)
        self.assertIn("[long]$mr.Groups[1].Value -ne $feats", cuerpo)
        self.assertIn("ESPEJO_INCOMPLETO", cuerpo)

    def test_no_determinista_conserva_los_ficheros_y_diagnostica(self):
        cuerpo = CODIGO[CODIGO.index("\ntry {"):]
        llamada = cuerpo.index("Diagnostico-NoDeterminista $f")
        lanzar = cuerpo.index("throw \"ERROR: NO_DETERMINISTA")
        borrar = cuerpo.index('Remove-Item -LiteralPath "${f}.2"')
        self.assertLess(llamada, lanzar)
        self.assertLess(lanzar, borrar)  # los dos ficheros se conservan: el .2 solo se borra tras superar la comprobación
        fn = re.search(r"function Diagnostico-NoDeterminista.*?\n}\n", CODIGO, re.S).group(0)
        for pieza in ("(c) features:", "(a) campos de primer nivel que difieren (sin features)", "(b) las features", "CUSEC", "diagnostico_NO_DETERMINISTA_", "Where-Object { $_ -ne 'features' }"):
            self.assertIn(pieza, fn)
        self.assertNotIn("Write-Host $js.Serialize($d1", fn)  # nunca se vuelcan features ni geometrías completas
        self.assertIn("Corto $t1", fn)

    def test_provincia_repite_solo_esa_provincia_y_exige_solo_bajar(self):
        self.assertIn("[string[]]$Provincia", CODIGO)
        self.assertIn("-Limite y -Provincia solo se usan con -SoloBajar", CODIGO)
        self.assertIn("-Provincia 01 -SoloBajar", PS1)
        self.assertRegex(CODIGO, r"\$parcial = \(\$Limite -gt 0 -or \$Provincia\.Count -gt 0\)")
        self.assertRegex(CODIGO, r"if \(\$conPadron\) \{\s*\$gz")  # el padrón no se baja en una pasada parcial

    # --- regla de determinismo: solo el VALOR de timeStamp de primer nivel puede cambiar (lógica emulada en Python con la misma expresión regular extraída del guion) ---
    def _igual_salvo_ts(self, a: str, b: str) -> bool:
        fn = re.search(r"function Igual-Salvo-TimeStamp.*?\n}\n", CODIGO, re.S).group(0)
        regex = re.search(r"\$re = '([^']*)'", fn).group(1)
        t = [a.encode("latin-1").decode("latin-1"), b.encode("latin-1").decode("latin-1")]
        n = []
        for x in t:
            if x.count('"timeStamp"') != 1:
                return False
            m = re.search(regex, x)
            if not m:
                return False
            pre = x[:m.start(2)]
            if pre.count("{") - pre.count("}") != 1 or pre.count("[") - pre.count("]") != 0:
                return False
            n.append(x[:m.start(2)] + "TIMESTAMP_NORMALIZADO" + x[m.end(2):])
        return n[0] == n[1]

    def test_solo_cambia_el_valor_de_timestamp_pasa_y_cualquier_otra_cosa_para(self):
        base = lambda ts, **kw: self._geojson("01", 3, timeStamp=ts, numberMatched=3, numberReturned=3, **kw)  # noqa: E731
        a, b = base("2026-12-02T17:31:15.699Z"), base("2026-12-02T17:31:20.032Z")
        self.assertNotEqual(a, b)
        self.assertTrue(self._igual_salvo_ts(a, b))                       # solo el valor de timeStamp (el caso real de CPRO=01)
        self.assertFalse(self._igual_salvo_ts(a, b + " "))                # timeStamp y un byte más
        self.assertIn("0100100001", b)
        self.assertFalse(self._igual_salvo_ts(a, b.replace("0100100001", "0100100009", 1)))  # timeStamp y un dato de una feature
        self.assertTrue(self._igual_salvo_ts(a.replace("2026-12-02T17:31:15.699Z", "x"), b))  # longitudes de valor distintas: sigue siendo solo el valor
        self.assertFalse(self._igual_salvo_ts(a, b.replace('"timeStamp"', '"TimeStamp"')))     # otro nombre de campo
        self.assertFalse(self._igual_salvo_ts(a, b.replace('"timeStamp": "', '"timeStamp":  "')))  # otro espaciado: el resto no es idéntico

    def test_timestamp_solo_vale_si_es_unico_y_de_primer_nivel(self):
        doble = lambda t1, t2: self._geojson("01", 2, timeStamp=t1, otro={"timeStamp": t2})  # noqa: E731
        self.assertFalse(self._igual_salvo_ts(doble("a", "x"), doble("b", "x")))  # dos apariciones: no es elegible
        anidado = lambda ts: json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "01", "timeStamp": ts}}]})  # noqa: E731
        self.assertFalse(self._igual_salvo_ts(anidado("a"), anidado("b")))        # timeStamp dentro de una feature: NO es de primer nivel
        al_final = lambda ts: '{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "01"}}], "timeStamp": "' + ts + '"}'  # noqa: E731
        self.assertTrue(self._igual_salvo_ts(al_final("a"), al_final("b")))       # tras las features también es de primer nivel

    def test_se_sube_la_primera_descarga_tal_cual_y_el_manifiesto_lo_anota(self):
        self.assertIn("Igual-Salvo-TimeStamp $f", CODIGO)
        self.assertIn("$sha = $a1", CODIGO)                                 # sha256 real de la primera descarga
        self.assertIn("comparacion_excluye", CODIGO)
        self.assertIn("regla_determinismo", CODIGO)
        self.assertIn("[string]::Equals($n[0], $n[1], [StringComparison]::Ordinal)", CODIGO)
        self.assertIn("Sha256-Texto $n[0]", CODIGO)
        self.assertNotIn("WriteAllBytes", CODIGO)                           # ningún fichero descargado se reescribe
        self.assertNotRegex(CODIGO, r"Set-Content|\bOut-File\b")

    def test_solo_bajar_no_toca_el_release_y_limite_exige_solo_bajar(self):
        self.assertIn("-Limite y -Provincia solo se usan con -SoloBajar", PS1)
        self.assertRegex(PS1, r"if \(-not \$SoloBajar\) \{\s*\$gh = Buscar-Gh")


if __name__ == "__main__":
    unittest.main()
