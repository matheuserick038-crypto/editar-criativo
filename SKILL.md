---
name: editar-criativo
description: Fábrica de criativos de vídeo em lote para ofertas (anúncios 9:16 para Meta/TikTok). Cria a pasta da oferta, escreve roteiros (hook + body), gera narração (voz neural grátis, ElevenLabs ou áudio próprio), corta b-roll no ritmo da fala, aplica faixa de gancho, legenda palavra-a-palavra (caixa roxa ou palavra amarela), efeitos sonoros e trilha, e exporta tudo pronto em 01_prontos. Três modos — criativos novos, modelagem de um criativo que já escala, variações de hook sobre um criativo validado. Use sempre que o usuário disser "editar criativo", "edite meu criativo", "/editar-criativo", pedir para fazer/gerar/montar/editar criativos, variações de criativo, novos hooks, modelar um anúncio, ou volume de criativos para testar oferta — mesmo sem dizer "skill".
allowed-tools: Bash, PowerShell, Read, Write, Edit, Glob, AskUserQuestion, WebSearch, Skill
---

# Editar criativo

Kit em `kit/` (ao lado deste arquivo). Todos os scripts são Python 3.10+ e usam ffmpeg/ffprobe.
No Windows rode com `python` (não `python3`). Se `ffmpeg` não estiver no PATH da sessão, os scripts
o encontram pelo PATH do usuário automaticamente.

```
KIT = <pasta deste SKILL.md>/kit
```

## 1. Oferta e pastas

Descubra o nome da oferta (pergunte se não veio no pedido). Raiz padrão: `~/Documents/Ofertas` (no Windows, `%USERPROFILE%\Documents\Ofertas`).

```powershell
python "$KIT/criar_oferta.py" "Velas de Natal"
```

Cria (ou completa, sem apagar nada) a estrutura:

| Pasta | Conteúdo |
|---|---|
| `_work` | temporários (limpos ao final) |
| `01_prontos` | criativos finais `.mp4` + `lote_XX_resumo.csv` |
| `02_brutos` | b-roll e vídeos de referência |
| `03_apresentadora` | gravações de UGC / apresentadora |
| `04_imagens` | fotos do produto, prints da página |
| `05_audios` | narrações (`<id>.mp3` + `<id>.palavras.json`) |
| `06_efeitos` | efeitos de banco (Pixabay, via `sons_banco.py`) + `musica_emocional.mp3` (troque por uma que combine) |
| `07_roteiros` | lotes de roteiro `.json` |
| `08_validados` | criativos que já vendem (base para modelagem/variação) |

Leia `oferta.json`. Se `produto`/`publico`/`promessa` estiverem vazios, pergunte ao usuário (ou leia a
página de vendas se ele passar o link) e preencha — os roteiros dependem disso.

## 2. As quatro perguntas (uma única chamada AskUserQuestion)

1. **Modo — "O que vamos fazer?"**
   - Criativos novos — testar ângulos e roteiros novos
   - Modelagem de criativos — vídeos do zero com a estrutura de um criativo que já vende/escala
     (do próprio usuário ou do mercado)
   - Variações de validados — reaproveitar o próprio vídeo validado e trocar só o hook

**Atenção — "melhora esse validado e cria variações":** quando o usuário manda um criativo dele que vende e
pede variações/versões melhores, o padrão é **Modelagem** (vídeos totalmente novos, com roteiro e imagens
novas, usando o validado só como referência de estrutura). Só use "Variações de validados" (que reaproveita
as imagens e o áudio do vídeo enviado) se o usuário pedir explicitamente para manter o vídeo original.
2. **Quantidade — "Quantas variações?"** 5 / 10 / 20 / 50
3. **Legenda — "Qual estilo de legenda?"**
   - Variar entre os dois (Recomendado) — alterna caixa roxa e palavra amarela entre as variações
   - Caixa roxa — palavra falada dentro de uma caixa roxa
   - Palavra amarela — palavra falada em amarelo, sem fundo
4. **Narração — "Como vamos fazer a narração dos novos hooks e bodies?"**
   - Gerar com voz grátis (Recomendado) — vozes neurais em português, sem custo
   - Gerar com ElevenLabs — usa a conta do usuário e consome créditos
   - Já tenho as narrações — coloco os áudios em 05_audios

Se o usuário já respondeu algo no pedido, não pergunte de novo.

**Voz preferida do usuário (21/12/2026): Roberta, do ElevenLabs, sem soar robótica.** Sem chave de API, gere pelo
site, no Chrome dele, onde já está logado (`elevenlabs.io/app/speech-synthesis/text-to-speech`):
1. Voz "Roberta - Casual, Engaging and Clear", modelo v4, **estabilidade perto de 28%** (50% soa mais plana),
   similaridade 75%.
2. Escreva como conversa: reticências onde ela respiraria, "ó", "né?", "tá?", "sabe?" no máximo 2 ou 3 por vídeo,
   números por extenso, `hook` e `body` no mesmo áudio. Oferta e preço não mudam.
3. Cada geração cria 2 versões e gasta os caracteres uma vez. Baixe as duas; o arquivo pode ficar alguns segundos
   como `.tmp` antes de ganhar o nome.
4. Copie para `05_audios/<id>.mp3`, ponha o mesmo texto no lote, `"narracao": {"motor": "existente"}`, e rode
   `narrar.py --refazer`: a legenda sai com o texto do roteiro, não com o "117" que a transcrição escreve.
