"""Legendas .ass estilo "karaokê": blocos de poucas palavras, palavra atual destacada."""
from pathlib import Path

from .. import config

HIGHLIGHT = "&H0000E1FF&"  # amarelo (formato BGR do ASS)
WHITE = "&H00FFFFFF&"


def _ts(t: float) -> str:
    t = max(0.0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _esc(s: str) -> str:
    return s.replace("\\", "").replace("{", "(").replace("}", ")")


def _chunks(words, max_words=3, max_chars=16):
    chunk = []
    for w in words:
        text = w[0]
        size = sum(len(x[0]) + 1 for x in chunk) + len(text)
        if chunk and (len(chunk) >= max_words or size > max_chars):
            yield chunk
            chunk = []
        chunk.append(w)
        if text[-1:] in ".!?;:,":
            yield chunk
            chunk = []
    if chunk:
        yield chunk


def build_ass(words: list[tuple[str, float, float]], out_path: Path, W: int, H: int):
    """words: [(texto, início, fim)] em tempo absoluto do vídeo."""
    fs = int(H * 0.043)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{config.SUBTITLE_FONT},{fs},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,1,0,1,{max(4, fs // 11)},{max(2, fs // 25)},2,{int(W * 0.08)},{int(W * 0.08)},{int(H * 0.30)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    chunks = list(_chunks(words))
    lines = []
    for ci, chunk in enumerate(chunks):
        chunk_end = chunk[-1][2] + 0.1
        if ci + 1 < len(chunks):
            nxt = chunks[ci + 1][0][1]
            chunk_end = nxt if nxt - chunk_end < 0.5 else chunk_end
        for j, (_, start, _) in enumerate(chunk):
            end = chunk[j + 1][1] if j + 1 < len(chunk) else chunk_end
            if end <= start:
                continue
            parts = []
            for k, (txt, _, _) in enumerate(chunk):
                txt = _esc(txt.upper())
                if k == j:
                    parts.append(f"{{\\c{HIGHLIGHT}\\fscx112\\fscy112}}{txt}{{\\c{WHITE}\\fscx100\\fscy100}}")
                else:
                    parts.append(txt)
            prefix = "{\\fad(60,0)}" if j == 0 else ""
            lines.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Main,,0,0,0,,{prefix}{' '.join(parts)}")
    out_path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return out_path
