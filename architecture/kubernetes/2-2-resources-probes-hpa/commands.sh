#!/usr/bin/env bash
# Урок 2-2: requests/limits, QoS, пробы, HPA.
# Команды выполняю по одной.

# Опционально: локальный кластер с metrics-server (нужен для kubectl top и HPA)
minikube start
minikube addons enable metrics-server

kubectl apply -f namespace.yaml

# Ресурсы и QoS
kubectl apply -f deployment.yaml
kubectl describe pod -n lesson2-2 -l app=goapp | grep -E 'QoS|Limits|Requests' -A2
kubectl get pod -n lesson2-2 -l app=goapp -o jsonpath='{.items[0].status.qosClass}'; echo   # Burstable
kubectl top pods -n lesson2-2
kubectl describe node | grep -A8 'Allocated resources'    # сколько requests уже занято на ноде

# Liveness: смотрю, как растёт RESTARTS
kubectl apply -f liveness-probe.yaml
kubectl get pod -n lesson2-2 liveness-http -w
kubectl describe pod -n lesson2-2 liveness-http           # Events: Liveness probe failed: HTTP probe failed with statuscode: 500

# Readiness: READY 1/1 → 0/1 через 30 секунд, рестартов нет
kubectl apply -f readiness-probe.yaml
kubectl get pod -n lesson2-2 readiness-exec -w

# Startup
kubectl apply -f startup-probe.yaml
kubectl describe pod -n lesson2-2 startup-http

# HPA
kubectl apply -f hpa.yaml
kubectl get hpa -n lesson2-2 -w                           # TARGETS: cpu: 1%/80%
# Нагрузка из другого терминала
kubectl run -n lesson2-2 load --rm -it --image=busybox:1.37 --restart=Never -- \
  /bin/sh -c 'while true; do wget -q -O- http://goapp/load >/dev/null; done'
kubectl describe hpa -n lesson2-2 goapp                   # события масштабирования

# Отладка живого пода
POD=$(kubectl get pods -n lesson2-2 -l app=goapp -o name | head -n 1 | cut -d/ -f2)
kubectl logs -f -n lesson2-2 "$POD"
kubectl get pod -n lesson2-2 "$POD" -o yaml

# Уборка
kubectl delete namespace lesson2-2