5. **O plano grátis não tem licença comercial.** Olhe o plano em `/app/subscription` e avise antes de o vídeo virar
   anúncio. Assinar é com o usuário.

**Modo autônomo** (pedido do usuário em 21/12/2026: "a ponto de eu não precisar fazer quase nada"): quando ele
pedir para fazer tudo, ou não quiser decidir, não abra as perguntas. Use: criativos novos, 4 vídeos com ideias
bem diferentes, legenda variada, voz da Roberta se houver crédito
(senão, voz grátis). Diga em uma linha o que escolheu. Pergunte só o que gasta dinheiro,
publica ou não dá para descobrir.

**ElevenLabs:** a chave fica em `~/.config/editar-criativo/.env` (`ELEVENLABS_API_KEY=` e, opcional,
`ELEVENLABS_VOICE_ID=`). Se faltar, ofereça abrir o arquivo no Bloco de Notas para o usuário colar.
Nunca imprima a chave nem a coloque em comando de shell.

## 3. Material visual

Liste `02_brutos`, `03_apresentadora` e `04_imagens`. Fontes de material, nesta ordem de preferência:

1. **Material do próprio usuário** (fotos/vídeos do produto, gravação da página): sempre o melhor.
   - **Vídeos que o usuário baixou** (Pinterest, TikTok, Reels — às vezes numa pasta à parte, separados por
     tema): faça uma folha de miniaturas (5 quadros por vídeo) para ver o conteúdo, depois corte em cenas limpas:
     ```powershell
     python "$KIT/cenas.py" "<pasta_oferta>" "<video.mp4>" --prefixo usr_costas_a --ate 8.0
     python "$KIT/cenas.py" "<pasta_oferta>" "<video.mp4>" --listar   # só mostra as cenas
     ```
     Cada troca de plano vira um clipe sem áudio em `02_brutos/<prefixo>_NN.mp4`. Use `--ate`/`--de` para
     deixar de fora o que não pode entrar: **anúncio/logo/site de outra marca no fim** (comum em compilações),
     vinheta, número animado. Use prefixos por tema (`usr_pc_`, `usr_costas_`, `usr_demo_`) — facilita montar
     `midias_gancho` (clipes de problema/dor) e `midias` (demonstração).
   - Evite no corpo clipes com texto gravado no meio da tela (conflita com `rotulos`); texto no topo some
     sob a `faixa_fixa`. Vídeo de terceiros: avise o usuário do risco de direitos autorais em anúncio pago.
2. **Bancos gratuitos (Pexels + Pixabay)** — b-roll de apoio, uso comercial liberado:
   ```powershell
   python "$KIT/buscar_midias.py" "<pasta_oferta>" "candle making" --qtd 6
   python "$KIT/buscar_midias.py" "<pasta_oferta>" "christmas candle" --tipo foto --qtd 4
   ```
   - Faça 3–5 buscas com termos **em inglês** que cubram o que a narração mostra (processo, ingredientes,
     resultado, cena de uso, emoção). `--listar` mostra antes de baixar.
   - **Biblioteca local primeiro:** todo download fica em `~/Documents/Ofertas/_biblioteca`
     (`videos/`, `fotos/`, `indice.json` com as tags do banco + termos já buscados). Cada busca procura lá antes
     e só chama a API para o que faltar — economiza requisições. Os arquivos entram na oferta por hardlink (sem
     ocupar espaço duplicado). `--sem-api` usa só a biblioteca; `--forcar-api` ignora a biblioteca.
     Por isso use termos em inglês consistentes entre ofertas ("stretching", "back pain", "yoga mat"…).
   - Padrão: prefere vertical e completa com horizontal (o kit recorta), vídeos de até 40 s, `--qtd` itens
     novos de cada tipo. Vídeos vão para `02_brutos/`, fotos para `04_imagens/`, créditos em
     `02_brutos/creditos.csv` (coluna `origem`: biblioteca ou banco).
   - Depois de baixar, escolha as mídias certas para cada criativo em `midias`/`midias_baixo` em vez de
     deixar o sorteio — b-roll que combina com a fala converte mais.
   - Não use banco de imagens para simular depoimento: pessoa reconhecível não pode parecer endossar a oferta.
   - Chaves grátis em `~/.config/editar-criativo/.env` (`PEXELS_API_KEY`, `PIXABAY_API_KEY`). Se faltar,
     o script avisa; ofereça abrir o arquivo no Bloco de Notas para o usuário colar. Funciona com uma só.
     (Em nov/2026 o Pexels pausou a emissão de chaves novas; o usuário usa só o Pixabay até reabrir.)
3. **Referências de redes sociais** (para modelagem/variação), com links que o usuário aprovar:
   `python "$KIT/baixar.py" "<pasta_oferta>" <url1> <url2> ... --pasta 08_validados`.
   Use apenas material que o usuário tem direito de usar.

Gravação de tela do web app / página: o usuário grava (Win+Alt+R) e salva em `02_brutos`.

## 4. Roteiros por modo

