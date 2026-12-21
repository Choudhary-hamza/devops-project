FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
ARG VERSION=dev
ENV APP_VERSION=$VERSION PYTHONUNBUFFERED=1
USER nobody
EXPOSE 5000
# one process (metrics live in its memory), several threads for I/O
CMD ["gunicorn", "-b", "0.0.0.0:5000", "-w", "1", "--threads", "8", "app:create_app()"]
