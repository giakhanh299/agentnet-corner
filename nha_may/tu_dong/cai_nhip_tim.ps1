# Đăng ký 1 tác vụ Windows "NhaMay-NhipTim": cứ 15 phút gọi bộ chạy worker một lần.
# Chế độ thử hay thật nằm ở nha_may/tu_dong/lich.json ("che_do"), KHÔNG nằm ở đây.
#   Cài:  powershell -ExecutionPolicy Bypass -File nha_may\tu_dong\cai_nhip_tim.ps1
#   Gỡ:   powershell -ExecutionPolicy Bypass -File nha_may\tu_dong\cai_nhip_tim.ps1 -Go
param([switch]$Go)
$ErrorActionPreference = 'Stop'
$name = 'NhaMay-NhipTim'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$worker = Join-Path $repo 'nha_may\tu_dong\chay.py'

$existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($existing) {
    $managed = @($existing.Actions | Where-Object { $_.Arguments -like "*$worker*" })
    if ($managed.Count -eq 0) { throw "Tên tác vụ $name đang thuộc về việc khác, không ghi đè." }
}
if ($Go) {
    if ($existing) { Unregister-ScheduledTask -TaskName $name -Confirm:$false }
    "Đã gỡ $name"
    return
}

$python = (Get-Command python -ErrorAction Stop).Source
$windowless = Join-Path (Split-Path -Parent $python) 'pythonw.exe'
if (Test-Path -LiteralPath $windowless) { $python = $windowless }
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name

$action = New-ScheduledTaskAction -Execute $python -Argument ('"' + $worker + '" --tu-dong') -WorkingDirectory $repo
$nhip = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 15)
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 50)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$task = New-ScheduledTask -Action $action -Trigger @($nhip, $logon) -Settings $settings -Principal $principal `
    -Description 'Nhà máy nội dung AI: nhịp tim 15 phút, chạy các nhóm worker đến lượt (xem nha_may/tu_dong/lich.json).'
Register-ScheduledTask -TaskName $name -InputObject $task -Force | Out-Null
Get-ScheduledTask -TaskName $name | Select-Object TaskName, State
Get-ScheduledTaskInfo -TaskName $name | Select-Object NextRunTime, LastTaskResult
