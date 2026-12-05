# 2-4. Отладка в Kubernetes

Цель: иметь под рукой порядок действий, когда «под не работает». Почти любая проблема находится четырьмя командами: `get`, `describe`, `logs`, `get events`. Дальше — по статусу пода.

## Файлы

| Файл | Что это |
|---|---|
| [aliases.sh](aliases.sh) | Алиасы `k`, `kgp`, `kdp`, ... и функции `kex` (войти в под), `klf` (сохранить логи) |
| [debug-diagram.png](debug-diagram.png) | Блок-схема отладки Deployment от learnk8s в переводе Фланта |

## Порядок действий

```bash
kubectl get pods -n <ns> -o wide                 # статус, рестарты, нода, IP
kubectl describe pod <pod> -n <ns>               # Events внизу: почему не стартует
kubectl logs <pod> -n <ns>                       # что пишет приложение
kubectl logs <pod> -n <ns> --previous            # логи предыдущего, упавшего контейнера
kubectl get events -n <ns> --sort-by=.lastTimestamp   # все события неймспейса по времени
```

![Блок-схема отладки Kubernetes](debug-diagram.png)

## Шпаргалка

### describe и events

```bash
kubectl describe pod <pod>                      # State, Last State (Reason, Exit Code), Events
kubectl describe deployment <deploy>            # Conditions: Progressing, Available
kubectl describe node <node>                    # Conditions (MemoryPressure, DiskPressure), Allocated resources
kubectl get events -A --field-selector type=Warning --sort-by=.lastTimestamp
kubectl get pod <pod> -o jsonpath='{.status.containerStatuses[0].lastState}'   # причина прошлого падения
```

> **Ловушка.** События хранятся около часа (по умолчанию `--event-ttl=1h`). Если под упал ночью, в `describe` событий уже не будет — нужны логи во внешней системе (EFK, Loki).

### logs

```bash
kubectl logs <pod>                              # текущий контейнер
kubectl logs <pod> -c <container>               # конкретный контейнер (sidecar, init)
kubectl logs <pod> --all-containers
kubectl logs <pod> --previous                   # предыдущий запуск: главное при CrashLoopBackOff
kubectl logs -f <pod> --since=10m --tail=100    # следить, последние 10 минут
kubectl logs deploy/<deploy>                    # логи одного из подов деплоймента
kubectl logs -l app=goapp --prefix              # все поды по метке, с именем пода в начале строки
```

### exec и port-forward

```bash
kubectl exec -it <pod> -- sh                    # shell в контейнере
kubectl exec <pod> -- env                       # переменные окружения
kubectl exec <pod> -- cat /etc/resolv.conf      # DNS внутри пода
kubectl port-forward pod/<pod> 8080:8080        # обойти Service и Ingress, проверить сам под
kubectl port-forward service/<svc> 8080:80      # проверить Service
```

Если через `port-forward` к поду всё работает, а через сервис нет — проблема в Service (selector, `targetPort`); если и к поду не работает — в приложении.

### Временный под для проверки сети

```bash
kubectl run tmp --rm -it --restart=Never --image=nicolaka/netshoot -- bash
# внутри: curl http://<svc>.<ns>:80, nslookup <svc>.<ns>, dig, tcpdump
kubectl run curl --rm -it --restart=Never --image=curlimages/curl -- curl -sv http://<svc>.<ns>
```

### kubectl debug: эфемерные контейнеры

В distroless-образе нет shell, `kubectl exec ... sh` не работает. `kubectl debug` добавляет в работающий под временный (эфемерный) контейнер с нужными инструментами. Стабильно с Kubernetes 1.25.

```bash
# Контейнер с busybox в том же поде; --target даёт видеть процессы контейнера app
kubectl debug -it <pod> --image=busybox:1.37 --target=app
# внутри: ps aux, ls /proc/1/root/ (файловая система контейнера app), wget -qO- localhost:8080

# Копия пода с другой командой (под падает при старте — запускаю sleep и смотрю внутри)
kubectl debug <pod> -it --copy-to=<pod>-debug --container=app -- sh

# Копия пода с другим образом (например, с :debug-вариантом distroless)
kubectl debug <pod> --copy-to=<pod>-debug --set-image=app=gcr.io/distroless/static-debian12:debug

# Отладка ноды: под с доступом к ФС ноды в /host
kubectl debug node/<node> -it --image=busybox:1.37
```

> **Ловушка.** Эфемерный контейнер нельзя удалить из пода: он остаётся в спецификации до пересоздания пода. Копии из `--copy-to` удаляю сам.

### Ресурсы и состояние кластера

