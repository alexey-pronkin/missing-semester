# 1-6. Secret и ConfigMap

Цель: вынести конфигурацию и секреты из образа и передать их в под — через переменные окружения или через файлы в томе.

## Файлы

| Файл | Что это |
|---|---|
| [namespace.yaml](namespace.yaml) | Неймспейс `lesson1-6` |
| [secrets.yaml](secrets.yaml) | Secret `first-secret` с ключом `password` |
| [configmap.yaml](configmap.yaml) | ConfigMap `goapp-config`: ключ-значение и целый файл |
| [deployment-env.yaml](deployment-env.yaml) | Секрет и ConfigMap в переменных окружения |
| [deployment-volume.yaml](deployment-volume.yaml) | Секрет и ConfigMap файлами в `/etc/secrets` и `/etc/goapp` |
| [commands.sh](commands.sh) | Команды урока |

## ConfigMap и Secret

| | ConfigMap | Secret |
|---|---|---|
| Для чего | Несекретные настройки | Пароли, токены, ключи, TLS-сертификаты |
| Хранение в etcd | Открытым текстом | В base64; шифрование — только если включено encryption at rest |
| Поля | `data`, `binaryData` | `data` (base64), `stringData` (открытый текст при записи) |
| Типы | — | `Opaque`, `kubernetes.io/tls`, `kubernetes.io/dockerconfigjson`, ... |
| Ограничение размера | 1 MiB | 1 MiB |

> **Ловушка.** base64 — это кодировка, а не шифрование. `kubectl get secret -o yaml` + `base64 --decode` показывает пароль любому, у кого есть право `get` на секреты. Защищают секрет RBAC (кто может читать), encryption at rest в etcd и внешние хранилища: External Secrets Operator + Vault/облачный KMS, Sealed Secrets или SOPS для git.

> **Ловушка.** [secrets.yaml](secrets.yaml) с паролем в открытом виде — учебный пример. В реальном репозитории такого файла быть не должно: секрет создаю командой `kubectl create secret` из CI, через Sealed Secrets/SOPS или External Secrets.

## env или том

| | Переменные окружения | Файлы в томе |
|---|---|---|
| Как читает приложение | `os.Getenv` | Чтение файла |
| Обновление при изменении секрета | Только после перезапуска пода | Автоматически, с задержкой (до минуты и больше) |
| Риск утечки | Попадают в `/proc/<pid>/environ`, дампы, логи падений, наследуются дочерними процессами | Меньше: файл с правами `0400` |
| Подходит для | Простых флагов и строк | Сертификатов, конфигов целиком, ротации секретов |

Если монтировать ConfigMap или Secret через `subPath`, автоматическое обновление файлов не работает.

## Команды

```bash
kubectl apply -f namespace.yaml -f secrets.yaml -f configmap.yaml
kubectl apply -f deployment-env.yaml
kubectl exec -n lesson1-6 deploy/goapp-deployment -- env | grep SECRET_PASSWORD
kubectl delete namespace lesson1-6
```

## На что смотреть

- `kubectl get secret first-secret -o yaml`: в `data.password` строка `SWtub3dUaGF0WW91S25vd1RoaXM=` — base64 от `IknowThatYouKnowThis`, а `stringData` в сохранённом объекте нет.
- В варианте с томом каждый ключ секрета становится отдельным файлом: `/etc/secrets/password`.

## Частые ошибки

| Симптом | Причина |
|---|---|
| Под в `CreateContainerConfigError`, в событиях `secret "first-secret" not found` | Секрет не создан или лежит в другом неймспейсе: под видит секреты только своего неймспейса |
| `couldn't find key password in Secret` | Опечатка в `key` |
| В `data` положил открытый текст, а приложение получает мусор | В `data` значение должно быть в base64; для открытого текста — `stringData` |
| Поменял секрет, а приложение видит старое значение | Переменные окружения читаются при старте: нужен `kubectl rollout restart` |

## Источники
- [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)
- [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