Escreva em português do Brasil (ou de Portugal se a oferta for PT), tom UGC falado, frases curtas.
- **hook**: 1 frase, 6–14 palavras, ≤ 3 s falado. Quebra padrão, curiosidade, dor ou resultado.
- **gancho_tela**: texto da faixa vermelha, ≤ 7 palavras, complementa (não repete) o hook.
- **body**: 15–35 s falados (~40–90 palavras): problema → mecanismo/demonstração → prova → CTA.
- **cta_tela** (opcional): texto curto da faixa verde nos últimos 3 s ("LINK NA DESCRIÇÃO").
- Varie ângulos no lote: dor, curiosidade, antes/depois, prova social, objeção, demonstração, preço/ancoragem,
  urgência sazonal, "erro comum", lista. Não repita a mesma abertura.
- Respeite políticas de anúncio: nada de promessa de cura, renda garantida, ou "você é [atributo pessoal]".

**Criativos novos:** N roteiros com ângulos diferentes.

**Gancho que para o dedo** — cada roteiro passa por estas perguntas antes de virar vídeo:
1. A pessoa se reconhece numa **cena** em 2 s, sem ouvir o nome do produto? ("seis horas de estrada, e aí chega
   a pior parte: descer do carro"). Lista de benefícios não é gancho.
2. A 1ª imagem mostra o objeto da fala, grande e claro (falou mala, aparece a mala)?
3. Dá para resumir a ideia em 3 palavras, e elas são diferentes das dos outros vídeos do lote? Trocar só a frase
   mantendo a ideia não é criativo novo.
4. O preço falado, o da faixa, o da página e o do checkout são o mesmo? Abra o checkout e leia; não confie no
   lote antigo.
Falhou em uma, reescreva antes de renderizar.

**Fim de ano (15/12 a 10/01):** a pessoa viaja, gasta com festa e segura dinheiro. Não brigue com isso, use:
| Ideia | Cena |
|---|---|
| Vai junto na viagem | mala, estrada, aeroporto: "não pesa e vai no celular" |
| Alívio depois do trajeto | horas no carro ou no ônibus |
| Conta pequena | custa o mesmo que uma pizza, pagamento único, sem mensalidade |
| Virada | academia cheia em janeiro e vazia em fevereiro: começar menor, hoje |
Não invente prazo, vaga ou "última chance": a data já dá o motivo.

**Avatar do usuário** (documento de persona/pesquisa — ex.: "SEARCH 1 - <oferta>.txt" no cofre): leia inteiro e
escreva a partir dele, não de suposições. Use: subnicho prioritário; cenas de "Everyday Life Relatability"
como gancho (reconhecível em 2 s); as palavras de "Verbal Triggers" (e evite as que espantam); "Common Enemy";
"False Solutions" e "Comparisons" (listas e preço); objeções e "Confusions" (formato pergunta); "Metaphor
Mapping"; tom de "Communication Style". **O preço e a oferta vêm do documento** — se divergirem do validado ou
de lotes antigos, siga o documento e avise o usuário. Inclua o rodapé "Não substitui acompanhamento
profissional." quando o documento pedir. Duração pedida (ex.: ~35 s ≈ 90 palavras com a voz Thalita a +0%).

**Formatos** (quando o usuário pedir "outros formatos" ou variar além do ângulo) — receitas com o kit:
| Formato | Como montar |
|---|---|
| Tela dividida "parado × em movimento" | `layout: dividida`, `gancho_tela: false`, `midias` = problema (cima), `midias_baixo` = solução; `textos` fixos `desde: 0` com `y` ≈ 0.425 (vermelho, cima) e 0.515 (verde, baixo) |
| Tour pela área de membros / produto | gravação da área (celular filmando ou tela) cortada por seção; `midias` na ordem das falas, `ritmo` alto, `textos` destacando cada seção (`y` ≈ 0.76) |
| Pergunta frequente (quebra de objeção) | `gancho_estilo: "pergunta"`, hook = a pergunta; body responde mostrando o produto |
| Lista numerada ("3 testes", "3 erros") | `textos` "Teste 1/2/3" em `palavra:primeiro/segundo/terceiro`, `ritmo` 12, uma mídia por item |
| Comparação de preço ("o que R$ 10 compra") | `textos` por item em `palavra:lanche`… com a mídia de cada item, fecha no produto |
| Depoimento | **Só com depoimento real** do usuário (vídeo/print de cliente). Nunca invente depoimento, cliente, comentário ou resultado — é propaganda enganosa e reprova no Meta. Sem material real, ofereça "Pergunta frequente". |

Área de membros/app gravado em 4K/HEVC: corte por seção e reduza antes (`ffmpeg -ss A -to B -i x.MOV -an
-vf "scale=1080:-2,fps=30" ... 02_brutos/area_<secao>.mp4`) — a montagem fica muito mais rápida.

**Modelagem de criativos:** o criativo de referência fica em `08_validados` (ou baixe pelo link). Transcreva:
`python "$KIT/transcrever.py" "<arquivo>"` — e, se a parte visual importar, assista com a skill `watch`.
Mapeie a estrutura (tipo de hook, blocos e duração de cada um, CTA) e escreva N roteiros com **a mesma estrutura**
para esta oferta. Não copie o texto. Nenhum quadro nem áudio do vídeo de referência entra nos vídeos novos.

Checklist de modelagem (anote no lote em `estrutura_modelada`):
1. **Duração e blocos de fala** — ex.: gancho 0–3,5 s → apresenta o produto → benefícios → CTA com preço.
2. **Formato visual** — tela cheia ou dividida; o que aparece o tempo todo (demonstração, apresentadora, tela).
3. **Elementos fixos que vendem** — reproduza com o kit:
   - faixa com nome + preço fixa no topo → `faixa_fixa` (entra **depois** do gancho, para não ter cara de
     anúncio no 1º segundo);
   - contador sobre o exercício/passo ("12 reps", "8 x lado") → `rotulos`;
   - estilo de legenda e gênero da voz → `legenda` e `voz` iguais aos do validado.
4. **Preço e oferta** exatamente como no validado (é o que ele vende), salvo pedido em contrário.
5. **Se o validado tem CTR baixo e venda boa:** o corpo funciona e a abertura não para o dedo. Mantenha a
   estrutura do corpo e invista no gancho: tensão, teste ("tenta encostar a mão no chão…"), número/conta
   ("117 exercícios por menos de R$ 10"), quebra de crença. Faixa de gancho desde 0 s, imagens próprias do
   gancho em `midias_gancho` (moedas, esqueleto, academia), cortes a cada ~1,8 s, e `encaixe: "desfoque"`
   quando o b-roll for horizontal em tela cheia.

**Variações de validados** (só quando o usuário quer manter o vídeo original): transcreva o criativo que já vende, encontre onde o hook original termina
(fim da 1ª frase, geralmente 2–5 s) e escreva N hooks novos. Cada criativo leva só `hook` (sem `body`) e
`"base": {"video": "08_validados/arquivo.mp4", "a_partir_de": <segundos>}` — o kit monta hook novo narrado +
body original com o áudio original.
- Corte em `a_partir_de` logo antes da 1ª palavra depois do hook (pule o silêncio — ex.: hook acaba em 3,56 s,
  próxima palavra em 4,16 s → 4,05). Use `transcrever.py` para ter o tempo de cada palavra.
- Use voz do mesmo gênero da narração original (a emenda soa estranha com troca de voz) e a mesma legenda
  do validado, se ele tiver uma parecida. O kit iguala o volume do hook novo ao do validado (LUFS) sozinho.
- CTR baixo com venda boa = o corpo vende e a abertura não para o dedo: troque só os 3–6 s iniciais
  (gancho com tensão/teste/número, faixa de gancho desde 0 s, corte a cada ~1,3 s com `"ritmo": 1.3`).

## 5. Lote de roteiros

Grave em `<oferta>/07_roteiros/lote_NN.json` (próximo número livre):

```json
{
  "modo": "novos",
  "legenda": "variar",
  "narracao": {"motor": "edge", "voz": "pt-BR-AntonioNeural", "velocidade": "+8%"},
  "criativos": [
    {
      "id": "c01",
      "angulo": "curiosidade",
      "layout": "dividida",
      "hook": "Ninguém acredita que essa vela foi feita em casa.",
      "gancho_tela": "Ninguém acredita que foi feita em casa",
      "body": "Eu comecei com uma panela comum e um pote de vidro...",
      "cta_tela": "Link na bio",
      "midias": ["02_brutos/x.mp4", "04_imagens/y.jpg"],
      "midias_baixo": ["02_brutos/z.mp4"]
    }
  ]
}
```

Campos:
- `legenda`: `variar` | `caixa_roxa` | `palavra_amarela` (por criativo também aceita `legenda`).
- `narracao.motor`: `edge` (grátis) | `eleven` | `existente` (lê `05_audios/<id>.mp3` e transcreve).
  Vozes edge: `pt-BR-AntonioNeural`, `pt-BR-FranciscaNeural`, `pt-BR-ThalitaMultilingualNeural`,
  `pt-PT-DuarteNeural`, `pt-PT-RaquelNeural`. Alterne voz masculina/feminina entre criativos com `"voz"` no criativo.
- `layout`: `dividida` (tela dividida com linha vermelha, padrão) | `cheia`.
- `midias` / `midias_baixo`: opcionais. Sem elas, o kit sorteia de `02_brutos`, `04_imagens`, `03_apresentadora`
  (metade em cima, metade embaixo). Escolha manualmente quando houver mídia que combina com a fala.
- `ritmo`: segundos por corte (padrão 2.2). `sfx`: false desliga efeitos. `musica`: false desliga trilha.
  `volume_musica` (padrão 0.16): a trilha abaixa sozinha quando a voz fala (ducking).
- **Acabamento profissional (ligado por padrão em todos os criativos):** legenda em Poppins com contorno fino,
  sombra suave e entrada com "pop"; faixas com sombra e linhas equilibradas; zoom lento em todo vídeo e imagem
  + "punch" de zoom em cada corte; cor unificada (contraste, saturação, nitidez, grão leve); whoosh só nos
  cortes que marcam mudança (fim do gancho, itens de lista); áudio final a -14 LUFS (padrão Reels/TikTok) com
  **ganho fixo** — não ponha compressor/EQ/loudnorm dinâmico na voz neural: ela já vem tratada e fica
  "espremida/travada"; exportação H.264 high CRF 17. Desligue por criativo com
  `"movimento": false` (ex.: tela gravada com texto pequeno na borda), `"acabamento": false` (cor original) ou
  `"sfx_todos_cortes": true` (volta o whoosh em todo corte).
- `gancho_duracao`: força quanto tempo a faixa de gancho fica na tela (padrão: até o fim do hook falado).
- `midias_gancho` (tela cheia): mídias usadas só durante o hook; o corpo usa só `midias`. Evita que a imagem
  de impacto do gancho (moeda, esqueleto) volte no meio do vídeo. O kit sempre corta no fim do hook.
- `faixa_fixa`: `{"texto": "117 Exercícios de\nMobilidade e Estabilidade\nApenas R$ 9,90", "cor": "#F97316",
  "cor_texto": "#111111", "desde": "fim_hook", "y": 0.07, "tamanho": 66, "caixa_alta": false}` — faixa que
  fica do fim do gancho até o fim (ou até o `fechamento`). `\n` quebra linha; só `texto` é obrigatório.
- `rotulos`: `["12 reps", "8 x lado", "30 seg"]` — rótulo pequeno sobre cada corte depois do hook, em ciclo.
- `encaixe`: `corte` (padrão, recorta o centro) | `desfoque` — em tela cheia, vídeo horizontal aparece numa
  faixa larga sobre ele mesmo desfocado, sem perder o movimento (bom para demonstração de exercício).
- `textos`: textos na tela com tempo — `[{"texto": "Teste 1", "desde": "palavra:primeiro", "ate": "proximo",
  "cor": "#7C3AED", "cor_texto": "#FFFFFF", "y": 0.26, "tamanho": 62, "cortar": true}]`.
  `desde`/`ate` aceitam segundos, `"fim_hook"`, `"fim"`, `"proximo"` (início do texto seguinte) ou
  `"palavra:X"` (início da palavra X na narração — `desde` procura em ordem; `ate` procura depois do início
  do próprio texto). Texto ancorado em palavra corta a imagem nesse instante (`cortar`, padrão true) e vai até
  o próximo; texto com `desde` em segundos vai até `"fim"`. Os cortes obrigatórios (fim do hook + textos)
  dividem o vídeo em seções e o `ritmo` corta só dentro delas — para uma lista, use `ritmo` alto (ex.: 12)
  e uma mídia por item em `midias`, na ordem.
- `textos[].midias`: mídias próprias da seção daquele texto (ex.: cada item de uma lista com suas 2–3
  imagens). Com isso o `ritmo` pode ser normal (~1.9) sem bagunçar qual imagem cai em cada item.
- Garanta que `midias` (corpo) tenha pelo menos tantas mídias quantos cortes: quando a lista acaba ela
  recomeça, e a imagem de dor do começo volta em cima da garantia/CTA. Termine a lista com imagens positivas.
- `gancho_estilo`: `"pergunta"` troca a faixa vermelha por um cartão branco de "PERGUNTA FREQUENTE"
  (título muda com `gancho_titulo`).
- `gancho_tela: false` desliga a faixa de gancho (útil na tela dividida com rótulos fixos em cada metade).


IDs: `c01…cNN` em criativos novos, `m01…` em modelagem, `v01…` em variações — únicos por oferta, porque
`05_audios/<id>` e `01_prontos/<id>.mp4` usam o id. Em lotes novos continue a numeração.

Mostre ao usuário uma tabela curta (id, ângulo, hook) e siga para a renderização, a menos que ele tenha pedido
para revisar antes.

## 6. Renderizar

```powershell
python "$KIT/montar.py" "<oferta>/07_roteiros/lote_NN.json"
```

**Rede:** a voz grátis (edge) e o ElevenLabs precisam de internet. Se o shell estiver em sandbox e a narração
falhar com `getaddrinfo failed` / `ClientConnectorDNSError`, rode o comando fora do sandbox. A voz grátis falha
de forma intermitente; o kit já tenta 5 vezes antes de desistir daquele criativo (os demais continuam).

Narra quem ainda não tem narração e monta tudo em `01_prontos/<id>.mp4` (1080x1920, 30 fps, H.264 + AAC),
mais `01_prontos/lote_NN_resumo.csv`. Lotes grandes demoram (≈20–60 s por criativo): rode em segundo plano.
`--ids c03,c07` refaz só alguns; `narrar.py --refazer --ids c03` regenera a voz.
`--saida _work/teste` renderiza em outra pasta da oferta, sem sobrescrever o que já está em `01_prontos`
(use para comparar antes × depois).

## 7. Conferir e entregar

Renderize em `--saida _work/teste` e confira **todos** os vídeos, inteiros, antes de copiar para `01_prontos`:
`python "$KIT/conferir.py" "<oferta>/_work/teste"` gera uma folha de quadros por vídeo, mede o volume (alvo
−14 LUFS) e aponta tela preta. Veja cada folha com Read. Olhar um quadro só não basta: num lote de 4 (21/12/2026) os 4 pareciam
certos no texto e foram reprovados na folha. Reprove e troque a cena se:
- a 1ª imagem é escura, vazia ou o objeto ficou fora do corte (vídeo horizontal cortado no centro: recorte
  antes com `crop=ih*9/16:ih:(iw-ih*9/16)*0.86:0`, mudando o 0.86 até centralizar);
- a imagem não é o que a fala diz (batata no lugar de pizza, quadra de vôlei no lugar de academia);
- o texto nomeia um exercício e aparece outro (junte num texto só: "Quadril, ombro e coluna");
- aparece marca de terceiros, texto em outro idioma ou cripto/dinheiro prometendo ganho;
- faixa ou legenda cobre o que importa, sai da tela, ou há tela preta.
Antes de escolher b-roll, monte a folha dos candidatos: a busca do banco devolve muita coisa fora do tema.
Para ir mais rápido, rode um processo por id em paralelo (`--ids c01 --sem-narrar`, até 4), com a narração já
gerada antes por `narrar.py`.
Entregue: pasta `01_prontos`, quantidade, e o CSV para nomear os anúncios no Gerenciador.

## 8. Estilo "3D explainer" (cards + recorte com profundidade, sem apresentadora)

Quando o usuário pedir esse estilo (referência: Edita Club "3D explainer"), ou pedir imagens "separadas do
fundo" com "desfoque no fundo para dar profundidade", o `montar.py` não serve. Use
`kit/estilos/3d_explainer/`. É o criativo n01 de Natal do 117 Exercícios BR (dez/2026): copie
`montar_3d.py` para `<oferta>/_work/<nome>/` e troque as cenas, os textos e os tempos.

Como o estilo funciona: fundo branco ↔ uma cor principal, trocando a cada ideia (corte seco + whoosh).
Palavra pequena sobe, palavra grande escala 0,9 → 1 no tempo exato da palavra falada, pílula cresce da
esquerda e o texto é digitado. Card alto com trilhos e objeto 3D saindo pela borda, sempre em movimento
(nunca PNG parado). Cena de profundidade = fundo gerado desfocado, que anda mais, + palavra grande ATRÁS
da pessoa + pessoa recortada nítida, que anda menos. Legenda queimada numa caixa da cor escura.

1. **Narração:** um lote com 1 criativo e `narrar.py` (voz Thalita é a mais natural sem ElevenLabs). Sem
   apresentadora real, escreva **impessoal** ("tem gente que…"), nunca 1ª pessoa: voz de IA contando a
   "própria" história é depoimento inventado.
2. **Imagens:** ComfyUI local + SDXL (`gerar_imagens_comfyui.py`), cerca de 4,5 min por imagem na Radeon 780M.
   Gere em segundo plano, **2–3 sementes por imagem**. Pessoas "isolated on plain light gray seamless studio
   background"; objetos em **"plain mid gray studio background"**, nunca fundo branco (no presente de Natal o
   branco contaminou a caixa e o recorte apagou a tampa). Para a mesma pessoa em todas as cenas, use uma
   descrição fixa e detalhada (idade, pele, cabelo, brinco) em todos os prompts; mesmo assim o SDXL base troca o
   rosto, então escolha a semente mais parecida.
   **Antes de montar, passe todas as imagens e recortes pelo agente `avaliador-imagens`**
   (`~/.claude/agents/avaliador-imagens.md`): nota por critério (anatomia, objeto, coerência, acabamento,
   recorte, uso em anúncio, continuidade), nota final = a menor, só entra o que tirar 8+. O usuário reprovou o
   presente da 1ª versão; o agente achou mais 6 com defeito (mão fundida, panetone que era bolo, escudo borrado).
   - O SDXL base ignora pose específica (braços acima da cabeça, ajoelhada): de 3 sementes, às vezes nenhuma
     obedece. Escolha a que serve à fala e ajuste o texto/cena, em vez de insistir.
   - **Mesma pessoa em todas as cenas: IPAdapter Plus Face** (instalado em dez/2026:
     `ComfyUI/custom_nodes/ComfyUI_IPAdapter_plus`, `models/ipadapter/ip-adapter-plus-face_sdxl_vit-h.safetensors`,
     `models/clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors`). Não use FaceID/insightface: as DLLs
     dele são bloqueadas pelo Smart App Control. Referência = recorte **só do rosto** (sem roupa) em
     `ComfyUI/input/ref_rosto.png`. O que funcionou, depois de 3 tentativas:
     - gerar do zero com o rosto (`fluxo_rosto`): o rosto fica igual, mas o IPAdapter atropela o prompt (copiou
       a blusa da referência e nunca pôs o celular na mão). Peso 0,8 com `start_at` 0,3 ajuda na roupa, não na pose;
     - **img2img sobre uma imagem que já tem a pose certa + IPAdapter** (`fluxo_pose`, denoise 0,55): mantém pose,
       mão e objeto e troca o rosto. É o caminho certo. Atenção: se a base tem barriga de fora, continua tendo.
   - **Objeto simples (presente, caixa, ícone) sai melhor desenhado em código** do que no SDXL: veja
     `estilos/3d_explainer/presente_3d.py` (caixa 3/4 com degradê, fita, laço com volume, sombra; PNG já recortado).
   - Escudo/selo: gere o escudo **vazio** e desenhe o ✓ branco com sombra por cima (nunca peça o símbolo ao SDXL).
   - Migalhas e objetos soltos grudados no recorte: corte a base reta ou fique só com o maior componente.
