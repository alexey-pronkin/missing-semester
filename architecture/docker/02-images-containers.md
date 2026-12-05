# Команды: образы и контейнеры

Шпаргалка по повседневным командам Docker CLI: посмотреть, запустить, остановить, удалить. Как устроены образ и контейнер, разбираю в [01-basics.md](01-basics.md).

## Образы

| Команда | Что делает |
|---|---|
| `docker images` или `docker image ls` | Список локальных образов |
| `docker pull <образ>` | Скачать образ из реестра |
| `docker rmi <образ> [образ...]` или `docker image rm ...` | Удалить образ(ы) |
| `docker image prune` | Удалить «висячие» образы без тега (`<none>`) |
| `docker history <образ>` | Слои образа и их размер |
| `docker image inspect <образ>` | Метаданные: `CMD`, `ENTRYPOINT`, `ENV`, `USER`, слои |

## Контейнеры

| Команда | Что делает |
|---|---|
| `docker run <образ>` | Создать и запустить контейнер |
| `docker run --name <имя> <образ>` | Задать контейнеру имя (иначе Docker придумает случайное) |
| `docker run --rm <образ>` | Удалить контейнер после завершения |
| `docker run -it <образ> sh` | Интерактивный режим: `-i` держит stdin открытым, `-t` выделяет терминал |
| `docker run -d <образ>` | Запустить в фоне (detached) |
| `docker run -p 8080:80 <образ>` | Пробросить порт: `хост:контейнер` |
| `docker run -e KEY=value <образ>` | Передать переменную окружения |
| `docker ps` | Работающие контейнеры |
| `docker ps -a` | Все контейнеры, включая остановленные |
| `docker logs -f <контейнер>` | Логи (stdout/stderr) в реальном времени |
| `docker stop <контейнер> [...]` | Остановить: SIGTERM, через 10 секунд SIGKILL |
| `docker start <контейнер> [...]` | Запустить остановленный контейнер |
| `docker rm <контейнер> [...]` | Удалить контейнер (`-f` — даже работающий) |
| `docker exec <контейнер> <команда>` | Выполнить команду в работающем контейнере |
| `docker exec -it <контейнер> sh` | «Войти» в контейнер (`bash`, если он есть в образе) |
| `docker inspect <контейнер>` | Всё о контейнере: IP, монтирования, статус healthcheck |
| `docker stats` | Потребление CPU и памяти в реальном времени |

Типичный сценарий:

```bash
docker run -d --name web -p 8080:80 nginx:1.27-alpine
curl -s localhost:8080 | head -n 4
docker logs web
docker exec -it web sh
docker stop web && docker rm web
```

> **Ловушка.** Контейнер живёт, пока жив его главный процесс (PID 1). `docker run -d ubuntu` сразу завершается: у `bash` нет терминала, и он выходит. Это не ошибка Docker, а нормальное поведение.

> **Ловушка.** `docker system prune -a --volumes` удаляет все неиспользуемые образы, сети, кеш сборки и тома. Тома с данными баз тоже уйдут.

## Источники
- [Docker CLI reference](https://docs.docker.com/reference/cli/docker/)
- [docker run](https://docs.docker.com/reference/cli/docker/container/run/)
