"""Imagens das cenas.

Provedores:
  local        -> Stable Diffusion (sd-turbo por padrão) via diffusers. 100% local/open source. CPU ou GPU.
  pollinations -> API gratuita na internet, sem chave (não é self-hosted).
  procedural   -> ilustração gerada por código (sem IA). Serve de fallback e para testes rápidos.
"""
import gc
import logging
import math
import random
import urllib.parse
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter

from .. import config
from .fonts import font, wrap

log = logging.getLogger(__name__)

TYPE_COLORS = {
    "intro": ((40, 90, 200), (120, 200, 255)),
    "problema": ((150, 25, 40), (255, 120, 80)),
    "solucao": ((15, 120, 70), (120, 230, 150)),
    "final": ((90, 40, 160), (255, 180, 80)),
}

_pipe = None


# ----------------------------------------------------------------- local SD
def _load_sd():
    global _pipe
    if _pipe is not None:
        return _pipe
    import os

    import torch
    from diffusers import AutoPipelineForText2Image

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        torch.set_num_threads(os.cpu_count() or 4)
    dtype = torch.float16 if device == "cuda" else torch.float32
    log.info("Carregando %s em %s (primeira vez baixa o modelo)...", config.SD_MODEL, device)
    try:
        pipe = AutoPipelineForText2Image.from_pretrained(config.SD_MODEL, torch_dtype=dtype, variant="fp16")
    except Exception:  # noqa: BLE001 - modelo sem variante fp16
        pipe = AutoPipelineForText2Image.from_pretrained(config.SD_MODEL, torch_dtype=dtype)
    pipe = pipe.to(device)
    pipe.set_progress_bar_config(disable=True)
    if hasattr(pipe, "safety_checker"):
        pipe.safety_checker = None
    _pipe = (pipe, device)
    return _pipe


def unload():
    global _pipe
    if _pipe is not None and not config.SD_KEEP_LOADED:
        _pipe = None
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:  # noqa: BLE001
            pass


def _gen_local(prompt: str, seed: int) -> Image.Image:
    import torch

    pipe, device = _load_sd()
    gen = torch.Generator(device).manual_seed(seed)
    out = pipe(
        prompt=prompt,
        negative_prompt="text, words, letters, watermark, blurry, deformed" if config.SD_GUIDANCE > 1 else None,
        num_inference_steps=config.SD_STEPS,
        guidance_scale=config.SD_GUIDANCE,
        width=config.SD_WIDTH,
        height=config.SD_HEIGHT,
        generator=gen,
    )
    return out.images[0].convert("RGB")


# ----------------------------------------------------------------- pollinations
def _gen_pollinations(prompt: str, seed: int) -> Image.Image:
    url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt)
    params = {"width": 720, "height": 1280, "seed": seed, "nologo": "true"}
    r = requests.get(url, params=params, timeout=180)
    r.raise_for_status()
    return Image.open(BytesIO(r.content)).convert("RGB")


# ----------------------------------------------------------------- procedural
def _gen_procedural(scene: dict, seed: int, size=(720, 1280)) -> Image.Image:
    rnd = random.Random(seed)
    w, h = size
    c1, c2 = TYPE_COLORS.get(scene.get("type"), TYPE_COLORS["intro"])
    img = Image.new("RGB", size)
    px = ImageDraw.Draw(img)
    for y in range(h):
        k = y / h
        px.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(c1, c2)))
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(14):
        r = rnd.randint(40, 220)
        x, y = rnd.randint(-50, w + 50), rnd.randint(-50, h + 50)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rnd.randint(18, 50)))
    layer = layer.filter(ImageFilter.GaussianBlur(6))
    img = Image.alpha_composite(img.convert("RGBA"), layer)
    d = ImageDraw.Draw(img)
    # "palco" central com o rótulo da cena
    cx, cy = w // 2, int(h * 0.42)
    d.rounded_rectangle([60, cy - 200, w - 60, cy + 200], radius=48, fill=(255, 255, 255, 235))
    f = font(64)
    lines = wrap(scene.get("label") or "", f, w - 180)
    yy = cy - len(lines) * 40
    for line in lines:
        tw = d.textlength(line, font=f)
        d.text((cx - tw / 2, yy), line, font=f, fill=c1)
        yy += 80
    # engrenagens decorativas
    for i in range(3):
        gx, gy, gr = rnd.randint(80, w - 80), rnd.randint(int(h * 0.7), h - 80), rnd.randint(40, 90)
        teeth = 10
        pts = []
        for k in range(teeth * 2):
            a = math.pi * k / teeth
            rr = gr if k % 2 == 0 else gr * 0.78
            pts.append((gx + rr * math.cos(a), gy + rr * math.sin(a)))
        d.polygon(pts, fill=(255, 255, 255, 120))
        d.ellipse([gx - gr * 0.3, gy - gr * 0.3, gx + gr * 0.3, gy + gr * 0.3], fill=c1)
    return img.convert("RGB")


# ----------------------------------------------------------------- API
def generate(scene: dict, out_path: Path, seed: int, provider: str | None = None, style: str | None = None) -> Path:
    provider = provider or config.IMAGE_PROVIDER
    prompt = f"{scene['image_prompt']}, {style or config.IMAGE_STYLE}"
    chain = [provider] + ([config.IMAGE_FALLBACK] if config.IMAGE_FALLBACK != provider else [])
    for p in chain:
        try:
            if p == "local":
                img = _gen_local(prompt, seed)
            elif p == "pollinations":
                img = _gen_pollinations(prompt, seed)
            else:
                img = _gen_procedural(scene, seed)
            img.save(out_path, quality=95)
            return out_path
        except Exception as e:  # noqa: BLE001
            log.warning("Provedor de imagem '%s' falhou: %s", p, e)
    raise RuntimeError("Nenhum provedor de imagem funcionou")
