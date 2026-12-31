FROM python:3.12-slim

RUN useradd -m -u 1000 user
WORKDIR /app

RUN pip install --no-cache-dir numpy onnxruntime tokenizers

COPY --chown=user:user . /app
RUN python model_files.py && chown -R user:user /app/.models

USER user

ENV HOST=0.0.0.0 \
    PORT=7860 \
    WA_RECEIVE=0 \
    RELAY_EDITION=5.0 \
    RELAY_PUBLIC_DEMO=1 \
    PYTHONUNBUFFERED=1

EXPOSE 7860

CMD ["python", "server.py"]
