# 2-1. Helm: свой чарт и Grafana

Цель: перестать копировать почти одинаковые YAML для разных окружений. Helm — пакетный менеджер для Kubernetes: чарт — это шаблоны манифестов плюс `values.yaml`, релиз — установленный экземпляр чарта.

## Файлы

| Файл | Что это |
|---|---|
| [test-chart/Chart.yaml](test-chart/Chart.yaml) | Метаданные чарта: имя, `version` чарта, `appVersion` |
| [test-chart/values.yaml](test-chart/values.yaml) | Значения по умолчанию |
| [test-chart/dev.yaml](test-chart/dev.yaml) | Переопределения для dev: 1 реплика, другой секрет |
| [test-chart/templates/](test-chart/templates/) | Шаблоны Deployment, Service, Secret, общие метки в `_helpers.tpl`, `NOTES.txt` |
| [commands.sh](commands.sh) | Команды урока: свой чарт и Grafana |

## Термины

| Термин | Что это |
|---|---|
| Chart | Пакет: `Chart.yaml`, `values.yaml`, `templates/` |
| Release | Установка чарта под именем в неймспейсе; один чарт можно поставить много раз |
| Values | Параметры: `values.yaml` < `-f file.yaml` < `--set key=value` (правые перекрывают левые) |
| Revision | Версия релиза; каждый `upgrade` и `rollback` создаёт новую |
| Repository | HTTP-сервер или OCI-реестр с упакованными чартами |

## Команды

```bash
helm lint test-chart
helm template my-helm-release test-chart                 # отрендерить без кластера
helm install my-helm-release test-chart -n tst-namespace --create-namespace
helm upgrade my-helm-release test-chart -n tst-namespace --set replicas=2
helm rollback my-helm-release 1 -n tst-namespace
helm uninstall my-helm-release -n tst-namespace
```

## На что смотреть

- `helm template` показывает итоговые манифесты: удобно проверить шаблон до установки и в CI.
- `helm get values my-helm-release` и `helm get manifest my-helm-release` — что реально применено в кластере.
- Аннотация `checksum/secret` в Deployment: при смене пароля меняется хеш, и `helm upgrade` перезапускает поды, иначе переменная окружения осталась бы старой.

Что исправил в чарте относительно исходной версии курса:

| Было | Стало | Почему |
|---|---|---|
| `name: {{ .Values.secret.name }}` у переменной окружения | `SECRET_PASSWORD` | Имя переменной совпадало с именем секрета (`load-secret`) — бессмысленно и с дефисом |
| `targetPort: 8080` захардкожен | `targetPort: http` (именованный порт) | Порт задаётся одним значением `port` |
| `image: mathinaction/lesson2:v0.2` одной строкой | `image.repository` + `image.tag` | Тег удобно переопределять в CI: `--set image.tag=$SHA` |
| Метки `app: <релиз>` | `app.kubernetes.io/*` через `_helpers.tpl` | Рекомендованные метки, их понимают инструменты |
| Пароль без кавычек | `required ... \| quote` | Пароль из цифр или с `:` ломал бы YAML; пустой пароль — ошибка рендеринга |
| `test-chart-0.1.0.tgz` в репозитории | удалён | Артефакт `helm package`, пересобирается командой |

## Частые ошибки

| Симптом | Причина |
|---|---|
| `cannot re-use a name that is still in use` | Релиз с таким именем уже есть: `helm upgrade --install` |
| `Error: INSTALLATION FAILED: ... namespaces "x" not found` | Нет флага `--create-namespace` |
| `spec.selector: field is immutable` при upgrade | Поменял метки в `selector`; в selector кладу только неизменяемые метки |
| `mapping values are not allowed in this context` | Ошибка отступов в шаблоне: проверяю `helm template` и использую `nindent` |
| Значение из `-f dev.yaml` не применилось | Ключ написан не так, как в `values.yaml` (Helm молча принимает неизвестные ключи), или `--set` перекрыл его |
| `Error: repo grafana not found` | Не выполнен `helm repo add grafana ...` |

Проверено: `helm lint` (0 ошибок, только INFO про иконку) и `helm template` с `values.yaml` и `dev.yaml`, Helm v4.3.1.

## Источники
- [Helm: Getting Started](https://helm.sh/docs/chart_template_guide/getting_started/)
- [Chart Best Practices](https://helm.sh/docs/chart_best_practices/)
- [Grafana Helm chart](https://github.com/grafana/helm-charts/tree/main/charts/grafana)
