# Como produzir vídeos 3D neste projeto

## Limites e modo de trabalho

- Leia o `README.md` e o pedido atual antes de trabalhar. Instruções explícitas do usuário prevalecem sobre este guia.
- **Não altere `.env`. Não apague nada em `data/`.** Preserve roteiros, modelos, jobs, vídeos e prévias anteriores. Use arquivos/pastas novos para novas versões. Não use `retry?fresh=true`, exclusão de jobs ou comandos de limpeza de dados.
- **Se o pedido disser para não usar Docker, apenas edite os arquivos necessários e salve o roteiro.** Não rode `docker`, Compose, exec/build/restart, não envie jobs à API e não tente contornar isso executando o pipeline localmente. Pode conferir sintaxe com ferramentas locais já disponíveis; informe que não houve renderização. Não instale dependências nem inicie serviços só para validar.
- Quando a geração estiver autorizada, execute a implementação, prévias, correções e geração até o fim. Publicar ou levar ao servidor é outra ação; não está implícita em gerar um vídeo local.
- Não confunda uma intenção escrita no roteiro com uma animação implementada. Verifique o quadro e o movimento reais.

## Referências e nível de qualidade

O vídeo `WhatsApp Video 2026-12-15 at 10.50.31.mp4`, na raiz, é a referência de linguagem: mundo low-poly completo, personagem presente, câmera que passeia, cores legíveis e ações conectadas à fala. Não copie o tema religioso para outros assuntos.

A primeira versão de moto está em `data/jobs/20261216-191009-5ad6cf/video.mp4` (90,5 s, 1080×1920, 24 fps). As comparações estão em `data/moto-preview/`; o roteiro original completo também está no job. Foi um avanço em modelagem e correção mecânica, **mas o usuário avaliou que ainda parecia uma vitrine**: peças paradas em pedestais, ausência de personagem e informação técnica demais por cena. Não trate essa versão como o objetivo final de qualidade.

Regras para qualquer tema:

1. Mostre causa e consequência. O objeto precisa fazer algo: receber, falhar, reagir, transformar ou resolver. Movimento de câmera sozinho não substitui ação.
2. Inclua um personagem do contexto que aponta, manipula e reage. Um personagem imóvel no canto também não resolve.
3. Alterne plano de contexto, interação e detalhe no próprio objeto. Use peça isolada apenas quando esclarecer algo; não repita pedestal em todas as cenas.
4. Conte UMA história, com uma ideia por cena, frases ligadas e faladas, tom de conversa e humor leve. Não picote a fala em frases de 5 ou 6 palavras. Explique o termo técnico na hora, sem transformar a fala em uma lista de causas ou de manutenção.
5. Confira fatos em fontes confiáveis. Não transforme uma causa possível em diagnóstico universal. No tema moto: distinguir carburador e injeção, motor frio e defeito persistente; aquecimento não é incêndio e centelha não é vela de cera.
6. Mostre o gancho visual logo no começo. Reserve espaço para título e legendas; evite texto sobre o rosto ou sobre o mecanismo explicado.

## História e retenção

O vídeo de referência responde UMA pergunta: situação estranha → mistério → motivo → origem → "agora você já sabe o segredo". Ele fala cerca de 3 palavras por segundo, em frases longas e encadeadas. As duas primeiras versões da moto listavam várias causas possíveis, e o usuário achou que faltava contexto. O modelo a seguir é `exemplos/roteiro-moto.json`.

- A primeira frase já mostra o problema acontecendo, em até 3 segundos, sem apresentação.
- Abra uma pergunta no início e só responda perto do fim.
- Cada cena termina deixando algo em aberto para a próxima.
- Inclua uma quebra de expectativa verdadeira no meio ou perto do fim.
- Algo muda na tela a cada 2 a 4 segundos: ação, câmera ou reação do personagem.
- A última cena retoma a primeira e termina com uma pergunta fácil de responder.
- Nunca prometa o que o vídeo não entrega nem exagere riscos.

## Arquivos e registros

