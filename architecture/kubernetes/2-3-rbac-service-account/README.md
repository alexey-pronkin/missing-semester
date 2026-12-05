# 2-3. RBAC и ServiceAccount

Цель: разобраться, как Kubernetes решает, кому что можно. RBAC (Role Based Access Control) — основной механизм авторизации: права описываются ролями, роли привязываются к пользователям, группам и ServiceAccount-ам.

## Файлы

| Файл | Что это |
|---|---|
| [namespace.yaml](namespace.yaml) | Неймспейс `lesson2-3` |
| [role.yaml](role.yaml) | Role `pod-reader`: читать поды и их логи |
| [serviceaccount.yaml](serviceaccount.yaml) | ServiceAccount `demo-sa` без автомонтирования токена |
| [rolebinding.yaml](rolebinding.yaml) | RoleBinding: `pod-reader` для пользователя `ivanov_aa` и `demo-sa` |
| [clusterrole.yaml](clusterrole.yaml) | ClusterRole `node-reader` и ClusterRoleBinding для `demo-sa` |
| [pod-kubectl.yaml](pod-kubectl.yaml) | Под с kubectl, который ходит в API от имени `demo-sa` |
| [commands.sh](commands.sh) | Команды урока, проверка через `kubectl auth can-i` |

## Объекты RBAC

| Объект | Область | Что это |
|---|---|---|
| Role | Неймспейс | Набор правил: какие `verbs` над какими `resources` в каких `apiGroups` |
| ClusterRole | Кластер | То же, плюс кластерные ресурсы (ноды, PV, неймспейсы) и не-ресурсные URL (`/healthz`) |
| RoleBinding | Неймспейс | Выдаёт Role или ClusterRole субъектам **в этом неймспейсе** |
| ClusterRoleBinding | Кластер | Выдаёт ClusterRole во всех неймспейсах сразу |
| ServiceAccount | Неймспейс | Учётная запись для программ (подов, CI) |
| User / Group | — | Объектов нет: имя берётся из клиентского сертификата (CN, O) или OIDC-токена |

Правила только разрешающие: запретить что-то ролью нельзя, по умолчанию всё запрещено.

## Role

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: lesson2-3
rules:
  - apiGroups: [""]                  # "" — core API group
    resources: ["pods", "pods/log"]
    verbs: ["get", "watch", "list"]
```

Роль даёт доступ к просмотру подов и их логов. `apiGroups` смотрю в `kubectl api-resources`: у Deployment это `apps`, у Ingress — `networking.k8s.io`.

## RoleBinding

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-reader-binding
  namespace: lesson2-3
subjects:
  - kind: User
    name: ivanov_aa
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: demo-sa
    namespace: lesson2-3
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

Так пользователь `ivanov_aa` и ServiceAccount `demo-sa` могут смотреть поды в неймспейсе `lesson2-3`, и только в нём.

Частый приём: одна ClusterRole (например, встроенные `view`, `edit`, `admin`) и много RoleBinding-ов в разных неймспейсах — права описаны один раз, а выдаются точечно.

## ServiceAccount

Если программе в поде нужно ходить в API Kubernetes (оператор, CI-раннер, сборщик метрик), ей нужен ServiceAccount. Отличия от пользователя:

| | User | ServiceAccount |
|---|---|---|
| Для кого | Люди | Программы |
| Где живёт | Вне Kubernetes (сертификаты, OIDC) | Объект API в неймспейсе |
| Имя в RBAC | `ivanov_aa` | `system:serviceaccount:<ns>:<name>` |
| Как получить токен | У IdP | Автоматически в под (`/var/run/secrets/kubernetes.io/serviceaccount/token`) или `kubectl create token` |

В каждом неймспейсе есть ServiceAccount `default`, и без явного `serviceAccountName` под получает его.

> **Ловушка.** По умолчанию токен ServiceAccount монтируется в каждый под. Если приложению не нужен API Kubernetes, отключаю `automountServiceAccountToken: false` в ServiceAccount или поде: украденный токен — это доступ к кластеру с правами этого SA.

> **Ловушка.** С Kubernetes 1.24 для ServiceAccount больше не создаются бессрочные токены в Secret. Токены теперь короткоживущие и привязаны к поду (projected volume); для внешних систем — `kubectl create token`.

## Команды

```bash
kubectl apply -f namespace.yaml -f role.yaml -f serviceaccount.yaml -f rolebinding.yaml
kubectl auth can-i list pods -n lesson2-3 --as=ivanov_aa        # yes
kubectl auth can-i delete pods -n lesson2-3 --as=ivanov_aa      # no
kubectl auth can-i list pods -n lesson2-3 --as=system:serviceaccount:lesson2-3:demo-sa
```

## На что смотреть

- `kubectl auth can-i ... --as=...` проверяет права без настройки kubeconfig под другого пользователя.
- `kubectl logs kubectl-client`: под получил список подов, потому что у `demo-sa` есть `list pods`. Если удалить RoleBinding, будет `Forbidden`.
- В исходной версии урока Role создавалась в `default`, а RoleBinding — в `lesson2`: RoleBinding ссылается на Role **своего** неймспейса, так что права не выдавались бы.

## Частые ошибки

| Симптом | Причина |
|---|---|
| `... is forbidden: User "system:serviceaccount:ns:default" cannot list resource "pods"` | Под работает от SA `default` без прав: нужен свой SA и RoleBinding |
| `metadata.name: Invalid value: "ivanov_aa-reader-pods"` | Имена объектов — DNS-1123: строчные буквы, цифры, `-` и `.`; подчёркивание нельзя (в `subjects.name` пользователя — можно) |
| RoleBinding создан, а прав нет | Role и RoleBinding в разных неймспейсах, или опечатка в `apiGroups`/`resources` |
| `cannot change roleRef` | `roleRef` неизменяем: удалить и создать binding заново |
| Права «на всё» через `cluster-admin` | Работает, но это root кластера. Выдаю минимально нужное |

## Источники
- [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)
- [Понимаем RBAC в Kubernetes (Флант, Хабр)](https://habr.com/ru/company/flant/blog/422801/)
- [Курс на Stepik, урок про RBAC](https://stepik.org/lesson/550150/)
