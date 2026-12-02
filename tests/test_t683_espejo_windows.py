# VERSIÓN: 1.0.0
# CAMBIOS: 1.0.0 (revisión de #1249: patrones de completitud probados contra respuestas simuladas; token sin CRLF, prueba de cabecera previa): fichero nuevo (T-683): comprobaciones estáticas del guion de Windows y su equivalencia con el del Mac (PowerShell no está en la nube: no se ejecuta aquí).
# ANTERIOR: ninguna (fichero nuevo)
"""T-683: espejo_windows.ps1 declara lo mismo que espejo_mac.sh (release, URL, assets, esquema del manifiesto) y respeta las reglas de Windows del propietario."""
import json
import re
import unittest
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "docs" / "ESTUDIOS" / "T683_ESPEJO_INE"
PS1 = (DIR / "espejo_windows.ps1").read_text(encoding="utf-8")
SH = (DIR / "espejo_mac.sh").read_text(encoding="utf-8")
CODIGO = re.sub(r"(?m)(^|\s)#[^\n]*", "", re.sub(r"(?s)<#.*?#>", "", PS1))  # sin la cabecera ni los comentarios
INDICE = json.loads((Path(__file__).resolve().parents[1] / "orchestracion" / "espejo_ine_ogc_secciones.json").read_text(encoding="utf-8"))


def constante_ps(nombre):
    return re.search(r"(?m)^\$" + nombre + r" = '([^']*)'", PS1).group(1)


def constante_sh(nombre):
    return re.search(r'(?m)^' + nombre + r'="([^"]*)"', SH).group(1)


