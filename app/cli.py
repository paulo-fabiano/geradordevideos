"""Uso pela linha de comando (sem fila), útil para automações via cron.

  python -m app.cli video "Como atravessar um rio" --steps 7
  python -m app.cli ideias --tema "cozinha"
  python -m app.cli lote --tema "transporte" --quantidade 5     (enfileira para o worker)
"""
import argparse
import json
import logging

from . import config, db
from .pipeline import orchestrator, script


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(prog="python -m app.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("video", help="gera um vídeo agora")
    v.add_argument("tema")
    v.add_argument("--steps", type=int, default=config.DEFAULT_STEPS)
    v.add_argument("--voz")
    v.add_argument("--personagem")
    v.add_argument("--musica")
    v.add_argument("--imagens", choices=["local", "pollinations", "procedural"])
    v.add_argument("--visual", choices=["3d", "blender", "imagens"])
    v.add_argument("--formato", choices=["cadeia", "curiosidade"])
    v.add_argument("--fatos", help="arquivo de texto com fatos para o roteiro se basear")
    v.add_argument("--roteiro", help="arquivo JSON com roteiro pronto (pula o LLM)")

    i = sub.add_parser("ideias", help="sugere temas")
    i.add_argument("--tema", default="")
    i.add_argument("--quantidade", type=int, default=8)

    b = sub.add_parser("lote", help="gera ideias e enfileira os vídeos para o worker")
    b.add_argument("--tema", default="")
    b.add_argument("--quantidade", type=int, default=5)
    b.add_argument("--steps", type=int, default=config.DEFAULT_STEPS)

    a = ap.parse_args()
    db.init()
    if a.cmd == "video":
        params = {"steps": a.steps, "voice": a.voz, "character": a.personagem, "music": a.musica, "image_provider": a.imagens,
                  "visual": a.visual, "format": a.formato}
        if a.fatos:
            params["context"] = open(a.fatos, encoding="utf-8").read()
        if a.roteiro:
            params["script"] = json.load(open(a.roteiro, encoding="utf-8"))
        params = {k: val for k, val in params.items() if val}
        job_id = db.create_job(a.tema, params)
        db.update(job_id, status="running")
        res = orchestrator.run(job_id, a.tema, params, lambda s, p: print(f"[{p * 100:5.1f}%] {s}", flush=True))
        db.update(job_id, status="done", stage="pronto", progress=1.0, title=res["title"])
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif a.cmd == "ideias":
        for idea in script.generate_ideas(a.tema, a.quantidade):
            print("-", idea)
    elif a.cmd == "lote":
        for idea in script.generate_ideas(a.tema, a.quantidade):
            print(db.create_job(idea, {"steps": a.steps}), idea)


if __name__ == "__main__":
    main()
