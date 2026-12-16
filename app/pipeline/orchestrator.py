"""Pipeline completo: roteiro -> narração -> legendas -> imagens -> trilha -> vídeo.

Cada etapa salva seus arquivos na pasta do job e é pulada se já existir,
então "tentar de novo" reaproveita o que deu certo.
"""
import json
import logging
import random
import zlib
from pathlib import Path

from .. import config
from . import align, images, music, proofread, render, render3d, script, stage, subtitles, tts

log = logging.getLogger(__name__)


class Canceled(Exception):
    pass


def _seed(job_id: str) -> int:
    return zlib.crc32(job_id.encode()) & 0x7FFFFFFF


def pick_music(choice: str, job_dir: Path, duration: float, seed: int) -> Path | None:
    mdir = config.ASSETS_DIR / "music"
    files = sorted(p for p in mdir.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".ogg", ".m4a")) if mdir.exists() else []
    if choice == "nenhuma":
        return None
    if choice == "aleatoria" and files:
        return random.Random(seed).choice(files)
    if choice not in ("procedural", "aleatoria") and (mdir / choice).exists():
        return mdir / choice
    return music.generate(job_dir / "music.wav", duration, seed)


def _narrate(job_dir: Path, data: dict, params: dict, voice: str, tail: float, report):
    """Grava a narração e garante config.MIN_DURATION. Devolve (wavs, pausa entre cenas, se o texto mudou)."""
    scenes = data["scenes"]
    wavs = [job_dir / "audio" / f"scene_{i:02d}.wav" for i in range(len(scenes))]

    stamp = job_dir / "audio" / "voice.txt"  # trocou a voz? regrava tudo
    if not stamp.exists() or stamp.read_text() != voice:
        for w in wavs:
            w.unlink(missing_ok=True)
        stamp.write_text(voice)

    def record(i, scale=None):
        tmp = wavs[i].with_suffix(".tmp")
        tts.synthesize(scenes[i]["narration"], tmp, voice=voice, length_scale=scale)
        tmp.rename(wavs[i])

    def missing(gap=config.SCENE_GAP):
        return config.MIN_DURATION - (sum(tts.wav_duration(w) for w in wavs) + gap * len(wavs) + tail)

    for i, w in enumerate(wavs):
        if not w.exists():
            record(i)
        report("gravando a narração", 0.1 + 0.05 * (i + 1) / len(wavs))

    rewritten = False
    if not params.get("script"):  # roteiro escrito pelo usuário nunca é alterado
        context, tried = stage.context_block(params.get("context")), set()
        while (short := missing()) > 0:
            left = [i for i in range(len(scenes) - 1) if i not in tried]  # a última cena fecha com a pergunta
            if not left:
                break
            i = min(left, key=lambda k: len(scenes[k]["narration"].split()))
            tried.add(i)
            report(f"desenvolvendo o roteiro (faltam {short:.0f}s)", 0.16)
            words = sum(len(s["narration"].split()) for s in scenes)
            rate = words / sum(tts.wav_duration(w) for w in wavs)
            new = script.expand_narration(data, i, max(8, min(16, round(short * rate))), context)
            if new:
                scenes[i]["narration"] = proofread.fix(new)
                record(i)
                rewritten = True

    gap = config.SCENE_GAP
    if (short := missing()) > 0:  # último recurso: fala um pouco mais calma e pausas maiores
        speech = sum(tts.wav_duration(w) for w in wavs)
        scale = config.TTS_LENGTH_SCALE * min(1.18, (speech + short) / speech * 1.01)
        for i in range(len(wavs)):
            record(i, scale)
        gap = min(0.9, gap + max(0.0, missing()) / len(wavs) + 0.01)
        if missing(gap) > 0:
            log.warning("Vídeo ficará %.0fs abaixo do mínimo: use mais etapas ou textos maiores", missing(gap))
    return wavs, gap, rewritten


