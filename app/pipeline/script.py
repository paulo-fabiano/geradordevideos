"""Geração do roteiro no formato "cadeia de problema -> solução" via LLM local (Ollama)."""
import copy
import json
import logging
import random
import re

import requests

from .. import config

log = logging.getLogger(__name__)

SCENE_TYPES = ("intro", "problema", "solucao", "final")

SCRIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": list(SCENE_TYPES)},
                    "label": {"type": "string"},
                    "narration": {"type": "string"},
                    "image_prompt": {"type": "string"},
                },
                "required": ["type", "label", "narration", "image_prompt"],
            },
        },
    },
    "required": ["title", "description", "hashtags", "scenes"],
}

IDEAS_SCHEMA = {
    "type": "object",
    "properties": {"ideas": {"type": "array", "items": {"type": "string"}}},
    "required": ["ideas"],
}

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "stages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"solution": {"type": "string", "minLength": 12}, "problem": {"type": "string", "minLength": 12}},
                "required": ["solution", "problem"],
            },
        },
    },
    "required": ["stages"],
}

# Etapa 1: planejar a cadeia de evolução (só fatos, sem texto bonito).
PLAN_SYSTEM = """Você é um divulgador científico que explica como as coisas evoluíram, da solução mais ingênua até a moderna.
Responda sempre em português do Brasil, com fatos reais de física, química, biologia, engenharia ou história."""

PLAN_EXAMPLE = {"stages": [
    {"solution": "Deixar a carne caçada num canto da caverna",
     "problem": "Bactérias se multiplicam no calor e a carne apodrece em poucos dias"},
    {"solution": "Salgar a carne, porque o sal puxa a água e as bactérias não conseguem viver",
     "problem": "Só funciona para carne e peixe, e a comida fica salgada demais"},
    {"solution": "Guardar a comida em casas de gelo, com blocos cortados de lagos congelados no inverno",
     "problem": "O gelo derrete no verão e precisa ser trazido de longe, o que custa caro"},
    {"solution": "A geladeira elétrica, que tira o calor de dentro com um gás que evapora e condensa",
     "problem": "Gasta energia o tempo todo e para de funcionar quando falta luz"},
]}

# Etapa 2: transformar o plano em roteiro narrado.
SYSTEM_PROMPT = """Você é roteirista de vídeos curtos virais (Shorts, Reels, TikTok) no formato "cadeia de problemas e soluções".
Você recebe uma lista de cenas já definidas (tipo + fato) e escreve o texto de cada uma, NA MESMA ORDEM e com a MESMA quantidade.

ESTILO POR TIPO DE CENA:
- intro: a frase começa com as palavras "Se você" e apresenta a solução ingênua de forma divertida.
- problema: a frase começa com a palavra "Mas" e explica por que a solução anterior falha.
- solucao: a frase começa com a palavra "Então" e explica como a nova solução resolve o problema anterior.
- final: apresenta a solução moderna e termina com uma pergunta para o público comentar.

EXEMPLO de cenas completas (outro tema):
{"type": "intro", "label": "CARNE NA CAVERNA", "narration": "Se você guardar a carne que caçou num cantinho da caverna, parabéns, você inventou a despensa.", "image_prompt": "a caveman storing a piece of raw meat in a dark cave corner"}
{"type": "problema", "label": "BACTÉRIAS", "narration": "Mas no calor as bactérias se multiplicam sem parar, e em dois dias essa carne está podre e fedendo.", "image_prompt": "rotten meat with flies buzzing around inside a cave"}
{"type": "solucao", "label": "SALGAR", "narration": "Então você cobre a carne de sal, que puxa a água para fora, e sem água as bactérias não sobrevivem.", "image_prompt": "hands rubbing coarse salt over pieces of meat on a wooden table"}

REGRAS:
- Somente português do Brasil correto. Nunca misture espanhol. Frases curtas, tom curioso e bem-humorado, como se contasse para um amigo.
- Cada "narration" tem de 18 a 32 palavras. Sem emojis, sem listas, sem siglas soltas. Fale só do fato da cena.
- "label": rótulo curto em MAIÚSCULAS, no máximo 3 palavras, diferente em cada cena. Ex.: "CARNE NA CAVERNA", "BACTÉRIAS", "SAL".
- "image_prompt": SEMPRE em inglês, descrição visual concreta da cena (objetos, ação, ambiente), sem texto escrito na imagem, no máximo 25 palavras.
- "title": título chamativo com até 60 caracteres. "description": 1 ou 2 frases para a legenda do post. "hashtags": 5 hashtags sem o símbolo #.
"""


