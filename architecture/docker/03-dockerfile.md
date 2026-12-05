# Dockerfile: инструкции, сборка и публикация

Dockerfile — рецепт сборки образа: базовый образ, команды и метаданные запуска. Здесь основные инструкции, разница `CMD`/`ENTRYPOINT` и `ADD`/`COPY`, сборка и публикация в Docker Hub. Как писать Dockerfile хорошо, разбираю в [05-best-practices.md](05-best-practices.md).

## Инструкции

| Инструкция | Что делает | Создаёт слой |
|---|---|---|
| `FROM` | Базовый образ, с которого начинается сборка (или стадия) | — |
| `RUN` | Выполнить команду при сборке | да |
| `COPY` | Скопировать файлы из контекста сборки (или из другой стадии: `--from`) | да |
| `ADD` | Как `COPY`, плюс распаковка локальных архивов и скачивание по URL | да |
| `WORKDIR` | Рабочая директория для следующих инструкций и для запуска | — |
| `ENV` | Переменная окружения при сборке и в контейнере | — |
| `ARG` | Переменная только на время сборки (`--build-arg`) | — |
| `USER` | Пользователь для следующих `RUN` и для запуска | — |
| `EXPOSE` | Документирует порт; сам ничего не публикует, для этого `-p` | — |
| `VOLUME` | Объявляет точку монтирования тома | — |
| `HEALTHCHECK` | Команда проверки здоровья контейнера | — |
| `ENTRYPOINT` | Исполняемый файл, который запускается всегда | — |
| `CMD` | Аргументы по умолчанию (или команда, если нет `ENTRYPOINT`) | — |

Минимальный пример:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY app.py .
CMD ["python", "app.py"]
```

## CMD и ENTRYPOINT

Обе инструкции задают, что запустится в контейнере, но роли у них разные:

- `ENTRYPOINT` — *что* запускать. Переопределяется только флагом `docker run --entrypoint`.
- `CMD` — *с какими аргументами* по умолчанию. Всё, что написано после имени образа в `docker run <образ> ...`, заменяет `CMD`.

У каждой инструкции две формы:

- **exec-форма** `["python", "app.py"]` — процесс запускается напрямую и становится PID 1;
- **shell-форма** `python app.py` — запускается `/bin/sh -c "python app.py"`, PID 1 становится shell.

Как они комбинируются (таблица из документации Docker):

| | Нет `ENTRYPOINT` | `ENTRYPOINT exec_entry p1_entry` | `ENTRYPOINT ["exec_entry", "p1_entry"]` |
|---|---|---|---|
| **Нет `CMD`** | ошибка | `/bin/sh -c exec_entry p1_entry` | `exec_entry p1_entry` |
| **`CMD ["exec_cmd", "p1_cmd"]`** | `exec_cmd p1_cmd` | `/bin/sh -c exec_entry p1_entry` | `exec_entry p1_entry exec_cmd p1_cmd` |
| **`CMD ["p1_cmd", "p2_cmd"]`** | `p1_cmd p2_cmd` | `/bin/sh -c exec_entry p1_entry` | `exec_entry p1_entry p1_cmd p2_cmd` |
| **`CMD exec_cmd p1_cmd`** | `/bin/sh -c exec_cmd p1_cmd` | `/bin/sh -c exec_entry p1_entry` | `exec_entry p1_entry /bin/sh -c exec_cmd p1_cmd` |

![CMD и ENTRYPOINT](cmd-entrypoint.png)

Выводы из таблицы:

- `ENTRYPOINT` в shell-форме игнорирует `CMD` и аргументы `docker run`;
- рабочая связка — `ENTRYPOINT ["программа"]` + `CMD ["--флаги", "по-умолчанию"]`: `docker run образ --help` подменит только флаги;
- если нужна только команда, хватает одного `CMD` в exec-форме.

```dockerfile
FROM alpine:3.22
ENTRYPOINT ["ping", "-c", "3"]
CMD ["localhost"]
```

```bash
docker build -t pinger .
docker run --rm pinger              # ping -c 3 localhost
docker run --rm pinger 1.1.1.1      # ping -c 3 1.1.1.1
```

Почему shell-форма плоха для долгоживущих процессов (сигналы, PID 1, `docker stop` ждёт 10 секунд), разбираю с замерами в [05-best-practices.md](05-best-practices.md#pid-1-сигналы-и-tini).

## ADD и COPY

| | `COPY` | `ADD` |
|---|---|---|
| Файлы из контекста сборки | да | да |
| Файлы из другой стадии (`--from`) | да | да |
| Распаковывает локальные `.tar`, `.tar.gz`, ... | нет, копирует архив как есть | да |
| Скачивает по URL | нет, ошибка сборки | да (удалённые архивы не распаковывает) |
| Git-репозиторий как источник | нет | да, в новых версиях Dockerfile frontend |

Правило из документации: по умолчанию `COPY`, а `ADD` — только когда нужна его особая логика. Неявная распаковка удивляет при чтении Dockerfile, а скачанный по URL файл без проверки контрольной суммы (`ADD --checksum=sha256:...`) — риск для цепочки поставок.

## Сборка

```bash
docker build .                         # собрать образ из Dockerfile в текущей директории
docker build -t myapp:1.0 .            # с именем и тегом
docker build -f docker/Dockerfile .    # Dockerfile лежит не в корне контекста
docker build --target build .          # собрать только до стадии build
docker build --build-arg VERSION=1.2 . # передать ARG
docker build --no-cache .              # пересобрать без кеша
```

Точка в конце — **контекст сборки**: директория, содержимое которой отправляется сборщику. `COPY` видит только файлы из контекста, а лишнее из него отсекает [.dockerignore](05-best-practices.md#dockerignore).

## Публикация в Docker Hub

1. Регистрируюсь на [hub.docker.com](https://hub.docker.com/). Docker ID — это логин, он станет частью имени образа.
2. Создаю репозиторий (Create a Repository): публичный или приватный.
3. Логинюсь, переименовываю образ по схеме `<docker_id>/<репозиторий>:<тег>` и отправляю:

```bash
docker login                               # спросит Docker ID и пароль (лучше access token)
docker tag myapp:1.0 mydockerid/myapp:1.0  # тег — это ещё одно имя того же образа
docker push mydockerid/myapp:1.0
docker logout
```

После этого образ можно скачать на любой машине: `docker pull mydockerid/myapp:1.0`.

## Источники
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Understand how CMD and ENTRYPOINT interact](https://docs.docker.com/reference/dockerfile/#understand-how-cmd-and-entrypoint-interact)
- [Building best practices: ADD or COPY](https://docs.docker.com/build/building/best-practices/#add-or-copy)
- [What is the difference between CMD and ENTRYPOINT (Stack Overflow)](https://stackoverflow.com/questions/21553353/what-is-the-difference-between-cmd-and-entrypoint-in-a-dockerfile)