3. **Recorte:** `recortar.py` (rembg + isnet) num venv à parte, `Documents/Ofertas/_ferramentas/venv-recorte`.
   **Confira cada recorte numa prévia sobre a cor da cena antes de montar.** Erros que já aconteceram:
   - capa de produto escura vira "fundo" e some → use a capa num card arredondado, sem recorte;
   - objeto com miolo branco (escudo) fica oco → preencha os buracos com floodfill a partir da borda;
   - o SDXL inventa símbolo errado (saiu um **X** no escudo da garantia) → pinte por cima e desenhe o ✓;
   - pose que não obedeceu ao prompt (mãos na cintura em vez de alongar) → gere de novo com outra semente.
4. **Prova real > banco:** se a oferta tem gravação da área de membros (`02_brutos/area_*.mp4`), ela entra
   num card no trecho que fala do conteúdo. Vídeo no card: `LeitorVideo` lê pelo ffmpeg.
5. **Quadros antes do vídeo:** `montar_3d.py <oferta> --quadros 3.9,10.8,…` gera JPGs. Faça uma folha e
   corrija sobreposições antes de renderizar. 52 s levam cerca de 3 min. O áudio sai a -14 LUFS com ganho fixo.
   `--so-audio` refaz só a mixagem (segundos), para acertar volumes antes do render.
