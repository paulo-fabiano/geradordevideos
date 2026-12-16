# 🎬 Fábrica de Shorts

Gera automaticamente vídeos verticais (Shorts / Reels / TikTok) no formato **"cadeia de problemas e soluções"**:

> "Se você colocar um tronco sobre um rio, você tem uma ponte. **Mas** a madeira apodrece e quebra.
> **Então** você usa pedras em arco... **mas** aí..."

Você digita um tema (ou pede para a IA sugerir) e recebe um `.mp4` 1080×1920 pronto para postar, com
narração, legenda animada palavra a palavra, ilustrações, personagem narrador animado, trilha sonora,
thumbnail e texto do post com hashtags.

**Tudo open source, gratuito e rodando local em containers.** Nenhuma chave de API é necessária.

## Dois visuais, dois formatos

| Opção | Valores |
|---|---|
| **Visual** | `3d` (padrão): mundo low-poly em Three.js, câmera contínua, personagem na cena. `imagens`: ilustrações do Stable Diffusion com zoom. |
| **Formato** | `cadeia`: problema → solução → novo problema. `curiosidade`: gancho → mistério → explicação → origem. |

`blender` usa a mesma cena do `3d`, renderizada no Blender (Cycles) com luz realista. Sem GPU são ~3 s por quadro: conte **cerca de 45 min por vídeo**.
Ajuste em `BLENDER_SAMPLES`, `BLENDER_SCALE` e `BLENDER_STEP`.

O `.env.example` vem com `WITH_LOCAL_IMAGES=false` e `WITH_BLENDER=false`, para instalar só o visual `3d`. Para usar `imagens` ou `blender`,
mude para `true` e rode `docker compose up -d --build`.

**Voz:** as vozes `edge-*` (padrão: Francisca, pt-BR) são da Microsoft, gratuitas e exigem internet: o texto narrado é enviado a ela, por um
acesso não oficial, sem garantia de continuidade nem licença comercial explícita. Para tudo local e licença aberta, use as vozes `kokoro-*`.

**Português:** todo texto passa pelo Hunspell pt-BR ([proofread.py](app/pipeline/proofread.py)) antes da gravação.

No visual `3d`, a IA escreve o texto e as regras de [lexicon.py](app/pipeline/lexicon.py) escolhem objetos e efeitos pelas
palavras da narração. Os ~95 objetos ficam em [kit.js](app/three/kit.js) e os cenários e a câmera em [world.js](app/three/world.js).
Para ensinar um objeto novo: crie a função no `kit.js`, acrescente o nome em `PROPS` no [stage.py](app/pipeline/stage.py) e as palavras no `lexicon.py`.

**Duração:** todo vídeo tem no mínimo `MIN_DURATION` segundos (padrão 65). A narração é medida depois de gravada; se ficar curta, a
IA desenvolve as cenas menores e, em último caso, a fala fica um pouco mais calma. Roteiros manuais não são reescritos.

Use o campo **Fatos** (`context` na API, `--fatos arquivo.txt` na CLI) para o roteiro se basear em informação correta.

## Como funciona

