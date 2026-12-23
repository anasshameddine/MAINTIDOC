# Image de l'application MaintiDoc : interface web, serveur MCP, bots.
# Ollama reste sur Windows (carte graphique) ; les donnees et les modeles sont montes, jamais copies.

# ---------- 1. Installation des bibliotheques ----------
FROM python:3.12-slim AS build
RUN pip install --no-cache-dir uv
WORKDIR /build
COPY pyproject.toml uv.lock ./
# Versions exactes de uv.lock. Torch est installe en version processeur :
# la version Linux par defaut ajoute plusieurs Go de bibliotheques NVIDIA inutiles ici.
RUN uv export --frozen --no-dev --no-emit-project --prune torch -o requirements.txt > /dev/null \
 && echo "torch==$(python -c "import tomllib; print(next(p['version'] for p in tomllib.load(open('uv.lock','rb'))['package'] if p['name']=='torch'))")" >> requirements.txt \
 && uv venv /opt/venv \
 && uv pip install --python /opt/venv/bin/python --torch-backend cpu --no-cache -r requirements.txt

# ---------- 2. Image finale ----------
FROM python:3.12-slim
RUN useradd --create-home --uid 1000 maintidoc
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY assets ./assets
COPY src ./src
RUN mkdir -p data qdrant_storage /models/huggingface && chown -R maintidoc /app /models
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/models/huggingface \
    MAINTIDOC_HOST=0.0.0.0 \
    OLLAMA_HOST=http://host.docker.internal:11434
USER maintidoc
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/', timeout=4)"]
CMD ["python", "-m", "maintidoc_anass.run_all"]