def _sized(schema: dict, key: str, n: int) -> dict:
    """Cópia do schema exigindo exatamente n itens na lista `key` (o Ollama transforma em gramática)."""
    sc = copy.deepcopy(schema)
    sc["properties"][key]["minItems"] = n
    sc["properties"][key]["maxItems"] = n
    return sc


def _norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def plan_chain(topic: str, n_solutions: int, context: str = "") -> list[dict]:
    messages = [
        {"role": "system", "content": PLAN_SYSTEM},
        {"role": "user", "content": (
            "Exemplo para o tema \"Como guardar comida sem estragar\":\n"
            + json.dumps(PLAN_EXAMPLE, ensure_ascii=False)
            + f"\n\nAgora faça o mesmo para o tema: \"{topic}\".{context}\n"
            f"Liste exatamente {n_solutions} soluções em ordem de evolução, da mais ingênua até a mais moderna que existe hoje. "
            "Cada solução deve ser DIFERENTE das anteriores e resolver o problema da etapa anterior. "
            "O problema de cada etapa é o defeito real que motiva a próxima. Preencha problem em todas as etapas, sem exceção. "
            "Responda somente com o JSON."
        )},
    ]
    data = _parse_json(_chat(messages, _sized(PLAN_SCHEMA, "stages", n_solutions)))
    stages, seen = [], set()
    for st in data.get("stages") or []:
        sol = str(st.get("solution", "")).strip()
        key = _norm_key(sol)[:40]
        if not sol or key in seen:
            continue
        seen.add(key)
        stages.append({"solution": sol, "problem": str(st.get("problem", "")).strip()})
    stages = stages[:n_solutions]
    if len(stages) < max(2, n_solutions - 1):
        raise ValueError(f"Plano com só {len(stages)} soluções distintas")
    for st in stages[:-1]:
        if not st["problem"]:
            raise ValueError("Etapa intermediária sem problema")
    return stages


def beats_from_plan(stages: list[dict]) -> list[dict]:
    beats = []
    for i, st in enumerate(stages):
        last = i == len(stages) - 1
        beats.append({"type": "intro" if i == 0 else ("final" if last else "solucao"), "fact": st["solution"]})
        if not last:
            beats.append({"type": "problema", "fact": st["problem"]})
    return beats


def _user_prompt(topic: str, beats: list[dict]) -> str:
    lines = "\n".join(f"{i + 1}. [{b['type']}] {b['fact']}" for i, b in enumerate(beats))
    return (
        f"Tema do vídeo: \"{topic}\"\n\nCenas ({len(beats)} no total):\n{lines}\n\n"
        f"Escreva o roteiro com exatamente {len(beats)} cenas, uma para cada item acima, na mesma ordem e com o mesmo type. "
        "Responda somente com o JSON."
    )


# ---------------------------------------------------------------- LLM calls
def _chat(messages, schema) -> str:
    if config.LLM_PROVIDER == "openai_compat":
        r = requests.post(
            f"{config.OPENAI_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {config.OPENAI_API_KEY}"},
            json={
                "model": config.LLM_MODEL,
                "messages": messages,
                "temperature": config.LLM_TEMPERATURE,
                "response_format": {"type": "json_object"},
            },
            timeout=600,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]

    r = requests.post(
        f"{config.OLLAMA_URL}/api/chat",
        json={
            "model": config.LLM_MODEL,
            "messages": messages,
            "stream": False,
            "format": schema,
            "keep_alive": config.OLLAMA_KEEP_ALIVE,
            "options": {"temperature": config.LLM_TEMPERATURE, "num_ctx": 8192},
        },
        timeout=900,
    )
    r.raise_for_status()
    return r.json()["message"]["content"]


