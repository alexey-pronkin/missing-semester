# 1-1. Первый Pod

Цель: собрать минимальный образ и запустить его в Kubernetes как Pod — самую маленькую единицу, которой управляет кластер.

## Файлы

| Файл | Что это |
|---|---|
| [app.py](app.py) | Скрипт, который печатает `GLHF` и завершается |
| [Dockerfile](Dockerfile) | Образ на `python:3.13-alpine`, непривилегированный пользователь, exec-форма `ENTRYPOINT` |
| [pod.yaml](pod.yaml) | Pod с `restartPolicy: Never`, `securityContext` и ресурсами |
| [commands.sh](commands.sh) | Команды урока |

## Команды

```bash
docker build -t glhf:0.1 .
minikube image load glhf:0.1      # только для minikube
kubectl apply -f pod.yaml
kubectl logs glhf
kubectl delete -f pod.yaml
```

## На что смотреть

- `kubectl get pods`: статусы `Pending` → `ContainerCreating` → `Completed`. Pod — не «сервер», это обёртка над процессом: процесс завершился, и Pod тоже.
- `kubectl describe pod glhf`: блок `Events` в конце показывает, что делал кластер — назначил ноду, скачал образ, запустил контейнер.
- Если убрать `restartPolicy: Never`, сработает значение по умолчанию `Always`: kubelet будет перезапускать успешно завершившийся скрипт, и Pod уйдёт в `CrashLoopBackOff`. Для разовых задач есть [Job](../1-5-controllers/README.md#job).

## Частые ошибки

| Симптом | Причина |
|---|---|
| `ErrImagePull` / `ImagePullBackOff` для `glhf:0.1` | Образ собран в локальном Docker, а кластер (minikube, kind) его не видит. Загрузить: `minikube image load` / `kind load docker-image` |
| Kubernetes пытается скачать образ, хотя он загружен | Тег `latest` или его отсутствие включает `imagePullPolicy: Always`. Использую явный тег |
| `CreateContainerConfigError: container has runAsNonRoot and image has non-numeric user` | В Dockerfile `USER app` вместо числового UID: kubelet не может проверить, что это не root |
| `CrashLoopBackOff` у скрипта, который отработал успешно | `restartPolicy: Always` для разовой задачи |