6. **Efeitos e trilha só de banco (regra do usuário, dez/2026):** nunca use efeito sonoro gerado por nós
   (os sintéticos do antigo `gerar_sfx.py` soavam artificiais; ele foi removido). Whoosh, pop, tecla, chime e impacto vêm do Pixabay (ou Mixkit), e todo
   criativo leva **trilha emocional** do começo ao fim. Biblioteca em `Documents/Ofertas/_biblioteca/audio_bancos/`
   (`baixar.ps1` baixa, `analisar.py` mede duração/pico/energia para escolher sem ouvir, `creditos.csv`).
   - Busca: a página `pixabay.com/sound-effects/search/<termo>/` e `/music/search/<termo>/` tem um
     `application/ld+json` com nome, duração e `contentUrl` (mp3 direto). Na página da música, o mesmo JSON diz
     **"Content ID Registered"**: use só trilha **sem** Content ID, senão o anúncio/vídeo leva reivindicação.
   - Alinhe cada efeito pelo **pico** (instante medido com `analisar.py`), não pelo início do arquivo.
   - Trilha: escolha uma que cresce; corte o início para a batida forte cair na virada do roteiro, deixe o miolo
     ~10 dB abaixo da voz (ducking com `sidechaincompress`) e suba nos últimos 10 s (oferta + CTA), com fade.
   - Efeito de banco vem com volume muito diferente entre si: confira os níveis separados (voz × trilha × efeitos
     por janela de 2 s). Efeito no máximo ~6 dB abaixo da voz; tecla e pop têm pico alto, use 0,3.

