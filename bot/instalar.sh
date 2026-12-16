#!/usr/bin/env bash
# Instala o app e o bot num servidor Linux. Rode dentro do servidor:  bash bot/instalar.sh
# Pode rodar de novo quantas vezes quiser: ele pula o que já está pronto.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:$HOME/.codex/bin:$PATH"
CONFIG="$HOME/.config/fabrica-bot.env"

passo() { printf '\n==> %s\n' "$*"; }
falta() { printf '\nFALTA: %s\n\nResolva com:\n  %s\n\nDepois rode este script de novo.\n' "$1" "$2" >&2; exit 1; }

# comandos de instalação conforme o sistema
if command -v dnf >/dev/null; then
  ADMIN=wheel; INSTALA="sudo dnf -y install"
  DOCKER="sudo dnf -y install dnf-plugins-core && sudo dnf config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo && sudo dnf -y install docker-ce docker-ce-cli containerd.io docker-compose-plugin && sudo systemctl enable --now docker"
else
  ADMIN=sudo; INSTALA="sudo apt-get install -y"
  DOCKER="curl -fsSL https://get.docker.com | sudo sh"
fi

passo "Conferindo o servidor"
[ "$(id -u)" -ne 0 ] || falta "um usuário comum (não rode como root)" "useradd -m -s /bin/bash magnata; usermod -aG $ADMIN magnata; passwd magnata; su - magnata   # e baixe o projeto de novo, na pasta dele"
command -v docker >/dev/null || falta "Docker" "$DOCKER && sudo usermod -aG docker $USER   # depois saia do usuário e entre de novo"
docker info >/dev/null 2>&1 || falta "permissão para usar o Docker" "sudo systemctl enable --now docker && sudo usermod -aG docker $USER   # depois saia do usuário e entre de novo"
docker compose version >/dev/null 2>&1 || falta "Docker Compose" "$INSTALA docker-compose-plugin"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null || falta "Python 3.8 ou mais novo" "$INSTALA python3"
python3 -c 'import requests' 2>/dev/null || falta "biblioteca requests do Python" "$INSTALA python3-requests"
command -v codex >/dev/null || falta "Codex" "curl -fsSL https://chatgpt.com/codex/install.sh | sh"
echo "$(nproc) núcleos, $(free -g | awk '/^Mem/{print $2}') GB de RAM, $(df -BG --output=avail . | tail -1 | tr -d ' G') GB livres no disco (recomendado: 12 / 16 / 40)"

passo "Conectando o Codex"
codex login status >/dev/null 2>&1 || codex login --device-auth

passo "Subindo o app, acessível só de dentro do servidor (a primeira vez demora)"
[ -f .env ] || cp .env.example .env
if grep -q '^PORT=' .env; then sed -i 's/^PORT=.*/PORT=127.0.0.1:8000/' .env; else printf '\nPORT=127.0.0.1:8000\n' >> .env; fi
docker compose up -d --build
for i in $(seq 60); do
  curl -fs http://localhost:8000/health >/dev/null 2>&1 && break
  [ "$i" -lt 60 ] || { echo "O app não respondeu. Veja: docker compose logs api worker" >&2; exit 1; }
  sleep 3
done
echo "App no ar."

passo "Testando o Codex"
mkdir -p data/bot
rm -f data/bot/teste.txt
if timeout 300 codex exec --sandbox workspace-write --skip-git-repo-check --color never \
     "Crie o arquivo data/bot/teste.txt contendo apenas: ok. Não faça mais nada." </dev/null >/tmp/codex-teste-$$.log 2>&1 && [ -f data/bot/teste.txt ]; then
  echo "Codex funcionando."
else
  echo "AVISO: o Codex não conseguiu criar um arquivo. Os vídeos sairão pelo Ollama até isso ser resolvido."
  echo "Detalhes em /tmp/codex-teste-$$.log"
fi
rm -f data/bot/teste.txt

passo "Configurando o bot do Telegram"
grep -q '^TELEGRAM_USER_ID=.' "$CONFIG" 2>/dev/null || python3 bot/bot.py --configurar
grep -q '^TELEGRAM_USER_ID=.' "$CONFIG" || { echo "O bot não foi configurado." >&2; exit 1; }
sed -i '/^CODEX_BIN=/d' "$CONFIG"
echo "CODEX_BIN=$(command -v codex)" >> "$CONFIG"

passo "Criando o serviço, para o bot ligar sozinho (pode pedir sua senha)"
sudo tee /etc/systemd/system/fabrica-bot.service >/dev/null <<UNIT
[Unit]
Description=Bot do Telegram da Fabrica de Shorts
After=network-online.target docker.service
Wants=network-online.target

[Service]
User=$(id -un)
WorkingDirectory=$PWD
Environment="PATH=$PATH"
ExecStart=$(command -v python3) -u bot/bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable fabrica-bot
sudo systemctl restart fabrica-bot
sleep 3
systemctl is-active --quiet fabrica-bot || { echo "O bot não ligou. Veja: journalctl -u fabrica-bot -n 50" >&2; exit 1; }

printf '\nPronto! Mande "gerar vídeo" para o seu bot no Telegram.\n'
printf 'Ver o que ele está fazendo:  journalctl -u fabrica-bot -f\nReiniciar:                   sudo systemctl restart fabrica-bot\n'
