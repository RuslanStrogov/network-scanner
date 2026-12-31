# =============================================================================
#  install.ps1 — установка network-scanner как задачи Windows Task Scheduler.
#
#  Запуск (PowerShell):
#    powershell -ExecutionPolicy Bypass -File .\deploy\windows\install.ps1
#    powershell -ExecutionPolicy Bypass -File .\deploy\windows\install.ps1 -IntervalMinutes 5 -Api
#
#  Параметры:
#    -IntervalMinutes N   период запуска в минутах (по умолчанию 5)
#    -Api                 дополнительно поднять API/дашборд при входе в систему
#    -Python <path>       путь к python.exe (по умолчанию из .venv или из PATH)
# =============================================================================
param(
    [int]$IntervalMinutes = 5,
    [switch]$Api,
    [string]$Python = ""
)

$ErrorActionPreference = "Stop"
$Proj = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$TaskName = "network-scanner"

function Fail($msg) { Write-Host "✗ $msg" -ForegroundColor Red; exit 1 }
function Say($msg)  { Write-Host "▸ $msg" -ForegroundColor Cyan }

# --- проверка python -----------------------------------------------------
if (-not $Python) {
    $venvPy = Join-Path $Proj ".venv\Scripts\python.exe"
    if (Test-Path $venvPy) {
        $Python = $venvPy
    } else {
        $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
        if (-not $cmd) { Fail "Python не найден. Установите Python 3.10+ и повторите." }
        $Python = $cmd.Source
    }
}
if (-not (Test-Path $Python)) { Fail "python.exe не найден: $Python" }
Say "Python: $Python"
Say "Проект: $Proj"

if (-not (Test-Path (Join-Path $Proj ".env"))) {
    Write-Host "! .env не найден — скопируйте .env.example в .env и заполните настройки." -ForegroundColor Yellow
}
if (-not (Get-Command nmap -ErrorAction SilentlyContinue)) {
    Write-Host "! nmap не найден — установите с https://nmap.org/download.html" -ForegroundColor Yellow
}

# --- задача для сканера --------------------------------------------------
$action = New-ScheduledTaskAction -Execute $Python -Argument "sync.py --quiet" -WorkingDirectory $Proj
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
    -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Settings $settings -Description "network-scanner: скан локальной сети и алерты" -Force | Out-Null
Say "Задача '$TaskName' зарегистрирована (каждые $IntervalMinutes мин)"

# --- опционально API -----------------------------------------------------
if ($Api) {
    $apiAction = New-ScheduledTaskAction -Execute $Python -Argument "-m api.rest" -WorkingDirectory $Proj
    $apiTrigger = New-ScheduledTaskTrigger -AtLogOn
    $apiSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Days 0)
    Register-ScheduledTask -TaskName "$TaskName-api" -Action $apiAction -Trigger $apiTrigger `
        -Settings $apiSettings -Description "network-scanner: API + дашборд" -Force | Out-Null
    Say "Задача '$TaskName-api' зарегистрирована (при входе в систему)"
}

Write-Host "`nГотово." -ForegroundColor Green
Write-Host "  Запустить сейчас:  Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "  Статус:            Get-ScheduledTask -TaskName '$TaskName' | Get-ScheduledTaskInfo"
Write-Host "  Удалить:           .\deploy\windows\uninstall.ps1"
