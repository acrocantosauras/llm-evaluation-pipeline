FROM python:3.11.11-slim-bookworm

WORKDIR /app

COPY requirements.txt constraints.txt ./
# CPU-only torch first (the default Linux wheel bundles ~2.5 GB of CUDA libs
# that this service never uses); requirements.txt then sees torch as satisfied.
# constraints.txt pins every package to known-good versions (reproducible builds).
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch -c constraints.txt --extra-index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r requirements.txt -c constraints.txt

COPY . .

# Create non-root user
RUN useradd --create-home appuser

# Persist the HuggingFace/torch model cache under the user's home so a mounted
# volume (see docker-compose.prod.yml) survives container recreation and models
# are not re-downloaded on every restart.
ENV HF_HOME=/home/appuser/.cache/huggingface
RUN mkdir -p /home/appuser/.cache/huggingface && chown -R appuser:appuser /home/appuser/.cache

USER appuser

EXPOSE 8000

# Default command — override in docker-compose
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