## 9. VSL 16:9 para página de vendas (~4 min)

Quando o usuário pedir VSL (vídeo longo para a página de vendas), use `kit/estilos/vsl_16x9/montar_vsl.py`
(copie para `<oferta>/_work/vsl/`). Foi a VSL do 117 Exercícios BR (dez/2026): 1920x1080, 244 s, 664 palavras.

1. **Pergunte formato e estilo** (16:9 página × 9:16 anúncio; mais gravação real × 3D explainer). O usuário escolheu
   16:9 + "mais gravação real".
2. **Roteiro** com a skill do produto (ugc-117: espelho → viragem → o que já tentou → mecanismo → prova → oferta
   completa → garantia → CTA "clique no botão abaixo deste vídeo"). ~2,7 palavras/s na Thalita a +0%: 4 min ≈ 650
   palavras. Narrador impessoal; o único depoimento é um real da página, citado como "relato que está na página".
   Números por extenso no texto falado; a legenda converte para dígitos (`NUMEROS`).
3. **Planos** (`PLANOS`, um por ideia, tempos tirados do `.palavras.json`): b-roll horizontal do Pixabay em tela
   cheia com pan lento e gradiente escuro à esquerda/baixo para o texto; gravação da área de membros **dentro de um
   celular** à direita com texto à esquerda; cards verde/claro para números, frase de autoridade, oferta (linhas com
   valor), preço, garantia (escudo) e CTA com seta + rodapé "não substitui acompanhamento profissional".
   Busque b-roll das cenas do espelho com `buscar_midias.py --orientacao qualquer` (sapato, escada, sofá, escritório).
