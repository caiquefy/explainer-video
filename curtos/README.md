# curtos — vídeos curtos 9:16 em PT-BR

Fluxo próprio do fork para vídeos de explicação de 25 a 40 s (TikTok, Reels e Shorts), narrados
pelo **VoiceStudio**. É independente do Motion Educator: não usa nada dele e não mexe nele.
Usa o motor deste repositório (`core/render` para gerar o MP4 e `core/audio/mix_master.py` para
a trilha e os efeitos, com o volume final em -14 LUFS).

```
curtos/
  template/index.html   layout vertical desenhado num canvas, tudo em função de t
  canais/_modelo/       modelo de canal.json
  tools/novo-canal.mjs  cria a pasta de um canal (canal.json, filmes/, videos/)
  tools/canais.mjs      painel: canais e situação de cada filme
  tools/novo.mjs        cria a pasta de um filme (dentro de um canal ou avulso)
  tools/storyboard.mjs  confere o roteiro, gera storyboard.md e a folha de contato, aprova
  tools/voz.mjs         adaptador do VoiceStudio: take + words.json -> timing.json + legendas.srt
  tools/build.mjs       render final do MP4 (para com erro em vez de sair mudo)
  tools/test.mjs        testes rápidos (npm run test:curtos)
  exemplo/ceu-azul/     filme de exemplo ("Por que o céu é azul?")
```

## Vários canais

Cada canal é uma pasta com um `canal.json` (identidade e regras) e os filmes dentro dela.
Assim dá para tocar quantos canais quiser com a mesma ferramenta:

```
canais/                       # em qualquer lugar do PC
  explica-ai/
    canal.json                # cores, @, voz, fecho, música, limites de legenda e duração
    filmes/ceu-azul/          # film.json, take, timing.json, legendas.srt, out/
    videos/ceu-azul.mp4       # MP4 final (campo "saida" do canal)
  outro-canal/
    canal.json
    ...
```

O filme acha o canal sozinho, subindo as pastas até um `canal.json`. Também dá para apontar com
`--canal <pasta>` em qualquer comando, ou com `"canal": "<caminho>"` no film.json. O que vem do canal:

- **cores, música, ganho da música**: o `film.json` pode sobrescrever em um vídeo específico;
- **assinatura**: o @ do canal aparece pequeno no topo direito (`"assinatura": false` desliga, ou um texto próprio);
- **fecho**: a última cena que `novo.mjs` já coloca em todo filme novo do canal;
- **limites**: caracteres/s da legenda, tamanho da legenda, duração ideal e máxima, regra do gancho;
- **voz**: perfil e seed do VoiceStudio e o ritmo (palavras/min), usado na estimativa antes do take;
- **saída**: a pasta onde o MP4 final é gravado (o rascunho fica sempre em `filmes/<id>/out/`).

Também aceita o `canal.json` dos canais do Motion Educator: `visual.accent/accent2` viram as
cores, `formato.duracao_s` a duração ideal, `formato.fecho` a cena final e `voz.perfil_id` a voz.

Estilo para público jovem (no canal.json ou num film.json):

- `"legenda_modo": "palavras"` mostra a legenda palavra por palavra no ritmo da voz, em caixa alta. A palavra falada fica na cor de destaque e os números na segunda cor. Precisa do take.
- `"energia": "alta"` dá um soco de zoom e um flash em cada corte, mais um zoom lento durante a cena.

Um campo do canal.json com formato diferente do esperado (por exemplo um canal.json de outro
sistema com `"duracao": 30`) é ignorado com aviso e o padrão é usado.

## Passo a passo

