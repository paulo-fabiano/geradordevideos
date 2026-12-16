"""Direção de cena 3D: traduz cada narração em cenário, objetos, efeitos e câmera.

O LLM só escolhe itens de listas fechadas (o schema vira gramática no Ollama), então
o resultado é sempre renderizável. O que faltar é corrigido aqui por regras.
"""
import copy
import json
import logging
import re

from . import lexicon
from . import script as llm

log = logging.getLogger(__name__)

PROPS = """mechanic motorcycle engine carburetor spark_plug fuel_tank injector helmet person crowd king tree pine rock bush flower wheat log wood_bridge stone_bridge iron_bridge concrete_bridge suspension_bridge
raft boat ship house hut castle church building factory wall pillar pyramid table bed campfire torch candle oil_lamp
light_bulb led_lamp pot cauldron barrel bucket bottle well crate chest coins ice fridge microwave stove meat bread fish apple cow
horse rat germ wheel cart car truck train airplane rocket satellite planet moon sun mountain volcano drop cloud rain
lightning gear wind_turbine solar_panel battery antenna phone computer telephone book scroll letter clock pipe faucet
sword shield crown flag heart axe hammer rope umbrella shoe question warning sphere cube""".split()
ENVIRONMENTS = ["rio", "campo", "vila", "deserto", "neve", "cidade", "praia", "caverna", "sala", "espaco", "oficina", "estrada"]
EFFECTS = ["engasgar", "frio", "misturar", "enriquecer", "obstruir", "injetar", "centelhar", "aquecer", "apontar", "ajustar", "reagir", "nenhum", "quebrar", "queimar", "apodrecer", "derreter", "afundar", "tombar", "tremer", "girar", "pular", "crescer", "voar", "andar"]
BAD = {"quebrar", "queimar", "apodrecer", "derreter", "afundar", "tombar", "tremer"}
SPOTS = ["centro", "esquerda", "direita", "frente", "fundo"]
SHOTS = ["medio", "perto", "geral", "baixo", "alto", "orbita"]
FOCUS = ["conjunto", "engine", "carburetor", "spark_plug", "fuel_tank", "injector"]
COLORS = {"padrao": "", "vermelho": "#e5533d", "azul": "#3f78c9", "verde": "#4fa36b", "amarelo": "#f0b429", "roxo": "#7b3fc4",
          "rosa": "#f0508c", "branco": "#f4f4f2", "preto": "#30343d", "marrom": "#8a5a34", "laranja": "#f2762e"}


def _enum(v):
    return {"type": "string", "enum": v}


SCHEMA = {"type": "object", "required": ["environment", "time", "scenes"], "properties": {
    "environment": _enum(ENVIRONMENTS), "time": _enum(["dia", "entardecer", "noite"]),
    "scenes": {"type": "array", "items": {"type": "object", "required": ["objects", "shot", "subtitle", "keywords"], "properties": {
        "objects": {"type": "array", "minItems": 1, "maxItems": 3, "items": {
            "type": "object", "required": ["kind", "spot", "effect", "color"], "properties": {
                "kind": _enum(PROPS), "spot": _enum(SPOTS), "effect": _enum(EFFECTS), "color": _enum(list(COLORS))}}},
        "environment": _enum(ENVIRONMENTS), "focus": _enum(FOCUS), "shot": _enum(SHOTS), "subtitle": {"type": "string"},
        "keywords": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"type": "string"}}}}}}}

