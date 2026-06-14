FROM python:3.12-slim

WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000
# On the host, set OLLAMA_BASE_URL=http://host.docker.internal:11434 so the
# container can reach the host's Ollama.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