| Arquivo | Responsabilidade |
| --- | --- |
| `app/three/kit.js` | Geometria, materiais, grupos e referências das partes animáveis; exporta `PROPS`. |
| `app/three/world.js` | Cenários, posicionamento, luzes, câmera e atualização determinística da animação. |
| `app/pipeline/stage.py` | Catálogos fechados, schema e normalização da direção de cena. |
| `app/pipeline/lexicon.py` | Palavras/contextos → objetos, efeitos e escolha de cenário. |
| `app/pipeline/script.py` | Normaliza roteiro e preserva os campos de direção explicitamente permitidos. |
| `app/pipeline/render3d.py` | Converte cenas em `beats`, acrescenta legendas e marca, monta o vídeo. |
| `app/pipeline/shoot.py` | Chromium/Three.js no worker; renderiza quadros em instantes específicos. |

### Objetos em `kit.js`

- Crie uma função que devolve um `THREE.Group`, com base em `y=0`, eixo Y para cima e proporções coerentes. A moto aponta para +X; a lateral visível fica em +Z.
- Reutilize `G`, `box`, `cyl`, `ball`, `cone`, `torus`, `link`, `extrude`, `at`, `rot`, `sc` e `mat`. Confira quais helpers são exportados antes de importá-los em outro módulo.
- Use silhueta reconhecível e detalhes funcionais. Exemplos: pneus/raios/freios/suspensão na moto; aletas no motor; cuba e passagem no carburador; cerâmica, rosca e eletrodos na vela. Não substitua tudo por engrenagens ou esferas genéricas.
- Dê nomes às partes relevantes e guarde referências em `userData` para animar rodas, braços, partículas e mecanismos. A geometria é criada uma vez, não a cada quadro.
- `Item.update()` redefine posição, escala e materiais. Animações específicas devem ser aplicadas depois desses resets e recompor o estado completo a cada chamada.
- `renderAt(t)` deve produzir o mesmo quadro ao receber o mesmo `t`, mesmo fora de ordem. Não use relógio real, aleatoriedade não determinística, acumulação `+= velocidade` ou estado dependente do quadro anterior. O renderizador divide quadros entre navegadores.
- Registre a função em `PROPS` do JS **e o mesmo identificador** em `stage.PROPS`. Os sete modelos de moto são `motorcycle`, `engine`, `carburetor`, `spark_plug`, `fuel_tank`, `injector`, `helmet`.

### Cenários e câmera em `world.js`

- Implemente um construtor de grupo e conecte-o a `environment(scene, env)`. Registre o nome em `stage.ENVIRONMENTS` e ensine o contexto pertinente no `lexicon.py`/`stage._apply_rules()`.
- Use elementos que identifiquem o lugar: bancada, ferramentas, armários e letreiro na oficina; pista, acostamento, árvores e relevo na estrada.
- Há `environment` global e substituição por cena. Os cenários adicionais recebem offsets; objetos, suas caixas delimitadoras e câmera precisam usar o mesmo deslocamento.
- Verifique os limites reais da geometria. O espaçamento atual de 22 unidades não garante que uma estrada ou decoração extensa fique fora de outro cenário.
- A câmera usa a caixa delimitadora, o aspecto vertical e o `shot`. Recalcule o enquadramento quando mudar tamanho, posição ou foco. Um close do conjunto inteiro não é um close da peça interna.
- Luz e volume de sombras precisam cobrir todos os locais visitados. Preserve uma margem durante órbitas e aproximações, não só no primeiro quadro.
- O letreiro atual da oficina contém `MAGNATA MOTOS` na geometria; `channel` da API muda o cartão final, não esse letreiro. Adapte a identidade ao tema/canal solicitado.

### Vocabulário e efeitos

- Em `lexicon._WORDS`, use padrões sobre texto normalizado, sem acentos, com limites de palavra quando necessários. Os resultados são ordenados pela posição no texto; adicionar uma entrada não basta para resolver uma colisão.
- Correções que devem continuar funcionando: `lenta`/`lento` não acionam `clock`; `motor` não aciona `gear`; `vela` em contexto automotivo aciona `spark_plug`, enquanto vela de igreja continua sendo `candle`.
- Novos efeitos precisam existir em `stage.EFFECTS` e no atualizador JS. Se houver reconhecimento automático, acrescente também a regra em `lexicon.EFFECTS`.
- Não escreva campos novos no JSON sem implementar sua passagem por `normalize_script()` → `stage._fix()` → `render3d` → `world.js`. Um campo descartado no meio não produz imagem.

