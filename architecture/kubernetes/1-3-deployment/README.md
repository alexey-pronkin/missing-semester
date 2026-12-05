# 1-3. Deployment и основные команды kubectl

Цель: запустить приложение через Deployment, увидеть цепочку Deployment → ReplicaSet → Pod и самовосстановление, освоить базовые команды kubectl.

## Файлы

| Файл | Что это |
|---|---|
| [deployment.yaml](deployment.yaml) | Deployment на 2 реплики сервера из [урока 1-2](../1-2-docker/README.md) |
| [commands.sh](commands.sh) | Команды урока |
| [kubectl-alias.sh](kubectl-alias.sh) | Алиас `k` с автодополнением |

## Команды

```bash
kubectl apply -f deployment.yaml
kubectl get deploy,rs,pods --show-labels
kubectl delete pod <pod>          # и сразу kubectl get pods -w
kubectl port-forward deployment/declarative-deployment 8080:8080
```

## На что смотреть

- Имя пода `declarative-deployment-<hash ReplicaSet>-<случайный суффикс>`: Deployment управляет ReplicaSet, а тот — подами.
- После `kubectl delete pod` число подов почти сразу снова равно `replicas`: контроллер приводит фактическое состояние к желаемому.
- `selector.matchLabels` должен совпадать с `template.metadata.labels`, иначе API отклонит манифест.

## Шпаргалка kubectl

### Контексты

Кластеров в реальной работе несколько, переключаюсь между ними так:

```bash
kubectl config get-contexts                 # список контекстов
kubectl config current-context              # текущий контекст
kubectl config use-context my-cluster-name  # сделать контекстом по умолчанию
kubectl config set-context --current --namespace=dev  # неймспейс по умолчанию
```

### Создание и просмотр

```bash
kubectl apply -f ./my-manifest.yaml          # создать или обновить объект из файла
kubectl create deployment nginx --image=nginx:1.27   # императивно
kubectl get pods -o wide                     # поды и ноды, на которых они запущены
kubectl get pod my-pod -o yaml               # полный манифест с status
kubectl describe pod my-pod                  # время старта, рестарты и их причины, QoS-класс, события
kubectl logs -f my-pod                       # логи в реальном времени
kubectl top pods                             # потребление CPU и памяти (нужен metrics-server)
kubectl explain deployment.spec.strategy     # документация по полю прямо в терминале
```

### Изменение и удаление

```bash
kubectl edit deployment my-deploy            # открыть живой манифест в редакторе
kubectl delete pod my-pod                    # удалить под
kubectl delete -f ./my-manifest.yaml         # удалить всё, что описано в файле
```

![kubectl edit](kubectl-edit.png)

> **Ловушка.** `kubectl edit` меняет объект в кластере, но не YAML в git. При следующем `kubectl apply` из репозитория правка молча откатится. Правлю файл и применяю его.

### Внутрь пода

```bash
kubectl exec -it -n <namespace> <pod> -- sh          # если нет sh, пробую bash
kubectl cp <namespace>/<pod>:/path/in/pod ./local    # из пода
kubectl cp ./local <namespace>/<pod>:/path/in/pod    # в под
```

### Проброс портов

```bash
kubectl port-forward pod/mongo-75f59d57f4-4nd6q 28015:27017   # порт пода
kubectl port-forward deployment/mongo 28015:27017             # любой под деплоймента
kubectl port-forward service/mongo 28015:27017                # под за сервисом
```

## Частые ошибки

| Симптом | Причина |
|---|---|
| `error: no context exists with the name: "..."` | Опечатка в имени контекста; смотреть `kubectl config get-contexts` |
| `` `selector` does not match template `labels` `` | Разные метки в `selector.matchLabels` и `template.metadata.labels` |
| `error: Metrics API not available` у `kubectl top` | Не установлен metrics-server |
| `kubectl exec ... sh` → `executable file not found` | В образе нет shell (distroless, scratch). Использовать `kubectl debug`, см. [2-4-debug](../2-4-debug/README.md) |
| `exec [POD] [COMMAND] is not supported anymore` | Старый синтаксис `kubectl exec -it pod sh`: команду отделяю `--` (проверял на kubectl 1.37) |

## Источники
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [kubectl Quick Reference](https://kubernetes.io/docs/reference/kubectl/quick-reference/)