SYSTEM = """Você é diretor de animação 3D low-poly. Recebe as cenas narradas de um vídeo e monta o que aparece na tela.
Escolha um cenário principal (environment); cenas podem indicar outro environment. Oficina e estrada são cenários para motos. Em cada cena escolha de 1 a 3 objetos que MOSTREM literalmente o que a narração diz.

REGRAS:
- O primeiro objeto é o assunto principal da cena e fica no spot "centro". Os outros ficam em "esquerda", "direita", "frente" ou "fundo".
- Inclua "person" na maioria das cenas (frente, esquerda ou direita): é o personagem do vídeo. "effect": "andar" faz ele caminhar.
- Cena [problema]: repita o objeto principal da cena anterior com o efeito do problema (quebrar, queimar, apodrecer, derreter, afundar, tombar, tremer).
- Cena [solucao]: mostre o objeto NOVO, inteiro, com effect "nenhum", "crescer" ou "girar".
- germ = bactéria/doença/sujeira. warning = perigo. question = dúvida. coins = dinheiro/custo. clock = tempo. crowd = muita gente. sphere = cor ou ideia abstrata.
- environment "rio" só quando o assunto é atravessar ou usar um rio. Dentro de casa, igreja ou laboratório = "sala".
- "color": use "padrao", a não ser que a narração fale de uma cor.
- "shot": varie entre as cenas.
- "subtitle": complemento curto do título da cena, de 2 a 4 palavras, em português.
- "keywords": de 1 a 4 palavras copiadas da narração que merecem destaque."""

CURIOSITY_SYSTEM = """Você é roteirista de vídeos curtos (Shorts, Reels, TikTok) em português do Brasil.
Conte UMA história só, para quem não entende do assunto. Nunca faça uma lista de causas, dicas ou problemas.

ESTRUTURA:
1. Primeira cena: o problema ou fato estranho já acontecendo, numa situação do dia a dia, com um toque de humor. Sem apresentação e sem explicar.
2. Segunda cena: o mistério. Diga que aquilo não acontece por acaso, sem contar o motivo ainda.
3. Cenas do meio: revele UM motivo aos poucos, uma ideia por cena. Cada cena continua a anterior e deixa algo em aberto para a próxima.
4. Penúltima cena: a virada, um fato verdadeiro que contraria o que as pessoas imaginam.
5. Última cena: volte à situação da primeira, diga que agora a pessoa já sabe o segredo e termine com uma pergunta fácil de responder.

TOM (exemplo de outro tema, não copie):
"O padre subiu ao altar vestido de rosa, e não foi erro da lavanderia."
"Essa cena não acontece por acaso, nem depende do gosto dele: ela segue uma regra de séculos."

REGRAS:
- Somente português do Brasil correto. Nunca misture espanhol.
- "narration": de 18 a 32 palavras, frases ligadas, como quem conta para um amigo. Sem emojis e sem siglas soltas.
- Use SOMENTE fatos de que você tem certeza. Não invente datas, números nem nomes e não exagere riscos: na dúvida, fale de forma geral.
- "label": até 3 palavras sobre o que APARECE na cena, diferente em cada uma. Nunca use nomes da estrutura, como mistério, motivo, virada, segredo ou pergunta.
- "image_prompt": resumo visual curto em inglês.
- "title" até 60 caracteres. "description": 1 ou 2 frases para o post. "hashtags": 5, sem o símbolo #."""


def context_block(context: str | None) -> str:
    return f"\n\nFATOS FORNECIDOS (baseie-se neles e não os contradiga):\n{context.strip()[:4000]}" if context else ""


def generate_curiosity(topic: str, steps: int, context: str | None = None) -> dict:
    last = None
    for attempt in range(4):
        try:
            raw = llm._chat([{"role": "system", "content": CURIOSITY_SYSTEM}, {"role": "user", "content":
                f"Tema: \"{topic}\".{context_block(context)}\n\nEscreva o roteiro com exatamente {steps} cenas. Responda somente com o JSON."}],
                llm._sized(llm.SCRIPT_SCHEMA, "scenes", steps))
            data = llm.normalize_script(llm._parse_json(raw))
            if len(data["scenes"]) != steps or any(len(s["narration"].split()) < 7 for s in data["scenes"]):
                raise ValueError("cenas faltando ou curtas demais")
            if len({llm._norm_key(s["narration"])[:50] for s in data["scenes"]}) < steps:
                raise ValueError("cenas repetidas")
            for i, s in enumerate(data["scenes"]):
                s["type"] = "intro" if i == 0 else "final" if i == steps - 1 else "fato"
            data["topic"] = topic
            return data
        except Exception as e:  # noqa: BLE001
            last = e
            log.warning("Tentativa %d de roteiro falhou: %s", attempt + 1, e)
    raise RuntimeError(f"Falha ao gerar roteiro: {last}")


