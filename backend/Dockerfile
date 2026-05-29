ARG PYTHON_BASE_IMAGE=python:3.12-slim
FROM ${PYTHON_BASE_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATA_DIR=/app/data \
    STORAGE_DIR=/app/storage \
    PORT=8000 \
    RELOAD=false

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libportaudio2 \
        libsndfile1 \
        alsa-utils \
        pulseaudio-utils \
        udev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

COPY app ./app
COPY run.py ./run.py

RUN mkdir -p /app/data /app/storage/audio /app/storage/logs /app/storage/reports

EXPOSE 8000

CMD ["python", "run.py"]
