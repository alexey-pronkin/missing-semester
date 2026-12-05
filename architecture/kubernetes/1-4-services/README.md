# 1-4. Namespace и сервисы

Цель: понять, как достучаться до пода. У пода IP меняется при каждом пересоздании, поэтому к нему обращаются через Service — стабильное имя и IP, за которым стоят все поды с нужными метками.

## Файлы

| Файл | Что это |
|---|---|
| [namespace.yaml](namespace.yaml) | Неймспейс `lesson1-4` |
| [pod.yaml](pod.yaml) | Pod `static-web` с меткой `app: goweb` |
| [cluster-ip.yaml](cluster-ip.yaml) | Service типа ClusterIP |
| [node-port.yaml](node-port.yaml) | Service типа NodePort на порту 30050 |
| [load-balancer.yaml](load-balancer.yaml) | Service типа LoadBalancer |
| [ingress.yaml](ingress.yaml) | Ingress для `goweb.local` |
| [commands.sh](commands.sh) | Команды урока |

## Типы сервисов

| Тип | Откуда доступен | Как | Когда использую |
|---|---|---|---|
| `ClusterIP` | Только изнутри кластера | `my-service.lesson1-4.svc.cluster.local:80` | Связь между сервисами |
| `NodePort` | Снаружи, через любую ноду | `<IP ноды>:30050` | Отладка, bare metal без балансировщика |
| `LoadBalancer` | Снаружи, через внешний IP | `<EXTERNAL-IP>:80` | Облако, один сервис — один балансировщик |
| `ExternalName` | — | DNS CNAME на внешний хост | Внешняя БД под внутренним именем |
| Ingress (не тип Service) | Снаружи, HTTP/HTTPS | `goweb.local/` → `my-service` | Много HTTP-сервисов за одним балансировщиком, TLS |

Каждый следующий тип включает предыдущий: у NodePort есть ClusterIP, у LoadBalancer — NodePort.

## Команды

```bash
kubectl apply -f namespace.yaml -f pod.yaml -f cluster-ip.yaml
kubectl get svc,endpointslices -n lesson1-4
kubectl port-forward -n lesson1-4 service/my-service 8080:80
curl localhost:8080/service
kubectl delete namespace lesson1-4
```

## На что смотреть

- `kubectl get endpointslices -n lesson1-4`: в эндпоинтах сервиса должен быть IP пода. Пустой список — сервис не нашёл ни одного пода по `selector`.
- `port` — порт сервиса, `targetPort` — порт контейнера (числом или именем из `ports[].name`), `nodePort` — порт на ноде.
- Внутри кластера сервис доступен по DNS: из того же неймспейса — просто `my-service`, из другого — `my-service.lesson1-4`.
- `EXTERNAL-IP <pending>` у LoadBalancer в локальном кластере — нормально, пока не запущен `minikube tunnel` или MetalLB.

## Частые ошибки

| Симптом | Причина |
|---|---|
| Сервис есть, но `Endpoints: <none>` | `selector` сервиса не совпадает с метками пода. В исходной версии урока NodePort искал `app: goapp`, а у пода `app: goweb` |
| `connection refused` через сервис | `targetPort` не совпадает с `containerPort`, или приложение слушает `127.0.0.1` вместо `0.0.0.0` |
| `provided port is already allocated` | `nodePort` уже занят другим сервисом |
| `EXTERNAL-IP` вечно `<pending>` | В кластере нет реализации LoadBalancer (облачного контроллера или MetalLB) |
| Ingress создан, но `404` или нет адреса | Не установлен Ingress-контроллер или `ingressClassName` не совпадает с его классом |

> **Ловушка.** Проект ingress-nginx (именно он ставится `minikube addons enable ingress`) объявлен устаревшим: SIG Network анонсировала его вывод из поддержки в марте 2026 года. Сам API Ingress остаётся, но для новых кластеров смотрю на Gateway API (`HTTPRoute`) или другие контроллеры. ⚠️ не проверено: состояние аддона minikube на момент чтения.

`spec.loadBalancerIP` из исходного манифеста убрал: поле устарело с Kubernetes 1.24, а статический IP задаётся аннотациями конкретного облака.

## Источники
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