## Roteiro com direção explícita

Salve JSON UTF-8 em `data/roteiro-<tema>.json` ou em uma versão nova se já existir. Inclua no topo `title`, `description`, `hashtags`, `environment`, `time`, `scenes`. Cada cena deve ter `type`, `label`, `narration`, `image_prompt`, **`objects`, `shot`, `subtitle`, `keywords`**. `environment` por cena é opcional e substitui o global.

Exemplo estrutural; não é um roteiro pronto nem tem duração suficiente para publicação:

```json
{
  "title": "Por que a moto falha?",
  "description": "Uma explicação visual da partida a frio.",
  "hashtags": ["Motos", "Mecanica"],
  "environment": "oficina",
  "time": "dia",
  "scenes": [
    {
      "type": "intro",
      "label": "LIGOU E MORREU?",
      "narration": "Ela liga. Você acelera. E pronto: silêncio!",
      "image_prompt": "Motorcycle and presenter in a detailed workshop",
      "objects": [
        {"kind": "motorcycle", "spot": "centro", "effect": "nenhum", "color": "padrao"},
        {"kind": "person", "spot": "esquerda", "effect": "nenhum", "color": "azul"}
      ],
      "shot": "medio",
      "subtitle": "Vamos descobrir por quê",
      "keywords": ["liga", "silêncio"]
    },
    {
      "type": "final",
      "label": "E A SUA?",
      "narration": "Sua moto é carburada ou injetada? Conta aqui!",
      "image_prompt": "Motorcycle and presenter beside a road",
      "environment": "estrada",
      "objects": [
        {"kind": "motorcycle", "spot": "centro", "effect": "nenhum", "color": "padrao"},
        {"kind": "person", "spot": "esquerda", "effect": "nenhum", "color": "azul"}
      ],
      "shot": "geral",
      "subtitle": "Continue a conversa",
      "keywords": ["carburada", "injetada"]
    }
  ]
}
```

Consulte sempre as listas reais do `stage.py`. `shot`: `medio`, `perto`, `geral`, `baixo`, `alto`, `orbita`. `spot`: `centro`, `esquerda`, `direita`, `frente`, `fundo`. `time`: `dia`, `entardecer`, `noite`. Use 1–3 objetos distintos e 1–4 keywords por cena; primeiro objeto no centro. Use as cores nomeadas do schema, normalmente `padrao`. Limite `subtitle` a 30 caracteres e mantenha `label` curto.

Com objetos explícitos em todas as cenas, `stage.direct()` evita o LLM de direção. Roteiro manual não é reescrito para alongar a fala, mas a duração mínima pode causar uma nova síntese mais lenta. Meça a narração: não prometa duração pelo número de cenas. Tipos de cena também são normalizados; confira o plano resultante, especialmente efeitos no gancho e no final.

## Falhas já observadas e prevenção

| Falha | Correção / prevenção |
| --- | --- |
| Pista atravessava o piso da oficina | Reduzir sua extensão e conferir bounds + offset; não basta mover o centro. |
| Rochas e postes da estrada apareciam dentro da oficina | Limitar também a distribuição de cada elemento decorativo. |
| Moto sem sombra na estrada | Mover o alvo da luz e ampliar o volume da câmera de sombras para cobrir os dois ambientes. |
| Rodas/peças cortadas na aproximação | Aumentar margem do cálculo de distância e testar início, meio e fim da órbita. |
| Motor pequeno ao dividir quadro com tanque | Reduzir objetos concorrentes e focar no componente que está sendo explicado. |
| Peças pareciam flutuar | Dar apoio ou fixação coerente. Pedestais resolveram contato, mas viraram repetição: preferir montagem na máquina, bancada ou mãos do personagem. |
| Cenário bonito, pouca ação | Animar o fenômeno sincronizado à fala; alternar estados antes/depois e conferir trecho animado. |
| Vídeo abria com o cenário vazio | Os objetos da primeira cena já estão em cena no quadro 0 (`t0 = b.t0 - 1` em `world.js`); confira sempre `frame(0)`. |
| Não aparecia personagem | Incluir personagem explicitamente no roteiro manual; não esperar que o diretor automático o acrescente. |
| Código novo não aparecia no render | `app/` é copiado para a imagem Docker. `restart` sozinho não atualiza código. Rebuild quando Docker estiver autorizado. |

