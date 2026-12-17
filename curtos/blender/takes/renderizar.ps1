# Renderiza as tomadas (72 quadros, 24 fps) e codifica cada uma em MP4 H.264 crf 16 com leve vinheta e grao.
# Uso: .\renderizar.ps1 [-Saida <pasta dos mp4>] [-Quadros <pasta temporaria>] [t01-... t02-...]
#
# Modo rapido (-Rapido): o Blender renderiza 540x960 a 12 qps (37 quadros: 1,3,...,73), o RIFE
# dobra para 24 qps, o Real-ESRGAN amplia 2x e o ffmpeg poe vinheta e grao. Saida em <Saida>\rapido.
#   -Blur vetor   Vector Blur no compositor (passe de vetor); com mar animado o Eevee fica 2,3x mais lento
#   -Blur rife    (padrao) sem blur no Blender; RIFE interpola 4x (48 qps) e cada quadro final mistura 3
#                 vizinhos (1-2-1), um obturador de ~180 graus que borra tambem nuvens e mar
#   -Blur nenhum  sem motion blur
#   -Modelo realesr-animevideov3 (x2 direto) | realesrgan-x4plus (x4 e reduz para 1080x1920)
[CmdletBinding(PositionalBinding = $false)]
param(
  [string]$Video = "ceu-azul-blender",
  [string]$Saida = "C:\Projetos IA\Biblioteca\tomadas\$Video",   # MP4 nao entram no git
  [string]$Quadros = "$env:TEMP\takes-quadros",
  [string]$Blender = "C:\Projetos IA\Ferramentas\Blender 5.3\blender.exe",
  [switch]$Rapido,
  [ValidateSet("vetor", "rife", "nenhum")][string]$Blur = "rife",
  [ValidateSet("realesr-animevideov3", "realesrgan-x4plus")][string]$Modelo = "realesr-animevideov3",
  [string]$Rife = "C:\Projetos IA\Ferramentas\rife-ncnn-vulkan\rife-ncnn-vulkan.exe",
  [string]$Esrgan = "C:\Projetos IA\Ferramentas\realesrgan-ncnn-vulkan\realesrgan-ncnn-vulkan.exe",
  [Parameter(ValueFromRemainingArguments = $true)][string[]]$Nomes
)
if (-not $Nomes) { $Nomes = Get-ChildItem "$PSScriptRoot\t*.py" | Sort-Object Name | ForEach-Object BaseName }
if ($Rapido) { $Saida = Join-Path $Saida "rapido"; $Quadros = "$Quadros-rapido" }
New-Item -ItemType Directory -Force $Saida | Out-Null
$vinheta = "vignette=angle=PI/6,noise=alls=5:allf=t,format=yuv420p"
$total = [Diagnostics.Stopwatch]::StartNew()

function Limpar-Pasta($p) { if (Test-Path $p) { Remove-Item -Recurse -Force $p }; New-Item -ItemType Directory -Force $p | Out-Null }

foreach ($n in $Nomes) {
  $q = Join-Path $Quadros $n
  Limpar-Pasta $q
  $t = [Diagnostics.Stopwatch]::StartNew()
  $extra = @()
  if ($Rapido) { $extra += "--rapido"; if ($Blur -ne "vetor") { $extra += "--sem-blur" } }
  & $Blender -b --factory-startup -P "$PSScriptRoot\$n.py" -- --anim "$q\f_" @extra 2>&1 | Select-String 'Traceback|^  File|\[ok\]|vector blur' | ForEach-Object Line
  $r = $t.Elapsed.TotalSeconds
  if (-not $Rapido) {
    ffmpeg -y -loglevel error -framerate 24 -i "$q\f_%04d.png" -vf $vinheta `
      -c:v libx264 -preset slow -crf 16 -r 24 -movflags +faststart "$Saida\$n.mp4"
    "{0}  render {1:N0} s  ({2:N1} s/quadro)  total {3:N0} min" -f $n, $r, ($r / 72), $total.Elapsed.TotalMinutes
    continue
  }
  $nIn = (Get-ChildItem "$q\f_*.png").Count                      # 37
  # 1) RIFE: 2x (24 qps) ou 4x (48 qps, para o blur por mistura)
  $t = [Diagnostics.Stopwatch]::StartNew()
  $qr = "$q\rife"; $q24 = "$q\q24"; $qe = "$q\esr"
  Limpar-Pasta $qr; Limpar-Pasta $q24; Limpar-Pasta $qe
  $mult = if ($Blur -eq "rife") { 4 } else { 2 }
  New-Item -ItemType Directory -Force "$q\entrada" | Out-Null
  Get-ChildItem "$q\f_*.png" | Move-Item -Destination "$q\entrada"
  & $Rife -i "$q\entrada" -o $qr -m rife-v4.6 -n ($nIn * $mult) 2>&1 | Out-Null
  $tRife = $t.Elapsed.TotalSeconds
  # 2) 72 quadros de 24 qps em 540x960 (no modo rife, mistura 1-2-1 centrada em cada quadro)
  $t = [Diagnostics.Stopwatch]::StartNew()
  if ($Blur -eq "rife") {
    ffmpeg -y -loglevel error -framerate 48 -i "$qr\%08d.png" `
      -vf "tmix=frames=3:weights='1 2 1',select='mod(n\,2)'" -fps_mode passthrough -frames:v 72 "$q24\%04d.png"
  } else {
    ffmpeg -y -loglevel error -framerate 24 -i "$qr\%08d.png" -frames:v 72 "$q24\%04d.png"
  }
  $tMix = $t.Elapsed.TotalSeconds
  # 3) Real-ESRGAN 2x (ou 4x e reduz)
  $t = [Diagnostics.Stopwatch]::StartNew()
  $esc = if ($Modelo -eq "realesrgan-x4plus") { 4 } else { 2 }
  & $Esrgan -i $q24 -o $qe -n $Modelo -s $esc -f png 2>&1 | Out-Null
  $tEsr = $t.Elapsed.TotalSeconds
  # 4) MP4 final 1080x1920, vinheta e grao, crf 16
  $t = [Diagnostics.Stopwatch]::StartNew()
  ffmpeg -y -loglevel error -framerate 24 -i "$qe\%04d.png" -vf "scale=1080:1920:flags=lanczos,$vinheta" `
    -c:v libx264 -preset slow -crf 16 -r 24 -movflags +faststart "$Saida\$n.mp4"
  $tEnc = $t.Elapsed.TotalSeconds
  $soma = $r + $tRife + $tMix + $tEsr + $tEnc
  "{0}  [rapido blur={1} {2}]  blender {3:N0} s ({4:N1} s/quadro)  rife {5:N0} s  mistura {6:N0} s  esrgan {7:N0} s  mp4 {8:N0} s  = {9:N1} min  (lote {10:N0} min)" -f `
    $n, $Blur, $Modelo, $r, ($r / $nIn), $tRife, $tMix, $tEsr, $tEnc, ($soma / 60), $total.Elapsed.TotalMinutes
}
