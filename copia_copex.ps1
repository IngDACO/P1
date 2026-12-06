# copia_copex.ps1 — TODO lo de COPEX con copia en Google Drive Y en disco local (regla del usuario, 06/12/2026).
# Uso: .\copia_copex.ps1        (solo AÑADE y actualiza: `copy`, nunca borra en el destino)
# Decidido el 06/12: a Drive va C:\CopeX SIN Library ni Lifts (4.4 GB, no caben en Drive: solo en local hasta nuevo
# aviso); lo que solo vive en Drive se copia a C:\CopeX_copia_drive. El disco D: ya NO se usa (06/12): todo vive en C:.
# ⚠️ NUNCA a la nube: la llave de WhatsApp (whatsapp\local\session), secrets.toml, node_modules.

$rclone = "C:\Users\diego\AppData\Local\Microsoft\WinGet\Packages\Rclone.Rclone_Microsoft.Winget.Source_8wekyb3d8bbwe\rclone-v1.74.1-windows-amd64\rclone.exe"
$nube   = "gdrive:COPEX Copia"
$local  = "C:\CopeX_copia_drive"
$fallos = 0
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
# La captura de WhatsApp: en C:\CopeX\whatsapp en cuanto se mude (hasta entonces sigue viva en D:)
$wa = if (Test-Path "C:\CopeX\whatsapp\live.mjs") { "C:\CopeX\whatsapp" } else { "D:\CopeX\whatsapp" }
Paso "WhatsApp ($wa) -> Drive" { & $rclone copy $wa "$nube/CopeX/whatsapp" `
    --filter "- /local/session/**" --filter "- /node_modules/**" }
Paso "P1 -> Drive" { & $rclone copy "C:\Users\diego\P1" "$nube/P1" `
    --filter "- /.git/**" --filter "- __pycache__/**" --filter "- secrets.toml" }
$bundle = Join-Path $env:TEMP "P1_historia.bundle"
git -C "C:\Users\diego\P1" bundle create $bundle --all 2>$null
Paso "historia git -> Drive" { & $rclone copyto $bundle "$nube/P1_historia.bundle" }
Paso "memoria -> Drive" { & $rclone copy "C:\Users\diego\.claude\projects\C--Users-diego\memory" "$nube/memoria" }

# 2. Drive -> local
Paso "COPEX Projects -> local" { & $rclone copy "gdrive:COPEX Projects" "$local\COPEX Projects" }
Paso "versiones -> local" { & $rclone copy "gdrive:" "$local\versiones" --drive-root-folder-id "1PK7znRaCGWcycDJ6neUJPy72TqwgSxQW" }
Paso "hojas de Google -> local (xlsx)" { & $rclone copy "gdrive:" "$local\hojas" --max-depth 1 `
    --filter "+ /COPEX*" --filter "+ /Fichajes COPEX*" --filter "- **" --drive-export-formats xlsx }

if ($fallos) { Write-Host "Copia con $fallos fallo(s)" -ForegroundColor Red; exit 1 }
Write-Host "Copia completa: Drive ($nube) y local ($local)" -ForegroundColor Green
