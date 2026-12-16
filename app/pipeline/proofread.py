"""Revisão pt-BR: o Hunspell acha palavras que não existem em português; o LLM corrige; o Hunspell confere de novo."""
import difflib
import json
import logging
import re
import subprocess

from . import script as llm

log = logging.getLogger(__name__)
WORD = re.compile(r"[A-Za-zÀ-ÿ]+(?:-[A-Za-zÀ-ÿ]+)*")
ALLOW = {"deque", "led", "leds", "gps", "wifi", "internet", "lego", "online", "ok", "dna", "raio-x", "tiktok", "pra", "pro", "pras", "pros", "né", "tá"}


def check(words: list[str]) -> dict[str, list[str]]:
    """{palavra errada: sugestões}"""
    words = sorted({w for w in words if len(w) > 2 and w.lower() not in ALLOW})
    if not words:
        return {}
    try:
        out = subprocess.run(["hunspell", "-a", "-i", "UTF-8", "-d", "pt_BR"], input="\n".join("^" + w for w in words),
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        log.warning("Corretor ortográfico indisponível: %s", e)
        return {}
    bad = {}
    for line in out.splitlines():
        if line.startswith("&"):
            head, sug = line.split(": ", 1)
            bad[head.split()[1]] = [s.strip() for s in sug.split(",")]
        elif line.startswith("#"):
            bad[line.split()[1]] = []
    return bad


# radicais técnicos que o dicionário não traz; acrescente aqui os do seu canal
TECH = re.compile(r"^(magnetr|klystr|semicondut|nano|micro|bio|eletro|termo|foto|geo|hidro|aero|ciber|protendid|criptogr|smart|drone|laser|radar|chip|pixel|blockchain|bluetooth|airbag|velcro|teflon|nylon|kevlar)")


def _words(text: str, upper: bool = False) -> list[str]:
    if upper:  # plaquinhas são em maiúsculas
        return [w.lower() for w in WORD.findall(text)]
    out = []
    for m in WORD.finditer(text):
        start = m.start() == 0 or text[:m.start()].rstrip()[-1:] in ".!?"
        if m.group()[0].isupper() and not start:
            continue  # nome próprio
        out.append(m.group().lower())
    return out


def errors_in(text: str, upper: bool = False, known: set | None = None) -> dict:
    return {w: s for w, s in check(_words(text, upper)).items() if w not in (known or set()) and not TECH.match(w)}


def _llm_fix(text: str, bad: dict) -> str | None:
    schema = {"type": "object", "properties": {"texto": {"type": "string"}}, "required": ["texto"]}
    prompt = (f"Texto: {json.dumps(text, ensure_ascii=False)}\nPalavras que NÃO existem em português do Brasil: {', '.join(bad)}.\n"
              "Reescreva o texto trocando só essas palavras pela forma correta em português do Brasil. Não mude mais nada. Responda em JSON: {\"texto\": \"...\"}")
    try:
        return str(llm._parse_json(llm._chat([{"role": "system", "content": "Você é revisor de textos em português do Brasil."},
                                              {"role": "user", "content": prompt}], schema))["texto"]).strip()
    except Exception as e:  # noqa: BLE001
        log.warning("Revisão pelo LLM falhou: %s", e)
        return None


def _by_dictionary(text: str, bad: dict, upper: bool, cutoff: float) -> str:
    for w, sug in bad.items():
        score = lambda x, w=w: difflib.SequenceMatcher(a=w, b=x.lower()).ratio()  # noqa: E731
        best = max((x for x in sug if x.isalpha() and x.islower()), key=score, default=None)  # sem partir palavra nem nome próprio
        if best and score(best) >= cutoff:
            log.info("Revisão: %s -> %s", w, best)
            text = re.sub(rf"\b{re.escape(w)}\b", lambda m, b=best: b.upper() if upper else b.capitalize() if m.group()[0].isupper() else b, text, flags=re.I)
    return text


def fix(text: str, upper: bool = False, known: set | None = None) -> str:
    """1) erro de digitação óbvio: dicionário; 2) palavra estrangeira/inventada: LLM; 3) sobra: dicionário mais tolerante."""
    bad = errors_in(text, upper, known)
    if not bad:
        return text
    text = _by_dictionary(text, bad, upper, 0.88)
    bad = errors_in(text, upper, known)
    if bad:
        new = _llm_fix(text, bad)
        if new and difflib.SequenceMatcher(a=text.lower(), b=new.lower()).ratio() > 0.75 and len(errors_in(new, upper, known)) < len(bad):
            log.info("Revisão: %r -> %r", text, new)
            text = new.upper() if upper else new
            bad = errors_in(text, upper, known)
        text = _by_dictionary(text, bad, upper, 0.8)
        if left := errors_in(text, upper, known):
            log.warning("Palavras fora do dicionário mantidas: %s", ", ".join(left))
    return text


def review(data: dict, context: str = "") -> bool:
    """Corrige título, descrição, plaquinhas e narração. Devolve se algo mudou."""
    before = json.dumps(data, ensure_ascii=False)
    # palavras digitadas pelo usuário valem como certas (nomes, termos técnicos)
    known = {w.lower() for w in WORD.findall(f"{data.get('topic', '')} {context}")}
    for s in data["scenes"]:
        s["narration"] = fix(s["narration"], known=known)
        s["label"] = fix(s["label"], upper=True, known=known)
    data["title"] = fix(data["title"], upper=data["title"].isupper(), known=known)
    data["description"] = fix(data["description"], known=known)
    return json.dumps(data, ensure_ascii=False) != before
