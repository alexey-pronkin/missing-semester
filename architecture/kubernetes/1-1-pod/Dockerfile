FROM python:3.13-alpine

# Логи сразу в stdout без буферизации, без .pyc в образе
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY app.py .

# Непривилегированный пользователь с числовым UID (нужно для runAsNonRoot в Kubernetes)
RUN adduser -D -H -u 10001 app
USER 10001

ENTRYPOINT ["python3", "app.py"]
