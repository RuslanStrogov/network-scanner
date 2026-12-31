# =============================================================================
#  uninstall.ps1 — удаление задач network-scanner из Windows Task Scheduler.
# =============================================================================
$ErrorActionPreference = "SilentlyContinue"
foreach ($name in @("network-scanner", "network-scanner-api")) {
    if (Get-ScheduledTask -TaskName $name) {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
        Write-Host "▸ Задача '$name' удалена" -ForegroundColor Cyan
    } else {
        Write-Host "· Задача '$name' не найдена"
    }
}
