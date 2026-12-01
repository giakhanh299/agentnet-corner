$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$python = (Get-Command python -ErrorAction Stop).Source
$windowless = Join-Path (Split-Path -Parent $python) 'pythonw.exe'
if (Test-Path -LiteralPath $windowless) { $python = $windowless }
$worker = Join-Path $repo 'studio\pipeline\daily_stickman.py'
$name = 'AgentNet-Stickman-Daily'
$existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($existing) {
    $managed = @($existing.Actions | Where-Object { $_.Arguments -like "*$worker*" })
    if ($managed.Count -eq 0) { throw 'Task name is already owned by a different action.' }
}
$localZone = [TimeZoneInfo]::Local
$bangkokZone = [TimeZoneInfo]::FindSystemTimeZoneById('SE Asia Standard Time')
$bangkokDay = [TimeZoneInfo]::ConvertTimeFromUtc([DateTime]::UtcNow, $bangkokZone).ToString('yyyy-MM-dd')
$bangkokTime = [DateTimeOffset]::Parse($bangkokDay + 'T20:30:00+07:00')
$hostTime = [TimeZoneInfo]::ConvertTime($bangkokTime, $localZone).DateTime
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute $python -Argument ('"' + $worker + '"') -WorkingDirectory $repo
$daily = New-ScheduledTaskTrigger -Daily -At $hostTime.ToString('HH:mm')
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 5)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$task = New-ScheduledTask -Action $action -Trigger @($daily, $logon) -Settings $settings -Principal $principal `
    -Description 'Render one unique queued Stickman video per Bangkok day at 20:30; stage for human approval only.'
Register-ScheduledTask -TaskName $name -InputObject $task -Force | Out-Null
Get-ScheduledTask -TaskName $name | Select-Object TaskName, State
Get-ScheduledTaskInfo -TaskName $name | Select-Object NextRunTime, LastTaskResult