def _fix(plan: dict, scenes: list[dict], *, manual: bool = False) -> dict:
    out, prev = [], None
    for s, p in zip(scenes, plan["scenes"]):
        objs, used = [], set()
        for o in p.get("objects", []):
            if o.get("kind") not in PROPS or o["kind"] in {x["kind"] for x in objs}:
                continue
            spot = o.get("spot") if o.get("spot") in SPOTS else "centro"
            if not objs:
                spot = "centro"
            elif spot in used:
                spot = next(x for x in ("direita", "esquerda", "frente", "fundo") if x not in used)
            used.add(spot)
            color = o.get("color", "")
            objs.append({"kind": o["kind"], "spot": spot, "effect": o.get("effect") if o.get("effect") in EFFECTS else "nenhum",
                         "color": color if color.startswith("#") else COLORS.get(color, "")})
        if not objs:
            objs = [copy.deepcopy(prev[0])] if prev else [{"kind": "person", "spot": "centro", "effect": "nenhum", "color": ""}]
        if not manual and s["type"] == "problema" and not any(o["effect"] in BAD for o in objs):
            target = next((o for o in objs if prev and o["kind"] == prev[0]["kind"]), objs[0])
            target["effect"] = "tremer"
        if not manual and s["type"] in ("solucao", "final", "intro"):
            for o in objs:
                if o["effect"] in BAD:
                    o["effect"] = "nenhum"
        out.append({**({"environment": p["environment"]} if p.get("environment") in ENVIRONMENTS else {}), "objects": objs, "focus": p.get("focus") if p.get("focus") in FOCUS else "conjunto", "shot": p.get("shot") if p.get("shot") in SHOTS else "medio",
                    "subtitle": re.sub(r"\s+", " ", str(p.get("subtitle", ""))).strip()[:30], "keywords": [str(k) for k in p.get("keywords", [])][:4]})
        prev = objs
    env = plan.get("environment")
    return {"environment": env if env in ENVIRONMENTS else "campo", "time": plan.get("time") if plan.get("time") in ("dia", "entardecer", "noite") else "dia", "scenes": out}


