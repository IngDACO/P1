# backup_survey.ps1
# Uso: .\backup_survey.ps1 -Version 3 -Mensaje "descripcion del cambio"

param(
    [Parameter(Mandatory=$true)]
    [int]$Version,
    [Parameter(Mandatory=$true)]
    [string]$Mensaje,
    # Saltarse la comprobacion de la tanda (una urgencia): se dice en la fila de la version.
    [switch]$SinTanda
)

# v780 · WHA-16: la carpeta de rclone lleva su VERSION: tras un `winget upgrade` la ruta escrita a mano no existia, PowerShell daba un
# error que no paraba nada y `$LASTEXITCODE` seguia siendo el 0 del programa anterior: "Drive OK" sin haber copiado.
$rclone = Get-ChildItem "C:\Users\diego\AppData\Local\Microsoft\WinGet\Packages\Rclone.Rclone_*\rclone-*\rclone.exe" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
# ⚠️ El repo sale de DONDE ESTA ESTE FICHERO, no de una ruta escrita a mano: el script
# vive dentro de P1 desde el 20/09/2026 (antes estaba suelto en el home, sin historial,
# y un arreglo suyo no dejaba rastro en ningun sitio). Asi no puede apuntar a otro arbol.
$repo    = $PSScriptRoot
$src     = "$repo\survey_app"
$date    = Get-Date -Format "yyyy-MM-dd"
$zipName = "survey_app_v${Version}_${date}.zip"
$zipPath = "C:\Users\diego\Downloads\$zipName"
$driveRoot = "1PK7znRaCGWcycDJ6neUJPy72TqwgSxQW"
$subFolder = "v${Version} -- ${date}"

# 0. Lo que se sube es lo que se probo (22/12/2026). La tanda trabaja en copias y se puede seguir escribiendo
# mientras corre, asi que "la tanda salio en verde" ya no quiere decir "ESTE codigo salio en verde".
if (-not $SinTanda) {
    & py -3.12 "$repo\guardianes\tanda.py" --comprobar
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  NO se ha desplegado nada. Corre la tanda, o repite con -SinTanda si es una urgencia." -ForegroundColor Red
        exit 1
    }
}

# 1. Actualizar VERSION
"v${Version}" | Set-Content -Path "$src\VERSION" -Encoding utf8 -NoNewline

# 1. Git push
Write-Host ""
Write-Host "[ 1/3 ] Git push a GitHub..." -ForegroundColor Cyan
Set-Location $repo
git add -A
$changes = git status --porcelain
if ($changes) {
    # El mensaje va por FICHERO, no por -m: pasarlo como argumento a un ejecutable
    # nativo rompe en cuanto lleva comillas dobles (PowerShell las come y git recibe
    # los trozos como si fueran rutas). Paso en v504: 30 errores de pathspec, el
    # commit sin hacer... y el script cantando OK. Por fichero no hay nada que escapar.
    # ⚠️ Sin BOM: `Set-Content -Encoding utf8` en PS 5.1 SIEMPRE lo escribe, y git se lo
    # traga dentro del mensaje — el asunto de cada commit empezaria por un caracter
    # invisible. Es el mismo BOM que obliga a leer VERSION con utf-8-sig.
    $msgFile = Join-Path $env:TEMP "copex_commit_msg.txt"
    [IO.File]::WriteAllText($msgFile, $Mensaje, (New-Object Text.UTF8Encoding($false)))
    git commit -F $msgFile
    $rcCommit = $LASTEXITCODE
    try { [IO.File]::Delete($msgFile) } catch {}
    if ($rcCommit -ne 0) {
        Write-Host "  Error en git commit (codigo $rcCommit): NO se ha desplegado nada" -ForegroundColor Red
        exit 1
    }

} else {
    Write-Host "  Sin cambios que commitear" -ForegroundColor Yellow
}

# v780 · WHA-16: se empuja SIEMPRE que HEAD no este en el remoto, no solo tras un commit. Con el push de antes caido, el segundo intento no
# encontraba nada que commitear, decia "Todo listo!" y el commit seguia sin subir: no se habia desplegado nada.
# Y se comprueba que el commit ESTA en el remoto: un push sin nada que subir tambien devuelve 0, asi que su codigo de salida por si solo
# no distingue "subido" de "no habia nada" — que es como v504 dijo OK sin subir nada.
$local = (git rev-parse HEAD).Trim()
if ($local -ne (git rev-parse "@{u}").Trim()) {
    git push origin main
    if ($LASTEXITCODE -ne 0) { Write-Host "Error en git push: NO se ha desplegado nada. Repite el mismo comando." -ForegroundColor Red; exit 1 }
}
if ($local -ne (git rev-parse "@{u}").Trim()) {
    Write-Host "  El commit $($local.Substring(0,7)) NO esta en el remoto" -ForegroundColor Red
    exit 1
}
Write-Host "  GitHub OK ($($local.Substring(0,7))) -- Streamlit redeploy iniciado" -ForegroundColor Green

