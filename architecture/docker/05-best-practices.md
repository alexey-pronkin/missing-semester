# Хороший Dockerfile: кеш, размер, безопасность, сигналы

Собрать образ просто, собрать хороший — набор привычек: правильный порядок слоёв, multi-stage сборка, `.dockerignore`, запуск не от root, healthcheck и корректный PID 1. Всё ниже проверено на рабочем примере [examples/multistage_go](examples/multistage_go/).

Проверял на Docker 29.8.2 (OrbStack, linux/arm64), BuildKit по умолчанию.

## Порядок слоёв и кеш

BuildKit кеширует каждый шаг. Если инструкция и её входные данные (для `COPY` — содержимое файлов) не изменились, слой берётся из кеша. Но как только один шаг пересобран, **все последующие** тоже пересобираются.

Отсюда правило: сначала то, что меняется редко (системные пакеты, зависимости), в конце то, что меняется часто (код).

```dockerfile
# Плохо: любое изменение кода инвалидирует слой COPY, и pip install идёт заново
COPY . .
RUN pip install -r requirements.txt
```

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# 1. Зависимости меняются редко — отдельный слой, который кешируется
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

# 2. Код меняется часто — копирую последним
COPY . .

# 3. Непривилегированный пользователь
RUN useradd --system --uid 10001 --no-create-home app
USER app