4. **Trilha em duas partes, só de banco e sem Content ID:** reflexiva no problema, esperançosa da apresentação do
   produto até o CTA, com o pico da 2ª caindo na oferta; ducking sob a voz (~10 dB abaixo), efeitos baixos (whoosh só
   nas trocas de card, pop nas pílulas). `--so-audio` mede antes do render.
5. **Voz de VSL: `pt-BR-FranciscaNeural` a -6% (≈ 4 min para 664 palavras), nunca a Thalita *Multilingual*.**
   Em texto longo a Thalita escorrega para sotaque de outro idioma em alguns trechos e o usuário reprovou
   ("tem partes em outro idioma"). A Francisca é só pt-BR.
   Trocou a voz? Não remarque os tempos à mão: `R(t)` em `montar_vsl.py` leva cada tempo da narração base
   (`PALAVRAS_BASE`) para a nova, palavra por palavra (o texto tem de ser o mesmo).
6. **Sem esqueleto, anatomia 3D ou pessoa em CGI no b-roll** (o usuário mandou tirar). Filtre tags `3d`, `skeleton`,
   `anatomy`, `cgi`, `render`, `ai generated` e confira a folha de miniaturas antes de usar.
7. `--quadros t1,t2,…` antes do render (o render de 4 min leva ~15–20 min). Legenda: branca com contorno no escuro,
   verde-escura sem contorno nos cards claros (contorno em fundo claro deixa as palavras grudadas).

## 10. Estilo "papel em movimento" (produto de folhas, PDF, planner, apostila)

Para produto que é papel ou arquivo, sem b-roll e sem cara de IA: as páginas reais do produto entram, giram, recebem
marca-texto, lápis e zoom no tempo da fala. Kit em `kit/estilos/papel_em_movimento/`; feito para o Ciências em 1
Clique (dez/2026, 3 vídeos de ~40 s). O usuário pediu 35 a 40 s, dinâmico, com curiosidade e oferta no fim, e já
entregar o vídeo pronto com a voz dentro.

