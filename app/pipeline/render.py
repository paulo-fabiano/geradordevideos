"""Montagem final: quadros gerados em Python (PIL) -> ffmpeg (libx264 + legendas ASS + áudio)."""
import logging
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .. import config
from .character import Mascot
from .fonts import font, wrap
from .tts import read_wav

log = logging.getLogger(__name__)

FADE = 0.25
TYPE_STYLE = {
    "intro": ("O COMEÇO", (45, 110, 235)),
    "problema": ("PROBLEMA", (225, 45, 60)),
    "solucao": ("SOLUÇÃO", (25, 165, 90)),
    "final": ("E AGORA?", (140, 70, 220)),
}


def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _cover(img: Image.Image, w: int, h: int) -> Image.Image:
    scale = max(w / img.width, h / img.height)
    nw, nh = math.ceil(img.width * scale), math.ceil(img.height * scale)
    img = img.resize((nw, nh), Image.LANCZOS)
    x, y = (nw - w) // 2, (nh - h) // 2
    return img.crop((x, y, x + w, y + h))


# ------------------------------------------------------------------ overlays
def _badge(scene: dict, W: int) -> Image.Image:
    tag, color = TYPE_STYLE.get(scene["type"], TYPE_STYLE["intro"])
    f_tag, f_label = font(int(W * 0.034)), font(int(W * 0.06))
    lines = wrap(scene["label"], f_label, int(W * 0.78))[:2]
    pad = int(W * 0.035)
    line_h = int(W * 0.074)
    label_w = max(int(f_label.getlength(l)) for l in lines) + pad * 2
    tag_w = int(f_tag.getlength(tag)) + pad * 2
    tag_h = int(W * 0.06)
    box_w = max(label_w, tag_w + pad)
    box_h = line_h * len(lines) + pad
    img = Image.new("RGBA", (box_w + 20, tag_h // 2 + box_h + tag_h + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    top = tag_h // 2 + 4
    # sombra + caixa do rótulo
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([14, top + 14, box_w + 14, top + box_h + 14], radius=28, fill=(0, 0, 0, 110))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    d.rounded_rectangle([4, top, box_w + 4, top + box_h], radius=28, fill=(255, 255, 255, 245), outline=color, width=6)
    y = top + pad // 2 + int(W * 0.012)
    for l in lines:
        tw = f_label.getlength(l)
        d.text((4 + (box_w - tw) / 2, y), l, font=f_label, fill=(25, 25, 35))
        y += line_h
    # etiqueta do tipo
    tx = 4 + (box_w - tag_w) // 2
    d.rounded_rectangle([tx, 2, tx + tag_w, 2 + tag_h], radius=tag_h // 2, fill=color)
    d.text((tx + pad, 2 + (tag_h - f_tag.size) / 2 - 2), tag, font=f_tag, fill="white")
    return img


def _chain(scenes: list, current: int, W: int) -> Image.Image:
    """'Corrente' de etapas no topo: mostra em qual elo da cadeia estamos."""
    n = len(scenes)
    r = int(W * 0.02)
    h = r * 4
    img = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0, x1 = W * 0.12, W * 0.88
    xs = [x0 + (x1 - x0) * i / max(1, n - 1) for i in range(n)]
    cy = h // 2
    for i in range(n - 1):
        col = (255, 255, 255, 230) if i < current else (255, 255, 255, 90)
        d.line([xs[i], cy, xs[i + 1], cy], fill=col, width=max(3, r // 3))
    for i, x in enumerate(xs):
        color = TYPE_STYLE.get(scenes[i]["type"], TYPE_STYLE["intro"])[1]
        rr = r * 1.45 if i == current else r
        if i <= current:
            d.ellipse([x - rr, cy - rr, x + rr, cy + rr], fill=color + (255,), outline=(255, 255, 255, 255), width=max(3, r // 4))
        else:
            d.ellipse([x - rr, cy - rr, x + rr, cy + rr], fill=(30, 30, 40, 150), outline=(255, 255, 255, 120), width=max(2, r // 5))
    return img


def _bottom_shade(W: int, H: int) -> Image.Image:
    h = int(H * 0.45)
    a = np.linspace(0, 170, h).astype(np.uint8)
    alpha = Image.fromarray(np.repeat(a[:, None], W, axis=1), "L")
    shade = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    shade.putalpha(alpha)
    return shade


def _envelope(narration: Path, fps: int, n_frames: int) -> np.ndarray:
    data, sr = read_wav(narration)
    x = data.astype(np.float32) / 32768.0
    hop = sr / fps
    env = np.zeros(n_frames, dtype=np.float32)
    for f in range(n_frames):
        a, b = int(f * hop), int((f + 1) * hop)
        seg = x[a:b]
        env[f] = float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0
    ref = np.percentile(env[env > 0.003], 90) if np.any(env > 0.003) else 1.0
    return env / (ref or 1.0)


# ------------------------------------------------------------------ main
class Composer:
    def __init__(self, scenes, timeline, image_paths, total, character):
        self.W, self.H, self.fps = config.VIDEO_WIDTH, config.VIDEO_HEIGHT, config.FPS
        W, H = self.W, self.H
        self.scenes = scenes
        self.total = total
        n = len(scenes)
        self.vs = [0.0] + [timeline[i][0] - config.SCENE_GAP / 2 for i in range(1, n)]
        self.ve = self.vs[1:] + [total]
        self.bw, self.bh = int(W * 1.2), int(H * 1.2)
        self.bases = [_cover(Image.open(p).convert("RGB"), self.bw, self.bh) for p in image_paths]
        self.badges = [_badge(s, W) for s in scenes]
        self.chains = [_chain(scenes, i, W) for i in range(n)]
        self.shade = _bottom_shade(W, H)
        self.mascot = Mascot(character, int(W * 0.3))

    def scene_at(self, t: float) -> int:
        for i in range(len(self.scenes) - 1, -1, -1):
            if t >= self.vs[i]:
                return i
        return 0

    def background(self, i: int, t: float) -> Image.Image:
        W, H, bw, bh = self.W, self.H, self.bw, self.bh
        span = max(0.1, self.ve[i] - self.vs[i])
        local = max(0.0, t - self.vs[i])
        p = _ease(local / span)
        motion = i % 4
        if motion == 0:      # zoom in
            z, fx, fy = 1.0 + 0.18 * p, 0.5, 0.45
        elif motion == 1:    # pan esquerda -> direita
            z, fx, fy = 1.1, 0.2 + 0.6 * p, 0.5
        elif motion == 2:    # zoom out
            z, fx, fy = 1.18 - 0.18 * p, 0.5, 0.5
        else:                # pan de cima para baixo
            z, fx, fy = 1.1, 0.5, 0.25 + 0.5 * p
        cw, ch = W * 1.2 / z, H * 1.2 / z  # base tem 1.2x a tela; z=1.2 => recorte do tamanho da tela
        x0 = (bw - cw) * fx
        y0 = (bh - ch) * fy
        if self.scenes[i]["type"] == "problema" and local < 0.45:  # tremidinha no problema
            amp = W * 0.012 * (1 - local / 0.45)
            x0 = min(max(0, x0 + amp * math.sin(local * 70)), bw - cw)
            y0 = min(max(0, y0 + amp * math.cos(local * 55)), bh - ch)
        return self.bases[i].resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))

    def frame(self, f: int, env: np.ndarray) -> Image.Image:
        W, H = self.W, self.H
        t = f / self.fps
        i = self.scene_at(t)
        img = self.background(i, t)
        if i + 1 < len(self.scenes) and t > self.ve[i] - FADE:
            a = (t - (self.ve[i] - FADE)) / FADE
            img = Image.blend(img, self.background(i + 1, self.vs[i + 1]), _ease(a))
        img.paste(self.shade, (0, H - self.shade.height), self.shade)
        img.paste(self.chains[i], (0, int(H * 0.035)), self.chains[i])
        badge = self.badges[i]
        local = t - self.vs[i]
        k = _ease(local / 0.35)
        by = int(H * 0.085 - (1 - k) * H * 0.06)
        img.paste(badge, ((W - badge.width) // 2, by), badge)
        if self.mascot.enabled:
            talking = env[f] > 0.35 if f < len(env) else False
            blinking = (f % int(self.fps * 3.3)) < 4
            m = self.mascot.frame(talking, blinking and not talking)
            bob = int(math.sin(t * 9) * W * 0.006) if talking else int(math.sin(t * 2) * W * 0.003)
            img.paste(m, (W - m.width - int(W * 0.02), H - m.height - int(H * 0.02) + bob), m)
        return img

    def thumbnail(self, title: str, out: Path):
        W, H = self.W, self.H
        img = self.background(0, 0.0).convert("RGBA")
        img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 90)))
        d = ImageDraw.Draw(img)
        f = font(int(W * 0.095))
        lines = wrap(title.upper(), f, int(W * 0.86))[:4]
        lh = int(W * 0.115)
        y = (H - lh * len(lines)) // 2
        for l in lines:
            tw = d.textlength(l, font=f)
            d.text(((W - tw) / 2, y), l, font=f, fill=(255, 225, 0), stroke_width=int(W * 0.01), stroke_fill=(0, 0, 0))
            y += lh
        if self.mascot.enabled:
            m = self.mascot.frame(False, False)
            img.alpha_composite(m, (W - m.width - int(W * 0.03), H - m.height - int(H * 0.03)))
        img.convert("RGB").save(out, quality=90)


def render(job_dir: Path, scenes, timeline, image_paths, narration: Path, ass: Path, music: Path | None,
           character: str, out: Path, progress=None):
    data, sr = read_wav(narration)
    total = len(data) / sr
    comp = Composer(scenes, timeline, image_paths, total, character)
    W, H, fps = comp.W, comp.H, comp.fps
    n_frames = int(math.ceil(total * fps))
    env = _envelope(narration, fps, n_frames)

    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-i", str(narration)]
    vf = f"[0:v]ass={ass.name}[v]"
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        af = (f"[1:a]highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=1.5,asplit=2[nar][sc];[2:a]volume={config.MUSIC_VOLUME}[mus];"
              f"[mus][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck];"
              f"[nar][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=7[a]")
    else:
        af = "[1:a]highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=1.5,loudnorm=I=-14:TP=-1.5:LRA=7[a]"
    cmd += ["-filter_complex", f"{vf};{af}", "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", config.X264_PRESET, "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-t", f"{total:.3f}",
            "-movflags", "+faststart", str(out)]

    log_path = job_dir / "ffmpeg.log"
    with open(log_path, "wb") as errlog:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=errlog, cwd=str(job_dir))
        try:
            for f in range(n_frames):
                proc.stdin.write(comp.frame(f, env).tobytes())
                if progress and f % 15 == 0:
                    progress(f / n_frames)
            proc.stdin.close()
        except BrokenPipeError:
            pass
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError("ffmpeg falhou: " + log_path.read_text(errors="ignore")[-1500:])
    return comp
