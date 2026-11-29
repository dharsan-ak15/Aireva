FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN groupadd --system aireva \
    && useradd --system --gid aireva --home-dir /app aireva \
    && mkdir -p /app/data/profiles \
    && chown -R aireva:aireva /app

USER aireva

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