1. **Pasta de trabalho:** copie o kit, rode `npm i puppeteer-core`, crie `img/` (fontes `titulo.woff2`, `corpo.woff2`),
   `cap/` (páginas e telas reais em alta), `snd/` (efeitos e trilha de banco) e `a/` (voz).
2. **Voz:** `aperta.py voz.mp3 a/v1.wav 38` encurta as pausas e chega ao tempo pedido. Transcreva **depois** disso e grave
   `words.js` como `const WD={1:[["palavra",inicio,fim],...]}`, corrigindo o que a transcrição errar.
3. **Cenas:** um `v1.js` por vídeo (veja `exemplo.js`): `S` cena, `P` folha com câmera, `T` título, `HD` faixa atrás do
   título, `MK` marca-texto, `LN` risco, `CUR_` cursor, `PRECO`, `BONUS`, `CTA`, `LEG` legenda. Tudo é função do tempo.
4. **Conferir antes de renderizar:** `node render.js v1 quadros 0,1.2,...` e `python folha.py v1`.
5. **Render:** `node render.js v1 tudo f1 4` (3 vídeos juntos: ~7 min). Para corrigir um trecho, só ele:
   `node render.js v1 tudo f1 4 31.9-35.8`. Depois `python mix.py 1` e junte com o ffmpeg.

O que a revisão pegou, para não repetir:
- título em cima da folha fica ilegível: use sempre `HD` atrás dele;
- resposta mostrada tem de ser da mesma versão da folha mostrada (o gabarito era de outra);
- o título do quadro 0 já deve estar na tela (tempo negativo), senão a capa sai vazia;
- meça a posição de palavras e números no DOM antes de circular; no olho, o círculo cai no lugar errado;
- "+ bônus", preço e "pagamento único" precisam de espaço próprio, sem sobrepor.

## 11. Estilo "demonstração com voz" (exercício real + tela do produto) e time de críticos

Usado nos 6 vídeos do 117 Ejercicios para o México (dez/2026, 27 a 31 s, espanhol). Cada fala mostra o exercício ou a
tela do produto que ela cita. Kit em `kit/estilos/demonstracao_com_voz/`: copie os `.py` para `<oferta>/_work/`.

1. **Voz primeiro.** `05_audios/<id>.mp3` e `<id>.palavras.json` (`[{"palavra","inicio","fim"}]`). Depois rode
   `ajustar_pausas.py <05_audios> r1 r2 …`: sem isso a legenda acende até 0,67 s antes da voz depois de cada pausa.
   O que sair como CONFERIR precisa de transcrição do trecho; confirmado, rode com `--forcar`.
2. **Plano** em `planos/<id>.json` (veja `exemplo_plano.json`): `faixa` (nome + preço) e `cenas`, cada uma com
   `desde` = número da palavra em que entra, `layout` (`quadro`, `cheia`, dividida), `midia`, `inicio`, `velocidade`, `texto`.
3. **Montar e conferir:** `python _work/montar_mx.py r1 --saida _work/teste`, `python _work/checar.py <video> r1`,
   `python _work/folha.py <video>`. Um render por vez (41 s com o computador livre, até 2,5 min sem memória); a trilha de cada id fica no topo do `mix.py`.
4. **Trilha:** instrumental de academia, bem baixo: 22 LU abaixo da voz (o usuário pediu para não atrapalhar a voz).
5. **ElevenLabs sem conseguir baixar** (o Chrome abre "Salvar como" e o usuário está longe): toque a geração na página e
   grave com `gravar_som_interno.py`, sem nenhum outro som tocando; confira o texto por transcrição. Isso não muda a
   licença: voz do plano grátis não vai para anúncio.

**Time de críticos** (quando o usuário pedir agentes ou críticos exigentes): quatro áreas separadas: gancho e venda;
idioma, legenda e som; imagem quadro a quadro; fatos, oferta e política da Meta. Dez critérios, corte 8,5 em todos, vale
a menor nota. Cada defeito precisa de segundo exato, quadro e troca possível; separe o que BLOQUEIA de melhoria.
- Congele uma cópia do vídeo para a avaliação e confirme que o arquivo entregue é o mesmo.
- Da segunda rodada em diante, avalie só o que mudou, e grave a nota de cada vídeo logo: o limite de uso pode cair no meio.
- Crítico também erra: confira o quadro ampliado antes de mandar refazer.

O que a revisão pegou, para não repetir:
- **não apague estampa de camisa** (o usuário dispensou): o retoque come braço, deixa franja branca e tarja preta. Se a
  frase da camisa distrai, troque a cena ou escolha o momento em que os braços a cobrem;
- marca de terceiros no equipamento se apaga só onde o corpo não passa na frente;
- folha pequena esconde defeito: amplie as mãos, os cotovelos e as bordas de cada cena retocada;
- dois vídeos do lote não podem abrir com os mesmos clipes, nem com a mesma cor de faixa;
- plano de R$/$ menor nunca aparece com o vídeo ou o bônus que só existe no plano maior;
- cartões de texto trocam em corte seco: na transição cruzada os dois textos se misturam;
- desacelerar com interpolação duplica dedos; prefira velocidade 1,0 e cena mais curta;
- palavra que a transcrição lê diferente ("vías" por "días"): teste em várias janelas antes de culpar a voz. Se
  persistir, use a mesma frase de outra narração da mesma voz, com a emenda dentro do silêncio.
