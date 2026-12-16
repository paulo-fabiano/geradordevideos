"""Regras que ligam palavras da narração a objetos, efeitos e cenários 3D.

Modelos pequenos erram muito nessa associação; aqui ela é exata. Para ensinar uma
palavra nova, basta acrescentar o radical (sem acento, minúsculo) na linha do objeto.
"""
import re
import unicodedata


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


# (objeto, expressão que casa a partir do início de uma palavra)
_WORDS = [
    ("mechanic", r"mecanic[oa]s?\b"),
    ("motorcycle", r"motos?\b|motociclet"), ("engine", r"motor(?:es)?\b|marcha lenta"),
    ("carburetor", r"carburador|carburad|afogador|gicle"), ("spark_plug", r"velas? de ignicao|centelha"),
    ("fuel_tank", r"tanque|combustivel|gasolina"), ("injector", r"bicos? injetor|injetor|injecao"), ("helmet", r"capacete"),
    ("raft", "jangada|balsa"), ("ship", "navio|cargueiro|caravela"), ("boat", "barc[oa]s?\\b|canoa|bote\\b|veleiro"),
    ("led_lamp", "leds?\\b"), ("light_bulb", "lampada|filamento|incandescente"), ("oil_lamp", "lampiao|lamparina|querosene"),
    ("candle", "velas?\\b|castical"), ("torch", "tocha"), ("campfire", "fogueira|lenha"),
    ("microwave", "micro-?ondas"),
    ("cauldron", "ferv[ea]|caldeir|panela|cozinh[ae]"), ("stove", "fogao|forno"), ("fridge", "geladeira|refrigera|freezer"),
    ("ice", "gelo\\b|congela"), ("meat", "carnes?\\b"), ("bread", "pao\\b|paes\\b|trigo moido"), ("fish", "peixe"), ("apple", "macas?\\b|frutas?\\b"),
    ("wheat", "trigo|plantac|colheita|graos?\\b|lavoura"), ("cow", "vacas?\\b|gado|bois?\\b|leite"), ("horse", "cavalos?\\b"), ("rat", "ratos?\\b|ratazana"),
    ("germ", "bacteria|microrganismo|microbio|virus|fungo|mofo|doenca|germe|contamina"),
    ("well", "pocos?\\b"), ("bucket", "baldes?\\b"), ("barrel", "barri[ls]|tonel"), ("bottle", "garrafa|frasco"), ("pot", "potes?\\b|jarro|vasos?\\b|anfora|barro\\b|ceramica|argila"),
    ("faucet", "torneira"), ("pipe", "canos?\\b|tubul|tubos?\\b|encanamento|aqueduto"), ("drop", "umidade|umid[oa]|gotas?\\b|agua potavel|infiltra"),
    ("rain", "chuva|tempestade|temporal|enchente"), ("lightning", "raios?\\b|relampago|eletric|energia\\b"), ("cloud", "nuve[mn]|vento|ventania|neblina"),
    ("sun", "sol\\b|calor\\b|verao"), ("moon", "lua\\b"), ("planet", "planeta|terra gira|mundo inteiro"), ("satellite", "satelite|gps\\b"), ("rocket", "foguete"),
    ("airplane", "aviao|avioes|aeronave"), ("train", "tre[mn]s?\\b|locomotiva|ferrovia"), ("truck", "caminh(ao|oes)\\b"), ("car", "carros?\\b|automove"),
    ("cart", "carroca|carruagem"), ("wheel", "rodas?\\b"), ("gear", "engrenage|maquina|mecanism"), ("battery", "bateria|pilhas?\\b"),
    ("solar_panel", "sola[r]\\b|solares|fotovoltaic"), ("wind_turbine", "eolic|turbina|moinho|catavento"), ("antenna", "antena|torre de|radio\\b|sinal\\b"),
    ("phone", "celular|smartphone|aplicativo"), ("computer", "computador|internet|digital"), ("telephone", "telefone"), ("letter", "cartas?\\b|correio|mensage"),
    ("scroll", "pergaminho|papiro|manuscrito|lei\\b"), ("book", "livros?\\b|biblia|imprensa|escrita"), ("clock", "relogio|demora|muito tempo|horas\\b|minutos\\b"),
    ("coins", "caros?\\b|cara\\b|custo|custa|dinheiro|moeda|preco|ouro\\b|impostos?\\b"), ("crown", "coroas?\\b|imperio"), ("king", "reis?\\b|rainha|imperador|farao|papa\\b"),
    ("sword", "espada|guerra|batalha"), ("shield", "escudo|defesa|protec"), ("flag", "bandeira"), ("castle", "castelo|fortaleza"), ("church", "igreja|catedral|capela"),
    ("pyramid", "piramide"), ("factory", "fabrica|industria"), ("building", "predio|arranha"), ("house", "casas?\\b|telhado"), ("hut", "cabana|palha|choupana|ocas?\\b"),
    ("wall", "muros?\\b|muralha|paredes?\\b|tijolo"), ("pillar", "pilar|coluna"), ("crate", "caixas?\\b|caixote"), ("chest", "bau\\b|tesouro"), ("bed", "camas?\\b|dormir|colchao"),
    ("table", "mesas?\\b"), ("rope", "cordas?\\b|cipo"), ("axe", "machado|cort[ae] (a |as )?arvore"), ("hammer", "martelo|pedreiro|ferramenta|mao de obra"), ("umbrella", "guarda-chuva|sombrinha"),
    ("shoe", "sapato|sandalia|calcado"), ("heart", "coracao|amor\\b"), ("volcano", "vulc[ao]"), ("mountain", "montanha|serras?\\b"), ("flower", "flor\\b|flores\\b|rosas\\b"),
    ("tree", "arvores?\\b|floresta|galhos?\\b"), ("log", "troncos?\\b|toras?\\b"), ("rock", "pedras?\\b|rochas?\\b"), ("crowd", "multidao|muita gente|pessoas\\b|populac|fieis\\b|povo\\b"),
    ("warning", "perig|acidente|insegur"), ("question", "misterio|segredo|por que|duvida"),
]
WORDS = [(k, re.compile(r"\b(?:" + v + ")")) for k, v in _WORDS]

