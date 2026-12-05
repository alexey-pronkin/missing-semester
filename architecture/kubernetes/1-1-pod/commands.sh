#!/usr/bin/env bash
# Урок 1-1: собрать образ и запустить его в Docker и в Kubernetes как Pod.
# Команды выполняю по одной, а не скриптом целиком.

# Опционально: локальный кластер
minikube start

# Сборка и проверка в Docker
docker build -t glhf:0.1 .
docker run --rm glhf:0.1                       # GLHF

# Загрузить локальный образ в minikube (для OrbStack, Docker Desktop и kind не нужно)
minikube image load glhf:0.1
# kind: kind load docker-image glhf:0.1

# Запуск Pod
kubectl apply -f pod.yaml
kubectl get pods -w                            # ждём статус Completed, выход — Ctrl+C
kubectl logs glhf                              # GLHF
kubectl describe pod glhf                      # события: Scheduled, Pulled, Created, Started

# Императивный вариант без YAML
kubectl run glhf-run --image=glhf:0.1 --image-pull-policy=IfNotPresent --restart=Never
kubectl logs glhf-run

# Уборка
kubectl delete pod glhf glhf-run
