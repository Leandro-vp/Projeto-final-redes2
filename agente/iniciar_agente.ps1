# F4.4 - HOST WINDOWS: iniciar_agente.ps1 (fica em C:\agente-vbox\)
# Lê agente.env (linhas CHAVE=VALOR) para variáveis de ambiente e inicia o agente.
# Rodado pela Tarefa Agendada criada em instalar_agente_windows.ps1 (ou à mão para testar).
$pasta = Split-Path -Parent $MyInvocation.MyCommand.Path
Get-Content (Join-Path $pasta "agente.env") | ForEach-Object {
    $l = $_.Trim()
    if ($l -and -not $l.StartsWith("#") -and $l.Contains("=")) {
        $k, $v = $l.Split("=", 2)
        [Environment]::SetEnvironmentVariable($k.Trim(), $v.Trim(), "Process")
    }
}
if (-not $env:VBOXMANAGE) { $env:VBOXMANAGE = "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" }
$log = Join-Path $pasta "agente.log"
& python (Join-Path $pasta "agente_vbox.py") *>> $log