```sh
npm install                      # playwright-core + three; precisa de ffmpeg e python3 com numpy, scipy e pillow
node curtos/tools/novo-canal.mjs ~/canais/meu-canal --nome "Meu Canal" --handle @meucanal   # uma vez por canal
node curtos/tools/novo.mjs --canal ~/canais/meu-canal "Meu tema"                            # -> filmes/meu-tema/
F=~/canais/meu-canal/filmes/meu-tema

# 1. Roteiro e storyboard (edite $F/film.json)
node curtos/tools/storyboard.mjs $F --png     # até 0 erros; olhe out/storyboard.png
node curtos/tools/storyboard.mjs $F --aprovar # trava o conteúdo aprovado

# 2. Voz (VoiceStudio, no PC)
node curtos/tools/voz.mjs $F --script         # texto do take -> roteiro.txt
#   VoiceStudio: POST /v1/audio/speech com o texto inteiro, num único take, voz do canal.json -> take.mp3
#   VoiceStudio: POST /v1/audio/transcriptions (verbose_json, timestamp_granularities=word, language pt) -> words.json
node curtos/tools/voz.mjs $F --take take.mp3 --words words.json
node curtos/tools/storyboard.mjs $F           # agora com os tempos reais da voz

# 3. Render
node curtos/tools/build.mjs $F --stills 1,8,15   # quadros soltos para conferir
node curtos/tools/build.mjs $F                    # <canal>/videos/<id>.mp4 + .srt

# Painel
node curtos/tools/canais.mjs ~/canais            # rascunho / aprovado / com voz / pronto, por canal
```

Prévia sem aprovação: `build.mjs <filme> --rascunho` (sai com a marca RASCUNHO). Prévia sem voz,
só com trilha: `--rascunho --sem-voz`.

## O que trava o build (código de saída diferente de 0)

- Não existe `timing.json` ou take, ou seja, o filme não tem narração. Vídeo mudo nunca sai como final.
- O volume médio do take está abaixo de -45 dB, ou o MP4 final saiu sem áudio ou mudo.
- O storyboard tem erro:
  - legenda acima de 21 caracteres/s (o aviso começa em 17) ou com mais de 40 caracteres (valores do padrão; o canal pode mudar);
  - cena com número ou dado (dígito, "mil", "por cento", visual `numero`/`comparacao`) sem `fonte`;
  - fonte sem URL de verdade (o `https://...` do modelo não conta);
  - visual que não existe;
  - mais que o limite de duração do canal (60 s no padrão).
- `film.json` não está aprovado, ou mudou depois da aprovação (o conteúdo aprovado é guardado por hash).

Avisos (não travam): o gancho não é uma pergunta, o gancho tem mais de 14 palavras, a duração
está fora de 25 a 40 s, a legenda passa de 30 caracteres.

## film.json

```jsonc
{
  "id": "ceu-azul",                 // minúsculas e hífen; vira o nome do MP4
  "titulo": "Por que o céu é azul?",
  "aprovado": false,                // storyboard.mjs --aprovar muda para true
  "canal": "../..",                 // opcional; sem isso o canal é achado subindo as pastas
  // cores e musica são opcionais: sem elas, valem as do canal
  "musica": "editorial_pulse",      // editorial_pulse | minimal_pad | cyber_grid | docu_drone | bento_warm | finance_drive | none
  "cores": { "fundo": "#0A1230", "fundo2": "#1E3A8A", "texto": "#F8FAFC", "accent": "#FACC15", "accent2": "#38BDF8" },
  "fontes": [{ "id": "nasa", "curto": "NASA Space Place", "titulo": "...", "url": "https://..." }],
  "shots": [
    {
      "voz": "Se a luz do Sol é branca, por que o céu é azul?",   // fala, PT-BR coloquial
      "legenda": "Por que o céu é <em>azul</em>?",               // frase-chave; <em> = cor 1, <em class=\"key2\"> = cor 2
      "visual": { "tipo": "emoji", "emoji": "☀️" },
      "fonte": "nasa",                                            // obrigatório quando a cena tem dado
      "sfx": "whoosh"                                             // efeito no corte: whoosh, pop, chime, data_tick, impact, riser...
    }
  ]
}
```

