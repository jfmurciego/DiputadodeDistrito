<#
PROYECTO: Diputado de Distrito - T-683 (ii) - VERSION 1.1.2 - 2026-12-03 - ANTERIOR: legacy/docs/ESTUDIOS/T683_ESPEJO_INE/espejo_windows_v1.1.1_20261203.ps1
CAMBIOS 1.1.2 (re-revision de #1288): la provincia que se baja del INE para comparar con un asset ya subido sin MANIFIESTO se valida con Valida-Provincia (la misma comprobacion estricta) ANTES de compararla: una respuesta incompleta que subio una pasada cortada y que el INE sigue dando ya no se acepta.
CAMBIOS 1.1.1 (revision de #1288): un asset que ya esta en el release y NO tiene MANIFIESTO.json publicado ya no se salta sin mirar: una provincia se baja otra vez del INE y debe ser igual a la del release (o diferir solo en el valor del timeStamp), si no para con ASSET_SIN_MANIFIESTO_DISTINTO; el padron (dinamico, 1,6 GB) no se puede comparar y para con ASSET_SIN_MANIFIESTO_PADRON. Lo demas, igual que la 1.1.0 (solo se renombra una variable de Curl-Autenticado para que ningun nombre dependa de mayusculas).
CAMBIOS 1.1.0 (T-683c): -Edicion 2023|2024|2025 (por defecto 2025): release fuente-ine-ogc-secciones-<edicion>, coleccion Secciones_<edicion>, assets secciones_<edicion>_<cpro>.geojson y "edicion" en el MANIFIESTO; el padron 65034 solo se baja con 2025 y en una pasada completa. Una edicion fuera de las admitidas para antes de tocar nada (ValidateSet); la tabla territorio -> edicion (TABLA_TERRITORIO_EDICION.md) la comprueba un test contra el catalogo de procedencia. Lo demas, igual que la 1.0.0.
CAMBIOS 1.0.0 (regla de determinismo, decidida tras el diagnostico real de CPRO=01 (296 features iguales; solo difiere el timeStamp de primer nivel): dos descargas que difieren SOLO en el VALOR del campo de primer nivel timeStamp (una unica aparicion por fichero, fuera de las features) se dan por iguales si, sustituyendo ese valor por una constante, el resto es identico byte a byte (mismo sha256 de lo restante); se sube y se indexa la PRIMERA descarga tal cual, con su sha256 real, y el MANIFIESTO anota comparacion_excluye = timeStamp; cualquier otra diferencia sigue siendo NO_DETERMINISTA. NO_DETERMINISTA conserva los dos ficheros y escribe un diagnostico corto sin datos personales: numero de features de cada descarga, campos de primer nivel que difieren (sin features) y si las features ordenadas por CUSEC son identicas; -Provincia 01 repite solo esa provincia; el token va a curl.exe por la entrada estandar SIN salto de linea (System.Diagnostics.Process, ASCII, sin BOM): el pipe de PowerShell anade CRLF y no esta probado que curl lo corte; antes del lote se prueba la cabecera contra api.github.com/user y se para si no la acepta. Incluye la comprobacion de completitud pedida tras la prueba de nac08, que dio 18.568 bytes): una respuesta paginada (enlace rel=next) o con numberMatched/numberReturned distintos de las features recibidas para sin subir nada (ESPEJO_INCOMPLETO); si el servidor no da numberMatched, avisa.
CAMBIOS 1.0.0: fichero nuevo, el mismo comportamiento que espejo_mac.sh 1.0.1 para el Windows del propietario (PowerShell 5.1+): baja del INE las 52 respuestas OGC de secciones censales (dos veces
cada una, con comparacion de sha256) y el padron 65034 vivo (una sola vez, ~1,6 GB), escribe MANIFIESTO.json y lo sube al release fuente-ine-ogc-secciones-2025 por REST sin sobrescribir.
MOTIVO: el INE corta la conexion a los runners y a la nube; el espejo con huella lo lee la adquisicion (herramientas/adquirir_fuentes_oficiales.py 1.5.0).
Necesita: curl.exe (viene con Windows 10 1803+; se llama explicitamente, nunca el alias de Invoke-WebRequest) y gh (GitHub CLI) con sesion iniciada y permiso de escritura en el repositorio. No usa WSL, no usa el
repositorio local, no instala nada. El token de gh no se imprime, no se guarda en disco ni queda en el historial: pasa a curl.exe por la entrada estandar (-H @-), sin salto de linea final, no por los argumentos; antes de bajar nada se comprueba contra api.github.com/user.
Se puede repetir sin estropear nada: lo que ya esta en el release se salta (y se compara con el MANIFIESTO.json publicado: si no es lo mismo, para); nunca sobrescribe.
Espacio: ~2 GB libres en la carpeta de trabajo (C:\ddd-espejo-ine; se puede borrar al terminar).
EDICIONES: una pasada por edicion (-Edicion 2023, -Edicion 2024; la 2025 ya esta). Cada edicion tiene su release y se sube sin sobrescribir.
USO (PowerShell del propietario, con su frase que autoriza crear el release y subir):
  1) Bajar el guion:   irm https://raw.githubusercontent.com/jfmurciego/DiputadodeDistrito/main/docs/ESTUDIOS/T683_ESPEJO_INE/espejo_windows.ps1 -OutFile espejo_windows.ps1
  2) Prueba sin subir: powershell -ExecutionPolicy Bypass -File .\espejo_windows.ps1 -Limite 1 -SoloBajar     (baja y valida la primera provincia; no toca el release)
     Repetir solo una provincia: powershell -ExecutionPolicy Bypass -File .\espejo_windows.ps1 -Provincia 01 -SoloBajar
     Si da NO_DETERMINISTA, pega en el chat el bloque DIAGNOSTICO (tambien queda en C:\ddd-espejo-ine\nuevo\diagnostico_NO_DETERMINISTA_01.txt) y NO borres los dos ficheros de esa carpeta.
  3) Lote completo:    powershell -ExecutionPolicy Bypass -File .\espejo_windows.ps1                          (20-40 min; el padron son ~1,6 GB)
  4) Pega en el chat el bloque entre "RESUMEN PARA PEGAR EN EL CHAT" y "FIN" (una linea por pieza: cpro, asset, sha256, bytes; y la del padron con contenido_sha256).
