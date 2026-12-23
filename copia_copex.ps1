# copia_copex.ps1 — TODO lo de COPEX con copia en Google Drive Y en disco local (regla del usuario, 06/12/2026).
# Uso: .\copia_copex.ps1        (solo AÑADE y actualiza: `copy`, nunca borra en el destino)
# v728: se lanza SOLA — la tarea «COPEX copia» (\COPEX\ en el Programador de tareas) cada noche a las 02:30 y, si el
# PC estaba apagado, al encenderlo; y `backup_survey.ps1` la arranca tras cada despliegue. Lo que dice queda en
# C:\CopeX\copias\copia_AAAA-MM-DD_HHMM.log.
# Decidido el 06/12: a Drive va C:\CopeX SIN Library ni Lifts (4.4 GB, no caben en Drive: solo en local hasta nuevo
# aviso); lo que solo vive en Drive se copia a C:\CopeX_copia_drive. El disco D: ya NO se usa (06/12): todo vive en C:.
# ⚠️ NUNCA a la nube: TODO whatsapp\local (la llave de la sesión y, desde el 23/12/2026, los mensajes SIN tachar: la base
# live.sqlite, sus fotos y sus resúmenes; decisión D1 del usuario), secrets.toml, node_modules. El original, en este PC.

$rclone = "C:\Users\diego\AppData\Local\Microsoft\WinGet\Packages\Rclone.Rclone_Microsoft.Winget.Source_8wekyb3d8bbwe\rclone-v1.74.1-windows-amd64\rclone.exe"
$nube   = "gdrive:COPEX Copia"
$local  = "C:\CopeX_copia_drive"
$fallos = 0
$logs   = "C:\CopeX\copias"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
Start-Transcript -Path (Join-Path $logs ("copia_{0:yyyy-MM-dd_HHmm}.log" -f (Get-Date))) | Out-Null
# ⚠️ v728 · la configuración de rclone (con el token de Drive) se creó desde Claude, que es una app MSIX: su %APPDATA%
# está VIRTUALIZADO y el fichero de verdad vive en el LocalCache del paquete. Desde Claude se ve en %APPDATA%; desde la
# tarea programada NO («Config file … not found»: la 1ª pasada de la tarea, 07/12, falló en los 7 pasos de Drive).
# Se busca en los dos sitios y se le dice a rclone cuál es: los dos lados usan el MISMO fichero (el mismo token).
$conf = Join-Path $env:APPDATA "rclone\rclone.conf"
if (-not (Test-Path $conf)) {
    $conf = Resolve-Path "$env:LOCALAPPDATA\Packages\Claude_*\LocalCache\Roaming\rclone\rclone.conf" -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty Path
}
if (-not $conf) {
    Write-Host "No rclone config found (APPDATA or the Claude package): nothing can go to Drive" -ForegroundColor Red
    Stop-Transcript | Out-Null; exit 1
}
$env:RCLONE_CONFIG = $conf
Write-Host "rclone config: $conf"
function Paso($nombre, [scriptblock]$cmd) {
    Write-Host "[ $nombre ]" -ForegroundColor Cyan
    & $cmd
    if ($LASTEXITCODE -ne 0) { Write-Host "  FALLO ($LASTEXITCODE)" -ForegroundColor Red; $script:fallos++ }
    else { Write-Host "  OK" -ForegroundColor Green }
}

# 1. Local -> Drive
Paso "C:\CopeX -> Drive" { & $rclone copy "C:\CopeX" "$nube/CopeX" `
    --filter "- /Library/**" --filter "- /Lifts/**" --filter "- /whatsapp/**" `
    --filter "- __pycache__/**" --filter "- secrets.toml" }
# La captura de WhatsApp vive en C:\CopeX\whatsapp desde el 07/12 (v728); la de D: quedó parada, sin borrar
$wa = "C:\CopeX\whatsapp"
Paso "WhatsApp ($wa) -> Drive" { & $rclone copy $wa "$nube/CopeX/whatsapp" `
    --filter "- /local/**" --filter "- /node_modules/**" }
Paso "P1 -> Drive" { & $rclone copy "C:\Users\diego\P1" "$nube/P1" `
    --filter "- /.git/**" --filter "- __pycache__/**" --filter "- secrets.toml" }
$bundle = Join-Path $env:TEMP "P1_historia.bundle"
git -C "C:\Users\diego\P1" bundle create $bundle --all 2>$null
Paso "historia git -> Drive" { & $rclone copyto $bundle "$nube/P1_historia.bundle" }
Paso "memoria -> Drive" { & $rclone copy "C:\Users\diego\.claude\projects\C--Users-diego\memory" "$nube/memoria" }

# 2. Drive -> local
Paso "COPEX Projects -> local" { & $rclone copy "gdrive:COPEX Projects" "$local\COPEX Projects" }
Paso "versiones -> local" { & $rclone copy "gdrive:" "$local\versiones" --drive-root-folder-id "1PK7znRaCGWcycDJ6neUJPy72TqwgSxQW" }
# v728 · por ID, no por nombre: el maestro y el libro de CADA empresa (`Groups.SheetID`), con la cuenta de servicio
# de la app en solo lectura. Antes se buscaban «COPEX*» y «Fichajes COPEX*» en la raíz del Drive: el libro de un
# cliente nuevo con otro nombre, o en otra carpeta, no se habría copiado nunca.
Paso "hojas de Google -> local (xlsx, por ID)" { & py -3.12 (Join-Path $PSScriptRoot "exportar_hojas.py") "$local\hojas" }

if ($fallos) { Write-Host "Copia con $fallos fallo(s)" -ForegroundColor Red; Stop-Transcript | Out-Null; exit 1 }
Write-Host "Copia completa: Drive ($nube) y local ($local)" -ForegroundColor Green
Stop-Transcript | Out-Null
