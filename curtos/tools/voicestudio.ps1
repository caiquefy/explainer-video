# VoiceStudio sob demanda: abre so para gerar voz ou transcrever e fecha logo depois (libera VRAM e RAM).
#
#   .\voicestudio.ps1 abrir      # abre (se estiver fechado) e espera a API responder em http://127.0.0.1:3900
#   .\voicestudio.ps1 fechar     # fecha o app e o backend Python dele
#   .\voicestudio.ps1 status
#
# Em outro script (dot-source):
#   . "$PSScriptRoot\voicestudio.ps1"
#   $abriu = Open-VoiceStudio
#   try { ...chamadas a /v1/audio/speech ou /v1/audio/transcriptions... }
#   finally { Close-VoiceStudio }
[CmdletBinding()]
param([ValidateSet("abrir", "fechar", "status", "")][string]$Acao = "")

$script:VsExe = if ($env:VOICESTUDIO_EXE) { $env:VOICESTUDIO_EXE } else { "C:\Projetos IA\Ferramentas\VoiceStudio\VoiceStudio.exe" }
$script:VsDir = Split-Path $script:VsExe
$script:VsApi = if ($env:VOICESTUDIO_API) { $env:VOICESTUDIO_API } else { "http://127.0.0.1:3900" }

function Get-VoiceStudioProcess {
  Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($script:VsDir, [StringComparison]::OrdinalIgnoreCase) }
}

function Test-VoiceStudioApi {
  try { $null = Invoke-WebRequest "$($script:VsApi)/health" -UseBasicParsing -TimeoutSec 3; $true } catch { $false }
}

function Open-VoiceStudio([int]$TimeoutSec = 240) {
  if (Test-VoiceStudioApi) { Write-Host "VoiceStudio ja estava aberto"; return $false }
  if (-not (Get-VoiceStudioProcess)) { Start-Process -FilePath $script:VsExe -WorkingDirectory $script:VsDir -WindowStyle Minimized | Out-Null }
  $sw = [Diagnostics.Stopwatch]::StartNew()
  while ($sw.Elapsed.TotalSeconds -lt $TimeoutSec) {
    if (Test-VoiceStudioApi) { Write-Host ("VoiceStudio pronto em {0:N0} s" -f $sw.Elapsed.TotalSeconds); return $true }
    Start-Sleep -Seconds 2
  }
  throw "VoiceStudio nao respondeu em $($script:VsApi)/health depois de $TimeoutSec s"
}

function Close-VoiceStudio {
  $ps = @(Get-VoiceStudioProcess)
  if (-not $ps) { Write-Host "VoiceStudio ja estava fechado"; return }
  # primeiro pede para a janela principal fechar; o que sobrar (backend Python) e encerrado
  Get-Process -Id ($ps | ForEach-Object ProcessId) -ErrorAction SilentlyContinue | Where-Object MainWindowHandle -ne 0 | ForEach-Object { $null = $_.CloseMainWindow() }
  Start-Sleep -Seconds 5
  foreach ($p in @(Get-VoiceStudioProcess)) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
  Write-Host ("VoiceStudio fechado ({0} processos)" -f $ps.Count)
}

switch ($Acao) {
  "abrir" { $null = Open-VoiceStudio }
  "fechar" { Close-VoiceStudio }
  "status" { "processos: {0}  api: {1}" -f @(Get-VoiceStudioProcess).Count, $(if (Test-VoiceStudioApi) { "respondendo" } else { "fora do ar" }) }
}
