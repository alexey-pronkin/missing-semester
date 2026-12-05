#!/usr/bin/env bash
# Урок 1-2: собрать образ Go-приложения и опубликовать его в реестре.
# Команды выполняю по одной.

# Локальная проверка без Docker
go run .                                         # в другом терминале: curl localhost:8080/kubernetes

# Сборка и запуск в Docker
docker build -t goapp:0.1 .
docker run --rm -d --name goapp -p 8080:8080 goapp:0.1
curl localhost:8080/kubernetes                   # Hi there, I love kubernetes!
docker images goapp                              # размер финального образа
docker stop goapp

# Публикация: DOCKER_ID — свой логин на Docker Hub
DOCKER_ID=mydockerid
docker login
docker tag goapp:0.1 "$DOCKER_ID"/goapp:0.1
docker push "$DOCKER_ID"/goapp:0.1

# Для Mac с Apple Silicon: собрать образ сразу под обе платформы
docker buildx build --platform linux/amd64,linux/arm64 -t "$DOCKER_ID"/goapp:0.1 --push .
