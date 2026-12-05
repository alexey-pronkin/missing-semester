# Данные: volumes, bind mounts и сокет Docker

Слой записи контейнера исчезает вместе с контейнером, поэтому всё, что должно пережить `docker rm`, храню вне его: в томе (volume) или в директории хоста (bind mount). Отдельно — проброс сокета Docker внутрь контейнера: удобно для CI, но опасно.

## Volume, bind mount, tmpfs

| | Volume | Bind mount | tmpfs |
|---|---|---|---|
| Где лежат данные | В области Docker (`/var/lib/docker/volumes/...`) | В любой директории хоста | В памяти |
| Кто управляет | Docker (`docker volume ...`) | Я сам | Никто, исчезает при остановке |
| Переносимость | Не зависит от структуры хоста | Привязан к путям хоста | — |
| Типичный случай | Данные БД, кеши | Исходники при разработке, конфиги | Временные секреты, кеш |
| Начальное содержимое | Пустой том заполняется файлами из образа | Директория хоста перекрывает содержимое образа | Пусто |

## Команды для томов

```bash
docker volume ls                  # список томов
docker volume create test_vol     # создать том
docker volume inspect test_vol    # где лежит, какой драйвер
docker volume rm test_vol         # удалить том
docker volume prune               # удалить тома, не используемые контейнерами
```

## Монтирование

Короткий синтаксис `-v`:

```bash
# Volume: имя тома и путь в контейнере. Тома нет — Docker создаст.
docker run -d --name db -v pgdata:/var/lib/postgresql/data -e POSTGRES_PASSWORD=secret postgres:17

# Bind mount: абсолютный путь на хосте и путь в контейнере
docker run --rm -v "$PWD":/app -w /app python:3.13-slim python app.py

# Только для чтения
docker run --rm -v "$PWD/config":/etc/app:ro alpine:3.22 ls /etc/app
```

Длинный синтаксис `--mount` многословнее, но явный, и я предпочитаю его в скриптах:

```bash
docker run --rm --mount type=bind,src="$PWD",dst=/app,readonly alpine:3.22 ls /app
docker run --rm --mount type=volume,src=pgdata,dst=/data alpine:3.22 ls /data
docker run --rm --mount type=tmpfs,dst=/tmp alpine:3.22 df -h /tmp
```

> **Ловушка.** Если путь хоста в `-v` не существует, Docker молча создаёт пустую директорию (на Linux — принадлежащую root). С `--mount type=bind` получаю ошибку `bind source path does not exist`, что намного понятнее (проверял на Docker 29.8.2).

> **Ловушка.** `-v data:/app` и `-v ./data:/app` — разные вещи: первое — именованный том `data`, второе — bind mount относительного пути (поддерживается в новых версиях Docker).

## Проброс сокета Docker

Через bind mount можно передать в контейнер сокет демона `/var/run/docker.sock`. Тогда CLI внутри контейнера управляет демоном **хоста**. Так часто делают в CI, чтобы внутри контейнера собирать образы (`docker build`).

Строго говоря, это не Docker-in-Docker (отдельный демон внутри контейнера, образ `docker:dind` с `--privileged`), а Docker-outside-of-Docker: демон один, общий с хостом.

```bash
docker run -it --rm -v /var/run/docker.sock:/var/run/docker.sock docker:29-cli sh
# внутри контейнера:
docker run --rm -d --name redis redis:8
docker ps        # виден redis, и он запущен на хосте, а не «внутри»
```

Если выполнить `docker ps` на хосте, там тоже будет контейнер `redis`: это его «сосед», а не вложенный контейнер. Поэтому перед экспериментом удаляю с хоста контейнер с таким же именем, иначе будет конфликт имён.

> **Ловушка.** Доступ к `docker.sock` равен root-доступу к хосту: `docker run -v /:/host --privileged ...` из такого контейнера читает и меняет любые файлы хоста. В CI предпочитаю сборщики без демона: BuildKit в rootless-режиме, Kaniko, Buildah.

## Источники
- [Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Can anyone explain docker.sock (Stack Overflow)](https://stackoverflow.com/questions/35110146/can-anyone-explain-docker-sock)
- [Using Docker-in-Docker for your CI or testing environment? Think twice (jpetazzo)](https://jpetazzo.github.io/2015/09/03/do-not-use-docker-in-docker-for-ci/)
- [Перевод статьи на Хабре](https://habr.com/ru/company/ua-hosting/blog/488536/)
