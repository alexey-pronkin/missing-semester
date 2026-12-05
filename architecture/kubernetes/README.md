# Kubernetes

Конспект курса по Kubernetes: от первого пода до Helm, RBAC и отладки. В каждом уроке — манифесты, `commands.sh` с командами по шагам и README: цель, что наблюдать, частые ошибки.

Команды проверяю на локальном кластере: minikube (`minikube start` в начале каждого `commands.sh` — необязательный шаг), подойдут также kind, OrbStack, Docker Desktop. Как собирать образы, разбираю в разделе [Docker](../docker/README.md).

![Kubernetes for beginners](kubernetes-for-beginners-meme.jpg)

## Уроки

| Урок | О чём |
|---|---|
| [1-1-pod](1-1-pod/README.md) | Минимальный образ на Python и первый Pod |
| [1-2-docker](1-2-docker/README.md) | Образ Go-сервера: multi-stage, distroless, публикация в реестр |
| [1-3-deployment](1-3-deployment/README.md) | Deployment, ReplicaSet, самовосстановление, шпаргалка kubectl |
| [1-4-services](1-4-services/README.md) | Namespace, Service: ClusterIP, NodePort, LoadBalancer; Ingress |
| [1-5-controllers](1-5-controllers/README.md) | RollingUpdate и откат, DaemonSet, Job, CronJob |
| [1-6-secrets](1-6-secrets/README.md) | Secret и ConfigMap: переменные окружения и тома |
| [2-1-helm-grafana](2-1-helm-grafana/README.md) | Helm: свой чарт, values для окружений, Grafana из репозитория |
| [2-2-resources-probes-hpa](2-2-resources-probes-hpa/README.md) | requests/limits, QoS, liveness/readiness/startup-пробы, HPA |
| [2-3-rbac-service-account](2-3-rbac-service-account/README.md) | Role, ClusterRole, RoleBinding, ServiceAccount |
| [2-4-debug](2-4-debug/README.md) | Шпаргалка по отладке и таблица решений по статусам подов |

## Словарь

### Рабочие нагрузки