class GuionWindows(unittest.TestCase):
    def test_mismas_constantes_que_el_del_mac_y_el_indice(self):
        for ps, sh in (("REPO", "REPO"), ("TAG", "TAG"), ("OGC", "OGC"), ("URL_PADRON", "URL_PADRON"), ("ASSET_PADRON", "ASSET_PADRON")):
            self.assertEqual(constante_ps(ps), constante_sh(sh), ps)
        self.assertEqual(constante_ps("TAG"), INDICE["release_tag"])
        self.assertEqual(constante_ps("ASSET_PADRON"), INDICE["piezas"][-1]["asset"])

    def test_url_de_reproduce_las_52_url_del_indice(self):
        plantilla = re.search(r'function Url-De\(\[string\]\$cpro\) \{\s*"([^"]*)"', PS1).group(1)
        for pieza in INDICE["piezas"][:52]:
            url = plantilla.replace("${OGC}", constante_ps("OGC")).replace("${cpro}", pieza["cpro"])
            self.assertEqual(url, pieza["url"])

    def test_assets_y_manifiesto_como_el_del_mac(self):
        self.assertIn('"secciones_2025_${cpro}.geojson"', PS1)
        self.assertIn("secciones_2025_$cpro.geojson", SH)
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
        self.assertRegex(CODIGO, r"if \(-not \$parcial\) \{\s*\$gz")  # el padrón no se baja en una pasada parcial

    # --- regla de determinismo: se decide sobre el JSON PARSEADO (sin regex ni texto): solo puede diferir la clave de primer nivel timeStamp ---
    def _fn_determinismo(self):
        return re.search(r"function Igual-Salvo-TimeStamp.*?\n}\n", CODIGO, re.S).group(0)

    def _igual_salvo_ts(self, a: str, b: str) -> bool:
        """Emula Igual-Salvo-TimeStamp: objetos parseados, ambas con timeStamp de primer nivel, quitada solo esa clave deben ser iguales (comparación ordenada, como el serializador)."""
        d1, d2 = json.loads(a), json.loads(b)
        if not (isinstance(d1, dict) and isinstance(d2, dict) and "timeStamp" in d1 and "timeStamp" in d2):
            return False
        d1.pop("timeStamp"); d2.pop("timeStamp")
        return json.dumps(d1) == json.dumps(d2)

    def test_la_regla_del_guion_usa_el_json_parseado_y_no_regex_ni_texto(self):
        fn = self._fn_determinismo()
        self.assertIn("DeserializeObject", fn)
        self.assertIn("$d1.Remove('timeStamp')", fn)
        self.assertIn("$d2.Remove('timeStamp')", fn)
        self.assertIn("ContainsKey('timeStamp')", fn)
        self.assertIn("[string]::Equals($s1, $s2, [StringComparison]::Ordinal)", fn)
        for prohibido in ("[regex]", "-replace", ".Replace(", "-match", "Substring", "ReadAllBytes"):
            self.assertNotIn(prohibido, fn, "la comparación no puede trabajar sobre el texto: " + prohibido)

    def test_solo_cambia_el_timestamp_de_primer_nivel_pasa_y_cualquier_otra_cosa_para(self):
        base = lambda ts, **kw: self._geojson("01", 3, timeStamp=ts, numberMatched=3, numberReturned=3, **kw)  # noqa: E731
        a, b = base("2026-12-02T17:31:15.699Z"), base("2026-12-02T17:31:20.032Z")
        self.assertNotEqual(a, b)
        self.assertTrue(self._igual_salvo_ts(a, b))                                  # el caso real de CPRO=01
        self.assertFalse(self._igual_salvo_ts(a, b.replace("0100100001", "0100100009", 1)))  # timeStamp y un dato de una feature
        self.assertFalse(self._igual_salvo_ts(a, base("2026-12-02T17:31:20.032Z", extra="x")))  # timeStamp y un campo más
        self.assertFalse(self._igual_salvo_ts(a, base("2026-12-02T17:31:20.032Z", links=[{"rel": "next"}])))  # timeStamp y links
        dos = json.loads(b); dos["features"].reverse()
        self.assertFalse(self._igual_salvo_ts(a, json.dumps(dos)))                   # timeStamp y otro orden de features
        sin = json.loads(b); sin.pop("timeStamp")
        self.assertFalse(self._igual_salvo_ts(a, json.dumps(sin)))                   # una de las dos sin timeStamp
        self.assertFalse(self._igual_salvo_ts(a, json.dumps([1, 2])))                # no es un objeto

    def test_un_timestamp_anidado_no_se_ignora(self):
        anidado = lambda raiz, interno: json.dumps({"type": "FeatureCollection", "timeStamp": raiz, "features": [{"type": "Feature", "properties": {"CPRO": "01", "timeStamp": interno}}]})  # noqa: E731
        self.assertTrue(self._igual_salvo_ts(anidado("a", "x"), anidado("b", "x")))   # cambia solo el de primer nivel
        self.assertFalse(self._igual_salvo_ts(anidado("a", "x"), anidado("a", "y")))  # cambia el anidado: es una diferencia real

    def test_se_sube_la_primera_descarga_tal_cual_y_el_manifiesto_anota_las_dos_huellas(self):
        self.assertIn("$cmp = Igual-Salvo-TimeStamp $f", CODIGO)
        self.assertIn("$sha = $a1", CODIGO)                                          # sha256 real de la primera descarga
        self.assertIn("comparacion_excluye", CODIGO)
        self.assertIn("sha256_normalizado_ps1_informativa", CODIGO)                  # huella de PowerShell, solo informativa
        self.assertIn("regla_determinismo", CODIGO)
        self.assertIn("espejo_ine_ogc.py indexar", CODIGO)                           # la canónica la calcula Python
        self.assertNotIn("WriteAllBytes", CODIGO)                                    # ningún fichero descargado se reescribe
        self.assertNotRegex(CODIGO, r"Set-Content|\bOut-File\b")

    def test_solo_bajar_no_toca_el_release_y_limite_exige_solo_bajar(self):
        self.assertIn("-Limite y -Provincia solo se usan con -SoloBajar", PS1)
        self.assertRegex(PS1, r"if \(-not \$SoloBajar\) \{\s*\$gh = Buscar-Gh")


if __name__ == "__main__":
    unittest.main()
