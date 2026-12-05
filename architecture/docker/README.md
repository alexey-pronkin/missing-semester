# Docker

Заметки по Docker: от модели «образ — слои — контейнер» до хорошего Dockerfile и Compose. Основа — курс по Docker, дополненная тем, что я проверил руками.

## Заметки

| Файл | О чём |
|---|---|
| [01-basics.md](01-basics.md) | Образ и контейнер, namespaces и cgroups, слои и union FS, реестр, теги и дайджесты |
| [02-images-containers.md](02-images-containers.md) | Шпаргалка по командам: образы и контейнеры |
| [03-dockerfile.md](03-dockerfile.md) | Инструкции Dockerfile, `CMD` и `ENTRYPOINT`, `ADD` и `COPY`, сборка, публикация в Docker Hub |
| [04-volumes.md](04-volumes.md) | Volumes, bind mounts, tmpfs, проброс `docker.sock` и его опасность |
| [05-best-practices.md](05-best-practices.md) | Порядок слоёв и кеш, cache mounts, multi-stage, `.dockerignore`, non-root, `HEALTHCHECK`, PID 1 и tini, размеры базовых образов |
| [06-compose.md](06-compose.md) | Docker Compose: `compose.yaml`, healthcheck и `depends_on`, команды |
| [examples/multistage_go](examples/multistage_go/) | Go HTTP-сервер: multi-stage сборка в distroless/scratch, healthcheck, graceful shutdown, тесты |

Смежное: [Kubernetes](../kubernetes/README.md).

## Словарь

| Термин | Коротко |
|---|---|
| **Образ (image)** | Неизменяемый набор слоёв ФС + конфиг запуска |
| **Контейнер** | Изолированный процесс, запущенный из образа, со своим слоем для записи |
| **Слой (layer)** | Разница ФС после одной инструкции `RUN`/`COPY`/`ADD` |
| **Реестр (registry)** | Хранилище образов: Docker Hub, ghcr.io, Harbor |
| **Тег / дайджест** | Изменяемое имя версии / неизменяемый `sha256` содержимого |
| **Контекст сборки** | Директория, которая отправляется сборщику в `docker build <путь>` |
| **BuildKit** | Сборщик Docker по умолчанию: параллельные стадии, cache и secret mounts |
| **Volume** | Хранилище данных, которым управляет Docker и которое переживает контейнер |
| **Compose** | Описание многоконтейнерного приложения в YAML |
