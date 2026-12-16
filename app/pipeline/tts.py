"""Narração. O prefixo da voz escolhe o motor:
  edge-*    vozes neurais da Microsoft (grátis, pela internet: o texto narrado é enviado a ela)
  kokoro-*  Kokoro, 100% local        demais: Piper, 100% local
"""
import asyncio
import logging
import subprocess
import time
import wave
from pathlib import Path

import numpy as np
import requests

from .. import config

log = logging.getLogger(__name__)

VOICE_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
_voices = {}


def _voice_files(voice: str) -> Path:
    """Baixa (uma vez) o modelo .onnx + .json da voz. Ex.: pt_BR-faber-medium."""
    parts = voice.split("-")
    if len(parts) < 3:
        raise ValueError(f"Nome de voz inválido: {voice}")
    lang_region, name, quality = parts[0], "-".join(parts[1:-1]), parts[-1]
    lang = lang_region.split("_")[0]
    folder = config.MODELS_DIR / "piper"
    folder.mkdir(parents=True, exist_ok=True)
    onnx = folder / f"{voice}.onnx"
    for suffix in (".onnx", ".onnx.json"):
        dest = folder / f"{voice}{suffix}"
        if dest.exists() and dest.stat().st_size > 0:
            continue
        url = f"{VOICE_BASE}/{lang}/{lang_region}/{name}/{quality}/{voice}{suffix}"
        log.info("Baixando voz %s", url)
        tmp = dest.with_suffix(dest.suffix + ".part")
        with requests.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        tmp.rename(dest)
    return onnx


def _load(voice: str):
    if voice not in _voices:
        from piper import PiperVoice

        _voices[voice] = PiperVoice.load(str(_voice_files(voice)))
    return _voices[voice]


KOKORO_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"


def _kokoro():
    if "kokoro" not in _voices:
        from kokoro_onnx import Kokoro

        folder = config.MODELS_DIR / "kokoro"
        folder.mkdir(parents=True, exist_ok=True)
        for name, remote in (("model.onnx", "kokoro-v1.0.onnx"), ("voices.bin", "voices-v1.0.bin")):
            if not (folder / name).exists():
                log.info("Baixando %s (só na primeira vez)", remote)
                tmp = folder / (name + ".part")
                with requests.get(f"{KOKORO_BASE}/{remote}", stream=True, timeout=120) as r:
                    r.raise_for_status()
                    with open(tmp, "wb") as f:
                        for chunk in r.iter_content(1 << 20):
                            f.write(chunk)
                tmp.rename(folder / name)
        _voices["kokoro"] = Kokoro(str(folder / "model.onnx"), str(folder / "voices.bin"))
    return _voices["kokoro"]


def _level(audio):
    """Mesmo volume em todas as cenas, sem estourar."""
    return audio * min(0.1 / (float(np.sqrt(np.mean(audio**2))) or 1.0), 0.89 / (float(np.max(np.abs(audio))) or 1.0))


def _edge(text: str, voice: str, speed: float, out_path: Path):
    import edge_tts

    mp3 = out_path.with_suffix(".mp3")
    for attempt in range(4):
        try:
            asyncio.run(edge_tts.Communicate(text, voice, rate=f"{round((speed * 1.08 - 1) * 100):+d}%").save(str(mp3)))
            break
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                raise RuntimeError(f"Voz da Microsoft indisponível ({e}). Sem internet? Escolha uma voz local.") from e
            time.sleep(2 * (attempt + 1))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-f", "s16le", "-ac", "1", "-ar", "24000", "-"], capture_output=True, check=True).stdout
    mp3.unlink()
    write_wav(out_path, _level(np.frombuffer(raw, np.int16) / 32768.0) * 32767, 24000)


def synthesize(text: str, out_path: Path, voice: str | None = None, length_scale: float | None = None) -> float:
    """Gera o WAV e devolve a duração em segundos."""
    voice = voice or config.TTS_VOICE
    ls = length_scale or config.TTS_LENGTH_SCALE
    if voice.startswith("edge-"):
        _edge(text, voice.removeprefix("edge-"), 1 / ls, out_path)
        return wav_duration(out_path)
    if voice.startswith("kokoro-"):
        audio, sr = _kokoro().create(text, voice=voice.removeprefix("kokoro-"), speed=1 / ls, lang="pt-br")
        write_wav(out_path, _level(audio) * 32767, sr)
        return wav_duration(out_path)
    pv = _load(voice)
    with wave.open(str(out_path), "wb") as wf:
        try:
            from piper import SynthesisConfig  # piper-tts >= 1.3

            pv.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=ls))
        except ImportError:  # piper-tts 1.2
            pv.synthesize(text, wf, length_scale=ls)
    return wav_duration(out_path)


def read_wav(path: Path):
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1).astype(np.int16)
    return data, sr


def write_wav(path: Path, data: np.ndarray, sr: int):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data.astype(np.int16).tobytes())


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def concat_scenes(paths: list[Path], out_path: Path, gap: float, tail: float = 0.8):
    """Concatena os áudios das cenas com pausa entre eles. Retorna [(início, fim)] de cada cena."""
    chunks, timeline, t, sr = [], [], 0.0, None
    for p in paths:
        data, this_sr = read_wav(p)
        sr = sr or this_sr
        if this_sr != sr:
            raise ValueError("Taxas de amostragem diferentes entre cenas")
        dur = len(data) / sr
        timeline.append((t, t + dur))
        chunks.append(data)
        chunks.append(np.zeros(int(gap * sr), dtype=np.int16))
        t += dur + gap
    chunks.append(np.zeros(int(tail * sr), dtype=np.int16))
    write_wav(out_path, np.concatenate(chunks), sr)
    return timeline
