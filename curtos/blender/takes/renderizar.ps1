# Renderiza as tomadas (72 quadros, 24 fps) e codifica cada uma em MP4 H.264 crf 16 com leve vinheta e grao.
# Uso: .\renderizar.ps1 [-Saida <pasta dos mp4>] [-Quadros <pasta temporaria>] [t01-... t02-...]
#
# Modo rapido (-Rapido): o Blender renderiza 540x960 a 12 qps (37 quadros: 1,3,...,73), o RIFE
# dobra para 24 qps, o Real-ESRGAN amplia 2x e o ffmpeg poe vinheta e grao. Saida em <Saida>\rapido.
#   -Blur vetor   Vector Blur no compositor (passe de vetor); com mar animado o Eevee fica 2,3x mais lento
#   -Blur rife    (padrao) sem blur no Blender; RIFE interpola (48 qps) e cada quadro final mistura 3
#                 vizinhos (1-2-1), um obturador de ~180 graus que borra tambem nuvens e mar
#   -Blur nenhum  sem motion blur
#   -Modelo realesr-animevideov3 (x2 direto) | realesrgan-x4plus (x4 e reduz para 1080x1920)
# Aceleracoes do modo rapido (todas ligadas por padrao):
#   - uma unica sessao do Blender renderiza todas as tomadas (lote.py), sem reabrir o programa;
#   - enquanto o Blender faz a tomada N+1, a N passa por RIFE/ESRGAN e e gravada em segundo plano;
#   - MP4 intermediario em NVENC (h264_nvenc cq 16), ou x264 veryfast crf 16 se nao houver NVENC;
#   - --leve no Blender: Eevee com no maximo 20 amostras e volume 48 amostras/tile 4;
#   - tomadas de camera lenta ($Lentas: ceu, nuvens, por do sol) a 8 qps (passo 3) + RIFE 6x;
#   - cache: cada MP4 tem um <nome>.hash (script da tomada + comum.py + biblioteca.py + parametros);
#     se nada mudou a tomada e pulada. -Forcar renderiza de novo mesmo assim.
#   -SemLeve desliga o --leve e as tomadas a 8 qps (qualidade do modo rapido antigo).
# Outros videos: -Video <id> procura os scripts em takes\<id>\ (se a pasta existir; senao -Pasta) e grava em
#   Biblioteca\tomadas\<id>. -SemSubpasta grava o modo rapido direto em <Saida> (sem \rapido).
#   -Lentas: so o ceu azul tem lista padrao; nos outros videos passe a lista (ex.: -Lentas t02-,t13-).
[CmdletBinding(PositionalBinding = $false)]
param(
  [string]$Video = "ceu-azul-blender",
  [string]$Pasta = "",
  [string]$Saida = "C:\Projetos IA\Biblioteca\tomadas\$Video",   # MP4 nao entram no git
  [string]$Quadros = "$env:TEMP\takes-quadros",
  [string]$Blender = "C:\Projetos IA\Ferramentas\Blender 5.3\blender.exe",
  [switch]$Rapido,
  [ValidateSet("vetor", "rife", "nenhum")][string]$Blur = "rife",
  [ValidateSet("realesr-animevideov3", "realesrgan-x4plus")][string]$Modelo = "realesr-animevideov3",
  [string]$Rife = "C:\Projetos IA\Ferramentas\rife-ncnn-vulkan\rife-ncnn-vulkan.exe",
  [string]$Esrgan = "C:\Projetos IA\Ferramentas\realesrgan-ncnn-vulkan\realesrgan-ncnn-vulkan.exe",
  [string[]]$Lentas,
  [switch]$SemSubpasta,
  [switch]$SemLeve,
  [switch]$Forcar,
  [Parameter(ValueFromRemainingArguments = $true)][string[]]$Nomes
)
if (-not $Pasta) { $Pasta = if (Test-Path "$PSScriptRoot\$Video") { "$PSScriptRoot\$Video" } else { $PSScriptRoot } }
if (-not $PSBoundParameters.ContainsKey("Lentas")) { $Lentas = if ($Pasta -eq $PSScriptRoot) { @("t01-", "t06-", "t09-", "t10-") } else { @() } }
if (-not $Nomes) { $Nomes = Get-ChildItem "$Pasta\t*.py" | Sort-Object Name | ForEach-Object BaseName }
if ($Rapido) { if (-not $SemSubpasta) { $Saida = Join-Path $Saida "rapido" }; $Quadros = "$Quadros-$Video-rapido" }
New-Item -ItemType Directory -Force $Saida | Out-Null
$vinheta = "vignette=angle=PI/6,noise=alls=5:allf=t,format=yuv420p"
$total = [Diagnostics.Stopwatch]::StartNew()

