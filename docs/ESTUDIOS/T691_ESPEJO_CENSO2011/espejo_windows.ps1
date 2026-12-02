<#
PROYECTO: Diputado de Distrito - T-691 - VERSION 1.0.0 - 2026-12-02 - ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo, el mismo comportamiento que espejo_mac.sh 1.0.0 para el Windows del propietario (PowerShell 5.1+): baja del INE las dos piezas del Censo 2011 que faltan en el indice de fuentes
(indicadores por seccion censal y cartografia), DOS veces cada una y compara; si las dos descargas difieren CONSERVA las dos y escribe un diagnostico (no se normaliza nada); compara sha256 y bytes con el
indice; sube al release fuente-ine-censo2011-2011 por REST sin sobrescribir y deja MANIFIESTO.json (solo con las dos piezas). Los valores esperados de abajo son los de orchestracion/fuentes_r2.json (un test lo comprueba).
MOTIVO: el INE corta la conexion a los runners y a la nube; P76 (herramientas/subir_fuentes_r2.py) toma las piezas de este release y para si su huella no es la del indice (D-198).
Necesita: curl.exe (viene con Windows 10 1803+; se llama explicitamente, nunca el alias de Invoke-WebRequest) y, sin -SoloBajar, gh (GitHub CLI) con sesion iniciada y permiso de escritura. No usa WSL ni el repositorio local.
El token de gh no se imprime, no se guarda en disco y no va en los argumentos: pasa a curl.exe por la entrada estandar (-H @-), sin salto de linea final (System.Diagnostics.Process, ASCII, sin BOM); antes se prueba contra api.github.com/user.
Se puede repetir sin estropear nada: lo que ya esta en el release se salta (si su huella no es la del indice, para); nunca sobrescribe.
USO (PowerShell del propietario, con su frase que autoriza crear el release y subir):
  1) Bajar el guion:   irm https://raw.githubusercontent.com/jfmurciego/DiputadodeDistrito/main/docs/ESTUDIOS/T691_ESPEJO_CENSO2011/espejo_windows.ps1 -OutFile espejo_windows.ps1
  2) Prueba sin subir: powershell -ExecutionPolicy Bypass -File .\espejo_windows.ps1 -SoloBajar
  3) Subir:            powershell -ExecutionPolicy Bypass -File .\espejo_windows.ps1
  Repetir una pieza:   powershell -ExecutionPolicy Bypass -File .\espejo_windows.ps1 -Pieza cartografia   (nombres: indicadores, cartografia)
  4) Pega en el chat el bloque entre "RESUMEN PARA PEGAR EN EL CHAT" y "FIN". Si da NO_DETERMINISTA o HUELLA_DISTINTA_DEL_INDICE, pega el bloque DIAGNOSTICO y NO borres C:\ddd-espejo-censo2011\nuevo.
