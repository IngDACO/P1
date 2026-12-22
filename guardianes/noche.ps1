# noche.ps1 — la pasada completa de las baterias, por turnos (22/12/2026).
# La lanza la tarea \COPEX\ «COPEX noche» a las 23:30 y acaba antes de la copia de las 02:30. Corre TODAS las roturas
# de verdad, sin mirar la memoria, sobre lo ya desplegado (HEAD) y en copias: el proyecto no se toca. Cubre lo que la
# tanda de una version no ve (una funcion lejana que ahora tapa una rotura). Lo que encuentra lo dice la primera linea
# de la tanda siguiente; lo que imprime, en C:\CopeX\tandas\noche_AAAA-MM-DD.log. Con el codigo ya comprobado, no hace nada.
param([int]$Minutos = 165)
(Get-Process -Id $PID).PriorityClass = "BelowNormal"     # lo heredan los hijos: si estas usando el PC, no estorba
$env:PYTHONIOENCODING = "utf-8"
$log = "C:\CopeX\tandas\noche_{0:yyyy-MM-dd}.log" -f (Get-Date)
Set-Location $PSScriptRoot
& cmd /c "py -3.12 tanda.py --noche=$Minutos --salida=C:\CopeX\tandas\noche >> `"$log`" 2>&1"
"salida $LASTEXITCODE" | Out-File -FilePath $log -Append -Encoding utf8
