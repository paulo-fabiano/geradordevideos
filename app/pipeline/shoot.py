"""Processo filho: renderiza 1 a cada N quadros da cena 3D no Chromium (WebGL por software, sem GPU)."""
import base64
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def translate_path(self, path):
        name = Path(path.split("?")[0]).name or "index.html"
        return str((ROOT.parent / "vendor" if path.startswith("/vendor/") else ROOT / "three") / name)

    def log_message(self, *a):
        pass


def main(stage_path, out_dir, w, h, fps, n_frames, k, n, export=None):
    w, h, fps, n_frames, k, n = map(int, (w, h, fps, n_frames, k, n))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/chromium", args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        page = b.new_page(viewport={"width": w, "height": h})
        page.on("pageerror", lambda e: print("JS:", e, file=sys.stderr, flush=True))
        page.goto(f"http://127.0.0.1:{srv.server_port}/index.html")
        page.wait_for_function("window.ready === true", timeout=60000)
        page.evaluate("([s, w, h]) => start(s, w, h)", [json.loads(Path(stage_path).read_text()), w, h])
        if export:  # cena animada para o Blender, uma linha JSON por quadro
            with open(export, "w") as out:
                out.write(json.dumps(page.evaluate("look()")) + "\n")
                todo = list(range(0, n_frames, n))
                for a in range(0, len(todo), 20):
                    for f, d in zip(todo[a:a + 20], page.evaluate("ts => dump(ts)", [x / fps for x in todo[a:a + 20]])):
                        out.write(json.dumps({"f": f, **d}) + "\n")
            b.close()
            return
        for f in range(k, n_frames, n):
            data = base64.b64decode(page.evaluate("t => frame(t)", f / fps))
            tmp = Path(out_dir) / f"{f:06d}.part"
            tmp.write_bytes(data)
            tmp.rename(tmp.with_suffix(".jpg"))
        b.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
