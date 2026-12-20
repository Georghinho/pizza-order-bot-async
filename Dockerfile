FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt


COPY bot/ ./bot/

ENV PYTHONUNBUFFERED=1
ENV PIZZA_DB_PATH=/data/orders.sqlite3

CMD ["python", "-m", "bot"]