def _parse_json(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise
        return json.loads(m.group(0))


def unload_model():
    """Libera a RAM/VRAM do LLM (as próximas etapas usam Whisper e Stable Diffusion)."""
    if config.LLM_PROVIDER != "ollama" or config.OLLAMA_KEEP_ALIVE in ("-1", "forever"):
        return
    try:
        requests.post(f"{config.OLLAMA_URL}/api/generate", json={"model": config.LLM_MODEL, "keep_alive": 0}, timeout=30)
    except requests.RequestException:
        pass


def ensure_model():
    """Baixa o modelo no Ollama se ainda não existir (só para provider ollama)."""
    if config.LLM_PROVIDER != "ollama":
        return
    tags = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=30).json()
    names = {m["name"] for m in tags.get("models", [])}
    wanted = config.LLM_MODEL if ":" in config.LLM_MODEL else config.LLM_MODEL + ":latest"
    if wanted in names:
        return
    log.info("Baixando modelo %s no Ollama (só na primeira vez)...", config.LLM_MODEL)
    r = requests.post(f"{config.OLLAMA_URL}/api/pull", json={"model": config.LLM_MODEL, "stream": False}, timeout=7200)
    r.raise_for_status()
    log.info("Modelo %s pronto.", config.LLM_MODEL)


# ---------------------------------------------------------------- public API
def normalize_script(data: dict, steps: int | None = None) -> dict:
    scenes = []
    for s in data.get("scenes") or []:
        narration = re.sub(r"\s+", " ", str(s.get("narration", ""))).strip()
        if not narration:
            continue
        scenes.append({
            "type": s.get("type") if s.get("type") in SCENE_TYPES else "",
            "label": str(s.get("label", "")).strip().upper()[:32],
            "narration": narration,
            "image_prompt": str(s.get("image_prompt") or narration).strip(),
            **{k: s[k] for k in ("objects", "shot", "subtitle", "keywords", "environment", "focus") if k in s},  # direção 3D manual
        })
    if len(scenes) < 2:
        raise ValueError("Roteiro com cenas insuficientes")
    if steps:
        scenes = scenes[:steps]
    # tipos coerentes: intro, problema/solucao alternados, final
    for i, s in enumerate(scenes):
        if i == 0:
            s["type"] = "intro"
        elif i == len(scenes) - 1:
            s["type"] = "final"
        elif s["type"] not in ("problema", "solucao"):
            s["type"] = "problema" if i % 2 == 1 else "solucao"
        if not s["label"]:
            s["label"] = {"intro": "O COMEÇO", "problema": "PROBLEMA", "solucao": "SOLUÇÃO", "final": "E AGORA?"}[s["type"]]
    tags = [re.sub(r"[^\w]", "", str(h)) for h in (data.get("hashtags") or [])]
    return {
        "title": str(data.get("title") or scenes[0]["label"]).strip()[:80],
        "description": str(data.get("description") or "").strip(),
        "hashtags": [t for t in tags if t][:8],
        "scenes": scenes,
        **{k: data[k] for k in ("environment", "time") if k in data},
    }


CLOSING_QUESTIONS = [
    "E você, qual dessas etapas achou mais genial? Comenta aí!",
    "Qual vai ser o próximo passo dessa evolução? Escreve nos comentários!",
    "Você conhecia essa história? Conta aqui embaixo!",
]


def _has_repeats(scenes: list[dict]) -> bool:
    labels = [_norm_key(s["label"]) for s in scenes]
    texts = [_norm_key(s["narration"])[:50] for s in scenes]
    return len(set(labels)) < len(labels) or len(set(texts)) < len(texts)


