# Renderiza as tomadas (72 quadros, 24 fps) e codifica cada uma em MP4 H.264 crf 16 com leve vinheta e grao.
# Uso: .\renderizar.ps1 [-Saida <pasta dos mp4>] [-Quadros <pasta temporaria>] [t01-... t02-...]
param(
  [string]$Video = "ceu-azul-blender",
  [string]$Saida = "C:\Projetos IA\Biblioteca\tomadas\$Video",   # MP4 nao entram no git
  [string]$Quadros = "$env:TEMP\takes-quadros",
  [string]$Blender = "C:\Projetos IA\Ferramentas\Blender 5.3\blender.exe",
  [Parameter(ValueFromRemainingArguments = $true)][string[]]$Nomes
)
if (-not $Nomes) { $Nomes = Get-ChildItem "$PSScriptRoot\t*.py" | Sort-Object Name | ForEach-Object BaseName }
New-Item -ItemType Directory -Force $Saida | Out-Null
$total = [Diagnostics.Stopwatch]::StartNew()
foreach ($n in $Nomes) {
  $q = Join-Path $Quadros $n
  New-Item -ItemType Directory -Force $q | Out-Null
  $t = [Diagnostics.Stopwatch]::StartNew()
  & $Blender -b --factory-startup -P "$PSScriptRoot\$n.py" -- --anim "$q\f_" 2>&1 | Select-String 'Traceback|^  File|\[ok\]' | ForEach-Object Line
  $r = $t.Elapsed.TotalSeconds
  ffmpeg -y -loglevel error -framerate 24 -i "$q\f_%04d.png" `
    -vf "vignette=angle=PI/6,noise=alls=5:allf=t,format=yuv420p" `
    -c:v libx264 -preset slow -crf 16 -r 24 -movflags +faststart "$Saida\$n.mp4"
  "{0}  render {1:N0} s  ({2:N1} s/quadro)  total {3:N0} min" -f $n, $r, ($r / 72), $total.Elapsed.TotalMinutes
}
