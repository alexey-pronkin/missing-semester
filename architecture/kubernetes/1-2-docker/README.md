# 1-2. Образ Go-приложения

Цель: упаковать HTTP-сервер на Go в маленький образ через multi-stage сборку и опубликовать его в реестре, чтобы кластер мог его скачать. Этот же сервер используется в следующих уроках (образ курса `mathinaction/lesson2:v0.2`).

## Файлы

| Файл | Что это |
|---|---|
| [main.go](main.go) | HTTP-сервер на `:8080`, отвечает `Hi there, I love <путь>!` |
| [go.mod](go.mod) | Модуль Go: без него современный `go build` не работает |
| [Dockerfile](Dockerfile) | Multi-stage: `golang:1.27-alpine` → `distroless/static-debian12:nonroot` |
| [.dockerignore](.dockerignore) | В контекст сборки попадают только `go.mod` и `main.go` |
| [commands.sh](commands.sh) | Сборка, запуск, публикация |

## Команды

```bash
docker build -t goapp:0.1 .
docker run --rm -p 8080:8080 goapp:0.1
curl localhost:8080/kubernetes
```

## На что смотреть

- Размер: финальный образ — 7.55 MB, при том что стадия сборки с тулчейном весит больше 250 MB (Docker 29.8.2, linux/arm64, проверял 2026-12-05).
- В distroless нет shell: `docker exec -it <контейнер> sh` не сработает. Это плата за минимальную поверхность атаки; для отладки в Kubernetes есть `kubectl debug`, см. [2-4-debug](../2-4-debug/README.md).
- `docker stop` завершает контейнер мгновенно: runtime Go сам завершает процесс по SIGTERM, даже когда тот работает как PID 1.

Что изменилось относительно исходного Dockerfile из курса и почему — подробнее в [заметке о хорошем Dockerfile](../../docker/05-best-practices.md):

| Было | Стало | Зачем |
|---|---|---|
| `golang:1.10` | `golang:1.27-alpine` | Go 1.10 давно без обновлений безопасности и не знает про модули |
| `go build -a -installsuffix cgo` | `CGO_ENABLED=0 go build -trimpath -ldflags="-s -w"` | Флаги `-a -installsuffix` больше не нужны; `-s -w` убирают отладочную информацию |
| `alpine:latest`, root | `distroless/static:nonroot` | Фиксированная версия, нет shell и пакетного менеджера, не root |
| `COPY . .` без `.dockerignore` | `COPY go.mod`, потом `COPY main.go` | Кеш зависимостей и чистый контекст сборки |

## Частые ошибки

| Симптом | Причина |
|---|---|
| `go: go.mod file not found` при сборке | Нет `go.mod`: с Go 1.16 сборка по умолчанию в module mode |
| `exec format error` при запуске в кластере | Образ собран на arm64 (Apple Silicon), а нода amd64. Собрать с `--platform linux/amd64` |
| `exec /app: no such file or directory`, хотя файл есть | Бинарник собран с CGO и ищет libc, которой нет в distroless/scratch. Нужен `CGO_ENABLED=0` |
| `denied: requested access to the resource is denied` при push | Не выполнен `docker login` или имя образа не начинается с `<docker_id>/` |
