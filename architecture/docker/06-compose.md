# Docker Compose: несколько контейнеров одной командой

Compose описывает в одном YAML-файле сервисы, сети и тома приложения и поднимает их командой `docker compose up`. Это стандартный способ запустить локально приложение вместе с базой, кешем и очередью.

Проверял на Docker Compose v5.5.0. Compose v2+ — плагин `docker compose` (через пробел); старый `docker-compose` на Python больше не развивается.

## Файл compose.yaml

Каноническое имя — `compose.yaml` (`docker-compose.yml` тоже понимается). Поле `version:` устарело и игнорируется.

```yaml
services:
  app:
    build: .                      # собрать из Dockerfile в текущей директории
    ports:
      - "8000:8000"               # хост:контейнер
    environment:
      DATABASE_URL: postgresql://app:secret@db:5432/app
    depends_on:
      db:
        condition: service_healthy  # ждать healthcheck, а не просто старта
    restart: unless-stopped

  db:
    image: postgres:17
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: secret
      POSTGRES_DB: app
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pgdata:
```

Что здесь важно:

- сервисы находятся друг друга **по имени сервиса**: Compose создаёт общую сеть со встроенным DNS, поэтому в `DATABASE_URL` указан хост `db`, а не `localhost`;
- `depends_on` без `condition` ждёт только запуска контейнера, а не готовности базы;
- именованный том `pgdata` переживает `docker compose down`, но не `down -v`.

> **Ловушка.** `localhost` внутри контейнера — это сам контейнер. Для обращения к соседнему сервису нужно имя сервиса, а к хосту — `host.docker.internal` (на Linux — с `extra_hosts: ["host.docker.internal:host-gateway"]`).

> **Ловушка.** Пароли в `compose.yaml` попадают в git. Для локальной разработки выношу их в `.env` (Compose читает его автоматически и подставляет `${VAR}`), а `.env` добавляю в `.gitignore`.

## Команды

| Команда | Что делает |
|---|---|
| `docker compose up -d` | Собрать (если нужно) и запустить всё в фоне |
| `docker compose up -d --build` | Принудительно пересобрать образы |
| `docker compose up -d --wait` | Дождаться, пока сервисы станут `healthy` |
| `docker compose ps` | Статус сервисов |
| `docker compose logs -f app` | Логи сервиса |
| `docker compose exec app sh` | Shell в работающем сервисе |
| `docker compose run --rm app pytest` | Разовая команда в новом контейнере сервиса |
| `docker compose down` | Остановить и удалить контейнеры и сеть |
| `docker compose down -v` | То же плюс удалить тома (данные пропадут) |
| `docker compose config` | Показать итоговую конфигурацию после подстановки переменных |
| `docker compose watch` | Синхронизировать код в контейнер при изменениях (секция `develop.watch`) |

Минимальный рабочий пример с healthcheck — [examples/multistage_go/compose.yaml](examples/multistage_go/compose.yaml): `docker compose up -d --wait` дождался статуса `healthy`.

## Compose и Kubernetes

Compose удобен для одной машины: разработка, тесты, небольшие стенды. Для кластера с самовосстановлением, масштабированием и rolling update нужен оркестратор — см. [Kubernetes](../kubernetes/README.md). Соответствие примерно такое:

| Compose | Kubernetes |
|---|---|
| `service` | Deployment + Service |
| `ports` | Service (NodePort/LoadBalancer) или Ingress |
| `environment` | `env`, ConfigMap, Secret |
| `volumes` | PersistentVolumeClaim |
| `healthcheck` | liveness/readiness/startup-пробы |
| `depends_on` | нет прямого аналога: приложение должно переживать недоступность зависимостей |

## Источники
- [Docker Compose overview](https://docs.docker.com/compose/)
- [Compose file reference](https://docs.docker.com/reference/compose-file/)
- [Control startup order](https://docs.docker.com/compose/how-tos/startup-order/)
