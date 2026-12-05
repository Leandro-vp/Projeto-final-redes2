# F4.4 - HOST WINDOWS: instalar_agente_windows.ps1
# Executar no PowerShell COMO ADMINISTRADOR, dentro de C:\agente-vbox\ (onde estão os arquivos do agente).
#   Set-ExecutionPolicy -Scope Process Bypass
#   .\instalar_agente_windows.ps1
# Cria: regra de firewall (porta 8765 só para 192.168.56.10) e uma Tarefa Agendada que
# inicia o agente no logon do SEU usuário (o dono das VMs do VirtualBox).
$pasta = "C:\agente-vbox"
$usuario = "$env:USERDOMAIN\$env:USERNAME"

# 1) Firewall: só o Debian (host-only) alcança o agente
Remove-NetFirewallRule -DisplayName "Agente VBox Console N2" -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "Agente VBox Console N2" -Direction Inbound -Protocol TCP `
    -LocalPort 8765 -RemoteAddress 192.168.56.10 -Action Allow -Profile Any | Out-Null

# 2) Tarefa agendada no logon (roda como o usuário atual, sem privilégio elevado)
$acao = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$pasta\iniciar_agente.ps1`""
$gatilho = New-ScheduledTaskTrigger -AtLogOn -User $usuario
$config = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit (New-TimeSpan -Days 0)
Unregister-ScheduledTask -TaskName "AgenteVBoxConsoleN2" -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName "AgenteVBoxConsoleN2" -Action $acao -Trigger $gatilho -Settings $config `
    -User $usuario -RunLevel Limited | Out-Null

Start-ScheduledTask -TaskName "AgenteVBoxConsoleN2"
Start-Sleep -Seconds 3
Get-ScheduledTask -TaskName "AgenteVBoxConsoleN2" | Select-Object TaskName, State
Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | Select-Object LocalAddress, LocalPort
Write-Host "Log do agente: $pasta\agente.log"
