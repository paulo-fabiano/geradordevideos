FROM python:3.11-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core fontconfig chromium hunspell hunspell-pt-br \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Geração de imagens local (Stable Diffusion). Desligue com --build-arg WITH_LOCAL_IMAGES=false
# para uma imagem bem menor (aí use IMAGE_PROVIDER=pollinations ou procedural).
ARG WITH_LOCAL_IMAGES=true
# CPU por padrão. Para NVIDIA: --build-arg TORCH_INDEX=https://download.pytorch.org/whl/cu121
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu

COPY requirements.txt requirements-sd.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN if [ "$WITH_LOCAL_IMAGES" = "true" ]; then \
      pip install --no-cache-dir torch==2.5.1 --index-url "$TORCH_INDEX" \
      && pip install --no-cache-dir -r requirements-sd.txt ; \
    fi

# Blender como biblioteca (bpy), isolado num venv próprio. Desligue com --build-arg WITH_BLENDER=false
ARG WITH_BLENDER=true
RUN if [ "$WITH_BLENDER" = "true" ]; then \
      apt-get update && apt-get install -y --no-install-recommends libxrender1 libxi6 libxkbcommon0 libxxf86vm1 libxfixes3 libsm6 libgl1 libegl1 \
      && rm -rf /var/lib/apt/lists/* && python -m venv /opt/blender \
      && /opt/blender/bin/pip install --no-cache-dir bpy==4.5.3 --extra-index-url https://download.blender.org/pypi/ ; \
    fi

# Motor 3D (Three.js, licença MIT), versão fixa
ADD https://registry.npmjs.org/three/-/three-0.170.0.tgz /tmp/three.tgz
RUN mkdir -p /app/vendor && tar -xzf /tmp/three.tgz -C /app/vendor --strip-components=2 package/build/three.module.min.js && rm /tmp/three.tgz

COPY app ./app
COPY assets ./assets

ENV DATA_DIR=/data \
    ASSETS_DIR=/app/assets \
    HF_HOME=/data/models/hf \
    PYTHONUNBUFFERED=1

EXPOSE 8000
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]
