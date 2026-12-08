<#
PROYECTO: Diputado de Distrito - T-711 - VERSION 1.0.6 - 2026-12-08 - ANTERIOR: archivo/legacy/espejo_unico_windows_t711_v1.0.5_20261208.ps1 - ANTERIOR (1.0.5): archivo/legacy/espejo_unico_windows_t711_v1.0.4_20261207.ps1
CAMBIOS 1.0.6 (T-762 5/5): solo el sha256 de motor/herramientas/espejo_unico.py (1.0.6, por el de espejo_ine_ogc.py 1.3.2: su tabla de cobertura pasa a archivo/docs/ESTUDIOS/). 1.0.5 (T-754, D-295): trae motor/herramientas/espejo_unico.py y fija su sha256 nuevo (mudanza del motor a motor/). 1.0.4 (T-750b): solo el sha256 de herramientas/espejo_unico.py (1.0.4, por el de espejo_ine_ogc.py: su ruta al catalogo pasa a datos/fuentes/). 1.0.3 (T-599): solo el sha256 de herramientas/espejo_unico.py (1.0.3, por el de subir_fuentes_r2.py 1.3.1). 1.0.2 (T-747c): solo el sha256 de herramientas/espejo_unico.py (1.0.2, por el de subir_fuentes_r2.py 1.3.0). 1.0.1 (T-599): solo el sha256 de herramientas/espejo_unico.py (1.0.1, por el de subir_fuentes_r2.py 1.2.0). 1.0.0: fichero nuevo. Version para Windows (PowerShell 5.1+) del guion unico de espejo_mac.sh: sustituye a los de T-683 y T-691. Baja SOLO lo que falte de las fuentes que declaran
orchestracion/espejo_ine_ogc_secciones.json y orchestracion/fuentes_r2.json. Todo lo hace herramientas/espejo_unico.py; este guion lo trae de main con gh, comprueba su sha256 (el de abajo) y lo ejecuta.
MOTIVO: Interior, el INE y otros portales rechazan la nube.
Necesita: gh con sesion (y permiso de escritura para subir), curl.exe (Windows 10 1803+) y Python 3.8+ (py -3 o python). No usa WSL.
USO: powershell -ExecutionPolicy Bypass -File .\espejo_windows.ps1 -EnSeco        (lista lo que falta y nada mas)
     powershell -ExecutionPolicy Bypass -File .\espejo_windows.ps1 -SoloBajar     (baja y valida; no toca ningun release)
     powershell -ExecutionPolicy Bypass -File .\espejo_windows.ps1                (baja lo que falta y lo sube sin sobrescribir)
     -Solo fuente-ine-ogc-secciones-2023   (solo ese release)
Pega en el chat el bloque entre "RESUMEN PARA PEGAR EN EL CHAT" y "FIN". Si para, pega tambien el DIAGNOSTICO y NO borres el directorio de trabajo. Ficheros ASCII (PowerShell 5.1 sin BOM los lee como ANSI).
#>
[CmdletBinding()]
param(
    [string]$Trabajo = (Join-Path $env:USERPROFILE 'ddd-espejo'),
    [switch]$EnSeco,
    [switch]$SoloBajar,
    [string[]]$Solo = @()
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$REPO = 'jfmurciego/DiputadodeDistrito'
$UNICO_SHA256 = 'cab64e811bb2aa04b25f53292a6655df62e12ae57ba13fad70a6ed4cb48bc666'

function Fallo([string]$m) { Write-Host "ERROR: $m"; exit 1 }

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { Fallo 'no encuentro gh' }
$py = $null
if (Get-Command py -ErrorAction SilentlyContinue) { $py = @('py', '-3') } elseif (Get-Command python -ErrorAction SilentlyContinue) { $py = @('python') }
if (-not $py) { Fallo 'PYTHON_NO_ENCONTRADO: este guion necesita Python 3.8 o mas (py -3 o python)' }
$ErrorActionPreference = 'Continue'
& gh auth status *> $null
$sesion = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($sesion -ne 0) { Fallo "gh no tiene sesion: ejecuta 'gh auth login'" }

$carpeta = Join-Path $Trabajo 'codigo\herramientas'
New-Item -ItemType Directory -Force -Path $carpeta | Out-Null
$unico = Join-Path $carpeta 'espejo_unico.py'
$ErrorActionPreference = 'Continue'
$b64 = (& gh api "repos/$REPO/contents/motor/herramientas/espejo_unico.py?ref=main" --jq '.content' 2>&1) -join ''
$traido = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($traido -ne 0) { Fallo "no pude traer motor/herramientas/espejo_unico.py de main: $b64" }
[IO.File]::WriteAllBytes($unico, [Convert]::FromBase64String($b64))
$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $unico).Hash.ToLower()
if ($hash -ne $UNICO_SHA256) { Fallo "UNICO_CAMBIADO: motor/herramientas/espejo_unico.py de main no tiene el sha256 que fija este guion ($UNICO_SHA256); pide al Coordinador un guion nuevo" }

$args2 = @('-I', $unico, '--fuera-del-repositorio', '--trabajo', $Trabajo)
if ($EnSeco) { $args2 += '--en-seco' }
if ($SoloBajar) { $args2 += '--solo-bajar' }
foreach ($t in $Solo) { $args2 += @('--solo', $t) }
$ErrorActionPreference = 'Continue'
if ($py.Count -gt 1) { & $py[0] $py[1] @args2 } else { & $py[0] @args2 }
exit $LASTEXITCODE
