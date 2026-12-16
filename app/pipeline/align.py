"""Tempo de cada palavra para a legenda karaokê.

Usa faster-whisper (word timestamps) e alinha com o texto ORIGINAL do roteiro,
assim a legenda tem a grafia correta mesmo se o Whisper transcrever algo errado.
Sem Whisper, distribui o tempo proporcionalmente ao tamanho das palavras.
"""
import difflib
import logging
import re
import unicodedata
from pathlib import Path

from .. import config

log = logging.getLogger(__name__)
_model = None


def _norm(w: str) -> str:
    w = unicodedata.normalize("NFKD", w.lower())
    w = "".join(c for c in w if not unicodedata.combining(c))
    return re.sub(r"[^\w]", "", w)


def _whisper_words(wav: Path):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        _model = WhisperModel(
            config.WHISPER_MODEL, device="cpu", compute_type="int8",
            download_root=str(config.MODELS_DIR / "whisper"),
        )
    segments, _ = _model.transcribe(str(wav), language="pt", word_timestamps=True, beam_size=1)
    out = []
    for seg in segments:
        for w in seg.words or []:
            out.append((w.word.strip(), float(w.start), float(w.end)))
    return out


def _fill_gaps(words: list[str], times: list, duration: float):
    """Preenche palavras sem tempo interpolando entre âncoras conhecidas."""
    n = len(words)
    i = 0
    while i < n:
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < n and times[j] is None:
            j += 1
        left = times[i - 1][1] if i > 0 else 0.0
        right = times[j][0] if j < n else duration
        right = max(right, left + 0.05 * (j - i))
        weights = [len(w) + 2 for w in words[i:j]]
        total = float(sum(weights))
        t = left
        for k, wgt in zip(range(i, j), weights):
            d = (right - left) * wgt / total
            times[k] = (t, t + d)
            t += d
        i = j
    return times


def word_timings(text: str, wav: Path, duration: float):
    """Retorna [(palavra, início, fim)] relativos ao início do áudio da cena."""
    words = text.split()
    times = [None] * len(words)
    if config.SUBTITLE_ALIGN == "whisper" and words:
        try:
            ww = _whisper_words(wav)
            a = [_norm(w) for w in words]
            b = [_norm(w[0]) for w in ww]
            sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
            for blk in sm.get_matching_blocks():
                for k in range(blk.size):
                    _, s, e = ww[blk.b + k]
                    times[blk.a + k] = (s, e)
        except Exception as e:  # noqa: BLE001
            log.warning("Whisper indisponível, usando tempo proporcional: %s", e)
    # garante monotonicidade (descarta âncoras fora de ordem)
    last = 0.0
    for i, t in enumerate(times):
        if t is not None:
            if t[0] < last - 0.01:
                times[i] = None
            else:
                last = t[1]
    times = _fill_gaps(words, times, duration)
    return [(w, s, e) for w, (s, e) in zip(words, times)]
