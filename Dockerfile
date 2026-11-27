FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY pilot0 ./pilot0
RUN useradd --system --create-home pilot && mkdir /data && chown pilot /data
USER pilot
ENV PYTHONUNBUFFERED=1 ANX_DB_PATH=/data/anx.sqlite3 ACP_DB_PATH=/data/acp.sqlite3
CMD ["python", "-m", "uvicorn", "pilot0.anx:app", "--host", "0.0.0.0", "--port", "8000"]