```bash
kubectl top pods -n <ns> --sort-by=memory
kubectl top nodes
kubectl get pods -A --field-selector=status.phase!=Running
kubectl get pods -A | grep -vE 'Running|Completed'
kubectl api-resources                           # какие ресурсы есть в кластере
kubectl get --raw='/readyz?verbose'             # здоровье API-сервера
```

## Таблица решений по статусу пода

| Статус / Reason | Что означает | Где смотреть | Частые причины и что делать |
|---|---|---|---|
| `Pending` | Под не назначен на ноду | `describe pod` → Events (`FailedScheduling`) | `Insufficient cpu/memory` — уменьшить requests или добавить ноды; taint без toleration; `nodeSelector`/affinity без подходящих нод; PVC в `Pending` |
| `ContainerCreating` долго | Нода назначена, контейнер не создаётся | `describe pod` → Events | Нет Secret/ConfigMap для тома; не монтируется том; проблемы CNI |
| `ErrImagePull` → `ImagePullBackOff` | kubelet не может скачать образ | `describe pod` → Events (`Failed to pull image`) | Опечатка в имени или теге; приватный реестр без `imagePullSecrets`; лимит запросов Docker Hub; образ только под другую архитектуру (`no match for platform`) |
| `CreateContainerConfigError` | Конфигурация контейнера не собирается | `describe pod` → Events | Нет Secret/ConfigMap или ключа в нём; `runAsNonRoot` с нечисловым `USER` |
| `RunContainerError` / `StartError` | Runtime не смог запустить процесс | `describe pod` → Last State | Нет исполняемого файла из `command`; `exec format error` (не та архитектура); нет прав на файл |
| `CrashLoopBackOff` | Контейнер стартует и падает, kubelet перезапускает с растущей паузой (до 5 минут) | `logs --previous`, `describe` → Last State, Exit Code | Ошибка приложения или конфигурации (нет переменной, нет БД); процесс сразу завершается (скрипт вместо сервера, `restartPolicy: Always`); падает liveness-проба |
| `OOMKilled` (Exit Code 137) | Контейнер превысил memory limit, ядро убило процесс | `describe pod` → Last State: `Reason: OOMKilled`; `kubectl top` | Утечка памяти или лимит слишком мал; рантайм не знает о лимите (JVM без `-XX:MaxRAMPercentage`, Go без `GOMEMLIMIT`) |
| Exit Code 137 без OOMKilled | Процесс убит SIGKILL | Events | Не прошла liveness-проба; не завершился за `terminationGracePeriodSeconds` после SIGTERM |
| Exit Code 1 / другие | Приложение завершилось с ошибкой | `logs --previous` | Читать лог приложения |
| `Running`, но `READY 0/1` | Не проходит readiness-проба | `describe pod` → Events (`Readiness probe failed`) | Неверный путь/порт пробы; приложение не готово (ждёт зависимость); слишком маленький `timeoutSeconds` |
| `Running`, сервис не отвечает | Трафик не доходит до пода | `kubectl get endpointslices`, `port-forward` к поду и к сервису | `selector` сервиса не совпадает с метками; `targetPort` ≠ `containerPort`; приложение слушает `127.0.0.1` вместо `0.0.0.0`; NetworkPolicy |
| `Evicted` | kubelet выселил под при нехватке ресурсов ноды | `describe pod` → Message | Давление по памяти или диску на ноде; первыми выселяются BestEffort-поды |
| `Terminating` бесконечно | Под не удаляется | `get pod -o yaml` → `finalizers` | Висящий finalizer; нода недоступна. Крайняя мера: `kubectl delete pod <pod> --grace-period=0 --force` |

## Частые ошибки

| Симптом | Причина |
|---|---|
| `kubectl logs` пустой при `CrashLoopBackOff` | Смотрю текущий, только что запущенный контейнер. Нужен `--previous` |
| `error: unable to upgrade connection` при `exec` | Под ещё не `Running` или контейнер уже упал |
| `kubectl exec ... sh`: `executable file not found` | В образе нет shell. Использую `kubectl debug` |
| Под поправил через `kubectl edit pod`, а после рестарта всё вернулось | Под принадлежит Deployment: править нужно Deployment (а лучше YAML в git) |

## Источники
- [Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/)
- [Debug Running Pods (kubectl debug)](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
- [Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/)
- [Determine the Reason for Pod Failure](https://kubernetes.io/docs/tasks/debug/debug-application/determine-reason-pod-failure/)
- [A visual guide on troubleshooting Kubernetes deployments (learnk8s)](https://learnk8s.io/troubleshooting-deployments)