function Limpar-Pasta($p) { if (Test-Path $p) { Remove-Item -Recurse -Force $p }; New-Item -ItemType Directory -Force $p | Out-Null }

if (-not $Rapido) {
  foreach ($n in $Nomes) {
    $q = Join-Path $Quadros $n
    Limpar-Pasta $q
    $t = [Diagnostics.Stopwatch]::StartNew()
    & $Blender -b --factory-startup -P "$Pasta\$n.py" -- --anim "$q\f_" 2>&1 | Select-String 'Traceback|^  File|\[ok\]' | ForEach-Object Line
    $r = $t.Elapsed.TotalSeconds
    ffmpeg -y -loglevel error -framerate 24 -i "$q\f_%04d.png" -vf $vinheta `
      -c:v libx264 -preset slow -crf 16 -r 24 -movflags +faststart "$Saida\$n.mp4"
    "{0}  render {1:N0} s  ({2:N1} s/quadro)  total {3:N0} min" -f $n, $r, ($r / 72), $total.Elapsed.TotalMinutes
  }
  return
}

# ------------------------------------------------------------------ modo rapido
$VersaoPos = "pos-v2"   # mude quando o pos-processamento (RIFE/mistura/ESRGAN/ffmpeg) mudar, para invalidar o cache

# codificador do MP4 intermediario: NVENC se existir
$nvenc = $false
ffmpeg -hide_banner -loglevel error -f lavfi -i "color=black:s=256x256:d=0.1" -c:v h264_nvenc -f null - 2>$null
if ($LASTEXITCODE -eq 0) { $nvenc = $true }
$codec = if ($nvenc) { "-c:v h264_nvenc -preset p6 -tune hq -rc vbr -cq 16 -b:v 0" } else { "-c:v libx264 -preset veryfast -crf 16" }

function Get-Sha1([byte[]]$b) { ([Security.Cryptography.SHA1]::Create().ComputeHash($b) | ForEach-Object { $_.ToString("x2") }) -join "" }
$baseBytes = [IO.File]::ReadAllBytes("$PSScriptRoot\comum.py") + [IO.File]::ReadAllBytes("$PSScriptRoot\..\biblioteca.py")
# modulos auxiliares da pasta do video (ex.: concreto-romano\cr.py) tambem invalidam o cache
if ($Pasta -ne $PSScriptRoot) { foreach ($aux in Get-ChildItem "$Pasta\*.py" | Where-Object { $_.Name -notlike "t*" } | Sort-Object Name) { $baseBytes += [IO.File]::ReadAllBytes($aux.FullName) } }

$tarefas = @()
foreach ($n in $Nomes) {
  $lenta = -not $SemLeve -and ($Lentas | Where-Object { $n.StartsWith($_) })
  $passo = if ($lenta) { 3 } else { 2 }
  $args_ = @("--rapido", "--passo", "$passo")
  if ($Blur -ne "vetor") { $args_ += "--sem-blur" }
  if (-not $SemLeve) { $args_ += "--leve" }
  $param = "$VersaoPos|$Blur|$Modelo|$($args_ -join ' ')|$codec"
  $hash = Get-Sha1 ([IO.File]::ReadAllBytes("$Pasta\$n.py") + $baseBytes + [Text.Encoding]::UTF8.GetBytes($param))
  $mp4 = "$Saida\$n.mp4"; $hf = "$Saida\$n.hash"
  if (-not $Forcar -and (Test-Path $mp4) -and (Test-Path $hf) -and ((Get-Content $hf -Raw).Trim() -eq $hash)) {
    "{0}  cache (nada mudou)" -f $n
    continue
  }
  $q = Join-Path $Quadros $n
  Limpar-Pasta $q; New-Item -ItemType Directory -Force "$q\entrada" | Out-Null
  $tarefas += [pscustomobject]@{ Nome = $n; Q = $q; Passo = $passo; Args = $args_; Hash = $hash; Mp4 = $mp4; HashArq = $hf; Marca = "$q\pronto.json" }
}
if (-not $tarefas) { "tudo em cache: {0:N1} s" -f $total.Elapsed.TotalSeconds; return }

# 1) uma sessao do Blender para todas as tomadas pendentes (segundo plano)
$lista = "$Quadros\lista.json"
New-Item -ItemType Directory -Force $Quadros | Out-Null
$itens = foreach ($t in $tarefas) {
  @{ script = "$Pasta\$($t.Nome).py"; args = @("--anim", "$($t.Q)\entrada\f_") + $t.Args; marca = $t.Marca }
}
ConvertTo-Json -InputObject @($itens) -Depth 5 | Out-File -Encoding utf8 $lista
$logB = "$Quadros\blender.log"
$pb = Start-Process -FilePath $Blender -NoNewWindow -PassThru -RedirectStandardOutput $logB -RedirectStandardError "$logB.err" `
  -ArgumentList @("-b", "--factory-startup", "-P", "`"$PSScriptRoot\lote.py`"", "--", "--lista", "`"$lista`"")
"blender: 1 sessao para {0} tomadas  (codificador {1})" -f $tarefas.Count, $(if ($nvenc) { "NVENC" } else { "x264 veryfast" })

# 2) conforme cada tomada fica pronta: RIFE + mistura + ESRGAN aqui, MP4 em segundo plano
$gravando = @()
foreach ($t in $tarefas) {
  while (-not (Test-Path $t.Marca)) {
    if ($pb.HasExited) { break }
    Start-Sleep -Milliseconds 500
  }
  if (-not (Test-Path $t.Marca)) { "{0}  ERRO: o Blender fechou antes (veja {1})" -f $t.Nome, $logB; continue }
  $m = Get-Content $t.Marca -Raw | ConvertFrom-Json
  if (-not $m.ok) { "{0}  ERRO no Blender:`n{1}" -f $t.Nome, $m.erro; continue }
  $q = $t.Q
  $nIn = (Get-ChildItem "$q\entrada\f_*.png").Count
  $tp = [Diagnostics.Stopwatch]::StartNew()
  $qr = "$q\rife"; $q24 = "$q\q24"; $qe = "$q\esr"
  Limpar-Pasta $qr; Limpar-Pasta $q24; Limpar-Pasta $qe
  $mult = if ($Blur -eq "rife") { 2 * $t.Passo } else { $t.Passo }      # chega em 48 qps (rife) ou 24 qps
  & $Rife -i "$q\entrada" -o $qr -m rife-v4.6 -n ($nIn * $mult) 2>&1 | Out-Null
  $tRife = $tp.Elapsed.TotalSeconds
  if ($Blur -eq "rife") {
    ffmpeg -y -loglevel error -framerate 48 -i "$qr\%08d.png" `
      -vf "tmix=frames=3:weights='1 2 1',select='mod(n\,2)'" -fps_mode passthrough -frames:v 72 "$q24\%04d.png"
  } else {
    ffmpeg -y -loglevel error -framerate 24 -i "$qr\%08d.png" -frames:v 72 "$q24\%04d.png"
  }
  $esc = if ($Modelo -eq "realesrgan-x4plus") { 4 } else { 2 }
  $t0 = $tp.Elapsed.TotalSeconds
  & $Esrgan -i $q24 -o $qe -n $Modelo -s $esc -f png 2>&1 | Out-Null
  $tEsr = $tp.Elapsed.TotalSeconds - $t0
  $ffArgs = "-y -loglevel error -framerate 24 -i `"$qe\%04d.png`" -vf `"scale=1080:1920:flags=lanczos,$vinheta`" $codec -r 24 -movflags +faststart `"$($t.Mp4)`""
  $pf = Start-Process ffmpeg -ArgumentList $ffArgs -NoNewWindow -PassThru
  $null = $pf.Handle   # sem isto o ExitCode do Start-Process volta vazio no PowerShell 5.1
  $gravando += [pscustomobject]@{ T = $t; P = $pf; Inicio = $total.Elapsed.TotalSeconds }
  "{0}  [passo {1}, {2} quadros{3}]  blender {4:N0} s ({5:N1} s/quadro)  rife+mistura {6:N0} s  esrgan {7:N0} s  (lote {8:N1} min)" -f `
    $t.Nome, $t.Passo, $nIn, $(if ($SemLeve) { "" } else { ", leve" }), $m.segundos, ($m.segundos / [math]::Max(1, $nIn)), $tRife, $tEsr, $total.Elapsed.TotalMinutes
}
foreach ($g in $gravando) {
  $g.P.WaitForExit()
  if ($g.P.ExitCode -eq 0 -and (Test-Path $g.T.Mp4)) {
    Set-Content -Encoding ascii $g.T.HashArq $g.T.Hash
  } else { "{0}  ERRO ao gravar o MP4 (ffmpeg {1})" -f $g.T.Nome, $g.P.ExitCode }
}
if (-not $pb.HasExited) { $pb.WaitForExit() }
"lote completo: {0:N1} min  ({1} tomadas renderizadas)" -f $total.Elapsed.TotalMinutes, $tarefas.Count