Si falla, el mensaje empieza por ERROR y se puede repetir el mismo comando. Sale con codigo 1 si algo falla.
NOTA de version: la validacion de cada provincia es heuristica (llaves, corchetes, FeatureCollection, CPRO); la estricta (json.loads) la repite `espejo_ine_ogc.py indexar` antes de fijar el indice.
Ficheros ASCII (PowerShell 5.1 sin BOM los lee como ANSI).
#>
[CmdletBinding()]
param(
    [ValidateSet(2023, 2024, 2025)][int]$Edicion = 2025,   # edicion del seccionado del INE; una pasada por edicion
    [string]$Trabajo = 'C:\ddd-espejo-ine',
    [switch]$SoloBajar,   # baja y valida, escribe MANIFIESTO.json, NO toca el release
    [int]$Limite = 0,     # procesa solo las N primeras provincias y no el padron (0 = todo); solo con -SoloBajar
    [string[]]$Provincia = @()   # procesa solo esas provincias (p. ej. -Provincia 01 o -Provincia 01,08) y no el padron; solo con -SoloBajar
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$REPO = 'jfmurciego/DiputadodeDistrito'
$TAG = "fuente-ine-ogc-secciones-$Edicion"
$OGC = "https://www.ine.es/geoserver/ogc/features/v1/collections/WMS_INE_SECCIONES_G01%3ASecciones_${Edicion}/items"
$URL_PADRON = 'https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv'
$ASSET_PADRON = 'padron_65034.csv.gz'
$UA = 'DiputadoDeDistrito/2.1 (+espejo INE)'

$LATIN1 = [Text.Encoding]::GetEncoding(28591)   # ISO-8859-1: 1 byte = 1 caracter, ida y vuelta sin perdidas

function Sha256-Texto([string]$t) {
    $sha = [Security.Cryptography.SHA256]::Create()
    (($sha.ComputeHash($LATIN1.GetBytes($t)) | ForEach-Object { $_.ToString('x2') }) -join '')
}

# Regla de determinismo (estricta, sin normalizacion general): dos descargas son iguales si difieren SOLO en el valor del campo de primer nivel timeStamp.
# Una unica aparicion de "timeStamp" por fichero, y fuera de toda feature (profundidad de llaves 1 y de corchetes 0 en ese punto); sustituido su valor por una constante, el
# resto debe ser identico byte a byte y con el mismo sha256. Cualquier otra diferencia, $false (NO_DETERMINISTA).
function Igual-Salvo-TimeStamp([string]$f1, [string]$f2) {
    $t1 = $LATIN1.GetString([IO.File]::ReadAllBytes($f1)); $t2 = $LATIN1.GetString([IO.File]::ReadAllBytes($f2))
    $re = '("timeStamp"\s*:\s*")([^"]*)(")'
    $n = @()
    foreach ($t in @($t1, $t2)) {
        if ([regex]::Matches($t, '"timeStamp"').Count -ne 1) { return $false }
        $m = [regex]::Match($t, $re)
        if (-not $m.Success) { return $false }
        $pre = $t.Substring(0, $m.Groups[2].Index)
        $llaves = ($pre.Length - $pre.Replace('{', '').Length) - ($pre.Length - $pre.Replace('}', '').Length)
        $corchetes = ($pre.Length - $pre.Replace('[', '').Length) - ($pre.Length - $pre.Replace(']', '').Length)
        if ($llaves -ne 1 -or $corchetes -ne 0) { return $false }
        $n += $t.Remove($m.Groups[2].Index, $m.Groups[2].Length).Insert($m.Groups[2].Index, 'TIMESTAMP_NORMALIZADO')
    }
    if (-not [string]::Equals($n[0], $n[1], [StringComparison]::Ordinal)) { return $false }
    return ((Sha256-Texto $n[0]) -eq (Sha256-Texto $n[1]))
}

function Url-De([string]$cpro) {
    "${OGC}?f=application%2Fgeo%2Bjson&filter=CPRO%3D%27${cpro}%27&filter-lang=cql2-text&limit=10000"
}

function Sha256Hex([string]$ruta) { (Get-FileHash -Algorithm SHA256 -LiteralPath $ruta).Hash.ToLower() }

# Los comandos nativos no se ejecutan con $ErrorActionPreference='Stop' (en PS 5.1 el stderr de un nativo seria una excepcion): se envuelven, se captura codigo y salida.
function Invoke-Nativo([string]$Exe, [string[]]$Argumentos, $Entrada = $null) {
    $ErrorActionPreference = 'Continue'
    if ($null -ne $Entrada) { $salida = $Entrada | & $Exe @Argumentos 2>&1 } else { $salida = & $Exe @Argumentos 2>&1 }
    $codigo = $LASTEXITCODE
    [pscustomobject]@{ Codigo = $codigo; Salida = (($salida | ForEach-Object { "$_" }) -join "`n") }
}

# curl.exe con reintentos y espera creciente; $true si baja
function Bajar-Url([string]$url, [string]$destino, [int]$maxSeg) {
    for ($i = 1; $i -le 6; $i++) {
        Remove-Item -LiteralPath $destino -Force -ErrorAction SilentlyContinue
        $r = Invoke-Nativo 'curl.exe' @('-fsS', '--max-time', "$maxSeg", '-A', $UA, '-o', $destino, $url)
        if ($r.Codigo -eq 0) { return $true }
        Write-Host "  intento $i de 6 fallido (curl.exe $($r.Codigo)); espero $($i * 10) s"
        Start-Sleep -Seconds ($i * 10)
    }
    return $false
}

# Respuesta OGC valida (heuristica, igual que el guion del Mac): un solo objeto JSON completo, FeatureCollection con al menos una Feature y todas las CPRO iguales a la pedida.
# Devuelve $null si vale o el motivo si no.
function Valida-Provincia([string]$ruta, [string]$cpro) {
    $t = [IO.File]::ReadAllText($ruta, [Text.Encoding]::UTF8).Trim()
    if ($t.Length -eq 0 -or $t[0] -ne '{' -or $t[$t.Length - 1] -ne '}') { return 'no empieza por { y acaba en } (XML, texto o cortado)' }
    $a = $t.Length - $t.Replace('{', '').Length; $b = $t.Length - $t.Replace('}', '').Length
    if ($a -ne $b) { return "llaves sin cerrar ($a abiertas, $b cerradas): JSON cortado" }
    $a = $t.Length - $t.Replace('[', '').Length; $b = $t.Length - $t.Replace(']', '').Length
    if ($a -ne $b) { return "corchetes sin cerrar ($a abiertos, $b cerrados): JSON cortado" }
    if (-not [regex]::IsMatch($t, '"type"\s*:\s*"FeatureCollection"')) { return 'no es un FeatureCollection' }
    $feats = [regex]::Matches($t, '"type"\s*:\s*"Feature"').Count
    if ($feats -eq 0) { return 'FeatureCollection sin ninguna Feature' }
    # completitud (ESPEJO_INCOMPLETO): la adquisicion pide limit=10000 y lee una sola pagina; una respuesta paginada o cortada por el servidor dejaria secciones fuera sin avisar
    if ([regex]::IsMatch($t, '"rel"\s*:\s*"next"')) { return "ESPEJO_INCOMPLETO: la respuesta esta paginada (enlace rel=next) y solo trae $feats features" }
    $mm = [regex]::Match($t, '"numberMatched"\s*:\s*(\d+)')
    if ($mm.Success -and [long]$mm.Groups[1].Value -ne $feats) { return "ESPEJO_INCOMPLETO: numberMatched=$($mm.Groups[1].Value) y llegaron $feats features" }
    $mr = [regex]::Match($t, '"numberReturned"\s*:\s*(\d+)')
    if ($mr.Success -and [long]$mr.Groups[1].Value -ne $feats) { return "ESPEJO_INCOMPLETO: numberReturned=$($mr.Groups[1].Value) y llegaron $feats features" }
    if (-not $mm.Success) { Write-Host "  AVISO CPRO=${cpro}: el servidor no da numberMatched; no se puede comprobar que esten todas las features ($feats recibidas, $([IO.FileInfo]::new($ruta).Length) bytes)" }
    $cps = @([regex]::Matches($t, '"CPRO"\s*:\s*"?(\d+)') | ForEach-Object { $_.Groups[1].Value.TrimStart('0') } | Sort-Object -Unique)
    if ($cps.Count -ne 1 -or $cps[0] -ne $cpro.TrimStart('0')) { return "las features traen CPRO distintas de $cpro (halladas: $($cps -join ','))" }
    return $null
}

function Gzip-Fichero([string]$origen, [string]$destino) {
    $in = [IO.File]::OpenRead($origen); $out = [IO.File]::Create($destino)
    try {
        $g = New-Object IO.Compression.GzipStream($out, [IO.Compression.CompressionLevel]::Optimal)
        try { $in.CopyTo($g, 1048576) } finally { $g.Dispose() }
    } finally { $out.Dispose(); $in.Dispose() }
}

# sha256 y bytes del contenido de un gzip (sin dejarlo descomprimido en disco)
function Sha256-Gunzip([string]$gz) {
    $sha = [Security.Cryptography.SHA256]::Create(); $fs = [IO.File]::OpenRead($gz)
    try {
        $g = New-Object IO.Compression.GzipStream($fs, [IO.Compression.CompressionMode]::Decompress)
        $buf = New-Object byte[] 1048576; $n = 0L
        while (($k = $g.Read($buf, 0, $buf.Length)) -gt 0) { [void]$sha.TransformBlock($buf, 0, $k, $null, 0); $n += $k }
        [void]$sha.TransformFinalBlock($buf, 0, 0); $g.Dispose()
        [pscustomobject]@{ Sha = (($sha.Hash | ForEach-Object { $_.ToString('x2') }) -join ''); Bytes = $n }
    } finally { $fs.Dispose() }
}

function Contra-Manifiesto([string]$asset, [string]$sha) {
    if ($null -eq $script:Publicado) { return }
    if ($script:Publicado[$asset] -ne $sha) {
        throw "ASSET_DISTINTO_DEL_MANIFIESTO ${asset}: la huella $sha no es la que declara el MANIFIESTO.json publicado; no se toca nada"
    }
}

# curl.exe con el token por la entrada estandar (-H @-) SIN salto de linea final: se usa System.Diagnostics.Process y un StreamWriter ASCII (sin BOM), porque el pipe de PowerShell 5.1
# anade CRLF y .NET anade BOM con UTF-8. El token no va en los argumentos (visibles en la lista de procesos) ni en disco.
function Curl-Autenticado([string]$lineaCurl) {
    $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = (Get-Command curl.exe -CommandType Application | Select-Object -First 1).Source
    $psi.Arguments = $lineaCurl
    $psi.UseShellExecute = $false
    $psi.RedirectStandardInput = $true; $psi.RedirectStandardError = $true; $psi.RedirectStandardOutput = $true
    $psi.CreateNoWindow = $true
    $p = [Diagnostics.Process]::Start($psi)
    $sw = New-Object IO.StreamWriter($p.StandardInput.BaseStream, (New-Object Text.ASCIIEncoding))
    $sw.Write("Authorization: Bearer $($script:Token)")
    $sw.Flush(); $sw.Close()
    $err = $p.StandardError.ReadToEnd()
    $null = $p.StandardOutput.ReadToEnd()
    $p.WaitForExit()
    [pscustomobject]@{ Codigo = $p.ExitCode; Salida = $err }
}

function Subir([string]$fichero, [string]$nombre, [string]$tipo) {
    $r = Curl-Autenticado ('-fsS -X POST -o NUL -H @- -H "Accept: application/vnd.github+json" -H "Content-Type: ' + $tipo + '" --data-binary "@' + $fichero + '" "https://uploads.github.com/repos/' + $REPO + '/releases/' + $script:Rel + '/assets?name=' + $nombre + '"')
    if ($r.Codigo -ne 0) { throw "no pude subir $nombre (curl.exe $($r.Codigo)): $($r.Salida)" }
    Write-Host "subido $nombre"
}

# NO_DETERMINISTA: diagnostico corto (sin geometrias ni datos personales). Si no se puede interpretar el JSON, lo dice y sigue: los dos ficheros quedan en disco.
function Corto([string]$t) { if ($t.Length -gt 110) { $t.Substring(0, 107) + '...' } else { $t } }
function Diagnostico-NoDeterminista([string]$f1, [string]$f2, [string]$cpro, [string]$sha1, [string]$sha2, [string]$carpeta) {
    $l = New-Object System.Collections.ArrayList
    [void]$l.Add("DIAGNOSTICO NO_DETERMINISTA CPRO=${cpro}")
    [void]$l.Add("  sha256: $sha1 / $sha2")
    [void]$l.Add("  bytes: $((Get-Item -LiteralPath $f1).Length) / $((Get-Item -LiteralPath $f2).Length)")
    try {
        Add-Type -AssemblyName System.Web.Extensions
        $js = New-Object System.Web.Script.Serialization.JavaScriptSerializer
        $js.MaxJsonLength = [int]::MaxValue; $js.RecursionLimit = 1000
        $d1 = $js.DeserializeObject([IO.File]::ReadAllText($f1, [Text.Encoding]::UTF8))
        $d2 = $js.DeserializeObject([IO.File]::ReadAllText($f2, [Text.Encoding]::UTF8))
        $x1 = @($d1['features']); $x2 = @($d2['features'])
        # (c) numero de features de cada descarga
        [void]$l.Add("  (c) features: descarga1=$($x1.Count) descarga2=$($x2.Count)")
        # (a) campos de primer nivel que difieren, excluyendo features
        $claves = @(@($d1.Keys) + @($d2.Keys) | Where-Object { $_ -ne 'features' } | Sort-Object -Unique)
        $difieren = @()
        foreach ($k in $claves) {
            $t1 = if ($d1.ContainsKey($k)) { $js.Serialize($d1[$k]) } else { '(no existe)' }
            $t2 = if ($d2.ContainsKey($k)) { $js.Serialize($d2[$k]) } else { '(no existe)' }
            if ($t1 -ne $t2) { $difieren += $k; [void]$l.Add("      $k : $(Corto $t1) / $(Corto $t2)") }
        }
        [void]$l.Add("  (a) campos de primer nivel que difieren (sin features): $(if ($difieren.Count) { $difieren -join ', ' } else { 'ninguno' })")
        # (b) features ordenadas por CUSEC (o id): identicas?
        $idDe = { param($f) $p = $f['properties']; if ($p -and $p.ContainsKey('CUSEC')) { [string]$p['CUSEC'] } elseif ($f.ContainsKey('id')) { [string]$f['id'] } else { '' } }
        $o1 = @($x1 | Sort-Object -Property @{ Expression = { & $idDe $_ } })
        $o2 = @($x2 | Sort-Object -Property @{ Expression = { & $idDe $_ } })
        $ids1 = @($o1 | ForEach-Object { & $idDe $_ }); $ids2 = @($o2 | ForEach-Object { & $idDe $_ })
        if (($ids1 -join ',') -ne ($ids2 -join ',')) {
            [void]$l.Add("  (b) las features NO tienen los mismos identificadores (descarga1 solo: $(@($ids1 | Where-Object { $ids2 -notcontains $_ }).Count); descarga2 solo: $(@($ids2 | Where-Object { $ids1 -notcontains $_ }).Count))")
        } else {
            $malas = @()
            for ($i = 0; $i -lt $o1.Count; $i++) { if ($js.Serialize($o1[$i]) -ne $js.Serialize($o2[$i])) { $malas += $i } }
            if ($malas.Count -eq 0) {
                [void]$l.Add("  (b) las features, ordenadas por CUSEC, son IDENTICAS: solo cambia el orden o los campos de primer nivel")
            } else {
                [void]$l.Add("  (b) las features ordenadas por CUSEC NO son identicas: difieren $($malas.Count) de $($o1.Count)")
                foreach ($i in ($malas | Select-Object -First 3)) {
                    $nombres = @()
                    foreach ($k in @(@($o1[$i].Keys) + @($o2[$i].Keys) | Sort-Object -Unique)) {
                        if ($js.Serialize($o1[$i][$k]) -ne $js.Serialize($o2[$i][$k])) { $nombres += $k }
                    }
                    [void]$l.Add("      ejemplo CUSEC=$($ids1[$i]): difieren los campos $($nombres -join ', ')")
                }
            }
        }
    } catch {
        [void]$l.Add("  diagnostico detallado no disponible: $($_.Exception.GetType().Name): $($_.Exception.Message)")
    }
    $texto = $l -join "`n"
    [IO.File]::WriteAllText((Join-Path $carpeta "diagnostico_NO_DETERMINISTA_${cpro}.txt"), $texto + "`n", (New-Object Text.UTF8Encoding($false)))
    Write-Host ''
    Write-Host $texto
    Write-Host ''
}

function Buscar-Gh {
    $c = Get-Command gh -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { return $c.Source }
    foreach ($p in @("$env:ProgramFiles\GitHub CLI\gh.exe", "$env:LOCALAPPDATA\Programs\GitHub CLI\gh.exe", "$env:USERPROFILE\.local\bin\gh.exe")) {
        if (Test-Path -LiteralPath $p) { return $p }
    }
    return $null
}

try {
    if (($Limite -gt 0 -or $Provincia.Count -gt 0) -and -not $SoloBajar) { throw 'ERROR: -Limite y -Provincia solo se usan con -SoloBajar (una subida parcial dejaria el release incompleto).' }
    if (-not (Get-Command curl.exe -CommandType Application -ErrorAction SilentlyContinue)) { throw 'ERROR: no encuentro curl.exe (Windows 10 1803 o posterior).' }
    $Trabajo = [IO.Path]::GetFullPath($Trabajo)
    $nuevo = Join-Path $Trabajo 'nuevo'
    New-Item -ItemType Directory -Force -Path $nuevo | Out-Null

    $script:Rel = $null; $script:Token = $null; $script:Publicado = $null
    $existentes = @{}      # nombre -> objeto asset del release
    $gh = $null
    if (-not $SoloBajar) {
        $gh = Buscar-Gh
        if (-not $gh) { throw 'ERROR: no encuentro gh (GitHub CLI).' }
        if ((Invoke-Nativo $gh @('auth', 'status')).Codigo -ne 0) { throw "ERROR: gh no tiene sesion: ejecuta 'gh auth login'." }
        $push = (Invoke-Nativo $gh @('api', "repos/$REPO", '--jq', '.permissions.push')).Salida.Trim()
        if ($push -ne 'true') { throw "ERROR: gh no tiene permiso de escritura en $REPO (permissions.push=$push)." }
        $script:Token = (Invoke-Nativo $gh @('auth', 'token')).Salida.Trim()
        if (-not $script:Token) { throw 'ERROR: gh no devolvio token.' }
        # prueba de la cabecera de autenticacion ANTES de bajar nada: GET /user da 401 si curl.exe no acepta la cabecera leida de la entrada estandar
        $r = Curl-Autenticado '-fsS -o NUL -H @- -H "Accept: application/vnd.github+json" https://api.github.com/user'
        if ($r.Codigo -ne 0) { throw "ERROR: curl.exe no logra autenticarse con el token de gh contra api.github.com/user (codigo $($r.Codigo)): $($r.Salida)" }
        Write-Host 'Cabecera de autenticacion comprobada (api.github.com/user).'

        $r = Invoke-Nativo $gh @('api', "repos/$REPO/releases/tags/$TAG")
        if ($r.Codigo -ne 0) {
            Write-Host "Creando el release $TAG"
            $r = Invoke-Nativo $gh @('api', '-X', 'POST', "repos/$REPO/releases", '-f', "tag_name=$TAG", '-f', "name=$TAG", '-f', 'target_commitish=main',
                '-f', "body=Espejo de fuentes del INE (secciones censales $Edicion por provincia; el padron 65034 solo en 2025); huellas en orchestracion/espejo_ine_ogc_secciones.json (T-683).")
            if ($r.Codigo -ne 0) { throw "ERROR: no pude crear el release: $($r.Salida)" }
        }
        $release = $r.Salida | ConvertFrom-Json
        $script:Rel = $release.id
        # lista fresca de assets (sin --jq: en PS 5.1 las comillas dentro de un argumento nativo se pierden)
        $r = Invoke-Nativo $gh @('api', "repos/$REPO/releases/$($script:Rel)")
        if ($r.Codigo -ne 0) { throw "ERROR: no pude leer los assets del release $TAG; no sigo con una lista vacia (repetir el guion)." }
        foreach ($a in @(($r.Salida | ConvertFrom-Json).assets)) { $existentes[[string]$a.name] = $a }

        # si el release ya tiene MANIFIESTO.json (pasada anterior completa), cada asset publicado o nuevo debe tener la huella que declara
        if ($existentes.ContainsKey('MANIFIESTO.json')) {
            $pub = Join-Path $nuevo 'publicado.json'
            if (-not (Bajar-Url ($existentes['MANIFIESTO.json'].browser_download_url) $pub 300)) { throw 'ERROR: no pude leer MANIFIESTO.json del release.' }
            $script:Publicado = @{}
            foreach ($p in @((Get-Content -LiteralPath $pub -Raw -Encoding UTF8 | ConvertFrom-Json).piezas)) { $script:Publicado[[string]$p.asset] = [string]$p.sha256 }
        }
    }

    # huella y bytes de un asset que ya esta en el release (si la API no da digest, se baja y se mide)
    function Del-Release([string]$nombre) {
        $a = $existentes[$nombre]
        $dig = if ($a.PSObject.Properties['digest'] -and $a.digest) { ([string]$a.digest) -replace '^sha256:', '' } else { '' }
        if (-not $dig) {
            $tmp = Join-Path $nuevo '_comprobar'
            if (-not (Bajar-Url ($a.browser_download_url) $tmp 600)) { throw "ERROR: no pude leer $nombre del release" }
            $dig = Sha256Hex $tmp
            Remove-Item -LiteralPath $tmp -Force
        }
        Contra-Manifiesto $nombre $dig
        [pscustomobject]@{ Sha = $dig; Bytes = [long]$a.size }
    }

    $piezas = New-Object System.Collections.ArrayList
    $pendientes = New-Object System.Collections.ArrayList

    # ---- 1/3 provincias: dos descargas iguales
    $lista = if ($Provincia.Count -gt 0) { @($Provincia | ForEach-Object { '{0:D2}' -f [int]$_ }) } elseif ($Limite -gt 0) { @(1..$Limite | ForEach-Object { '{0:D2}' -f $_ }) } else { @(1..52 | ForEach-Object { '{0:D2}' -f $_ }) }
    $parcial = ($Limite -gt 0 -or $Provincia.Count -gt 0)
    $conPadron = ($Edicion -eq 2025) -and (-not $parcial)   # el padron vivo solo va con la edicion 2025 y en una pasada completa
    foreach ($cpro in $lista) {
        $asset = "secciones_${Edicion}_${cpro}.geojson"
        $url = Url-De $cpro
        $f = Join-Path $nuevo $asset
        if ($existentes.ContainsKey($asset)) {
            $d = Del-Release $asset
            if ($null -eq $script:Publicado) {
                # sin MANIFIESTO publicado no hay con que comparar el asset ya subido: se baja otra vez del INE y debe ser igual (o diferir solo en el timeStamp)
                $vivo = Join-Path $nuevo '_vivo'; $delRelease = Join-Path $nuevo '_release'
                if (-not (Bajar-Url $url $vivo 600)) { throw "ERROR: CPRO=${cpro}: no se pudo bajar del INE para comparar con el release" }
                $motivoVivo = Valida-Provincia $vivo $cpro
                if ($motivoVivo) { throw "ERROR: ESPEJO_NO_VALIDO CPRO=${cpro}: $motivoVivo; lo que da el INE no sirve para dar por bueno el asset ya subido ($asset); no se toca nada" }
                if (-not (Bajar-Url ($existentes[$asset].browser_download_url) $delRelease 600)) { throw "ERROR: no pude leer $asset del release" }
                if ((Sha256Hex $vivo) -ne (Sha256Hex $delRelease) -and -not (Igual-Salvo-TimeStamp $vivo $delRelease)) {
                    throw "ERROR: ASSET_SIN_MANIFIESTO_DISTINTO ${asset}: el release no tiene MANIFIESTO.json y el asset publicado no coincide con lo que da ahora el INE (ni siquiera salvo el timeStamp); no se toca nada. Ficheros en $nuevo (_vivo y _release)"
                }
                Remove-Item -LiteralPath $vivo, $delRelease -Force
            }
            Write-Host "${cpro} ya estaba en el release"
            $sha = $d.Sha; $bytes = $d.Bytes; $excluyeTs = $false
        } else {
            if (-not (Bajar-Url $url $f 600)) { throw "ERROR: CPRO=${cpro}: no se pudo bajar del INE" }
            if (-not (Bajar-Url $url "${f}.2" 600)) { throw "ERROR: CPRO=${cpro}: no se pudo bajar del INE (2.a vez)" }
            $a1 = Sha256Hex $f; $a2 = Sha256Hex "${f}.2"
            $excluyeTs = $false
            if ($a1 -ne $a2 -and (Igual-Salvo-TimeStamp $f "${f}.2")) {
                # difieren SOLO en el valor de timeStamp: se usa la primera descarga tal cual, con su sha256 real
                $excluyeTs = $true
                Write-Host "  ${cpro}: las dos descargas difieren SOLO en el valor de timeStamp (comprobado byte a byte); se usa la primera tal cual"
            } elseif ($a1 -ne $a2) {
                # se CONSERVAN los dos ficheros y se explica en que difieren (sin features completas ni datos personales)
                Diagnostico-NoDeterminista $f "${f}.2" $cpro $a1 $a2 $nuevo
                throw "ERROR: NO_DETERMINISTA CPRO=${cpro}: dos peticiones seguidas dan bytes distintos ($a1 / $a2); no se sube nada de esa pieza. Ficheros conservados: $f y ${f}.2"
            }
            $motivo = Valida-Provincia $f $cpro
            if ($motivo) { throw "ERROR: ESPEJO_NO_VALIDO CPRO=${cpro}: $motivo; no se sube nada" }
            Contra-Manifiesto $asset $a1
            Remove-Item -LiteralPath "${f}.2" -Force
            $sha = $a1; $bytes = (Get-Item -LiteralPath $f).Length
            [void]$pendientes.Add($asset)
            Write-Host "${cpro} $sha"
        }
        $pieza = [ordered]@{ cpro = $cpro; asset = $asset; url = $url; sha256 = $sha; bytes = [long]$bytes }
        if ($excluyeTs) { $pieza['comparacion_excluye'] = 'timeStamp' }
        [void]$piezas.Add($pieza)
    }

    # ---- 2/3 padron vivo (una sola bajada: dinamico y de ~1,6 GB; se guarda en gzip)
    $padronPieza = $null
    if ($conPadron) {
        $gz = Join-Path $nuevo $ASSET_PADRON
        if ($existentes.ContainsKey($ASSET_PADRON)) {
            $d = Del-Release $ASSET_PADRON
            if ($null -eq $script:Publicado) { throw 'ERROR: ASSET_SIN_MANIFIESTO_PADRON: el padron ya esta en el release pero no hay MANIFIESTO.json publicado y el padron (dinamico, 1,6 GB) no se puede comparar; no se toca nada. Si la pasada anterior se corto al subir el manifiesto, decide el propietario: borrar ese asset del release y repetir' }
            if (-not (Bajar-Url ($existentes[$ASSET_PADRON].browser_download_url) $gz 3600)) { throw 'ERROR: no pude leer el padron del release' }
            $c = Sha256-Gunzip $gz
            Write-Host 'padron ya estaba en el release'
            $shaGz = $d.Sha; $bytesGz = $d.Bytes
        } else {
            $crudo = Join-Path $nuevo '_crudo'
            Write-Host 'Bajando el padron 65034 (~1,6 GB; tarda)'
            if (-not (Bajar-Url $URL_PADRON $crudo 7200)) { throw 'ERROR: no se pudo bajar el padron del INE' }
            $fs = [IO.File]::OpenRead($crudo)
            try { $buf = New-Object byte[] 200; $k = $fs.Read($buf, 0, 200) } finally { $fs.Dispose() }
            $cabecera = [Text.Encoding]::UTF8.GetString($buf, 0, $k).ToLower()
            if ($cabecera -match 'doctype|<html') { throw 'ERROR: ESPEJO_ES_HTML padron: el INE devolvio una pagina, no datos' }
            Gzip-Fichero $crudo $gz
            Remove-Item -LiteralPath $crudo -Force
            $c = Sha256-Gunzip $gz
            $shaGz = Sha256Hex $gz; $bytesGz = (Get-Item -LiteralPath $gz).Length
            Contra-Manifiesto $ASSET_PADRON $shaGz
            [void]$pendientes.Add($ASSET_PADRON)
        }
        $padronPieza = [ordered]@{ cpro = 'padron'; asset = $ASSET_PADRON; url = $URL_PADRON; compresion = 'gzip'; sha256 = $shaGz; bytes = [long]$bytesGz; contenido_sha256 = $c.Sha; contenido_bytes = [long]$c.Bytes }
        [void]$piezas.Add($padronPieza)
    }

    # ---- MANIFIESTO
    $manifiesto = [ordered]@{ edicion = $Edicion; regla_determinismo = 'sha256 igual en dos descargas, o difieren SOLO en el valor del campo de primer nivel timeStamp (resto identico byte a byte); se sube la primera descarga tal cual'; descargado_en = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'); piezas = @($piezas) }
    $json = $manifiesto | ConvertTo-Json -Depth 5
    $fm = Join-Path $nuevo 'MANIFIESTO.json'
    [IO.File]::WriteAllText($fm, $json + "`n", (New-Object Text.UTF8Encoding($false)))

    # ---- 3/3 subida (sin sobrescribir)
    if ($SoloBajar) {
        Write-Host "SoloBajar: no se toca el release. Ficheros y MANIFIESTO.json en $nuevo"
    } else {
        foreach ($asset in $pendientes) {
            $tipo = if ($asset.EndsWith('.gz')) { 'application/gzip' } else { 'application/geo+json' }
            Subir (Join-Path $nuevo $asset) $asset $tipo
        }
        if ($existentes.ContainsKey('MANIFIESTO.json')) {
            Write-Host "MANIFIESTO.json ya estaba en el release: no se sobrescribe (el de esta pasada queda en $fm)"
        } else {
            Subir $fm 'MANIFIESTO.json' 'application/json'
        }
    }

    # ---- resumen para pegar en el chat
    Write-Host ''
    Write-Host "== RESUMEN PARA PEGAR EN EL CHAT: release $TAG (cpro asset sha256 bytes) =="
    foreach ($p in $piezas) { Write-Host "$($p.cpro) $($p.asset) $($p.sha256) $($p.bytes)" }
    if ($padronPieza) { Write-Host "padron contenido_sha256=$($padronPieza.contenido_sha256) contenido_bytes=$($padronPieza.contenido_bytes)" }
    Write-Host "ficheros subidos en esta pasada: $($pendientes.Count)"
    Write-Host '== FIN =='
    exit 0
} catch {
    # tipo, mensaje, linea y pila: nunca vacio
    Write-Host ''
    Write-Host "ERROR ($($_.Exception.GetType().FullName)): $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "En: $($_.InvocationInfo.PositionMessage)"
    Write-Host $_.ScriptStackTrace
    exit 1
}
