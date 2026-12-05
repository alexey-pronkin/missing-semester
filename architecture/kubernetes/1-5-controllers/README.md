# 1-5. Контроллеры: Deployment, DaemonSet, Job, CronJob

Цель: посмотреть на контроллеры — циклы, которые постоянно сравнивают желаемое состояние (YAML) с фактическим и исправляют разницу. Для разных задач разные контроллеры.

## Файлы

| Файл | Что это |
|---|---|
| [namespace.yaml](namespace.yaml) | Неймспейс `lesson1-5` |
| [deployment.yaml](deployment.yaml) | Deployment на 3 реплики со стратегией RollingUpdate |
| [daemonset.yaml](daemonset.yaml) | DaemonSet: fluentd на каждой ноде |
| [job-pi.yaml](job-pi.yaml) | Job: вычислить 2000 знаков числа π |
| [cronjob.yaml](cronjob.yaml) | CronJob: Job каждую минуту |
| [commands.sh](commands.sh) | Команды урока |

## Какой контроллер выбрать

| Контроллер | Что гарантирует | Пример |
|---|---|---|
| Deployment (→ ReplicaSet) | N одинаковых подов без состояния, rolling update и откат | Веб-сервер, API |
| StatefulSet | Стабильные имена (`db-0`, `db-1`), свой том на каждый под, упорядоченный запуск | PostgreSQL, Kafka, ZooKeeper |
| DaemonSet | Ровно один под на каждой (или выбранной) ноде | Сборщик логов, node-exporter, CNI |
| Job | Под отрабатывает до успешного завершения | Миграция БД, разовый расчёт |
| CronJob | Job по расписанию | Ночной бэкап, очистка |

## Deployment: RollingUpdate и откат

```yaml
spec:
  replicas: 3
  strategy:
    type: RollingUpdate        # по умолчанию; альтернатива Recreate — сначала убить все поды
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
```

При изменении `spec.template` Deployment создаёт новый ReplicaSet и постепенно переносит в него реплики: поднимает не больше `maxSurge` лишних подов, держит недоступными не больше `maxUnavailable`. Старый ReplicaSet остаётся с нулём реплик — к нему и откатывается `rollout undo`.

```bash
kubectl rollout status deployment/goapp-deployment     # дождаться окончания обновления
kubectl rollout history deployment/goapp-deployment    # история ревизий
kubectl rollout undo deployment/goapp-deployment       # откат к предыдущей ревизии
kubectl rollout restart deployment/goapp-deployment    # плавный перезапуск подов
```

> **Ловушка.** Без [readinessProbe](../2-2-resources-probes-hpa/README.md) Kubernetes считает под готовым сразу после старта контейнера и убирает старый, даже если новый ещё не может обслуживать запросы. Rolling update без проб не даёт обновления без простоя.

## DaemonSet

Реальный пример — стек логирования EFK: Elasticsearch хранит логи, Kibana их показывает, а Fluentd собирает с каждой ноды логи, которые поды пишут в stdout (kubelet складывает их в `/var/log/containers`).

![EFK: Elasticsearch, Fluentd, Kibana](efk.png)

Чтобы Fluentd работал на всех нодах, нужен DaemonSet ([daemonset.yaml](daemonset.yaml)): при добавлении ноды под на ней появится сам, при удалении — исчезнет. Другие примеры: [k8s-pinger](https://github.com/MadEngineX/k8s-pinger), [goldpinger](https://github.com/bloomberg/goldpinger) — проверка сетевой связности между нодами.

## Job

Job создаёт под и следит, чтобы он завершился успешно. Упавший под пересоздаётся до `backoffLimit` раз.

```bash
kubectl apply -f job-pi.yaml
kubectl wait --for=condition=complete job/pi -n lesson1-5 --timeout=180s
kubectl logs -n lesson1-5 job/pi          # 3.1415926535...
```

Пример из документации Kubernetes. В исходной версии урока был образ `perl` без тега, и на perl 5.36 Job падал:

```text
Can't use an undefined value as an ARRAY reference at /usr/local/lib/perl5/5.36.0/Math/BigInt/Calc.pm line 1049.
```

На `perl:5.34.0-slim` и `perl:5.42-slim` команда работает (проверял через `docker run`). Мораль: тег образа фиксирую всегда.

> **Ловушка.** У Job `restartPolicy` только `Never` или `OnFailure`. `Always` (значение по умолчанию для подов) API отклонит.

## CronJob

Если Job нужно запускать по расписанию, использую CronJob ([cronjob.yaml](cronjob.yaml)): поле `schedule` в формате cron, `timeZone` (стабильно с Kubernetes 1.27), `concurrencyPolicy: Forbid`, чтобы долгий запуск не накладывался на следующий.

## На что смотреть

- `kubectl get rs -n lesson1-5 -w` во время rolling update: старый ReplicaSet уменьшается, новый растёт.
- `kubectl get pods -o wide` для DaemonSet: подов столько же, сколько нод, по одному на каждой.
- Job в статусе `Complete`, под — `Completed`; логи остаются, пока под не удалён (`ttlSecondsAfterFinished`).

## Частые ошибки

| Симптом | Причина |
|---|---|
| `kubectl delete pod` у Deployment «не работает» — под появляется снова | Так и задумано: удалять или масштабировать нужно Deployment |
| Rolling update завис, `rollout status` ждёт бесконечно | Новые поды не проходят readinessProbe или не могут скачать образ: `kubectl describe pod` |
| DaemonSet не создаёт под на какой-то ноде | На ноде taint, а в DaemonSet нет соответствующей toleration |
| CronJob создаёт много одновременных Job | `concurrencyPolicy: Allow` (по умолчанию) и задача дольше интервала |

## Источники
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/)
- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/)
- [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/)
