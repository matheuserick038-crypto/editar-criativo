# editar-criativo

**Fábrica de criativos de vídeo para anúncios**, feita como skill do [Claude Code](https://claude.com/claude-code).
Você diz "edite 10 criativos da oferta X" e sai uma pasta com vídeos 9:16 (1080×1920) prontos para subir no
Meta Ads ou no TikTok — roteiro, narração, b-roll cortado no ritmo da fala, faixa de gancho, legenda palavra por
palavra, efeitos sonoros e uma planilha para nomear os anúncios.

![Exemplos de formatos gerados pelo kit](exemplos/galeria.jpg)

> Os exemplos desta página são de uma **oferta fictícia** ("Guia de Mobilidade em Casa") e usam só vídeos e fotos
> do Pixabay. Foram gerados pelo próprio kit, sem edição manual.

---

## Veja os formatos

| Tela dividida | Faixa fixa + contador | Pergunta frequente | Lista numerada | Comparação de preço |
|:---:|:---:|:---:|:---:|:---:|
| <img src="exemplos/e01.gif" width="160"> | <img src="exemplos/e02.gif" width="160"> | <img src="exemplos/e03.gif" width="160"> | <img src="exemplos/e04.gif" width="160"> | <img src="exemplos/e05.gif" width="160"> |
| [▶ vídeo com som](exemplos/e01.mp4) | [▶ vídeo com som](exemplos/e02.mp4) | [▶ vídeo com som](exemplos/e03.mp4) | [▶ vídeo com som](exemplos/e04.mp4) | [▶ vídeo com som](exemplos/e05.mp4) |
| Problema em cima, solução embaixo, com um rótulo fixo em cada metade. | Faixa de preço depois do gancho e "12 reps / 8 x lado" sobre cada exercício. | Cartão branco com a objeção, respondida na sequência. | "Sinal 1, 2, 3": cada item com seu texto e suas imagens. | "1 lanche, 2 passagens… ou o produto": cada item entra na palavra falada. |

Os GIFs mostram os primeiros segundos, sem som. Os vídeos completos têm de 15 a 20 s.

---

## O que ele faz

**1. Cria a pasta da oferta**, sempre com a mesma estrutura:

| Pasta | Conteúdo |
|---|---|
| `01_prontos` | vídeos finais + `lote_XX_resumo.csv` (id, ângulo, hook, duração) para nomear no Gerenciador |
| `02_brutos` | vídeos de apoio (b-roll) e referências |
| `03_apresentadora` | gravações de UGC / apresentadora |
| `04_imagens` | fotos, capa do produto, prints da página |
| `05_audios` | narrações + tempo de cada palavra |
| `06_efeitos` | efeitos sonoros de banco (Pixabay) + trilha emocional (`musica*.mp3`, sem Content ID) |
| `07_roteiros` | os lotes de roteiro (`.json`) |
| `08_validados` | criativos que já vendem, usados como referência |

**2. Faz as perguntas do fluxo** (numa tela só):

- **Modo:** criativos novos · modelagem de um criativo que já vende · variação de um validado
- **Quantidade:** 5, 10, 20 ou 50
- **Legenda:** caixa roxa · palavra amarela · alternar entre as duas
- **Narração:** voz neural grátis · ElevenLabs · áudio que você já gravou

**3. Escreve os roteiros** — hook + body — com ângulos diferentes (dor, curiosidade, objeção, teste, preço, lista,
quebra de crença). Se você tiver um documento de avatar/persona, ele escreve a partir dele: as palavras que o
público usa, o inimigo comum, as falsas soluções, as comparações de preço.

**4. Monta cada vídeo sozinho:**

- narração com o tempo exato de cada palavra;
- b-roll cortado no ritmo da fala, com corte obrigatório no fim do gancho;
- tela dividida (linha vermelha no meio) ou tela cheia;
- faixa vermelha de gancho nos primeiros segundos (ou cartão de "pergunta frequente");
- faixa fixa com nome e preço do produto, que entra depois do gancho;
- legenda palavra por palavra (fonte Poppins, contorno fino, sombra suave e entrada com "pop");
- textos na tela que entram numa palavra falada ("TESTE 1" quando a narração diz "primeiro");
- rótulos sobre cada exercício ("12 reps", "8 x lado");
- fechamento com a capa do produto e faixa verde de chamada para ação;
- zoom lento em tudo e "punch" de zoom em cada corte, para nada ficar parado;
- cor unificada entre clipes de origens diferentes (contraste, saturação, nitidez e grão leve);
- trilha que abaixa sozinha quando a voz fala, "whoosh" só nas viradas, "pop" no início, e áudio final a
  -14 LUFS (o volume padrão de Reels e TikTok) com ganho fixo, sem mexer na naturalidade da voz.

**5. Entrega** os vídeos em `01_prontos` e a planilha resumo.

---

## Os três modos

| Modo | Quando usar | O que sai |
|---|---|---|
| **Criativos novos** | testar ângulos e roteiros | N vídeos do zero, cada um com um ângulo |
| **Modelagem** | você tem um criativo que vende (seu ou do mercado) | vídeos **novos**, com roteiro e imagens novos, copiando a *estrutura* do validado: blocos de fala, faixa de preço, contador, voz, legenda |
| **Variação de validado** | você quer manter o vídeo original | hook novo narrado + o corpo original do criativo que já vende, com o volume igualado na emenda |

Dica que está embutida na skill: **criativo com CTR baixo e venda boa** = o corpo vende e a abertura não para o
dedo. Mantenha a estrutura e invista no gancho (teste, número, quebra de crença), com a faixa de preço só depois.

---

## De onde vêm as imagens

1. **Seu material primeiro** — vídeos do produto, gravação da área de membros, fotos.
   Vídeos que você baixou (Reels, TikTok, Pinterest) são cortados em cenas limpas pelo `cenas.py`, que deixa de
   fora o que não pode entrar (anúncio ou logo de outra marca no fim de uma compilação).
2. **Bancos gratuitos** — Pixabay e Pexels, com **biblioteca local**: tudo que é baixado fica guardado e indexado,
   e a próxima busca procura lá antes de gastar requisição. Itens ruins podem ser descartados para nunca mais
   aparecerem.
3. **Referências de redes sociais** — baixadas pelo link (yt-dlp), só material que você tem direito de usar.

O kit **não inventa imagens**. Ele usa o que estiver nas pastas ou o que baixar com a sua aprovação.

---

## Instalação

1. Copie esta pasta para `~/.claude/skills/editar-criativo`:

   ```bash
   git clone https://github.com/matheuserick038-crypto/editar-criativo.git ~/.claude/skills/editar-criativo
   ```

2. Instale as dependências:
   - Python 3.10+ e [ffmpeg](https://ffmpeg.org/) no PATH
   - `pip install pillow edge-tts`
   - opcional: `yt-dlp` (baixar referências)
   - opcional: Whisper local, para transcrever áudio próprio e criativos de referência. O kit usa o ambiente
     `~/.cache/watch/whisperx-venv` criado pela skill [claude-video (watch)](https://github.com/bradautomates/claude-video)
     com `--backend whisperx`.

3. Chaves opcionais (todas grátis, menos o ElevenLabs) em `~/.config/editar-criativo/.env`:

   ```
   PIXABAY_API_KEY=
   PEXELS_API_KEY=
   ELEVENLABS_API_KEY=
   ELEVENLABS_VOICE_ID=
   ```

## Como usar

Numa sessão do Claude Code, peça em linguagem natural:

- "edite 10 criativos para a oferta Velas de Natal"
- "esse é meu criativo validado, cria 5 variações do zero"
- "faz 5 criativos com outros formatos, tela dividida e pergunta frequente"
- "/editar-criativo"

Ou rode os scripts direto:

```bash
python kit/criar_oferta.py "Velas de Natal"
python kit/buscar_midias.py "~/Documents/Ofertas/Velas de Natal" "candle making" --qtd 6
python kit/cenas.py "~/Documents/Ofertas/Velas de Natal" "video_baixado.mp4" --prefixo usr_velas --ate 12
python kit/montar.py "~/Documents/Ofertas/Velas de Natal/07_roteiros/lote_01.json"
```

Cada lote é um `.json` com os roteiros e as opções de cada criativo (layout, voz, legenda, mídias, faixas, textos).
Todos os campos estão documentados no [SKILL.md](SKILL.md).

| Script | Para quê |
|---|---|
| `criar_oferta.py` | cria a pasta da oferta |
| `buscar_midias.py` | busca na biblioteca local e no Pixabay/Pexels; `--descartar` marca itens ruins |
| `cenas.py` | corta vídeos baixados em cenas limpas |
| `baixar.py` | baixa referências pelo link |
| `narrar.py` | gera as narrações com o tempo de cada palavra |
| `transcrever.py` | transcreve áudio próprio com Whisper local |
| `montar.py` | monta e exporta os vídeos |
| `sons_banco.py` | baixa efeitos e trilha do Pixabay (nunca efeito sintético) e troca os antigos nas ofertas |

---

## O que fica de fora

- **Minerar ofertas e criar páginas de vendas** — não faz parte deste kit.
- **Gravar a tela sozinho** — grave você (no Windows, Win+Alt+R) e coloque em `02_brutos`.
- **Depoimentos** — o formato só é montado com depoimento **real** de cliente. O kit não inventa depoimento,
  comentário nem resultado: além de enganoso, reprova no Meta.

## Bom saber

- A voz grátis (edge-tts) depende de internet e falha de vez em quando. O kit tenta de novo até 5 vezes e, se
  aquele criativo não sair, os outros continuam.
- Em ambientes com sandbox de rede, rode a narração e as buscas fora do sandbox.
- Vídeo de terceiros em anúncio pago pode gerar denúncia de direitos autorais. Prefira material próprio ou de
  banco com licença comercial; os créditos do Pixabay/Pexels ficam em `02_brutos/creditos.csv`.
- Respeite as políticas de anúncio: nada de promessa de cura ou de renda garantida, nem de afirmar que o
  espectador tem uma condição de saúde.