def generate_script(topic: str, steps: int = 7, context: str = "") -> dict:
    """Duas etapas: (1) planeja a cadeia de soluções/problemas; (2) escreve a narração de cada cena."""
    n_solutions = max(2, (steps + 1) // 2)
    last_err = None
    for attempt in range(4):
        try:
            beats = beats_from_plan(plan_chain(topic, n_solutions, context))
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _user_prompt(topic, beats)},
            ]
            script = normalize_script(_parse_json(_chat(messages, _sized(SCRIPT_SCHEMA, "scenes", len(beats)))))
            if len(script["scenes"]) != len(beats):
                raise ValueError(f"{len(script['scenes'])} cenas escritas para {len(beats)} planejadas")
            for sc, b in zip(script["scenes"], beats):
                sc["type"] = b["type"]
            final = script["scenes"][-1]
            if "?" not in final["narration"]:  # fechamento sempre com pergunta para engajar
                final["narration"] = final["narration"].rstrip() + " " + random.choice(CLOSING_QUESTIONS)
            short = [sc["narration"] for sc in script["scenes"] if len(sc["narration"].split()) < 8]
            if short:
                raise ValueError(f"Narração curta demais: {short[0]!r}")
            if _has_repeats(script["scenes"]):
                raise ValueError("Roteiro com cenas repetidas")
            script["topic"] = topic
            return script
        except Exception as e:  # noqa: BLE001
            last_err = e
            log.warning("Tentativa %d de roteiro falhou: %s", attempt + 1, e)
    raise RuntimeError(f"Falha ao gerar roteiro: {last_err}")


SIMILE = re.compile(r"(?i)\b(?:quase )?como (?:se|um|uma|uns|umas)\b|\bquase como\b|\bimagin[ae]\b|\bparece (?:um|uma)\b")


def expand_narration(data: dict, i: int, extra: int, context: str = "") -> str | None:
    """Reescreve a cena i com cerca de `extra` palavras a mais. None se o LLM não ajudar."""
    scenes = data["scenes"]
    old = scenes[i]["narration"]
    n = len(old.split())
    story = "\n".join(f"{k + 1}. {s['narration']}" for k, s in enumerate(scenes))
    schema = {"type": "object", "properties": {"narration": {"type": "string"}}, "required": ["narration"]}
    messages = [
        {"role": "system", "content": "Você é roteirista de vídeos curtos em português do Brasil, com tom curioso e de conversa. Nunca inventa datas, números ou nomes."},
        {"role": "user", "content": (
            f"Roteiro completo:\n{story}{context}\n\nReescreva SOMENTE a cena {i + 1}, com cerca de {n + extra} palavras. "
            "Mantenha o mesmo fato e as mesmas palavras de abertura, e acrescente UM detalhe concreto que explique melhor como isso funciona ou por que acontece. "
            "PROIBIDO usar comparações e metáforas (nada de 'como um...', 'quase como', 'imagina'). Frases simples, fáceis de falar em voz alta. "
            "Não repita o que outras cenas já dizem. Responda em JSON: {\"narration\": \"...\"}")},
    ]
    for _ in range(3):
        try:
            new = re.sub(r"\s+", " ", str(_parse_json(_chat(messages, schema))["narration"])).strip()
            if SIMILE.search(new) and not SIMILE.search(old):
                continue
            if n + 4 <= len(new.split()) <= n + extra * 2 + 6 and _norm_key(new)[:50] not in {_norm_key(s["narration"])[:50] for k, s in enumerate(scenes) if k != i}:
                return new
        except Exception as e:  # noqa: BLE001
            log.warning("Falha ao desenvolver a cena %d: %s", i + 1, e)
    return None


def generate_ideas(theme: str = "", n: int = 8) -> list[str]:
    base = f"sobre o tema geral \"{theme}\"" if theme.strip() else "sobre engenharia, ciência, natureza, história ou tecnologia do dia a dia"
    messages = [
        {"role": "system", "content": "Você cria pautas para vídeos curtos virais em português do Brasil."},
        {"role": "user", "content": (
            f"Liste {n} ideias de vídeos no formato 'cadeia de problemas e soluções' {base}. "
            "Cada ideia é um objetivo concreto que evolui de uma solução ingênua até a moderna, "
            "ex.: 'Como atravessar um rio', 'Como guardar comida sem estragar', 'Como mandar uma mensagem para longe'. "
            "Responda em JSON: {\"ideas\": [\"...\"]}"
        )},
    ]
    data = _parse_json(_chat(messages, IDEAS_SCHEMA))
    return [str(i).strip() for i in data.get("ideas", []) if str(i).strip()][:n]