# a ponte é escolhida pelo material; a ordem é a prioridade
BRIDGES = [("suspension_bridge", r"suspens|pensil|cabos?\b|estaiad"), ("concrete_bridge", r"concreto|cimento|protendid|modular|pre-fabric"),
           ("iron_bridge", r"ferro\b|\baco\b|metal|trelica"), ("stone_bridge", r"pedra|romano"),
           ("log", r"troncos?\b|\btora"), ("wood_bridge", r"madeira|corda|tabua|prancha|estaca"), ("stone_bridge", r"\barcos?\b")]
BRIDGE_KINDS = {b for b, _ in BRIDGES}

EFFECTS = [("engasgar", r"engasg|motor morre"), ("centelhar", r"centelha|faisca"), ("aquecer", r"motor aquece|aquecendo"), ("apodrecer", r"apodrec|\bpodre|estrag|mofa|enferruj|ferrugem|corro"), ("queimar", r"pega(r)? fogo|incendi|queima|inflama"), ("derreter", r"derret"),
           ("afundar", r"afund|naufrag|submerg"), ("tombar", r"tomba|\bcai\b|\bcaem\b|vira de|desequilibr"),
           ("quebrar", r"quebra|racha|rompe|desaba|desmorona|parte ao meio|despedac|desfaz|arrebenta|colaps|cede\b|destro|destrui"),
           ("tremer", r"balanc|treme|oscila|vibra|instave|insegur|fragil")]
# O que a moto sabe mostrar: (efeito, peça em foco, palavras). Só vale em vídeos sobre moto.
MOTO_EFFECTS = [("engasgar", "conjunto", r"engasg|(?:motor|moto|ela) (?:morre|apaga)"), ("enriquecer", "carburetor", r"afogador|mistura (?:mais )?rica"),
                ("injetar", "injector", r"inje[tc]|\bbicos?\b"), ("centelhar", "spark_plug", r"centelha|faisca|\bvelas?\b"),
                ("obstruir", "carburetor", r"entup|obstru|sujeira"), ("misturar", "carburetor", r"mistura|carburador"),
                ("aquecer", "engine", r"esquent|aquec"), ("frio", "engine", r"\bfri[oa]s?\b|gelad|vapor")]
NIGHT = re.compile(r"\bnoite|escur[oa]|estrelas?\b|\blua\b")
RIVER = re.compile(r"\brios?\b|\bpontes?\b|margens?\b|jangada|correnteza")


def bridge_for(text: str, first: bool = False) -> str | None:
    if first:  # abertura: vale o material citado primeiro
        hits = [(m.start(), k) for k, rx in BRIDGES if (m := re.search(rx, text))]
        return min(hits)[1] if hits else None
    return next((k for k, rx in BRIDGES if re.search(rx, text)), None)


def literal(text: str) -> str:
    """Remove comparações ("como um castelo de areia"): o que está nelas não aparece na cena."""
    return re.sub(r"\b(?:quase )?como (?:se|um|uma|uns|umas)\b[^.,;!?]*|\bquase como\b[^.,;!?]*|\bimagin[ae]\b[^.!?]*", " ", text)


MOTOR_CONTEXT = re.compile(r"\bmotos?\b|motociclet|carbur|motor(?:es)?\b|ignicao|injecao|injetor|marcha lenta")
WORKSHOP = re.compile(r"oficina|mecanic|manutenc|revisao|engasg|falh")
ROAD = re.compile(r"estrada|rodovia|viagem")


def objects_in(text: str, automotive: bool = False) -> list[str]:
    """Objetos citados, na ordem em que aparecem no texto."""
    hits = [(m.start(), k) for k, rx in WORDS if (m := rx.search(text))]
    if automotive or MOTOR_CONTEXT.search(text):
        # A bare "vela" in a motorcycle scene is an ignition component.
        hits = [(pos, "spark_plug" if k == "candle" and re.match(r"velas?\b", text[pos:]) else k) for pos, k in hits]
    return list(dict.fromkeys(k for _, k in sorted(hits)))


def effect_in(text: str) -> str | None:
    hits = [(m.start(), e) for e, rx in EFFECTS if (m := re.search(rx, text))]
    return min(hits)[1] if hits else None


def moto_effect_in(text: str, avoid: str | None = None) -> tuple[str, str] | None:
    """(efeito, foco) que a cena cita, de preferência diferente do da cena anterior."""
    hits = [(e, f) for e, f, rx in MOTO_EFFECTS if re.search(rx, text)]
    return next((h for h in hits if h[0] != avoid), None)
