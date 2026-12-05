# 2-2. Ресурсы, пробы и HPA

Цель: научиться говорить кластеру, сколько ресурсов нужно приложению, как понять, что оно живо и готово принимать трафик, и как автоматически добавлять поды под нагрузкой.

## Файлы

| Файл | Что это |
|---|---|
| [namespace.yaml](namespace.yaml) | Неймспейс `lesson2-2` |
| [deployment.yaml](deployment.yaml) | Deployment `goapp` с requests/limits и тремя пробами + Service |
| [hpa.yaml](hpa.yaml) | HorizontalPodAutoscaler `autoscaling/v2` для `goapp` |
| [liveness-probe.yaml](liveness-probe.yaml) | Pod, который через 10 секунд начинает отвечать 500 и перезапускается |
| [readiness-probe.yaml](readiness-probe.yaml) | Pod, который через 30 секунд становится NotReady |
| [startup-probe.yaml](startup-probe.yaml) | Startup-проба с именованным портом |
| [commands.sh](commands.sh) | Команды урока |

## Requests и limits

| | requests | limits |
|---|---|---|
| Смысл | Сколько гарантировано | Больше нельзя |
| Кто использует | Планировщик: под встанет только на ноду, где свободно ≥ requests; HPA считает % от requests | kubelet и ядро (cgroups) |
| CPU сверх значения | Можно, если на ноде есть свободный CPU | Троттлинг: процесс замедляется, но не умирает |
| Память сверх значения | Можно, но под первым кандидат на вытеснение | Контейнер убивается: `OOMKilled`, exit code 137 |

Единицы: CPU в ядрах (`1`, `0.5`, `500m` = полъядра), память в байтах (`128Mi` = 128 × 2²⁰, `128M` = 128 × 10⁶).

> **Ловушка.** CPU limit на многопоточном приложении даёт троттлинг даже при низкой средней загрузке: квота считается за период 100 мс на все потоки сразу. Многие команды ставят CPU requests без CPU limits, а memory limit — всегда.

> **Ловушка.** Go до 1.25 и JVM без настроек не видят limits контейнера: GOMAXPROCS равен числу ядер ноды, куча JVM считается от памяти ноды. В Go 1.25 GOMAXPROCS учитывает CPU limit cgroup; для памяти задаю `GOMEMLIMIT` чуть ниже memory limit.

## QoS-классы

Класс вычисляется автоматически из requests и limits и определяет, кого kubelet вытеснит первым при нехватке памяти на ноде.

| Класс | Условие | Вытесняется |
|---|---|---|
| `Guaranteed` | У каждого контейнера requests = limits и для CPU, и для памяти | Последним |
| `Burstable` | Хотя бы у одного контейнера есть request или limit, но не Guaranteed | В середине |
| `BestEffort` | Нет ни requests, ни limits | Первым |

[deployment.yaml](deployment.yaml) — `Burstable` (requests < limits). Проверить: `kubectl get pod <pod> -o jsonpath='{.status.qosClass}'`.

## Пробы

| Проба | Вопрос | Что делает при провале | Когда нужна |
|---|---|---|---|
| `startupProbe` | Приложение уже стартовало? | Перезапускает контейнер после `failureThreshold` провалов; пока не прошла, остальные пробы не работают | Медленный старт (JVM, прогрев кеша) |
| `readinessProbe` | Готов принимать трафик? | Убирает под из эндпоинтов сервиса, **не перезапускает** | Почти всегда: rolling update без простоя, временная перегрузка |
| `livenessProbe` | Не завис ли процесс? | Перезапускает контейнер | Только если приложение может зависнуть, не падая |

Механизмы проверки: `httpGet` (успех — код 200–399), `tcpSocket`, `exec` (код выхода 0), `grpc`.

> **Ловушка.** Liveness, которая проверяет зависимости (БД, другой сервис), опасна: БД недоступна — kubelet перезапускает все поды, и авария становится больше. Liveness проверяет только сам процесс; зависимости — максимум в readiness.

> **Ловушка.** `HEALTHCHECK` из Dockerfile Kubernetes игнорирует. Пробы описываются только в манифесте.

## HPA

HorizontalPodAutoscaler меняет `replicas` у Deployment (или StatefulSet) по метрикам. Формула: `желаемые = ceil(текущие × текущее значение / целевое)`. Для CPU-метрики нужен metrics-server и обязательно `resources.requests.cpu`: без requests процент посчитать не от чего.

Версия API — `autoscaling/v2` (стабильна с Kubernetes 1.23). `autoscaling/v2beta2` из исходной версии урока удалён в 1.26 и в современном кластере не применится.

## Команды

```bash
kubectl apply -f namespace.yaml -f deployment.yaml -f hpa.yaml
kubectl get hpa -n lesson2-2 -w
kubectl run -n lesson2-2 load --rm -it --image=busybox:1.37 --restart=Never -- \
  /bin/sh -c 'while true; do wget -q -O- http://goapp/load >/dev/null; done'
```

## На что смотреть

- `liveness-http`: `RESTARTS` растёт, в событиях `Liveness probe failed: HTTP probe failed with statuscode: 500`, затем `CrashLoopBackOff` с растущей задержкой.
- `readiness-exec`: `READY 0/1`, но `RESTARTS 0`. Сервис просто перестаёт слать трафик на такой под.
- HPA: под нагрузкой `TARGETS` превышает 80%, `REPLICAS` растёт; после снятия нагрузки уменьшается не раньше `stabilizationWindowSeconds`.

## Частые ошибки

| Симптом | Причина |
|---|---|
| Под `Pending`, в событиях `Insufficient cpu` / `Insufficient memory` | Сумма requests не помещается ни на одну ноду: уменьшить requests или добавить ноды |
| `OOMKilled`, exit code 137 | Превышен memory limit: утечка или лимит слишком мал |
| HPA показывает `<unknown>/80%` | Нет metrics-server или у контейнера не задан `requests.cpu` |
| `no matches for kind "HorizontalPodAutoscaler" in version "autoscaling/v2beta2"` | Устаревшая версия API, нужна `autoscaling/v2` |
| Под перезапускается при старте, хотя в итоге запустился бы | Liveness без startupProbe и с маленьким `initialDelaySeconds` |
| Rolling update «успешен», но часть запросов падает | Нет readinessProbe |

## Источники
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/)
- [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [Deprecated API Migration Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/)