| Термин | Коротко |
|---|---|
| **Pod** | Минимальная единица запуска: один или несколько контейнеров с общей сетью (один IP, `localhost`) и томами. Смертен: пересозданный под получает новое имя и IP. Сам по себе не перезапускается на другой ноде — для этого контроллеры. [1-1](1-1-pod/README.md) |
| **ReplicaSet** | Контроллер, который держит заданное число одинаковых подов по `selector`. Напрямую почти не используется — им управляет Deployment |
| **Deployment** | Поды без состояния: число реплик, rolling update, история ревизий и откат. Каждое изменение шаблона — новый ReplicaSet. [1-3](1-3-deployment/README.md), [1-5](1-5-controllers/README.md) |
| **StatefulSet** | Поды с состоянием: стабильные имена (`db-0`, `db-1`) и DNS, свой PersistentVolumeClaim на каждый под, упорядоченные запуск и остановка. Для БД, Kafka, ZooKeeper |
| **DaemonSet** | По одному поду на каждой (или выбранной) ноде: сборщики логов, node-exporter, CNI. [1-5](1-5-controllers/README.md#daemonset) |
| **Job** | Под, который должен успешно завершиться; при падении пересоздаётся до `backoffLimit`. Миграции, разовые расчёты |
| **CronJob** | Создаёт Job по расписанию в формате cron. Бэкапы, очистка |
| **Контроллер** | Цикл, который сравнивает желаемое состояние (`spec`) с фактическим (`status`) и устраняет разницу. На этом построен весь Kubernetes |

### Организация и сеть

| Термин | Коротко |
|---|---|
| **Namespace** | Логическое разделение кластера: имена уникальны внутри неймспейса, к нему привязываются RBAC, ResourceQuota, NetworkPolicy. Не изоляция сети и не граница безопасности сама по себе |
| **Label / selector** | Метки `ключ: значение` на объектах и выборка по ним. Так Service находит поды, а Deployment — свои ReplicaSet |
| **Service** | Стабильные имя (DNS) и IP перед набором подов, выбранных по меткам; балансирует трафик между ними. [1-4](1-4-services/README.md) |
| **ClusterIP** | Тип Service по умолчанию: виртуальный IP только внутри кластера |
| **NodePort** | ClusterIP + порт 30000–32767 на каждой ноде: доступ снаружи через `<IP ноды>:<порт>` |
| **LoadBalancer** | NodePort + внешний балансировщик от облака (или MetalLB): отдельный внешний IP на сервис |
| **Ingress** | Правила HTTP(S)-маршрутизации по хосту и пути к сервисам, TLS. Работает только с Ingress-контроллером (nginx, Traefik, ...). Преемник — Gateway API |

### Конфигурация

| Термин | Коротко |
|---|---|
| **ConfigMap** | Несекретная конфигурация: ключ-значение или целые файлы; в под — через `env` или том. [1-6](1-6-secrets/README.md) |
| **Secret** | То же для паролей, токенов, сертификатов. **base64 — это кодировка, а не шифрование**: `base64 --decode` показывает значение любому, кто может читать секрет. Защита — RBAC, encryption at rest, внешние хранилища (Vault, External Secrets, Sealed Secrets) |
| **Volume / PVC** | Том пода; PersistentVolumeClaim — запрос на постоянное хранилище, которое переживает под |

### Ресурсы, здоровье, масштабирование

| Термин | Коротко |
|---|---|
| **requests** | Гарантированные CPU и память; по ним планировщик выбирает ноду. [2-2](2-2-resources-probes-hpa/README.md) |
| **limits** | Потолок: CPU сверх лимита троттлится, память сверх лимита — `OOMKilled` |
| **QoS-класс** | `Guaranteed` (requests = limits), `Burstable` (что-то задано), `BestEffort` (ничего). Определяет порядок вытеснения при нехватке памяти на ноде |
| **livenessProbe** | «Процесс жив?» Провал — kubelet перезапускает контейнер |
| **readinessProbe** | «Готов принимать трафик?» Провал — под убирается из эндпоинтов сервиса без перезапуска |
| **startupProbe** | «Уже стартовал?» Пока не прошла, liveness и readiness не проверяются: защита медленного старта |
| **HPA** | HorizontalPodAutoscaler: меняет число реплик по метрикам (CPU, память, свои). API `autoscaling/v2`, нужен metrics-server и `requests` |

### Доступ и инструменты

| Термин | Коротко |
|---|---|
| **RBAC** | Авторизация через роли: только разрешающие правила, по умолчанию всё запрещено. [2-3](2-3-rbac-service-account/README.md) |
| **Role / ClusterRole** | Набор правил `verbs` × `resources` × `apiGroups`: в одном неймспейсе / во всём кластере |
| **RoleBinding / ClusterRoleBinding** | Выдают роль субъектам (User, Group, ServiceAccount) в неймспейсе / во всём кластере |
| **ServiceAccount** | Учётная запись для программ в подах; токен монтируется в под автоматически, если не отключить |
| **Helm** | Пакетный менеджер: чарт = шаблоны манифестов + `values.yaml`; релиз — установленный чарт с историей ревизий и откатом. [2-1](2-1-helm-grafana/README.md) |
| **kubectl debug** | Эфемерный контейнер с инструментами в работающем поде или копия пода для отладки. [2-4](2-4-debug/README.md) |

## Проверка манифестов

Синтаксис всех YAML проверен через PyYAML, схемы — `kubeconform -strict` (схемы Kubernetes последней версии), чарт — `helm lint` и `helm template` (Helm v4.3.1). Сами уроки в кластере я заново не прогонял: ⚠️ не проверено на живом кластере после правок.

```bash
uv run --no-project --with pyyaml python -c "import sys, yaml; [list(yaml.safe_load_all(open(f))) for f in sys.argv[1:]]" $(find . -name '*.yaml' -not -path '*/templates/*')
go run github.com/yannh/kubeconform/cmd/kubeconform@latest -strict -summary -ignore-filename-pattern 'test-chart' .
helm lint 2-1-helm-grafana/test-chart
```

## Источники
- [Kubernetes Documentation: Concepts](https://kubernetes.io/docs/concepts/)
- [kubectl Quick Reference](https://kubernetes.io/docs/reference/kubectl/quick-reference/)
- [Deprecated API Migration Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/)
