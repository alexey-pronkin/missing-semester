# multistage_go

Крошечный HTTP-сервер на Go и multi-stage Dockerfile: в стадии `build` собираю статический бинарник, в финальный образ копирую только его. Финальных стадий две: `runtime-distroless` (по умолчанию) и `runtime-scratch`.

Что показывает пример:

- multi-stage сборку и выбор стадии через `--target`;
- порядок слоёв для кеша: сначала `go.mod`, потом код;
- BuildKit cache mounts (`RUN --mount=type=cache`) для модулей и кеша сборки Go;
- `.dockerignore` в режиме «запрещено всё, кроме…»;
- запуск не от root (`USER nonroot`);
- `HEALTHCHECK` в образе без shell и curl: бинарник умеет проверять себя сам (`-healthcheck`);
- корректную обработку SIGTERM (`signal.NotifyContext` + `srv.Shutdown`).

## Запуск

```bash
go test ./...                                     # тесты обработчиков
docker build -t multistage-go:distroless .        # финальный образ на distroless
docker build --target runtime-scratch -t multistage-go:scratch .
docker run --rm -p 8080:8080 multistage-go:distroless
curl localhost:8080/hello/docker                  # Hello, docker!
docker compose up -d --wait && docker compose down  # то же через compose.yaml
```

## Размеры образов

Проверял 2026-12-05: Docker 29.8.2 (OrbStack), linux/arm64, `golang:1.27-alpine`. Размер из `docker images`.

| Образ | Размер |
|---|---|
| `multistage-go:build` (стадия сборки с тулчейном) | 254 MB |
| `multistage-go:distroless` (`gcr.io/distroless/static-debian12:nonroot`) | 8.08 MB |
| `multistage-go:scratch` | 5.96 MB |

Разница между distroless и scratch (около 2 MB) — это CA-сертификаты, tzdata, `/etc/passwd` с пользователем `nonroot`. Без CA-сертификатов в scratch не работают исходящие HTTPS-запросы, поэтому по умолчанию беру distroless.

Также проверил: `docker inspect` показывает статус `healthy` и пользователя `nonroot:nonroot`, `docker stop` завершает контейнер за доли секунды (SIGTERM обработан, десятисекундный таймаут не ждём).

Подробности — в заметке [05-best-practices.md](../../05-best-practices.md).
