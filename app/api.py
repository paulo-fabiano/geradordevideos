"""API HTTP + interface web."""
import json
import shutil
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, db
from .pipeline import character, script

app = FastAPI(title="Fábrica de Shorts")
db.init()
STATIC = Path(__file__).parent / "static"


class JobIn(BaseModel):
    topic: str = Field(..., min_length=3, max_length=300)
    steps: int = Field(config.DEFAULT_STEPS, ge=3, le=14)
    voice: str | None = None
    character: str | None = None
    music: str | None = None
    image_provider: str | None = None
    visual: Literal["3d", "blender", "imagens"] | None = None
    format: Literal["cadeia", "curiosidade"] | None = None
    channel: str | None = Field(None, max_length=40)
    handle: str | None = Field(None, max_length=40)
    style: str | None = None
    context: str | None = Field(None, max_length=4000)  # fatos para o LLM se basear
    script: dict | None = None  # roteiro pronto (opcional): pula o LLM


class BatchIn(BaseModel):
    theme: str = ""
    count: int = Field(5, ge=1, le=30)
    steps: int = Field(config.DEFAULT_STEPS, ge=3, le=14)
    voice: str | None = None
    character: str | None = None
    music: str | None = None
    image_provider: str | None = None
    visual: Literal["3d", "blender", "imagens"] | None = None
    format: Literal["cadeia", "curiosidade"] | None = None
    channel: str | None = Field(None, max_length=40)
    handle: str | None = Field(None, max_length=40)


class IdeasIn(BaseModel):
    theme: str = ""
    count: int = Field(8, ge=1, le=20)


def _public(job: dict) -> dict:
    job = dict(job)
    job_dir = config.JOBS_DIR / job["id"]
    job["has_video"] = (job_dir / "video.mp4").exists() and job["status"] == "done"
    sp = job_dir / "script.json"
    job["script"] = json.loads(sp.read_text()) if sp.exists() else None
    cp = job_dir / "caption.txt"
    job["caption"] = cp.read_text() if cp.exists() else None
    job["params"].pop("script", None)
    return job


@app.get("/api/options")
def options():
    mdir = config.ASSETS_DIR / "music"
    tracks = sorted(p.name for p in mdir.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".ogg", ".m4a")) if mdir.exists() else []
    return {
        "voices": list(config.VOICES), "voice_labels": config.VOICES,
        "characters": character.available(),
        "music": ["procedural", "nenhuma"] + (["aleatoria"] if tracks else []) + tracks,
        "image_providers": ["local", "pollinations", "procedural"],
        "defaults": {
            "voice": config.TTS_VOICE, "character": config.DEFAULT_CHARACTER, "music": config.DEFAULT_MUSIC,
            "image_provider": config.IMAGE_PROVIDER, "style": config.IMAGE_STYLE, "llm_model": config.LLM_MODEL,
            "visual": config.VISUAL, "steps": config.DEFAULT_STEPS, "format": config.FORMAT, "channel": config.CHANNEL_NAME, "handle": config.CHANNEL_HANDLE,
        },
    }


@app.post("/api/jobs")
def create_job(body: JobIn):
    params = body.model_dump(exclude_none=True)
    topic = params.pop("topic")
    return {"id": db.create_job(topic, params)}


@app.post("/api/batch")
def batch(body: BatchIn):
    try:
        ideas = script.generate_ideas(body.theme, body.count)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Falha no LLM: {e}") from e
    params = body.model_dump(exclude_none=True, exclude={"theme", "count"})
    return {"ids": [db.create_job(i, params) for i in ideas], "ideas": ideas}


@app.post("/api/ideas")
def ideas(body: IdeasIn):
    try:
        return {"ideas": script.generate_ideas(body.theme, body.count)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Falha no LLM: {e}") from e


@app.get("/api/jobs")
def list_jobs():
    return [_public(j) for j in db.list_jobs()]


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(404)
    return _public(job)


@app.post("/api/jobs/{job_id}/retry")
def retry(job_id: str, fresh: bool = False):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(404)
    if job["status"] == "running":
        raise HTTPException(409, "Job em andamento")
    job_dir = config.JOBS_DIR / job_id
    if fresh and job_dir.exists():
        shutil.rmtree(job_dir)  # refaz tudo do zero (novo roteiro, novas imagens)
    else:
        (job_dir / "video.mp4").unlink(missing_ok=True)
    db.update(job_id, status="queued", stage="na fila", progress=0, error=None)
    return {"ok": True}


@app.post("/api/jobs/{job_id}/cancel")
def cancel(job_id: str):
    db.update(job_id, status="canceled", stage="cancelado")
    return {"ok": True}


@app.delete("/api/jobs/{job_id}")
def delete(job_id: str):
    job = db.get_job(job_id)
    if job and job["status"] == "running":
        db.update(job_id, status="canceled")
    db.delete_job(job_id)
    shutil.rmtree(config.JOBS_DIR / job_id, ignore_errors=True)
    return {"ok": True}


def _file(job_id: str, name: str, media: str):
    if "/" in job_id or ".." in job_id:
        raise HTTPException(400)
    p = config.JOBS_DIR / job_id / name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type=media, filename=f"{job_id}-{name}")


@app.get("/api/jobs/{job_id}/video")
def video(job_id: str):
    return _file(job_id, "video.mp4", "video/mp4")


@app.get("/api/jobs/{job_id}/thumbnail")
def thumbnail(job_id: str):
    return _file(job_id, "thumbnail.jpg", "image/jpeg")


@app.get("/api/jobs/{job_id}/images/{idx}")
def scene_image(job_id: str, idx: int):
    return _file(job_id, f"images/scene_{idx:02d}.jpg", "image/jpeg")


@app.get("/health")
def health():
    return {"ok": True}


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
