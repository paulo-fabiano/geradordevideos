"""Vídeo no estilo "mundo 3D low-poly": quadros do Three.js + legendas em caixa + plaquinhas + cartão final."""
import json
import math
import re
import subprocess
import sys
import time
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from .. import config
from .fonts import font, wrap
from .tts import wav_duration

YELLOW, WHITE, INK = (255, 214, 64), (255, 255, 255), (22, 24, 38)
ACCENT = {"problema": (255, 112, 112), "solucao": (112, 226, 148)}
END_CARD = 3.2
BLENDER_PY = "/opt/blender/bin/python"


def _key(w):
    w = unicodedata.normalize("NFKD", w.lower())
    return re.sub(r"[^a-z0-9]", "", w)


def caption_groups(words, keywords_by_word):
    """1 palavra por vez; palavras curtinhas grudam na seguinte ("DA IGREJA")."""
    groups, cur = [], []
    for i, (w, s, e) in enumerate(words):
        cur.append(i)
        text = " ".join(words[j][0] for j in cur)
        nxt = words[i + 1] if i + 1 < len(words) else None
        short = len(_key(w)) <= 3 and w[-1:] not in ".,!?;:" and len(cur) < 3
        if nxt and short and len(text) + len(nxt[0]) < 15:
            continue
        groups.append([text.upper(), words[cur[0]][1], e, any(keywords_by_word[j] for j in cur)])
        cur = []
    for a, b in zip(groups, groups[1:]):
        a[2] = b[1] if b[1] - a[2] < 0.5 else a[2] + 0.15
    return groups


def pill(lines, pad, radius, border=None, bg=(*INK, 232)):
    """lines: [[(texto, fonte, cor)]], uma entrada por linha."""
    ws = [f.getlength(t) for t, f, _ in lines]
    hs = [int(f.size * 1.18) for _, f, _ in lines]
    w, h, m = int(max(ws)) + pad * 2, sum(hs) + int(pad * 0.9), 14
    img = Image.new("RGBA", (w + m * 2, h + m * 2))
    ImageDraw.Draw(img).rounded_rectangle([m, m + 5, m + w, m + h + 5], radius, fill=(0, 0, 0, 120))
    img = img.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([m, m, m + w, m + h], radius, fill=bg, outline=border, width=3 if border else 0)
    y = m + pad * 0.45
    for (t, f, c), tw, lh in zip(lines, ws, hs):
        d.text((m + (w - tw) / 2, y + lh / 2), t, font=f, fill=c, anchor="lm")
        y += lh
    return img


def faded(img, a):
    if a >= 1:
        return img
    img = img.copy()
    img.putalpha(img.getchannel("A").point(lambda v: int(v * max(0, a))))
    return img