# 2. Crear ZIP
Write-Host ""
Write-Host "[ 2/3 ] Creando ZIP..." -ForegroundColor Cyan
# v780 · WHA-16: con `Compress-Archive` los ficheros quedaban sueltos, sin carpetas (dos `__init__.py` con el mismo nombre) y sin
# requirements, config ni static: no se podia restaurar. `git archive` guarda el arbol del commit, tal como se desplego.
git archive --format=zip -o $zipPath HEAD survey_app
if ($LASTEXITCODE -ne 0) { Write-Host "Error creando el ZIP (el despliegue SI esta hecho)" -ForegroundColor Red; exit 1 }
$size = [math]::Round((Get-Item $zipPath).Length / 1KB, 1)
Write-Host "  $zipName ($size KB)" -ForegroundColor Green

# 3. Subir a Drive
Write-Host ""
Write-Host "[ 3/3 ] Subiendo a Google Drive..." -ForegroundColor Cyan
if (-not $rclone) { Write-Host "No encuentro rclone: el ZIP NO ha ido a Drive (el despliegue SI esta hecho)" -ForegroundColor Red; exit 1 }
& $rclone mkdir --drive-root-folder-id $driveRoot "gdrive:$subFolder"
& $rclone copy $zipPath --drive-root-folder-id $driveRoot "gdrive:$subFolder"
if ($LASTEXITCODE -ne 0) { Write-Host "Error subiendo a Drive" -ForegroundColor Red; exit 1 }
Write-Host "  Drive OK -- $subFolder" -ForegroundColor Green

# v728 · tras cada despliegue, la copia de TODO lo de COPEX (Drive y local, regla del 06/12/2026): la tarea
# «COPEX copia» corre `copia_copex.ps1` oculta y deja su registro en C:\CopeX\copias. No espera: tarda minutos.
# v789 · la v788 se desplego con la copia de las 02:30 en marcha: la tarea estaba en «si ya hay una, ignora la nueva», no arranco y aqui
# decia «lanzada». Ahora se pone EN COLA (empieza al acabar la otra) y se dice lo que ha pasado de verdad.
function Start-CopiaCopex {
    $t = Get-ScheduledTask -TaskPath "\COPEX\" -TaskName "COPEX copia" -ErrorAction SilentlyContinue
    if (-not $t) { Write-Host "  AVISO: no existe la tarea COPEX copia: esta version NO se copia sola" -ForegroundColor Red; return }
    try {
        if ("$($t.Settings.MultipleInstances)" -ne "Queue") {
            $t.Settings.MultipleInstances = "Queue"
            Set-ScheduledTask -InputObject $t -ErrorAction Stop | Out-Null
        }
        $ocupada = "$($t.State)" -in "Running", "Queued"
        Start-ScheduledTask -TaskPath "\COPEX\" -TaskName "COPEX copia" -ErrorAction Stop
    } catch { Write-Host "  AVISO: la copia COPEX no se ha podido lanzar: $_" -ForegroundColor Red; return }
    if ($ocupada) { Write-Host "  Copia COPEX en cola: hay otra en marcha y esta empieza cuando acabe (C:\CopeX\copias)" -ForegroundColor Green }
    else { Write-Host "  Copia COPEX lanzada (C:\CopeX\copias)" -ForegroundColor Green }
}
Start-CopiaCopex
# v780 · WHA-16: si la copia de cada noche falla, solo quedaba en un registro que nadie abre. La ultima BUENA, a la vista en cada despliegue
$buena = Get-Item "C:\CopeX\copias\ultima_buena.txt" -ErrorAction SilentlyContinue
if (-not $buena) { Write-Host "  AVISO: no consta ninguna copia completa todavia (C:\CopeX\copias)" -ForegroundColor Yellow }
elseif ($buena.LastWriteTime -lt (Get-Date).AddDays(-3)) { Write-Host "  AVISO: la ultima copia COMPLETA es del $($buena.LastWriteTime.ToString('dd/MM/yyyy HH:mm')): mira C:\CopeX\copias" -ForegroundColor Red }
else { Write-Host "  Ultima copia completa: $($buena.LastWriteTime.ToString('dd/MM/yyyy HH:mm'))" -ForegroundColor Green }

# Resumen
Write-Host ""
Write-Host "Todo listo!" -ForegroundColor Green
Write-Host "  GitHub   : https://github.com/IngDACO/P1"
Write-Host "  Streamlit: https://dwl6s39d7u3yfwfkbpcpah.streamlit.app/"
Write-Host "  Drive    : $subFolder"
