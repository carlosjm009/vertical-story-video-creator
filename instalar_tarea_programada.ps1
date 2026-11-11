# instalar_tarea_programada.ps1
# Registra una tarea del Programador de tareas de Windows que ejecuta el bot sin
# ventana y sobrevive a reinicios (no hace falta dejar ninguna consola abierta).
#
# La tarea lanza "run_scheduler.py --once" cada N minutos (30 por defecto). Ese comando
# decide si toca generar vídeo (cada SCHEDULER_HOURS horas, 8 por defecto), así que
# comprobarlo a menudo es barato y asegura que, tras un reinicio o con el PC apagado,
# se recupera el hueco en cuanto sea posible.
#
# Uso (PowerShell, desde la carpeta del proyecto):
#   .\instalar_tarea_programada.ps1                  # instala (o reinstala) la tarea
#   .\instalar_tarea_programada.ps1 -EveryMinutes 15 # comprueba cada 15 minutos
#   .\instalar_tarea_programada.ps1 -Remove          # la elimina
#
# La tarea solo se ejecuta con tu sesión de Windows iniciada (así puede mostrar avisos).
# Si ya usas "python run_scheduler.py" en una ventana, no hace falta: los dos comparten
# el mismo estado y un bloqueo evita que se pisen, pero basta con uno.

param(
    [int]$EveryMinutes = 30,
    [switch]$Remove
)

$taskName = "RedditVideoBot"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

if ($Remove) {
    if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
        Write-Host "Tarea '$taskName' eliminada."
    } else {
        Write-Host "La tarea '$taskName' no existe."
    }
    exit 0
}

$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) {
    Write-Error "No encuentro $pythonw. Crea primero el entorno virtual (ver README.md)."
    exit 1
}
if ($EveryMinutes -lt 5) {
    Write-Error "-EveryMinutes debe ser 5 o más."
    exit 1
}

$action = New-ScheduledTaskAction `
    -Execute $pythonw `
    -Argument "`"$root\run_scheduler.py`" --once" `
    -WorkingDirectory $root

$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
    -RepetitionInterval (New-TimeSpan -Minutes $EveryMinutes) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBattery `
    -ExecutionTimeLimit (New-TimeSpan -Hours 4)

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Genera un vídeo de historias cada SCHEDULER_HOURS horas (run_scheduler.py --once)." `
    -Force | Out-Null

Write-Host "Tarea '$taskName' instalada: comprueba cada $EveryMinutes minutos si toca generar un vídeo."
Write-Host "Registro del programador: $root\logs\scheduler.log"
Write-Host "Para quitarla: .\instalar_tarea_programada.ps1 -Remove"