| Etapa | Ferramenta (open source) | Saída |
|---|---|---|
| Roteiro | [Ollama](https://ollama.com) + Gemma 3 4B, em 2 etapas: planeja a cadeia, depois escreve (JSON estruturado) | `script.json` |
| Narração | Vozes neurais da Microsoft via [edge-tts](https://github.com/rany2/edge-tts) ou, local, [Kokoro 82M](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0, vozes pt-BR); Piper opcional | `audio/*.wav` |
| Legendas | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) alinhado ao texto do roteiro | `subs.ass` (karaokê) |
| Mundo 3D | [Three.js](https://threejs.org) no Chromium, por software (sem GPU) | quadros |
| Imagens (visual `imagens`) | [Stable Diffusion Turbo](https://huggingface.co/stabilityai/sd-turbo) via diffusers | `images/*.jpg` |
| Trilha | Sintetizada por código (sem direitos autorais) | `music.wav` |
| Personagem | Desenhado por código ou PNG próprio, boca sincronizada com a voz | — |
| Montagem | Pillow (Ken Burns, transições, selos) + FFmpeg (x264, legendas, ducking da música) | `video.mp4`, `thumbnail.jpg`, `caption.txt` |

Containers: `ollama` (LLM), `api` (interface web + API REST) e `worker` (processa a fila). A fila é um SQLite em `./data`.

## Subindo

```bash
cp .env.example .env        # opcional; tudo tem padrão
docker compose up -d --build
```

Abra **http://localhost:8000**.

Na primeira execução o worker baixa automaticamente o modelo do LLM (~3 GB), a voz (~350 MB), o Whisper
(~150 MB) e o SD-Turbo (~2,5 GB). Fica tudo em cache (`./data/models` e volume `ollama`).

Acompanhe com `docker compose logs -f worker`.

### Requisitos

- **CPU apenas (padrão):** ~8 GB de RAM livres. Um vídeo de ~50 s leva alguns minutos
  (a maior parte é a geração das imagens).
- **GPU NVIDIA (opcional, bem mais rápido):**
  ```bash
  TORCH_INDEX=https://download.pytorch.org/whl/cu121 \
    docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
  ```
  Com GPU vale usar `LLM_MODEL=gemma3:12b` e `SD_MODEL=stabilityai/sdxl-turbo` (`SD_WIDTH=576`, `SD_HEIGHT=1024`).
- **Máquina fraca:** `IMAGE_PROVIDER=procedural` (sem IA de imagem) ou `pollinations` (API gratuita online), e
  build sem torch: `WITH_LOCAL_IMAGES=false docker compose up -d --build`.

## Usando

**Interface web:** tema → "Gerar vídeo". "💡 Sugerir temas" pede ideias ao LLM; "Gerar lote" cria N ideias e
enfileira todas. Cada card mostra progresso, vídeo, roteiro e texto do post. "Refazer" reaproveita roteiro e
imagens já gerados (útil se a montagem falhar); "Do zero" gera tudo de novo.

**Linha de comando** (ótimo para cron):

```bash
docker compose exec worker python -m app.cli video "Como guardar comida sem estragar" --steps 8
docker compose exec worker python -m app.cli ideias --tema "espaço"
docker compose exec worker python -m app.cli lote --tema "transporte" --quantidade 10
```

**API REST:**

```bash
curl -X POST localhost:8000/api/jobs -H 'Content-Type: application/json' \
  -d '{"topic": "Como fazer fogo", "steps": 7, "voice": "kokoro-pm_santa", "character": "cientista"}'
curl localhost:8000/api/jobs                 # lista e status
curl -OJ localhost:8000/api/jobs/<id>/video  # baixa o mp4
```

Endpoints: `GET /api/options`, `POST /api/jobs`, `POST /api/batch`, `POST /api/ideas`, `GET /api/jobs[/{id}]`,
`POST /api/jobs/{id}/retry[?fresh=true]`, `POST /api/jobs/{id}/cancel`, `DELETE /api/jobs/{id}`,
`GET /api/jobs/{id}/video|thumbnail|images/{n}`. Documentação interativa em `/docs`.

**Roteiro manual:** envie `script` no POST (ou cole no campo "Avançado") para pular o LLM:

```json
{"title": "Ponte", "scenes": [
  {"type": "intro", "label": "PONTE DE TRONCO", "narration": "Se você colocar um tronco sobre um rio...", "image_prompt": "a log across a river"},
  {"type": "problema", "label": "MADEIRA APODRECE", "narration": "Mas a madeira apodrece...", "image_prompt": "rotten log breaking"}
]}
```

## Bot do Telegram e servidor

O bot ([bot/bot.py](bot/bot.py)) recebe o tema pelo Telegram, gera o vídeo e devolve o arquivo. Quem cria o roteiro e os objetos 3D que
faltarem é o Codex (login da conta ChatGPT); se ele falhar ou atingir o limite, o código anterior volta e o Ollama escreve o roteiro.
Ele busca as mensagens no Telegram, então não precisa de domínio nem de porta aberta, e só responde ao dono configurado.

Num servidor Linux, de preferência só para isto e com um usuário comum que tenha `sudo`:

```bash
git clone https://github.com/paulo-fabiano/geradordevideos.git
cd geradordevideos
bash bot/instalar.sh
```

O script confere o que falta, conecta o Codex, sobe o app só para o próprio servidor, pede o token do @BotFather e deixa o bot como serviço.
O token fica em `~/.config/fabrica-bot.env`, fora do projeto. A interface web não tem senha: não exponha a porta 8000 na internet.

As regras de história, visual e retenção que o Codex segue estão em [AGENTS.md](AGENTS.md), e o roteiro modelo em
[exemplos/roteiro-moto.json](exemplos/roteiro-moto.json).

## Personalizando

- **Personagens:** embutidos `padrao` (engenheiro de capacete), `cientista`, `robo`. Para um próprio, veja
  [assets/characters/LEIAME.md](assets/characters/LEIAME.md) (PNGs `idle`/`talk`/`blink`).
- **Músicas:** coloque `.mp3` livres de direitos em `assets/music/` (a música abaixa sozinha quando a voz fala).
- **Estilo das imagens:** `IMAGE_STYLE` no `.env` ou no campo "Avançado" (ex.: `flat vector illustration, minimal`).
- **Prompt do roteiro:** `SYSTEM_PROMPT` em [app/pipeline/script.py](app/pipeline/script.py).
- **Visual do vídeo** (selos, corrente de etapas, movimentos de câmera): [app/pipeline/render.py](app/pipeline/render.py).
- **Outro LLM:** qualquer servidor compatível com OpenAI (LM Studio, llama.cpp, vLLM) via `LLM_PROVIDER=openai_compat`.

## Estrutura

```
app/
  api.py              API FastAPI + serve a interface
  worker.py           consome a fila
  cli.py              linha de comando
  db.py               fila em SQLite
  static/index.html   interface web
  pipeline/
    orchestrator.py   encadeia as etapas (idempotente)
    script.py         roteiro via LLM
    tts.py            narração (Piper)
    align.py          tempo de cada palavra (faster-whisper)
    subtitles.py      legendas .ass karaokê
    images.py         SD-Turbo / Pollinations / procedural
    character.py      personagem narrador
    music.py          trilha procedural
    render.py         composição dos quadros + FFmpeg
data/jobs/<id>/       tudo que cada vídeo gerou
```

## Licenças a observar

O código usa apenas componentes open source. Ao publicar, confira as licenças dos **modelos**:
SD-Turbo usa a *Stability AI Community License* (uso comercial gratuito abaixo de US$ 1 mi/ano de receita);
Gemma 3 usa os *Gemma Terms of Use* (uso comercial permitido); as vozes Piper têm licenças
indicadas em cada `.onnx.json`. Plataformas como YouTube e TikTok pedem que conteúdo gerado por IA seja sinalizado.