def run(job_id: str, topic: str, params: dict, report=lambda stage, pct: None) -> dict:
    job_dir = config.JOBS_DIR / job_id
    (job_dir / "audio").mkdir(parents=True, exist_ok=True)
    (job_dir / "images").mkdir(parents=True, exist_ok=True)
    seed = int(params.get("seed") or _seed(job_id))
    voice = params.get("voice") or config.TTS_VOICE
    steps = int(params.get("steps") or config.DEFAULT_STEPS)

    visual = params.get("visual") or config.VISUAL
    fmt = params.get("format") or config.FORMAT

    # 1. roteiro --------------------------------------------------------
    script_path = job_dir / "script.json"
    if script_path.exists():
        data = json.loads(script_path.read_text())
    else:
        report("escrevendo o roteiro", 0.02)
        if params.get("script"):
            data = script.normalize_script(params["script"])
            data["topic"] = topic
        else:
            context = params.get("context")
            if fmt == "curiosidade":
                data = stage.generate_curiosity(topic, steps, context)
            else:
                data = script.generate_script(topic, steps, stage.context_block(context))
            report("revisando o português", 0.08)
            proofread.review(data, context or "")
        script_path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    scenes = data["scenes"]

    # 2. narração, com duração mínima garantida -------------------------
    tail = 0.4 + render3d.END_CARD if visual in ("3d", "blender") else 0.8
    wavs, gap, rewritten = _narrate(job_dir, data, params, voice, tail, report)
    if rewritten:
        script_path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    narration = job_dir / "narration.wav"
    timeline = tts.concat_scenes(wavs, narration, gap, tail=tail)

    plan_path = job_dir / "stage.json"
    if visual in ("3d", "blender") and (rewritten or not plan_path.exists()):
        report("dirigindo as cenas 3D", 0.2)
        plan = stage.direct(data)
        for p in plan["scenes"]:
            p["subtitle"] = proofread.fix(p["subtitle"].upper(), upper=True)
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2))
    script.unload_model()

    # 3. legendas -------------------------------------------------------
    report("sincronizando legendas", 0.24)
    words_by_scene = []
    for i, (s, wav, (start, end)) in enumerate(zip(scenes, wavs, timeline)):
        words_by_scene.append([(w, start + a, start + b) for w, a, b in align.word_timings(s["narration"], wav, end - start)])

    if visual in ("3d", "blender"):
        _render_3d(job_dir, params, data, json.loads(plan_path.read_text()), timeline, words_by_scene, narration, seed, report, visual)
        return _finish(job_dir, data, tts.wav_duration(narration), report)

    all_words = [w for ws in words_by_scene for w in ws]
    ass = subtitles.build_ass(all_words, job_dir / "subs.ass", config.VIDEO_WIDTH, config.VIDEO_HEIGHT)

    # 4. imagens --------------------------------------------------------
    image_paths = []
    provider = params.get("image_provider") or config.IMAGE_PROVIDER
    try:
        for i, s in enumerate(scenes):
            report(f"desenhando cena {i + 1}/{len(scenes)}", 0.3 + 0.4 * i / len(scenes))
            p = job_dir / "images" / f"scene_{i:02d}.jpg"
            if not p.exists():
                images.generate(s, p, seed=seed + i, provider=provider, style=params.get("style"))
            image_paths.append(p)
    finally:
        images.unload()

    # 5. trilha ---------------------------------------------------------
    report("compondo a trilha", 0.72)
    total = tts.wav_duration(narration)
    music_path = pick_music(params.get("music") or config.DEFAULT_MUSIC, job_dir, total + 1, seed)

    # 6. vídeo ----------------------------------------------------------
    character = params.get("character") or config.DEFAULT_CHARACTER
    out = job_dir / "video.mp4"
    comp = render.render(
        job_dir, scenes, timeline, image_paths, narration, ass, music_path, character, out,
        progress=lambda f: report("montando o vídeo", 0.75 + 0.24 * f),
    )
    comp.thumbnail(data["title"], job_dir / "thumbnail.jpg")

    return _finish(job_dir, data, total, report)


def _render_3d(job_dir, params, data, plan, timeline, words, narration, seed, report, visual):
    report("compondo a trilha", 0.28)
    music_path = pick_music(params.get("music") or config.DEFAULT_MUSIC, job_dir, tts.wav_duration(narration) + 1, seed)
    render3d.render(
        job_dir, data, plan, timeline, words, narration, music_path, params.get("character") or config.DEFAULT_CHARACTER,
        params.get("channel") or config.CHANNEL_NAME, params.get("handle") or config.CHANNEL_HANDLE, job_dir / "video.mp4",
        progress=lambda f: report("renderizando no Blender" if visual == "blender" else "renderizando o mundo 3D", 0.3 + 0.69 * f),
        engine=visual,
    )


def _finish(job_dir, data, total, report):
    caption = data["description"] + "\n\n" + " ".join("#" + h for h in data["hashtags"])
    (job_dir / "caption.txt").write_text(caption.strip() + "\n")
    report("pronto", 1.0)
    return {"title": data["title"], "video": str(job_dir / "video.mp4"), "duration": total}