## Sintaxe, prévias e entrega

As instruções de validação e execução abaixo só se aplicam dentro do escopo autorizado. Checagem sintática não comprova qualidade visual.

Checagem local sem importar dependências nem criar `__pycache__`:

```bash
python - <<'PY'
import ast, json
from pathlib import Path
for p in Path('app').rglob('*.py'):
    ast.parse(p.read_text(), filename=str(p))
json.loads(Path('data/roteiro-moto.json').read_text())
print('Sintaxe Python e JSON OK')
PY
node --input-type=module --check < app/three/kit.js
node --input-type=module --check < app/three/world.js
```

Use Node apenas se já disponível. Os módulos JS usam imports ES; a checagem acima interpreta o arquivo como módulo. Ela não resolve imports, não valida geometria e não detecta todos os erros de execução. A validação real usa Chromium com `pageerror`, `window.ready`, `window.start(stage,w,h)` e `window.frame(t)` de `app/three/index.html`.

Quando Docker e renderização estiverem autorizados:

1. Execute `docker compose up -d --build` depois das alterações em `app/`. Aguarde o comando terminar e confirme serviços ativos antes de usar `exec`.
2. Rode os testes relevantes. Para as associações automotivas e direção: `docker compose exec -T worker python < tests/test_moto_stage.py`.
3. Extraia a referência com o FFmpeg do worker. Se `docker compose cp` falhar com `Lchown ... invalid argument`, transfira por stdin para `/tmp`, sem mudar permissões ou dados do host:

```bash
docker compose exec -T worker sh -c 'cat > /tmp/referencia.mp4' < 'WhatsApp Video 2026-12-15 at 10.50.31.mp4'
# Escolha uma pasta NOVA em /data para cada rodada.
docker compose exec -T worker ffmpeg -hide_banner -loglevel error -i /tmp/referencia.mp4 -vf 'fps=1/8,scale=270:-1,tile=4x2' -frames:v 1 /data/SUA_PASTA_NOVA/referencia.jpg
```

4. Crie uma timeline curta de teste: `{environment,time,look,beats:[{t0,t1,objects,shot,...}]}`. Use o servidor/Handler de `shoot.py` e Playwright. Há um exemplo histórico em `data/moto-preview/preview.py`; ele tem caminhos e tempos fixos, portanto adapte-o para uma nova pasta/roteiro.
5. Compare quadros no começo, meio e fim de cada cena, nas transições e após o último segundo narrado. Gere também pequenos trechos animados para julgar gestos, fluxos, faíscas e falhas. Teste instantes fora de ordem para detectar animações dependentes de estado.
6. Corrija, reconstrua a imagem e repita apenas os checks afetados. Só então envie o job final por `POST http://localhost:8000/api/jobs` com `topic`, `script` contendo o JSON completo, `visual: "3d"`, `channel` e `handle` pedidos. Use JSON estruturado, sem interpolar texto em comandos shell.
7. Acompanhe `GET /api/jobs/<id>` até `status: "done"` e `has_video: true`. Verifique erros e logs do worker, `render3d.log` e `ffmpeg.log`. Não declare conclusão com base apenas na existência do arquivo, pois ele aparece antes de terminar.
8. Confira o MP4 com `ffprobe` e decodificação FFmpeg `-f null -`; extraia quadros do vídeo montado, incluindo legendas, marca e cartão final. Confira áudio, cortes e sincronização, além da imagem bruta.
9. Entregue o caminho real `data/jobs/<id>/video.mp4`, duração/resolução confirmadas e eventuais limitações. Registre novos aprendizados neste arquivo, distinguindo recurso implementado de sugestão futura.

Renderizar por software pode levar vários minutos. Preserve os jobs anteriores e informe progresso sem prometer prazo não medido. Os frames de `render3d.py` ficam em diretórios exclusivos `frames-*`; não os limpe automaticamente.
