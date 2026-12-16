"""Worker: consome a fila do SQLite e produz os vídeos."""
import logging
import time
import traceback

from . import db
from .pipeline import orchestrator, script

logging.basicConfig(level=logging.INFO, format="%(asctime)s [worker] %(levelname)s %(message)s")
log = logging.getLogger("worker")


def _process(job: dict):
    job_id = job["id"]
    log.info("Job %s: %s", job_id, job["topic"])

    def report(stage: str, pct: float):
        current = db.get_job(job_id)
        if current is None or current["status"] == "canceled":
            raise orchestrator.Canceled()
        db.update(job_id, stage=stage, progress=round(pct, 4))

    try:
        result = orchestrator.run(job_id, job["topic"], job["params"], report)
        db.update(job_id, status="done", stage="pronto", progress=1.0, title=result["title"], error=None)
        log.info("Job %s pronto (%.1fs de vídeo)", job_id, result["duration"])
    except orchestrator.Canceled:
        log.info("Job %s cancelado", job_id)
    except Exception as e:  # noqa: BLE001
        log.error("Job %s falhou: %s", job_id, e)
        db.update(job_id, status="error", stage="erro", error=f"{e}\n\n{traceback.format_exc()[-3000:]}")


def main():
    db.init()
    db.requeue_running()
    for attempt in range(60):
        try:
            script.ensure_model()
            break
        except Exception as e:  # noqa: BLE001
            log.warning("LLM ainda indisponível (%s). Tentando de novo em 5s...", e)
            time.sleep(5)
    log.info("Worker pronto, aguardando jobs.")
    while True:
        job = db.claim_next()
        if job is None:
            time.sleep(2)
            continue
        _process(job)


if __name__ == "__main__":
    main()
