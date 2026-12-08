FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY ara27 ./ara27
RUN pip install --no-cache-dir .
EXPOSE 8000
CMD ["uvicorn", "ara27.app:app", "--host", "0.0.0.0", "--port", "8000"]