Si falla, el mensaje empieza por ERROR y se puede repetir el mismo comando. Sale con codigo 1 si algo falla. Espacio: ~200 MB libres. Ficheros ASCII (PowerShell 5.1 sin BOM los lee como ANSI).
#>
[CmdletBinding()]
param(
    [string]$Trabajo = 'C:\ddd-espejo-censo2011',
    [switch]$SoloBajar,          # baja, compara y valida; NO toca el release
    [string[]]$Pieza = @()       # solo esas piezas (indicadores, cartografia)
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$REPO = 'jfmurciego/DiputadodeDistrito'
$TAG = 'fuente-ine-censo2011-2011'
$UA = 'DiputadoDeDistrito/2.1 (+espejo INE)'
# nombre, asset, url, sha256 y bytes del indice
$LISTA = @(
    @{ nombre = 'indicadores'; asset = 'indicadores_seccion_censal_csv.zip'; url = 'https://www.ine.es/censos2011_datos/indicadores_seccion_censal_csv.zip'; sha = '305a19f11b87d4e13d2ea4267774b9b0e3a69a3b7b1ff8e483aad90867628fe7'; bytes = 4575186 },
    @{ nombre = 'cartografia'; asset = 'cartografia_censo2011_nacional.zip'; url = 'https://www.ine.es/censos2011_datos/cartografia_censo2011_nacional.zip'; sha = 'd0151e0cc126695933bc30a922c803ab09af03fdfb622238b22f769c7a883acc'; bytes = 64103930 }
)

function Sha256Hex([string]$ruta) { (Get-FileHash -Algorithm SHA256 -LiteralPath $ruta).Hash.ToLower() }

# Los comandos nativos no se ejecutan con $ErrorActionPreference='Stop' (en PS 5.1 el stderr de un nativo seria una excepcion): se envuelven, se captura codigo y salida.
function Invoke-Nativo([string]$Exe, [string[]]$Argumentos) {
    $ErrorActionPreference = 'Continue'
    $salida = & $Exe @Argumentos 2>&1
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

# curl.exe con el token por la entrada estandar (-H @-) SIN salto de linea final: System.Diagnostics.Process y un StreamWriter ASCII (sin BOM), porque el pipe de PowerShell 5.1 anade CRLF.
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

function Hex16([string]$ruta) {
    $fs = [IO.File]::OpenRead($ruta)
    try { $b = New-Object byte[] 16; $k = $fs.Read($b, 0, 16) } finally { $fs.Dispose() }
    (($b[0..([Math]::Max($k, 1) - 1)] | ForEach-Object { $_.ToString('x2') }) -join '')
}

# primer byte distinto entre dos ficheros (por bloques de 1 MB); -1 si son iguales
function Primer-Offset([string]$f1, [string]$f2) {
    $a = [IO.File]::OpenRead($f1); $b = [IO.File]::OpenRead($f2)
    try {
        $b1 = New-Object byte[] 1048576; $b2 = New-Object byte[] 1048576; $base = 0L
        while ($true) {
            $k1 = $a.Read($b1, 0, $b1.Length); $k2 = $b.Read($b2, 0, $b2.Length)
            $m = [Math]::Min($k1, $k2)
            for ($i = 0; $i -lt $m; $i++) { if ($b1[$i] -ne $b2[$i]) { return ($base + $i) } }
            if ($k1 -ne $k2) { return ($base + $m) }
            if ($k1 -eq 0) { return -1 }
            $base += $k1
        }
    } finally { $a.Dispose(); $b.Dispose() }
}

# diagnostico corto, sin datos personales: huellas, bytes, primer byte distinto y primeros 16 bytes; se guarda y se imprime
function Diagnostico([string]$tipo, [string]$nombre, [string]$f1, [string]$f2, [string]$esperado, [long]$esperadoBytes) {
    $l = New-Object System.Collections.ArrayList
    [void]$l.Add("DIAGNOSTICO $tipo pieza=$nombre")
    [void]$l.Add("  indice: sha256=$esperado bytes=$esperadoBytes")
    [void]$l.Add("  descarga1: sha256=$(Sha256Hex $f1) bytes=$((Get-Item -LiteralPath $f1).Length) primeros16=$(Hex16 $f1)")
    if ($f2) {
        [void]$l.Add("  descarga2: sha256=$(Sha256Hex $f2) bytes=$((Get-Item -LiteralPath $f2).Length) primeros16=$(Hex16 $f2)")
        [void]$l.Add("  primer byte distinto (posicion desde 0): $(Primer-Offset $f1 $f2)")
    }
    $texto = $l -join "`n"
    [IO.File]::WriteAllText((Join-Path $script:Nuevo "diagnostico_${tipo}_${nombre}.txt"), $texto + "`n", (New-Object Text.UTF8Encoding($false)))
    Write-Host ''
    Write-Host $texto
    Write-Host "(diagnostico guardado en $($script:Nuevo); los ficheros quedan ahi: NO los borres y pega este bloque en el chat)"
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
    if (-not (Get-Command curl.exe -CommandType Application -ErrorAction SilentlyContinue)) { throw 'ERROR: no encuentro curl.exe (Windows 10 1803 o posterior).' }
    $nombres = @($LISTA | ForEach-Object { $_.nombre })
    foreach ($s in $Pieza) { if ($nombres -notcontains $s) { throw "ERROR: pieza desconocida: $s (indicadores o cartografia)" } }
    $Trabajo = [IO.Path]::GetFullPath($Trabajo)
    $script:Nuevo = Join-Path $Trabajo 'nuevo'
    New-Item -ItemType Directory -Force -Path $script:Nuevo | Out-Null

    $script:Rel = $null; $script:Token = $null
    $existentes = @{}      # nombre -> objeto asset del release
    $publicado = $null
    if (-not $SoloBajar) {
        $gh = Buscar-Gh
        if (-not $gh) { throw 'ERROR: no encuentro gh (GitHub CLI).' }
        if ((Invoke-Nativo $gh @('auth', 'status')).Codigo -ne 0) { throw "ERROR: gh no tiene sesion: ejecuta 'gh auth login'." }
        $push = (Invoke-Nativo $gh @('api', "repos/$REPO", '--jq', '.permissions.push')).Salida.Trim()
        if ($push -ne 'true') { throw "ERROR: gh no tiene permiso de escritura en $REPO (permissions.push=$push)." }
        $script:Token = @((Invoke-Nativo $gh @('auth', 'token')).Salida -split "`n" | Where-Object { $_.Trim() })[-1]
        if ($script:Token) { $script:Token = $script:Token.Trim() }
        if (-not $script:Token) { throw 'ERROR: gh no devolvio token.' }
        # prueba de la cabecera ANTES de bajar nada: GET /user da 401 si curl.exe no acepta la cabecera leida de la entrada estandar
        $r = Curl-Autenticado '-fsS -o NUL -H @- -H "Accept: application/vnd.github+json" https://api.github.com/user'
        if ($r.Codigo -ne 0) { throw "ERROR: curl.exe no logra autenticarse con el token de gh contra api.github.com/user (codigo $($r.Codigo)): $($r.Salida)" }
        Write-Host 'Cabecera de autenticacion comprobada (api.github.com/user).'

        $r = Invoke-Nativo $gh @('api', "repos/$REPO/releases/tags/$TAG")
        if ($r.Codigo -ne 0) {
            Write-Host "Creando el release $TAG"
            $r = Invoke-Nativo $gh @('api', '-X', 'POST', "repos/$REPO/releases", '-f', "tag_name=$TAG", '-f', "name=$TAG", '-f', 'target_commitish=main',
                '-f', 'body=Espejo de dos piezas del Censo 2011 del INE (indicadores por seccion censal y cartografia); huellas en orchestracion/fuentes_r2.json (T-691).')
            if ($r.Codigo -ne 0) { throw "ERROR: no pude crear el release: $($r.Salida)" }
        }
        $script:Rel = ($r.Salida | ConvertFrom-Json).id
        $r = Invoke-Nativo $gh @('api', "repos/$REPO/releases/$($script:Rel)")
        if ($r.Codigo -ne 0) { throw "ERROR: no pude leer los assets del release $TAG; no sigo con una lista vacia (repetir el guion)." }
        foreach ($a in @(($r.Salida | ConvertFrom-Json).assets)) { $existentes[[string]$a.name] = $a }
        if ($existentes.ContainsKey('MANIFIESTO.json')) {
            $pub = Join-Path $script:Nuevo 'publicado.json'
            if (-not (Bajar-Url ($existentes['MANIFIESTO.json'].browser_download_url) $pub 300)) { throw 'ERROR: no pude leer MANIFIESTO.json del release.' }
            $publicado = Get-Content -LiteralPath $pub -Raw -Encoding UTF8
        }
    }

    $acumuladas = New-Object System.Collections.ArrayList
    $pendientes = New-Object System.Collections.ArrayList
    $resumen = New-Object System.Collections.ArrayList
    foreach ($p in $LISTA) {
        $asset = $p.asset; $f = Join-Path $script:Nuevo $asset
        if ($existentes.ContainsKey($asset)) {
            $a = $existentes[$asset]
            $dig = if ($a.PSObject.Properties['digest'] -and $a.digest) { ([string]$a.digest) -replace '^sha256:', '' } else { '' }
            if (-not $dig) {
                $tmp = Join-Path $script:Nuevo '_comprobar'
                if (-not (Bajar-Url ($a.browser_download_url) $tmp 1800)) { throw "ERROR: no pude leer $asset del release" }
                $dig = Sha256Hex $tmp; Remove-Item -LiteralPath $tmp -Force
            }
            if ($dig -ne $p.sha -or [long]$a.size -ne [long]$p.bytes) { throw "ERROR: ASSET_DISTINTO_DEL_INDICE ${asset}: el release tiene sha256=$dig, el indice $($p.sha); no se toca nada" }
            Write-Host "$($p.nombre) ya estaba en el release"
            [void]$resumen.Add("$($p.nombre) $asset $($p.sha) $($p.bytes) en_release")
        } elseif ($Pieza.Count -eq 0 -or $Pieza -contains $p.nombre) {
            if (-not (Bajar-Url $p.url $f 1800)) { throw "ERROR: $($p.nombre): no se pudo bajar del INE" }
            if (-not (Bajar-Url $p.url "${f}.2" 1800)) { throw "ERROR: $($p.nombre): no se pudo bajar del INE (2.a vez)" }
            $a1 = Sha256Hex $f; $a2 = Sha256Hex "${f}.2"
            if ($a1 -ne $a2) {
                Diagnostico 'NO_DETERMINISTA' $p.nombre $f "${f}.2" $p.sha $p.bytes
                throw "ERROR: NO_DETERMINISTA $($p.nombre): dos peticiones seguidas dan bytes distintos ($a1 / $a2); no se sube nada de esa pieza (no se ha normalizado nada). Ficheros conservados: $f y ${f}.2"
            }
            $fs = [IO.File]::OpenRead($f)
            try { $buf = New-Object byte[] 200; $k = $fs.Read($buf, 0, 200) } finally { $fs.Dispose() }
            $cab = [Text.Encoding]::ASCII.GetString($buf, 0, $k).ToLower()
            if ($cab -match 'doctype|<html') {
                Diagnostico 'ESPEJO_ES_HTML' $p.nombre $f '' $p.sha $p.bytes
                throw "ERROR: ESPEJO_ES_HTML $($p.nombre): el INE devolvio una pagina, no datos"
            }
            $n = (Get-Item -LiteralPath $f).Length
            if ($a1 -ne $p.sha -or $n -ne [long]$p.bytes) {
                Diagnostico 'HUELLA_DISTINTA_DEL_INDICE' $p.nombre $f '' $p.sha $p.bytes
                throw "ERROR: HUELLA_DISTINTA_DEL_INDICE $($p.nombre): medido sha256=$a1 bytes=$n; indice sha256=$($p.sha) bytes=$($p.bytes); no se sube nada (el fichero queda en $f)"
            }
            Remove-Item -LiteralPath "${f}.2" -Force
            [void]$pendientes.Add($asset)
            Write-Host "$($p.nombre) $a1 $n"
            [void]$resumen.Add("$($p.nombre) $asset $a1 $n bajada_ok")
        } else {
            Write-Host "$($p.nombre) no seleccionada y no esta en el release: se salta"
            [void]$resumen.Add("$($p.nombre) $asset - - falta")
            continue
        }
        [void]$acumuladas.Add([ordered]@{ nombre = $p.nombre; asset = $asset; url = $p.url; sha256 = $p.sha; bytes = [long]$p.bytes })
    }
    $completo = ($acumuladas.Count -eq $LISTA.Count)

    # ---- MANIFIESTO (solo con las dos piezas)
    $fm = Join-Path $script:Nuevo 'MANIFIESTO.json'
    if ($completo) {
        $manifiesto = [ordered]@{ edicion = 2011; regla = 'dos descargas con el mismo sha256, igual al del indice; sin normalizacion'; descargado_en = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'); piezas = @($acumuladas) }
        [IO.File]::WriteAllText($fm, ($manifiesto | ConvertTo-Json -Depth 5) + "`n", (New-Object Text.UTF8Encoding($false)))
    }

    # ---- subida (sin sobrescribir)
    if ($SoloBajar) {
        Write-Host "SoloBajar: no se toca el release. Ficheros en $script:Nuevo"
    } else {
        foreach ($asset in $pendientes) { Subir (Join-Path $script:Nuevo $asset) $asset 'application/zip' }
        if (-not $completo) {
            Write-Host 'Faltan piezas: no se sube MANIFIESTO.json (repite el guion sin -Pieza)'
        } elseif ($existentes.ContainsKey('MANIFIESTO.json')) {
            foreach ($p in $LISTA) { if ($publicado -notmatch [regex]::Escape($p.sha)) { throw "ERROR: ASSET_DISTINTO_DEL_MANIFIESTO: el MANIFIESTO.json publicado no declara la huella $($p.sha) del indice; no se toca nada" } }
            Write-Host "MANIFIESTO.json ya estaba en el release: no se sobrescribe (el de esta pasada queda en $fm)"
        } else {
            Subir $fm 'MANIFIESTO.json' 'application/json'
        }
    }

    Write-Host ''
    Write-Host "== RESUMEN PARA PEGAR EN EL CHAT: release $TAG (pieza asset sha256 bytes estado) =="
    foreach ($x in $resumen) { Write-Host $x }
    Write-Host "ficheros subidos en esta pasada: $(if ($SoloBajar) { 0 } else { $pendientes.Count })"
    Write-Host '== FIN =='
    exit 0
} catch {
    Write-Host ''
    Write-Host "ERROR ($($_.Exception.GetType().FullName)): $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "En: $($_.InvocationInfo.PositionMessage)"
    Write-Host $_.ScriptStackTrace
    exit 1
}