CMD ["python", "-m", "app"]
```

Проверил: после правки кода в `app/` шаг `pip install` помечен `CACHED`, пересобираются только `COPY . .` и последующие слои.

Ещё приёмы:

- `apt-get update` и `apt-get install` в одном `RUN`, иначе закешированный `update` со старым индексом приведёт к `404` при установке;
- в том же `RUN` чищу за собой: `rm -rf /var/lib/apt/lists/*`;
- версии базового образа фиксирую (`python:3.13-slim`, а не `python`), иначе кеш и поведение «плывут».

## BuildKit cache mounts

`RUN --mount=type=cache,target=<путь>` монтирует на время шага постоянный кеш сборщика. Он **не попадает в образ** и переживает пересборку слоя: если `requirements.txt` изменился, pip всё равно не скачивает заново то, что уже скачивал.

| Инструмент | Путь кеша |
|---|---|
| pip | `/root/.cache/pip` |
| uv | `/root/.cache/uv` |
| Go | `/go/pkg/mod` и `/root/.cache/go-build` |
| npm | `/root/.npm` |
| apt | `/var/cache/apt` и `/var/lib/apt` (нужно `sharing=locked` и отключить `docker-clean`) |
| cargo | `/usr/local/cargo/registry` и `target` |

> **Ловушка.** С cache mount не нужен `pip install --no-cache-dir`: он отключает тот самый кеш. `--no-cache-dir` уместен без cache mount, чтобы кеш pip не остался в слое.

Для секретов при сборке (токен приватного реестра пакетов) — `RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci` и `docker build --secret id=npmrc,src=$HOME/.npmrc .`: секрет не остаётся ни в слоях, ни в истории.

## Multi-stage сборка

Сборочные инструменты (компилятор, заголовки, dev-зависимости) не нужны в рантайме. Multi-stage позволяет собрать в одной стадии и скопировать результат в чистую:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.27-alpine AS build
WORKDIR /src
COPY go.mod ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/server .

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/server /server
USER nonroot:nonroot
ENTRYPOINT ["/server"]
```

Полная версия с `HEALTHCHECK` и альтернативной стадией `scratch` — в [examples/multistage_go/Dockerfile](examples/multistage_go/Dockerfile). Результат на моей машине:

| Образ | Размер |
|---|---|
| стадия `build` (golang:1.27-alpine + исходники) | 254 MB |
| финальный на `distroless/static-debian12:nonroot` | 8.08 MB |
| финальный на `scratch` | 5.96 MB |

Полезное:

- `docker build --target build .` собирает только до нужной стадии (например, для тестов в CI);
- BuildKit строит только стадии, от которых зависит целевая, и независимые стадии собирает параллельно;
- `COPY --from=<образ>` работает и с внешним образом: `COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv`.

## .dockerignore

Всё из контекста сборки отправляется сборщику. Без `.dockerignore` туда уходят `.git`, `node_modules`, `.venv`, локальные `.env` с секретами, а `COPY . .` инвалидирует кеш при любом изменении в них.

```text
.git
.venv
node_modules
__pycache__/
*.pyc
.env
Dockerfile
compose.yaml
```

Для маленьких проектов удобнее белый список, как в примере:

```text
**
!go.mod
!go.sum
!*.go
*_test.go
```

> **Ловушка.** `.dockerignore` ищется в корне **контекста**, а не рядом с Dockerfile. Исключение: файл `<имя>.Dockerfile.dockerignore` рядом с `<имя>.Dockerfile` (BuildKit).

## Не root

По умолчанию процесс в контейнере работает от root. Ядро общее с хостом, поэтому уязвимость в приложении плюс ошибка конфигурации (смонтированный сокет, `--privileged`, лишние capabilities) превращаются в root на хосте.

```dockerfile
# Debian/Ubuntu
RUN useradd --system --uid 10001 --no-create-home app
# Alpine
RUN addgroup -S app && adduser -S -G app -u 10001 app

USER app
```

- UID задаю числом и больше 10000: так он не совпадёт с пользователем хоста, а Kubernetes с `runAsNonRoot: true` проверяет именно числовой UID;
- в distroless есть готовый пользователь `nonroot` (UID 65532), в `scratch` пользователей нет, только `USER 65532:65532`;
- файлы, которые приложение должно менять, копирую с `COPY --chown=app:app`;
- порты ниже 1024 без root недоступны, поэтому слушаю `8080`, а не `80`.

## HEALTHCHECK

`HEALTHCHECK` — команда, которую Docker периодически выполняет внутри контейнера. Код выхода `0` — здоров, `1` — нет. Статус виден в `docker ps` и `docker inspect`, его ждёт `docker compose up --wait` и `depends_on: condition: service_healthy`.

```dockerfile
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD ["/server", "-healthcheck"]
```

```bash
docker inspect --format '{{.State.Health.Status}}' <контейнер>   # starting | healthy | unhealthy
```

> **Ловушка.** `HEALTHCHECK CMD curl -f http://localhost/` не работает в `slim`, `distroless` и `scratch`: там нет curl, а в последних двух и shell. Варианты: подкоманда проверки в самом бинарнике (как в примере), маленький статический бинарник или `python -c "import urllib.request; ..."` в Python-образах.

> **Ловушка.** Docker сам по себе не перезапускает `unhealthy` контейнер, он только меняет статус. Kubernetes `HEALTHCHECK` вообще игнорирует: там свои [liveness, readiness и startup-пробы](../kubernetes/2-2-resources-probes-hpa/README.md).

## PID 1, сигналы и tini

`docker stop` посылает PID 1 сигнал SIGTERM и через 10 секунд (`-t`) — SIGKILL. У PID 1 в Linux особый статус: ядро **не применяет действие по умолчанию** для сигналов, на которые у него нет обработчика. Процесс, который вне контейнера умер бы от SIGTERM, в роли PID 1 его просто игнорирует.

Второй момент — shell-форма: `CMD python app.py` запускает `/bin/sh -c "python app.py"`, PID 1 становится `sh`, и сигнал до приложения не доходит.

Замер: `python:3.13-slim`, процесс `time.sleep(100)` без обработчиков сигналов, `docker stop -t 5`:

| Вариант | PID 1 | Время остановки |
|---|---|---|
| `CMD ["python", "-c", "..."]` | `python` | 5 с (SIGKILL по таймауту) |
| `CMD ["python", ...]` + `docker run --init` | `/sbin/docker-init` (tini) → `python` | 0 с |
| `CMD python -c "..."` (shell-форма, одна команда) | `/bin/sh -c python ...` | 5 с |
| `CMD python -c "..."; echo done` | `/bin/sh -c ...` | 6 с |
| shell-форма + `--init` | `docker-init` → `sh` | 0 с |

Неожиданная третья строка: в `python:3.13-slim` `dash` не заменил себя процессом python (`exec`), и PID 1 остался `sh`. Поэтому на то, что shell сам сделает `exec`, не полагаюсь.

Что из этого следует:

1. `CMD` и `ENTRYPOINT` пишу в exec-форме.
2. Приложение обрабатывает SIGTERM и корректно завершается: Go — `signal.NotifyContext` + `srv.Shutdown` (контейнер из примера останавливается за доли секунды), Python — `signal.signal(signal.SIGTERM, ...)`, uvicorn/gunicorn делают это сами.
3. Если приложение порождает дочерние процессы или я не контролирую его код — нужен init: `docker run --init`, `init: true` в compose или tini в образе. Init пробрасывает сигналы и собирает зомби-процессы.

```dockerfile
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends tini \
    && rm -rf /var/lib/apt/lists/*
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python", "app.py"]
```

Если нужен shell-скрипт перед запуском (миграции, подстановка конфигов), завершаю его через `exec "$@"`, чтобы приложение заменило shell и стало PID 1:

```bash
#!/bin/sh
set -e
python manage.py migrate
exec "$@"
```

## Размер образа: базовые образы

Замер на linux/arm64, `docker images`, 2026-12-05:

| Образ | Размер | libc | Что внутри |
|---|---|---|---|
| `python:3.13` | 1.13 GB | glibc 2.41 | Debian со сборочными инструментами (gcc, заголовки) |
| `python:3.13-slim` | 144 MB | glibc 2.41 | Минимальный Debian + Python |
| `python:3.13-alpine` | 49.3 MB | musl | Alpine + Python |
| `gcr.io/distroless/python3-debian12` | 65.5 MB | glibc 2.36 | Python без shell и пакетного менеджера, **Python 3.11.2** |
| `gcr.io/distroless/static-debian12:nonroot` | 2.11 MB | нет | Для статических бинарников (Go, Rust с musl) |

Как выбираю для Python:

- **`slim`** — разумный выбор по умолчанию: glibc, бинарные wheels с PyPI ставятся как есть.
- **Полный `python:3.13`** — только как стадия сборки, если нужно компилировать C-расширения.
- **`alpine`** — меньше, но использует musl вместо glibc. Wheel-ы `manylinux` под него не подходят, нужны `musllinux`; если их нет, pip компилирует пакет из исходников, и сборка становится долгой и требует компилятора. Плюс отличия musl в DNS-резолвере, локалях и аллокаторе памяти. ⚠️ не проверено мной: заявления о более медленной работе Python на musl (см. источники) я не замерял.
- **distroless** — минимальная поверхность атаки, но Python в нём системный из Debian (в `debian12` — 3.11), а без shell неудобно отлаживать. Отлаживаю через тег `:debug` (в нём есть busybox) или `kubectl debug` с эфемерным контейнером.

Для Go и Rust: статический бинарник + `distroless/static` или `scratch`, см. пример выше.

> **Ловушка.** Маленький образ не равен безопасному: важнее, чтобы базовый образ регулярно обновлялся, а сканер (`docker scout cves`, Trivy, Grype) не находил в нём известных уязвимостей.

## Чек-лист

- [ ] Базовый образ с зафиксированной версией, по возможности `slim`/distroless.
- [ ] Зависимости копирую и ставлю до кода; cache mounts для менеджера пакетов.
- [ ] Multi-stage, если есть шаг сборки.
- [ ] `.dockerignore` (как минимум `.git`, `.env`, виртуальные окружения).
- [ ] `USER` с числовым UID, не root.
- [ ] `CMD`/`ENTRYPOINT` в exec-форме; приложение обрабатывает SIGTERM или есть init.
- [ ] `HEALTHCHECK` (для Docker/compose) или пробы (для Kubernetes).
- [ ] Никаких секретов в `ENV`, `ARG` и слоях; для сборки — `--mount=type=secret`.

## Источники
- [Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/)
- [Build secrets](https://docs.docker.com/build/building/secrets/)
- [.dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files)
- [HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck)
- [tini](https://github.com/krallin/tini)
- [Distroless images](https://github.com/GoogleContainerTools/distroless)
- [Using Alpine can make Python Docker builds 50× slower (pythonspeed)](https://pythonspeed.com/articles/alpine-docker-python/)
