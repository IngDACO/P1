# resumen_manana.ps1 - el resumen de la manana, desde el PC de la oficina (v784, "Si dale", 24/12/2026).
# GitHub lanza su trabajo cuando puede: del 15 al 23/12/2026 falto 5 mananas de 9, sin que nadie lo dijera. Ahora lo
# manda este PC a su hora y GitHub queda de respaldo (el PC, apagado). Los dos corren el MISMO script,
# survey_app\resumen_manana.py, que manda uno al dia por persona (LastSent) y solo de 7 a 11, hora de la empresa.
#
#   .\resumen_manana.ps1              una pasada: lo que toque a esta hora
#   .\resumen_manana.ps1 -Instalar    crea (o rehace) la tarea \COPEX\ "COPEX resumen": de 7:02 a 10:47, cada 15 min
#
# Lo que dice queda en C:\CopeX\resumen\resumen.log: SOLO cuentas (ni personas, ni textos, ni el mensaje de un error).
# Este PC no tiene el bot de Telegram (vive en los secretos de la nube): desde aqui sale por CORREO; a quien solo tenga
# Telegram se lo manda GitHub. Ver C:\CopeX\resumen\oculto.vbs: lo escribe -Instalar, para que no se abra una ventana.
# -Ensayo (con -Instalar): dice como quedaria la tarea y NO la toca. Es el UNICO modo que usa un guardian: al escribirlo, uno
# rehizo la tarea de verdad apuntando a su carpeta temporal (24/12/2026).
param([switch]$Instalar, [switch]$Ensayo, [string]$Carpeta = "C:\CopeX\resumen")

New-Item -ItemType Directory -Force -Path $Carpeta | Out-Null

if ($Instalar) {
    $ErrorActionPreference = "Stop"
    $vbs = Join-Path $Carpeta "oculto.vbs"
    $orden = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""' + $PSCommandPath + '""'
    @("' Lo escribe resumen_manana.ps1 -Instalar (tarea COPEX resumen): una pasada, sin ventana, y su codigo de salida.",
      ('WScript.Quit CreateObject("WScript.Shell").Run("' + $orden + '", 0, True)')) | Set-Content -Path $vbs -Encoding ascii
    $quien = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
    $cuando = New-ScheduledTaskTrigger -Daily -At "07:02"
    # SIN huso en la hora de inicio: con el (+11:00), al acabar el horario de verano pasaria a las 6:02
    $cuando.StartBoundary = (Get-Date).ToString("yyyy-MM-dd") + "T07:02:00"
    $cuando.Repetition = (New-ScheduledTaskTrigger -Once -At "07:02" -RepetitionInterval (New-TimeSpan -Minutes 15) `
        -RepetitionDuration (New-TimeSpan -Hours 3 -Minutes 50)).Repetition
    $como = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
        -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
    $que = New-ScheduledTaskAction -Execute "wscript.exe" -Argument ('"' + $vbs + '"')
    if ($Ensayo) {
        "INICIO=$($cuando.StartBoundary)"; "DIAS=$($cuando.DaysInterval)"; "CADA=$($cuando.Repetition.Interval)"; "DURA=$($cuando.Repetition.Duration)"
        "ALVOLVER=$($como.StartWhenAvailable)"; "BATERIA=$($como.DisallowStartIfOnBatteries)"; "DOS=$($como.MultipleInstances)"
        "TOPE=$($como.ExecutionTimeLimit)"; "LANZA=$($que.Execute) $($que.Arguments)"
        exit 0
    }
    Register-ScheduledTask -TaskName "COPEX resumen" -TaskPath "\COPEX\" -Trigger $cuando -Settings $como -Principal $quien -Action $que `
        -Description "El resumen de la manana de COPEX, a quien lo pidio (GitHub, de respaldo)." -Force | Out-Null
    Get-ScheduledTask -TaskPath "\COPEX\" -TaskName "COPEX resumen" | Select-Object TaskName, State
    exit 0
}

$env:PYTHONIOENCODING = "utf-8"
$script = Join-Path $PSScriptRoot "survey_app\resumen_manana.py"
# cmd junta la salida de error: en PowerShell 5.1, redirigirla de un programa la convierte en un error del script
$dice = (& cmd /c "py -3.12 `"$script`" 2>&1 < nul" | Out-String).Trim() -replace "\s*\r?\n\s*", " / "
$codigo = $LASTEXITCODE
"{0:yyyy-MM-dd HH:mm} | {1} | salida {2}" -f (Get-Date), $dice, $codigo | Out-File -FilePath (Join-Path $Carpeta "resumen.log") -Append -Encoding utf8
exit $codigo
