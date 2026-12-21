FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

COPY requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt

COPY server.py web_server.py game.py card.py card_pile.py player.py ./
COPY web ./web
COPY images ./images

EXPOSE 8000

CMD ["python", "web_server.py"]