def end_card(base, channel, handle, title):
    W, H = base.size
    img = base.filter(ImageFilter.GaussianBlur(W // 90)).convert("RGBA")
    img.alpha_composite(Image.new("RGBA", (W, H), (12, 13, 26, 205)))
    d, y = ImageDraw.Draw(img), H * 0.4
    if channel:
        d.text((W / 2, y), channel, font=font(int(W * 0.07)), fill=WHITE, anchor="mm")
        d.line([W * 0.42, y + W * 0.07, W * 0.58, y + W * 0.07], fill=(240, 80, 140), width=4)
    y += W * 0.15
    f = font(int(W * 0.045))
    for i, line in enumerate(wrap("Curtiu essa curiosidade?", f, int(W * 0.8)) + wrap(title, f, int(W * 0.8))[:2]):
        d.text((W / 2, y), line, font=f, fill=YELLOW if i else WHITE, anchor="mm")
        y += W * 0.065
    y += W * 0.05
    d.rounded_rectangle([W * 0.33, y - W * 0.05, W * 0.67, y + W * 0.05], W * 0.05, fill=(46, 204, 96))
    d.text((W / 2, y), "SEGUIR", font=font(int(W * 0.045)), fill=WHITE, anchor="mm")
    if handle:
        d.text((W / 2, y + W * 0.11), handle, font=font(int(W * 0.035)), fill=WHITE, anchor="mm")
    return img.convert("RGB")


def render(job_dir: Path, data: dict, plan: dict, timeline, words_by_scene, narration: Path, music: Path | None,
           character: str, channel: str, handle: str, out: Path, progress=None, engine: str = "3d"):
    W, H, fps = config.VIDEO_WIDTH, config.VIDEO_HEIGHT, config.FPS_3D
    scenes, total = data["scenes"], wav_duration(narration)
    talk_end = total - END_CARD
    headline = data.get("topic") or data["title"]  # texto do usuário: sem erro de digitação do LLM
    starts = [0.0] + [a - config.SCENE_GAP / 2 for a, _ in timeline[1:]]
    ends = starts[1:] + [talk_end]
    beats = [{"t0": a, "t1": b, "shot": p["shot"], "focus": p.get("focus", "conjunto"), "objects": p["objects"], "environment": p.get("environment", plan["environment"])} for a, b, p in zip(starts, ends, plan["scenes"])]
    stage_file = job_dir / "stage_render.json"
    stage_file.write_text(json.dumps({"environment": plan["environment"], "time": plan["time"], "look": character, "beats": beats}))

    words, flags = [], []
    for s, p, ws in zip(scenes, plan["scenes"], words_by_scene):
        keys = {_key(k) for kw in p["keywords"] for k in kw.split() if len(_key(k)) > 3 or _key(k).isdigit()}
        for w in ws:
            words.append(w)
            flags.append(_key(w[0]) in keys or any(c.isdigit() for c in w[0]))
    groups = caption_groups(words, flags)
    f_cap, f_t, f_s = font(int(W * 0.062)), font(int(W * 0.04)), font(int(W * 0.026))
    caps = [pill([(t, f_cap, YELLOW if k else WHITE)], int(W * 0.032), 18, YELLOW if k else None) for t, _, _, k in groups]
    plates = []
    for s, p in zip(scenes, plan["scenes"]):
        c = ACCENT.get(s["type"], YELLOW)
        lines = [(t, f_t, c) for t in wrap(s["label"], f_t, int(W * 0.8))[:2]]
        if p["subtitle"]:
            lines.append((p["subtitle"].upper(), f_s, WHITE))
        plates.append(pill(lines, int(W * 0.034), 18, c))
    mark = Image.new("RGBA", (W // 2, int(W * 0.06)))
    if handle:
        ImageDraw.Draw(mark).text((W // 4, W * 0.03), handle, font=font(int(W * 0.028)), fill=(255, 255, 255, 190), anchor="mm")

    n_talk, n_total = int(talk_end * fps), int(total * fps)
    # Preserve existing render artifacts, including on retries.
    frames = Path(tempfile.mkdtemp(prefix="frames-", dir=job_dir))
    blender = engine == "blender"
    scale = config.BLENDER_SCALE if blender else config.SCALE_3D
    rw, rh = int(W * scale) // 2 * 2, int(H * scale) // 2 * 2
    n_proc = 1 if blender else config.WORKERS_3D
    err = open(job_dir / "render3d.log", "w+")
    if blender:  # o Three.js anima, o Blender (Cycles) ilumina e renderiza
        if not Path(BLENDER_PY).exists():
            raise RuntimeError("Blender não está nesta imagem: refaça o build com WITH_BLENDER=true")
        scene = job_dir / "cena.jsonl"
        subprocess.run([sys.executable, "-m", "app.pipeline.shoot", str(stage_file), str(frames), str(rw), str(rh), str(fps), str(n_talk), "0",
                        str(config.BLENDER_STEP), str(scene)], stderr=err, check=True)
        procs = [subprocess.Popen([BLENDER_PY, str(Path(__file__).parent.parent / "blender" / "render.py"), str(scene), str(frames), str(rw), str(rh),
                                   str(config.BLENDER_SAMPLES), str(config.BLENDER_STEP)], stdout=subprocess.DEVNULL, stderr=err)]
    else:
        procs = [subprocess.Popen([sys.executable, "-m", "app.pipeline.shoot", str(stage_file), str(frames), str(rw), str(rh), str(fps), str(n_talk), str(k), str(n_proc)],
                              stderr=err) for k in range(n_proc)]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", str(narration)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        af = (f"[1:a]highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=1.5,asplit=2[n][s];[2:a]volume={config.MUSIC_VOLUME}[m];[m][s]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[d];"
              "[n][d]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=7[a]")
    else:
        af = "[1:a]highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=1.5,loudnorm=I=-14:TP=-1.5:LRA=7[a]"
    cmd += ["-filter_complex", af, "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", config.X264_PRESET, "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)]
    ff_log = open(job_dir / "ffmpeg.log", "w+")
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=ff_log)

    def paste(img, o, cx, cy):
        img.paste(o, (int(cx - o.width / 2), int(cy - o.height / 2)), o)

    try:
        img = card = None
        g, beat = 0, time.time()
        for f in range(n_total):
            t = f / fps
            if f < n_talk:
                src = frames / f"{f:06d}.jpg"
                waited = time.time()
                while not src.exists():
                    if procs[f % n_proc].poll() not in (None, 0) or time.time() - waited > (600 if blender else 180):
                        err.seek(0)
                        raise RuntimeError("Renderizador 3D falhou: " + err.read()[-1500:])
                    time.sleep(0.02)
                    if blender and progress and time.time() - beat > 3:
                        beat = time.time()
                        progress(f / n_total)
                img = Image.open(src).convert("RGB")
                if img.size != (W, H):
                    img = img.resize((W, H), Image.BICUBIC)
                clean = img.copy() if f == n_talk - 1 or f == int(min(4, talk_end / 2) * fps) else None
                if clean is not None and f != n_talk - 1:
                    thumb = clean
                i = max(j for j, a in enumerate(starts) if t >= a)
                a = min((t - starts[i] - 0.3) / 0.25, (ends[i] - t) / 0.25, 1)
                if a > 0:
                    paste(img, faded(plates[i], a), W / 2, H * 0.085)
                while g + 1 < len(groups) and t >= groups[g + 1][1]:
                    g += 1
                if groups and groups[g][1] <= t < groups[g][2]:
                    c, k = caps[g], min(1, (t - groups[g][1]) / 0.1)
                    if k < 1:
                        z = 0.8 + 0.2 * k
                        c = c.resize((int(c.width * z), int(c.height * z)), Image.BILINEAR)
                    paste(img, c, W / 2, H * 0.83)
                if handle:
                    paste(img, mark, *((W * 0.76, H * 0.29) if int(t / 8) % 2 == 0 else (W * 0.24, H * 0.6)))
                last = clean or img
                if progress and f % 12 == 0:
                    progress(f / n_total)
            else:
                card = card or end_card(last, channel, handle, headline)
                img = Image.blend(last, card, min(1, (f - n_talk) / fps / 0.5))
            ff.stdin.write(img.tobytes())
        ff.stdin.close()
        if ff.wait():
            ff_log.seek(0)
            raise RuntimeError("ffmpeg falhou: " + ff_log.read()[-1500:])
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        if ff.poll() is None:
            ff.kill()

    d = ImageDraw.Draw(thumb)
    f, y = font(int(W * 0.095)), H * 0.12
    for line in wrap(headline.upper(), f, int(W * 0.88))[:4]:
        d.text((W / 2, y), line, font=f, fill=YELLOW, stroke_width=int(W * 0.011), stroke_fill=INK, anchor="mm")
        y += W * 0.115
    thumb.save(job_dir / "thumbnail.jpg", quality=90)
