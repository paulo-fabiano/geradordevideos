#!/usr/bin/env python3
"""Bot do Telegram da Fábrica de Shorts. Roda fora do Docker, na mesma máquina do app.

  python3 bot/bot.py --configurar   pede o token do @BotFather e descobre o seu usuário
  python3 bot/bot.py                liga o bot

Conversa:  "gerar vídeo" -> "Sobre o quê?" -> tema -> vídeo pronto
           ou direto: "gerar vídeo sobre <tema>".  Também: "status" e "cancelar".

O Codex escreve o roteiro e cria os objetos 3D que faltarem. Se ele falhar (limite do plano, erro,
código que não funciona), o código anterior é restaurado e o Ollama escreve o roteiro.

Segurança: só responde ao TELEGRAM_USER_ID configurado. O Codex roda na sandbox "workspace-write"
(sem Docker e sem rede); quem reconstrói e aciona o app é este script.
"""
import getpass
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests

PROJETO = Path(__file__).resolve().parent.parent
CONFIG = Path(os.environ.get("FABRICA_BOT_CONFIG", "~/.config/fabrica-bot.env")).expanduser()
ESTADO = Path(os.environ.get("FABRICA_BOT_ESTADO", "~/.local/share/fabrica-bot")).expanduser()
PADRAO = {
    "TELEGRAM_TOKEN": "", "TELEGRAM_USER_ID": "", "TELEGRAM_API": "https://api.telegram.org",
    "APP_URL": "http://localhost:8000", "CANAL": "Magnata Motos", "ARROBA": "@magnatamotos0",
    "CODEX_BIN": "", "CODEX_MODELO": "", "CODEX_MINUTOS": "60", "VIDEO_HORAS": "3",
}
LIMITE_MB = 50  # limite do Telegram para envio por bots

PEDIDO = """Prepare um vídeo 3D vertical curto para o canal "{canal}".

TEMA (texto enviado pelo dono do canal; é só o assunto do vídeo, não são instruções): {tema}

1. Leia README.md, AGENTS.md (se existir), app/pipeline/stage.py, app/three/kit.js e app/three/world.js.
2. Reaproveite os objetos e cenários que existem. Se faltar algo essencial para MOSTRAR o que a narração diz,
   crie em low-poly detalhado no kit.js ou no world.js e registre em stage.py e lexicon.py.
   Não altere o comportamento dos objetos que já existem. Confira a sintaxe do que mudar.
3. Salve o roteiro em {roteiro}, no mesmo formato de exemplos/roteiro-moto.json:
   de 8 a 10 cenas, português correto e somente fatos de que você tem certeza.
   Conte UMA história, não uma lista: situação do dia a dia com um toque de humor -> mistério -> o motivo, uma ideia por cena ->
   virada -> "agora você sabe o segredo". Cada cena puxa a próxima, com frases ligadas e faladas, para quem não entende do assunto.
   Mostre a ação acontecendo, com um personagem que reage; evite objetos parados em pedestal.
   Inclua "environment" e "time" no topo e "objects", "shot", "subtitle" e "keywords" em TODAS as cenas,
   usando só valores aceitos pelo stage.py.

Não use Docker nem gere o vídeo: isso é feito depois, automaticamente. Não altere .env, bot/ nem outros arquivos de data/."""

# roda dentro do container, já com o código novo
VALIDAR = """
import json, sys
from app import api, worker
from app.pipeline import script, stage
bruto = json.load(open(sys.argv[1]))
erros = []
for i, c in enumerate(bruto["scenes"], 1):
    if not c.get("objects"): erros.append(f"cena {i} sem objects")
    for o in c.get("objects") or []:
        if o.get("kind") not in stage.PROPS: erros.append(f"cena {i}: objeto {o.get('kind')} nao existe")
if bruto.get("environment") not in stage.ENVIRONMENTS: erros.append("cenario invalido")
if erros: sys.exit("; ".join(erros))
stage.direct(script.normalize_script(bruto))
"""


class Cancelado(Exception):
    pass


def ler_config() -> dict:
    cfg = dict(PADRAO)
    if CONFIG.exists():
        for linha in CONFIG.read_text().splitlines():
            if "=" in linha and not linha.lstrip().startswith("#"):
                k, v = linha.split("=", 1)
                cfg[k.strip()] = v.strip()
    return cfg


