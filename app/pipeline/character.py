"""Personagem narrador que fica no canto do vídeo e "fala" junto com o áudio.

Personagens embutidos (desenhados por código): padrao, cientista, robo.
Personagem próprio: crie assets/characters/<nome>/ com idle.png (boca fechada),
talk.png (boca aberta) e opcionalmente blink.png (olhos fechados). PNG com fundo transparente.
"""

from PIL import Image, ImageDraw

from .. import config

PRESETS = {
    "padrao": {"body": (255, 140, 40), "outline": (170, 80, 10), "accessory": "hardhat"},
    "cientista": {"body": (90, 170, 255), "outline": (30, 90, 170), "accessory": "glasses"},
    "robo": {"body": (175, 185, 200), "outline": (80, 90, 110), "accessory": "robot"},
}


def available() -> list[str]:
    custom = []
    cdir = config.ASSETS_DIR / "characters"
    if cdir.exists():
        custom = sorted(p.name for p in cdir.iterdir() if (p / "idle.png").exists())
    return list(PRESETS) + custom + ["nenhum"]


def _draw(preset: dict, mouth_open: bool, blink: bool, S: int = 1024) -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    body, outline, acc = preset["body"], preset["outline"], preset["accessory"]
    lw = int(S * 0.022)
    cx = S // 2

    # sombra
    d.ellipse([cx - S * 0.3, S * 0.93, cx + S * 0.3, S * 0.99], fill=(0, 0, 0, 70))
    # corpo
    if acc == "robot":
        d.rounded_rectangle([S * 0.16, S * 0.24, S * 0.84, S * 0.95], radius=int(S * 0.12), fill=body, outline=outline, width=lw)
        d.line([cx, S * 0.24, cx, S * 0.1], fill=outline, width=lw)
        d.ellipse([cx - S * 0.05, S * 0.05, cx + S * 0.05, S * 0.15], fill=(255, 80, 80), outline=outline, width=lw // 2)
    else:
        d.ellipse([S * 0.14, S * 0.2, S * 0.86, S * 0.96], fill=body, outline=outline, width=lw)

    # olhos
    ey, ex, er = S * 0.5, S * 0.14, S * 0.085
    for sx in (-1, 1):
        x = cx + sx * ex
        if blink:
            d.arc([x - er, ey - er * 0.5, x + er, ey + er * 0.9], 200, 340, fill=(30, 30, 40), width=lw)
        elif acc == "robot":
            d.rounded_rectangle([x - er, ey - er * 0.7, x + er, ey + er * 0.7], radius=int(er * 0.3), fill=(20, 30, 45))
            d.rounded_rectangle([x - er * 0.6, ey - er * 0.4, x + er * 0.6, ey + er * 0.4], radius=int(er * 0.2), fill=(80, 240, 255))
        else:
            d.ellipse([x - er, ey - er * 1.15, x + er, ey + er * 1.15], fill="white", outline=outline, width=lw // 2)
            pr = er * 0.5
            d.ellipse([x - pr, ey - pr * 0.6, x + pr, ey + pr * 1.4], fill=(30, 30, 40))
            d.ellipse([x - pr * 0.5, ey - pr * 0.4, x - pr * 0.05, ey + pr * 0.05], fill="white")

    # bochechas
    if acc != "robot":
        for sx in (-1, 1):
            x = cx + sx * S * 0.25
            d.ellipse([x - S * 0.05, S * 0.62, x + S * 0.05, S * 0.67], fill=(255, 120, 140, 150))

    # boca
    my = S * 0.7
    if acc == "robot":
        h = S * (0.08 if mouth_open else 0.025)
        d.rounded_rectangle([cx - S * 0.13, my - h / 2, cx + S * 0.13, my + h / 2], radius=int(S * 0.012), fill=(20, 30, 45))
        if mouth_open:
            for k in range(1, 4):
                xx = cx - S * 0.13 + k * S * 0.065
                d.line([xx, my - h / 2, xx, my + h / 2], fill=(80, 240, 255), width=lw // 2)
    elif mouth_open:
        d.ellipse([cx - S * 0.1, my - S * 0.05, cx + S * 0.1, my + S * 0.09], fill=(110, 20, 30), outline=outline, width=lw // 2)
        d.ellipse([cx - S * 0.06, my + S * 0.02, cx + S * 0.06, my + S * 0.085], fill=(255, 110, 120))
    else:
        d.arc([cx - S * 0.1, my - S * 0.06, cx + S * 0.1, my + S * 0.04], 20, 160, fill=(60, 20, 20), width=lw)

    # acessórios
    if acc == "hardhat":
        d.chord([S * 0.2, S * 0.1, S * 0.8, S * 0.5], 180, 360, fill=(255, 210, 30), outline=(180, 130, 0), width=lw)
        d.rounded_rectangle([S * 0.12, S * 0.28, S * 0.88, S * 0.34], radius=int(S * 0.03), fill=(255, 210, 30), outline=(180, 130, 0), width=lw)
        d.rectangle([cx - S * 0.03, S * 0.12, cx + S * 0.03, S * 0.29], fill=(240, 185, 10))
    elif acc == "glasses":
        for sx in (-1, 1):
            x = cx + sx * ex
            d.ellipse([x - er * 1.45, ey - er * 1.45, x + er * 1.45, ey + er * 1.45], outline=(30, 30, 40), width=lw)
        d.line([cx - ex + er * 1.45, ey, cx + ex - er * 1.45, ey], fill=(30, 30, 40), width=lw)
        # cabelo bagunçado de cientista
        for k in range(7):
            x = S * 0.3 + k * S * 0.067
            d.polygon([(x - S * 0.05, S * 0.27), (x + S * 0.01, S * 0.13 - (k % 2) * S * 0.04), (x + S * 0.06, S * 0.27)], fill=(240, 240, 245), outline=(150, 150, 160))
    return img


class Mascot:
    def __init__(self, name: str, width: int):
        self.enabled = name and name != "nenhum"
        self.frames = {}
        if not self.enabled:
            return
        custom = config.ASSETS_DIR / "characters" / name
        if (custom / "idle.png").exists():
            idle = Image.open(custom / "idle.png").convert("RGBA")
            talk = Image.open(custom / "talk.png").convert("RGBA") if (custom / "talk.png").exists() else idle
            blink = Image.open(custom / "blink.png").convert("RGBA") if (custom / "blink.png").exists() else idle
            raw = {(False, False): idle, (True, False): talk, (False, True): blink, (True, True): talk}
        else:
            preset = PRESETS.get(name, PRESETS["padrao"])
            raw = {(m, b): _draw(preset, m, b) for m in (False, True) for b in (False, True)}
        for k, im in raw.items():
            h = int(im.height * width / im.width)
            self.frames[k] = im.resize((width, h), Image.LANCZOS)
        self.size = self.frames[(False, False)].size

    def frame(self, talking: bool, blinking: bool) -> Image.Image:
        return self.frames[(talking, blinking)]