Visuais disponíveis (7):

| tipo | campos |
|---|---|
| `titulo` | `texto` (aceita `<em>`), `emoji` |
| `emoji` | `emoji`, `rotulo` |
| `numero` | `valor`, `unidade`, `prefixo`, `casas`, `rotulo` (conta até o valor) |
| `comparacao` | `titulo`, `itens: [{rotulo, valor, texto, cor}]` (barras, até 4) |
| `lista` | `titulo`, `itens: ["...", ...]` (até 4) |
| `seta` | `de`, `de_emoji`, `para`, `para_emoji`, `rotulo` (A → B) |
| `escala` | `altura`, `unidade`, `cor`, `rotulo`, `referencias: [{emoji, altura, rotulo}]` (algo enorme subindo ao lado de coisas conhecidas, em escala real) |

## Layout 9:16

- Tela 1080×1920.
- Zona segura do TikTok: x de 70 a 930, y de 170 a 1500. A base e a lateral direita ficam livres para os botões e a descrição.
- O visual da cena fica no centro, em torno de y=740.
- A legenda fica em uma caixa em torno de y=1320, com no máximo 2 linhas, de 92 px (diminui até 62 px se precisar).
- No topo ficam a barra de progresso e a linha "Fonte: …" das cenas que têm fonte.
- A cena 1 já aparece pronta no quadro 0, que vira a capa do vídeo.
- Sem `timing.json`, os tempos das cenas são estimados a 240 palavras/min, o ritmo do Narrador.

## Nota de 0 a 10 (controle de qualidade)

`python3 curtos/tools/nota.py <video.mp4> [...] [--conteudo analise.json] [--md tabela.md] [--minima 7]`
funciona com qualquer MP4, inclusive os vídeos do Motion Educator.

- **Técnica (55%)**, medida no próprio arquivo:
  - gancho: movimento nos 2 primeiros segundos e a voz começando logo;
  - ritmo: de quanto em quanto tempo a imagem muda e o maior trecho parado;
  - duração: 15 a 30 s é o ideal;
  - movimento;
  - cor e contraste;
  - áudio: perto de -14 LUFS e sem pausas de silêncio.
- **Conteúdo (45%)**, dado por quem analisa o roteiro, no campo `analise` do film.json: `gancho_texto`, `curiosidade`, `tema_jovem`, `payoff` e `clareza`, cada um de 0 a 10, mais um `comentario`.
- **Veredito:**
  - 8 ou mais: potencial viral;
  - 6,5 a 7,9: bom, ajustar;
  - 5 a 6,4: simples;
  - abaixo de 5: amador.

O `build.mjs` calcula a nota sozinho no fim e grava `nota.json` na pasta do filme. Com `"nota_minima"` no
canal.json (o modelo usa 7), um vídeo abaixo dela fica em `filmes/<id>/out/` e **não vai para a pasta de
saída**. O build termina com código 4 e mostra as 3 maiores correções.

## Adaptador do VoiceStudio (`voz.mjs`)

- Lê o `words.json` em verbose_json, com `words[]` ou `segments[].words[]`. Ignora o campo `text`, que às vezes traz alucinação do Whisper no fim.
- Alinha as palavras ouvidas com as do roteiro por programação dinâmica e tolera:
  - números escritos em dígitos ("750" ⇄ "setecentos e cinquenta", "40%" ⇄ "quarenta por cento");
  - acentos e palavras transcritas com erro;
  - ruído antes ou depois da fala.
- Cada cena começa 0,12 s antes da sua primeira palavra. O vídeo termina 0,8 s depois da última palavra do roteiro.
- Se menos de 60% do roteiro bater com o take, ele para, porque o take provavelmente é de outro roteiro. `--forcar` grava assim mesmo.
- `legendas.srt` usa o texto do roteiro, não o da transcrição, no ritmo da voz.
