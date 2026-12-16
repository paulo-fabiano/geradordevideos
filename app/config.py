"""Configuração central, toda via variáveis de ambiente (ver .env.example)."""
import os
from pathlib import Path


def _env(key: str, default: str) -> str:
    return os.environ.get(key, default)


def _bool(key: str, default: bool) -> bool:
    return _env(key, str(default)).strip().lower() in ("1", "true", "yes", "sim", "on")


# --- Diretórios ---
DATA_DIR = Path(_env("DATA_DIR", "/data"))
JOBS_DIR = DATA_DIR / "jobs"
MODELS_DIR = DATA_DIR / "models"
DB_PATH = DATA_DIR / "app.db"
ASSETS_DIR = Path(_env("ASSETS_DIR", str(Path(__file__).resolve().parent.parent / "assets")))

# --- LLM (roteiro) ---
LLM_PROVIDER = _env("LLM_PROVIDER", "ollama")  # ollama | openai_compat
OLLAMA_URL = _env("OLLAMA_URL", "http://ollama:11434").rstrip("/")
LLM_MODEL = _env("LLM_MODEL", "gemma3:4b")
LLM_TEMPERATURE = float(_env("LLM_TEMPERATURE", "0.8"))
OLLAMA_KEEP_ALIVE = _env("OLLAMA_KEEP_ALIVE", "5m")  # o worker descarrega o modelo ao fim do roteiro
OPENAI_BASE_URL = _env("OPENAI_BASE_URL", "http://localhost:8080/v1").rstrip("/")
OPENAI_API_KEY = _env("OPENAI_API_KEY", "sk-local")

# --- Voz (Piper TTS) ---
TTS_VOICE = _env("TTS_VOICE", "edge-pt-BR-FranciscaNeural")
TTS_LENGTH_SCALE = float(_env("TTS_LENGTH_SCALE", "1.0"))  # < 1 = fala mais rápida
MIN_DURATION = float(_env("MIN_DURATION", "65"))  # duração mínima do vídeo (s); folga sobre 1 min
DEFAULT_STEPS = int(_env("DEFAULT_STEPS", "9"))
SCENE_GAP = float(_env("SCENE_GAP", "0.25"))  # pausa entre cenas (s)
VOICES = {  # id: nome na interface
    "edge-pt-BR-FranciscaNeural": "Francisca (Microsoft, recomendada)", "edge-pt-BR-AntonioNeural": "Antônio (Microsoft)",
    "kokoro-pf_dora": "Dora (local)", "kokoro-pm_santa": "Santa (local)", "kokoro-pm_alex": "Alex (local)",
    "pt_BR-cadu-medium": "Cadu (Piper, menos clara)", "pt_BR-faber-medium": "Faber (Piper, menos clara)",
}

# --- Legendas ---
SUBTITLE_ALIGN = _env("SUBTITLE_ALIGN", "whisper")  # whisper | proportional
WHISPER_MODEL = _env("WHISPER_MODEL", "base")
SUBTITLE_FONT = _env("SUBTITLE_FONT", "DejaVu Sans")

# --- Imagens ---
IMAGE_PROVIDER = _env("IMAGE_PROVIDER", "local")  # local | pollinations | procedural
IMAGE_FALLBACK = _env("IMAGE_FALLBACK", "procedural")
IMAGE_STYLE = _env(
    "IMAGE_STYLE",
    "cute 3d cartoon illustration, pixar style, vibrant colors, soft lighting, simple background",
)
SD_MODEL = _env("SD_MODEL", "stabilityai/sd-turbo")
SD_STEPS = int(_env("SD_STEPS", "2"))
SD_GUIDANCE = float(_env("SD_GUIDANCE", "0.0"))
SD_WIDTH = int(_env("SD_WIDTH", "512"))
SD_HEIGHT = int(_env("SD_HEIGHT", "768"))
SD_KEEP_LOADED = _bool("SD_KEEP_LOADED", False)

# --- Vídeo ---
VIDEO_WIDTH = int(_env("VIDEO_WIDTH", "1080"))
VIDEO_HEIGHT = int(_env("VIDEO_HEIGHT", "1920"))
FPS = int(_env("FPS", "30"))
MUSIC_VOLUME = float(_env("MUSIC_VOLUME", "0.11"))
X264_PRESET = _env("X264_PRESET", "veryfast")
# --- Estilo 3D low-poly (padrão) ---
VISUAL = _env("VISUAL", "3d")  # 3d | blender | imagens
BLENDER_SAMPLES = int(_env("BLENDER_SAMPLES", "6"))
BLENDER_SCALE = float(_env("BLENDER_SCALE", "0.5"))
BLENDER_STEP = int(_env("BLENDER_STEP", "2"))  # renderiza 1 a cada N quadros (2 = 12 fps)
FORMAT = _env("FORMAT", "cadeia")  # cadeia | curiosidade
FPS_3D = int(_env("FPS_3D", "24"))
SCALE_3D = float(_env("SCALE_3D", "0.75"))  # resolução do 3D em relação ao vídeo final
WORKERS_3D = int(_env("WORKERS_3D", "4"))  # navegadores em paralelo
CHANNEL_NAME = _env("CHANNEL_NAME", "")
CHANNEL_HANDLE = _env("CHANNEL_HANDLE", "")

DEFAULT_CHARACTER = _env("DEFAULT_CHARACTER", "padrao")
DEFAULT_MUSIC = _env("DEFAULT_MUSIC", "procedural")

for d in (DATA_DIR, JOBS_DIR, MODELS_DIR):
    d.mkdir(parents=True, exist_ok=True)
