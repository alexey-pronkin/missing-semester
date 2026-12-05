#!/usr/bin/env bash
# Урок 1-3: Deployment — императивно и декларативно.
# Команды выполняю по одной. $POD — имя одного из подов (см. ниже)

# Опционально: локальный кластер и метрики для kubectl top
minikube start
minikube addons enable metrics-server
# не minikube: kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml

# Контексты (кластеры)
kubectl config get-contexts
kubectl config current-context
kubectl config use-context minikube

# Императивно: одна команда, без файла
kubectl create deployment first-deployment --image=mathinaction/lesson2:v0.2

# Декларативно: желаемое состояние в YAML
kubectl apply -f deployment.yaml
kubectl get deployments
kubectl get replicasets
kubectl get pods -o wide --show-labels
POD=$(kubectl get pods -l app=goapp -o name | head -n 1 | cut -d/ -f2)

# Подробности и события
kubectl describe deployment declarative-deployment
kubectl describe pod "$POD"

# Самовосстановление: удаляю под — ReplicaSet сразу создаёт новый
kubectl delete pod "$POD"
kubectl get pods -w

# Ресурсы (нужен metrics-server)
kubectl top pods
kubectl top pods -A

# Внутрь пода и обратно
kubectl exec -it "$POD" -- sh                     # в образе mathinaction/lesson2 shell есть; в distroless — нет
kubectl cp "$POD":/etc/hostname ./hostname.txt    # kubectl cp требует tar внутри контейнера
kubectl port-forward deployment/declarative-deployment 8080:8080
curl localhost:8080/k8s

# Уборка
kubectl delete -f deployment.yaml
kubectl delete deployment first-deployment