def _apply_rules(plan: dict, data: dict) -> dict:
    """O que o texto cita manda; o LLM só preenche o que as regras não reconhecem."""
    scenes = data["scenes"]
    full = lexicon.norm(" ".join([data.get("topic", ""), data["title"]] + [s["narration"] for s in scenes]))
    about_bridge = "ponte" in lexicon.norm(data.get("topic", "") + " " + data["title"])
    motor_topic = lexicon.MOTOR_CONTEXT.search(lexicon.norm(data.get("topic", "") + " " + data["title"]))
    if motor_topic:
        plan["environment"] = "estrada" if lexicon.ROAD.search(full) and not lexicon.WORKSHOP.search(full) else "oficina"
    elif about_bridge or len(lexicon.RIVER.findall(full)) >= 3:
        plan["environment"] = "rio"
    elif plan["environment"] == "rio":
        plan["environment"] = "campo"
    if plan["time"] == "noite" and not lexicon.NIGHT.search(full):
        plan["time"] = "dia"
    topic_hits = [h for h in lexicon.objects_in(lexicon.norm(data.get("topic", ""))) if h != "question"]
    topic_main = topic_hits[0] if topic_hits else None
    river, prev_main, prev_effect = plan["environment"] == "rio", None, None
    for n, (s, p) in enumerate(zip(scenes, plan["scenes"])):
        text = lexicon.literal(lexicon.norm(s["label"] + ". " + s["narration"]))
        hits, main, problem = lexicon.objects_in(text, automotive=bool(motor_topic)), None, s["type"] == "problema"
        if problem and prev_main:
            main = prev_main  # o problema acontece com a solução anterior
        elif about_bridge or (river and "ponte" in text):
            main = lexicon.bridge_for(text, s["type"] == "intro") if not (set(hits) & {"raft", "boat", "ship"}) else None
            main = main or (prev_main if about_bridge and not hits else None)
            if main:  # materiais da ponte já estão nela
                hits = [h for h in hits if h not in ("rock", "log", "rope", "tree", "pillar", "crowd")]
        # objetos do LLM que o texto não confirma só entram se não houver nada melhor
        llm_kinds = [o["kind"] for o in p["objects"] if o["kind"] not in ("person", "crowd")]
        main = main or (hits[0] if hits else None) or topic_main or prev_main or (llm_kinds[0] if llm_kinds else None) or "person"
        extras = [h for h in hits if h != main and not (h in lexicon.BRIDGE_KINDS and main in lexicon.BRIDGE_KINDS)][:1]
        colors = {o["kind"]: o["color"] for o in p["objects"]}
        old = {o["kind"]: o["effect"] for o in p["objects"]}
        effect = (lexicon.effect_in(text) or "tremer") if problem else ("crescer" if old.get(main) == "crescer" and main not in lexicon.BRIDGE_KINDS else "nenhum")
        spans = main in lexicon.BRIDGE_KINDS or (river and main in ("raft", "boat", "ship"))
        objs = [{"kind": main, "spot": "centro", "effect": effect, "color": colors.get(main, "")}]
        objs += [{"kind": k, "spot": "direita", "effect": "nenhum", "color": colors.get(k, "")} for k in extras]
        if main != "person":
            on_top = river and spans and effect not in ("quebrar", "afundar", "tombar", "queimar")
            objs.append({"kind": "person", "spot": "centro" if on_top else "esquerda",
                         "effect": "andar" if on_top and main in lexicon.BRIDGE_KINDS and not problem else "nenhum", "color": ""})
        if motor_topic:  # a moto mostra o fenômeno e quem apresenta é o mecânico
            for o in objs:
                if o["kind"] == "person":
                    o.update(kind="mechanic", effect="reagir" if n == 0 else "apontar")
            if found := lexicon.moto_effect_in(text, avoid=prev_effect):
                prev_effect, p["focus"] = found
                objs = [{"kind": "motorcycle", "spot": "centro", "effect": prev_effect, "color": colors.get("motorcycle", "")},
                        {"kind": "mechanic", "spot": "esquerda", "effect": "reagir" if prev_effect == "engasgar" else "apontar", "color": ""}]
                main = "motorcycle"
        p["objects"] = objs
        if p["shot"] == "perto" and spans:
            p["shot"] = "medio"
        if n and p["shot"] == plan["scenes"][n - 1]["shot"]:  # nunca dois enquadramentos iguais seguidos
            p["shot"] = [x for x in ("medio", "baixo", "orbita", "alto") if x != p["shot"]][n % 3]
        a, b = llm._norm_key(p["subtitle"]), llm._norm_key(s["label"])
        if a and (a in b or b in a):
            p["subtitle"] = ""
        prev_main = main
    return plan


def direct(data: dict) -> dict:
    scenes = data["scenes"]
    if all(s.get("objects") for s in scenes):  # roteiro manual já veio com a direção
        return _fix({"environment": data.get("environment"), "time": data.get("time"), "scenes": scenes}, scenes, manual=True)
    lines = "\n".join(f"{i + 1}. [{s['type']}] {s['label']}: {s['narration']}" for i, s in enumerate(scenes))
    schema = llm._sized(SCHEMA, "scenes", len(scenes))
    last = None
    for attempt in range(3):
        try:
            plan = llm._parse_json(llm._chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content":
                f"Tema: {data.get('topic', data['title'])}\n\nCenas:\n{lines}\n\nMonte as {len(scenes)} cenas, na mesma ordem. Responda somente com o JSON."}], schema))
            if len(plan["scenes"]) != len(scenes):
                raise ValueError("quantidade de cenas diferente do roteiro")
            return _apply_rules(_fix(plan, scenes), data)
        except Exception as e:  # noqa: BLE001
            last = e
            log.warning("Tentativa %d de direção falhou: %s", attempt + 1, e)
    raise RuntimeError(f"Falha ao dirigir as cenas: {last}")