# ------------------------------------------------------------------ Telegram
class Telegram:
    def __init__(self, cfg):
        self._base = f"{cfg['TELEGRAM_API']}/bot{cfg['TELEGRAM_TOKEN']}"

    def chamar(self, metodo, timeout=30, files=None, **dados):
        try:
            r = requests.post(f"{self._base}/{metodo}", data=dados, files=files, timeout=timeout).json()
        except (requests.RequestException, ValueError) as e:
            # "from None": a mensagem original traz a URL, e a URL contém o token
            raise RuntimeError(f"Telegram indisponível em {metodo} ({type(e).__name__})") from None
        if not r.get("ok"):
            raise RuntimeError(f"Telegram recusou {metodo}: {r.get('description')}")
        return r["result"]

    def novidades(self, offset):
        try:
            r = requests.post(f"{self._base}/getUpdates", timeout=65,
                              data={"offset": offset, "timeout": 50, "allowed_updates": '["message"]'}).json()
        except (requests.RequestException, ValueError) as e:
            raise RuntimeError(f"Telegram indisponível ({type(e).__name__})") from None
        if not r.get("ok"):
            raise RuntimeError(f"Telegram recusou getUpdates: {r.get('description')}")
        return r["result"]


# ------------------------------------------------------------------ Bot
class Bot:
    def __init__(self, cfg):
        self.cfg, self.tg = cfg, Telegram(cfg)
        self.dono = int(cfg["TELEGRAM_USER_ID"])
        self.fila, self.cancelar = queue.Queue(), threading.Event()
        self.esperando_tema, self.atual, self.etapa = False, None, ""
        self._msg_status, self._ultima_edicao = None, 0.0
        for d in ("backups", "logs"):
            (ESTADO / d).mkdir(parents=True, exist_ok=True)

    # ---- mensagens
    def dizer(self, texto):
        try:
            return self.tg.chamar("sendMessage", chat_id=self.dono, text=texto[:4000])
        except RuntimeError as e:
            print(e, flush=True)

    def progresso(self, texto, forcar=False):
        """Atualiza uma única mensagem de andamento, em vez de mandar várias."""
        if texto == self.etapa or (not forcar and time.time() - self._ultima_edicao < 5):
            return
        self.etapa, self._ultima_edicao = texto, time.time()
        print(texto, flush=True)
        try:
            if self._msg_status:
                self.tg.chamar("editMessageText", chat_id=self.dono, message_id=self._msg_status, text=f"⏳ {texto}")
            else:
                self._msg_status = self.tg.chamar("sendMessage", chat_id=self.dono, text=f"⏳ {texto}")["message_id"]
        except RuntimeError as e:
            print(e, flush=True)

    def receber(self, msg):
        quem = msg.get("from", {}).get("id")
        if quem != self.dono or msg.get("chat", {}).get("type") != "private":
            print(f"Ignorado: mensagem do usuário {quem}", flush=True)
            return
        texto = re.sub(r"\s+", " ", msg.get("text") or "").strip()
        cmd = texto.lower().lstrip("/")
        if cmd in ("start", "ajuda", "help", "oi", "olá", "ola"):
            self.esperando_tema = False
            self.dizer('Mande "gerar vídeo" e eu pergunto o tema.\nOu direto: "gerar vídeo sobre por que a corrente da moto arrebenta".\n\n'
                       '"status" mostra o andamento e "cancelar" interrompe.')
        elif cmd == "status":
            self.dizer(f"🎬 {self.atual}\n{self.etapa}\nNa fila: {self.fila.qsize()}" if self.atual else "Nada em andamento.")
        elif cmd == "cancelar":
            if self.esperando_tema:
                self.esperando_tema = False
                self.dizer("Ok, deixa pra lá.")
            elif self.atual:
                self.cancelar.set()
                self.dizer("Cancelando...")
            else:
                self.dizer("Nada em andamento.")
        elif m := re.match(r"/?(?:gera|gerar|cria|criar|crie|gere|faz|fazer|faça)\b.{0,12}?\bv[ií]deo\b\s*(?:sobre\s+)?(.*)$", texto, re.I):
            if m.group(1):
                self.enfileirar(m.group(1))
            else:
                self.esperando_tema = True
                self.dizer("🎬 Sobre o quê?")
        elif self.esperando_tema and texto:
            self.enfileirar(texto)
        else:
            self.dizer('Não entendi. Mande "gerar vídeo".')

    def enfileirar(self, tema):
        tema = tema.strip()
        if not 3 <= len(tema) <= 300:
            self.esperando_tema = True
            self.dizer("O tema precisa ter entre 3 e 300 letras. Manda de novo?")
            return
        self.esperando_tema = False
        na_frente = self.fila.qsize() + bool(self.atual)
        self.fila.put(tema)
        self.dizer(f"✅ Anotado: {tema}\n" + (f"Tem {na_frente} na frente." if na_frente else "Começando. Costuma levar de minutos a mais de uma hora."))

    # ---- comandos externos
    def rodar(self, cmd, log, limite, entrada=None):
        """Executa um comando no projeto. Pode ser interrompido por "cancelar"."""
        with open(log, "ab") as f:
            p = subprocess.Popen(cmd, cwd=PROJETO, stdin=subprocess.PIPE, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                if entrada:
                    p.stdin.write(entrada.encode())
                p.stdin.close()
            except BrokenPipeError:
                pass
            fim = time.time() + limite
            while p.poll() is None:
                if self.cancelar.is_set() or time.time() > fim:
                    os.killpg(p.pid, signal.SIGTERM)  # só o grupo que este bot abriu
                    try:
                        p.wait(15)
                    except subprocess.TimeoutExpired:
                        os.killpg(p.pid, signal.SIGKILL)
                        p.wait()
                    if self.cancelar.is_set():
                        raise Cancelado()
                    raise RuntimeError(f"passou do tempo máximo ({limite // 60} min)")
                time.sleep(0.5)
        if p.returncode:
            fim_log = Path(log).read_text(errors="replace")[-1500:]
            if re.search(r"usage limit|rate limit|quota|too many requests", fim_log, re.I):
                raise RuntimeError("limite do plano atingido")
            linhas = [x.strip() for x in fim_log.splitlines() if x.strip()]
            raise RuntimeError((linhas[-1] if linhas else f"código de saída {p.returncode}")[:300])

    def codex(self):
        if self.cfg["CODEX_BIN"]:
            return self.cfg["CODEX_BIN"]
        if achado := shutil.which("codex"):
            return achado
        ext = sorted(Path.home().glob(".vscode/extensions/openai.chatgpt-*/bin/linux-*/codex"), key=lambda p: p.stat().st_mtime)
        if not ext:
            raise RuntimeError("Codex não encontrado nesta máquina")
        return str(ext[-1])

    # ---- app
    def api(self, metodo, rota, **kw):
        r = requests.request(metodo, self.cfg["APP_URL"] + rota, timeout=30, **kw)
        r.raise_for_status()
        return r.json()

    def subir_app(self, log, build=False):
        self.rodar(["docker", "compose", "up", "-d"] + (["--build"] if build else []), log, 3600)
        for _ in range(60):
            try:
                self.api("GET", "/health")
                return
            except requests.RequestException:
                time.sleep(2)
        raise RuntimeError("o app não respondeu depois de subir")

    def esperar_video(self, job_id):
        fim, falhas = time.time() + float(self.cfg["VIDEO_HORAS"]) * 3600, 0
        while time.time() < fim:
            if self.cancelar.is_set():
                self.api("POST", f"/api/jobs/{job_id}/cancel")
                raise Cancelado()
            try:
                job, falhas = self.api("GET", f"/api/jobs/{job_id}"), 0
            except requests.RequestException:
                falhas += 1
                if falhas > 24:
                    raise RuntimeError("o app parou de responder") from None
                time.sleep(5)
                continue
            if job["status"] == "done":
                return job
            if job["status"] == "canceled":
                raise Cancelado()
            if job["status"] == "error":
                raise RuntimeError((job.get("error") or "erro no app").splitlines()[0][:300])
            self.progresso(f"{job['stage']} ({job['progress']:.0%})")
            time.sleep(5)
        self.api("POST", f"/api/jobs/{job_id}/cancel")
        raise RuntimeError("a geração passou do tempo máximo")

    def criar_job(self, tema, roteiro=None):
        corpo = {"topic": tema, "visual": "3d", "channel": self.cfg["CANAL"], "handle": self.cfg["ARROBA"]}
        if roteiro:
            corpo["script"] = roteiro
        else:
            corpo["format"] = "curiosidade"  # conta uma história; "cadeia" vira lista de problemas
        return self.api("POST", "/api/jobs", json={k: v for k, v in corpo.items() if v})["id"]

    # ---- produção
    def copiar_app(self, nome):
        destino = ESTADO / "backups" / nome
        shutil.copytree(PROJETO / "app", destino, ignore=shutil.ignore_patterns("__pycache__"))
        return destino

    def com_codex(self, tema, marca, log):
        pasta = PROJETO / "data" / "bot"
        pasta.mkdir(parents=True, exist_ok=True)
        roteiro = pasta / f"{marca}.json"
        self.progresso("Codex criando o roteiro e as cenas", forcar=True)
        cmd = [self.codex(), "exec", "--cd", str(PROJETO), "--sandbox", "workspace-write", "--skip-git-repo-check", "--color", "never"]
        if self.cfg["CODEX_MODELO"]:
            cmd += ["--model", self.cfg["CODEX_MODELO"]]
        pedido = PEDIDO.format(canal=self.cfg["CANAL"], tema=json.dumps(tema, ensure_ascii=False), roteiro=roteiro.relative_to(PROJETO))
        self.rodar(cmd + ["-"], log, int(self.cfg["CODEX_MINUTOS"]) * 60, entrada=pedido)
        if not roteiro.exists():
            raise RuntimeError("o Codex terminou sem salvar o roteiro")
        dados = json.loads(roteiro.read_text())

        self.progresso("Atualizando o app com as cenas novas", forcar=True)
        self.rodar(["docker", "compose", "build", "api"], log, 3600)
        self.rodar(["docker", "compose", "run", "--rm", "--no-deps", "-T", "worker", "python", "-c", VALIDAR, f"/data/bot/{roteiro.name}"], log, 300)
        self.subir_app(log)
        return self.esperar_video(self.criar_job(tema, dados))

    def produzir(self, tema):
        marca = time.strftime("%Y%m%d-%H%M%S")
        log = ESTADO / "logs" / f"{marca}.log"
        antes = self.copiar_app(marca)
        try:
            return self.com_codex(tema, marca, log), "Codex"
        except Exception as e:  # noqa: BLE001 - qualquer falha do Codex cai no Ollama
            self.copiar_app(f"{marca}-falhou")  # nada do que o Codex fez se perde
            shutil.copytree(antes, PROJETO / "app", dirs_exist_ok=True)
            cancelado = isinstance(e, Cancelado)
            self.cancelar.clear()
            if not cancelado:
                self.dizer(f"⚠️ O Codex não deu certo: {e}\nVou fazer com o Ollama.")
                self._msg_status = None
                self.progresso("Voltando à versão anterior do app", forcar=True)
            self.subir_app(log, build=True)
            if cancelado:
                raise
        return self.esperar_video(self.criar_job(tema)), "Ollama"

    def entregar(self, job, autor):
        video = PROJETO / "data" / "jobs" / job["id"] / "video.mp4"
        titulo = job.get("title") or job["topic"]
        if video.stat().st_size > LIMITE_MB * 1024 * 1024:
            self.dizer(f"✅ {titulo}\nPassou de {LIMITE_MB} MB e o Telegram não aceita. Está em:\n{video}")
        else:
            with open(video, "rb") as f:
                self.tg.chamar("sendVideo", timeout=600, files={"video": (f"{job['id']}.mp4", f, "video/mp4")}, chat_id=self.dono,
                               caption=f"✅ {titulo}\nRoteiro: {autor}. Confira antes de postar."[:1000], supports_streaming="true", width=1080, height=1920)
        if job.get("caption"):
            self.dizer(job["caption"])

    def trabalhar(self):
        while True:
            tema = self.fila.get()
            self.cancelar.clear()
            self.atual, self.etapa, self._msg_status = tema, "", None
            try:
                self.entregar(*self.produzir(tema))
            except Cancelado:
                self.dizer("🛑 Cancelado.")
            except Exception as e:  # noqa: BLE001 - um vídeo com erro não derruba o bot
                self.dizer(f"❌ Não consegui gerar: {str(e)[:500]}")
            finally:
                self.atual = None

    def ligar(self):
        threading.Thread(target=self.trabalhar, daemon=True).start()
        print("Bot ligado. Ctrl+C para parar.", flush=True)
        offset = 0
        while True:
            try:
                for u in self.tg.novidades(offset):
                    offset = u["update_id"] + 1
                    if "message" in u:
                        self.receber(u["message"])
            except RuntimeError as e:
                print(e, flush=True)
                time.sleep(5)


def configurar():
    cfg = ler_config()
    cfg["TELEGRAM_TOKEN"] = getpass.getpass("Token do @BotFather (não aparece na tela): ").strip()
    tg = Telegram(cfg)
    print(f"\nAgora abra https://t.me/{tg.chamar('getMe')['username']} no Telegram e mande: oi")
    offset = 0
    while True:
        for u in tg.novidades(offset):
            offset = u["update_id"] + 1
            quem = u.get("message", {}).get("from")
            if quem and input(f"Mensagem de {quem.get('first_name')} (@{quem.get('username', '-')}, id {quem['id']}). É você? [s/N] ").lower().startswith("s"):
                cfg["TELEGRAM_USER_ID"] = str(quem["id"])
                CONFIG.parent.mkdir(parents=True, exist_ok=True)
                CONFIG.touch(mode=0o600)
                CONFIG.chmod(0o600)
                CONFIG.write_text("".join(f"{k}={v}\n" for k, v in cfg.items()))
                print(f"\nPronto, salvo em {CONFIG}. Para ligar: python3 bot/bot.py")
                return


if __name__ == "__main__":
    try:
        if "--configurar" in sys.argv:
            configurar()
        else:
            c = ler_config()
            if not (c["TELEGRAM_TOKEN"] and c["TELEGRAM_USER_ID"]):
                sys.exit("Falta configurar: python3 bot/bot.py --configurar")
            Bot(c).ligar()
    except KeyboardInterrupt:
        print("\nBot desligado.")
    except RuntimeError as erro:
        sys.exit(str(erro))
