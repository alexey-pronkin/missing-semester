#!/usr/bin/env bash
# Урок 1-6: Secret и ConfigMap — через переменные окружения и через файлы.
# Команды выполняю по одной.

# Опционально: локальный кластер
minikube start

kubectl apply -f namespace.yaml
kubectl apply -f secrets.yaml -f configmap.yaml

# Секрет хранится в base64 — это кодировка, а не шифрование
kubectl get secret -n lesson1-6 first-secret -o yaml
kubectl get secret -n lesson1-6 first-secret -o jsonpath='{.data.password}' | base64 --decode; echo

# То же императивно (без YAML в git)
kubectl create secret generic second-secret -n lesson1-6 --from-literal=password='S3cr3t!'
kubectl create configmap second-config -n lesson1-6 --from-literal=LOG_LEVEL=debug

# Вариант 1: переменные окружения
kubectl apply -f deployment-env.yaml
kubectl exec -n lesson1-6 deploy/goapp-deployment -- env | grep -E 'SECRET_PASSWORD|LOG_LEVEL'

# Вариант 2: файлы в томе (тот же Deployment, манифест заменяется)
kubectl apply -f deployment-volume.yaml
kubectl exec -n lesson1-6 deploy/goapp-deployment -- ls -l /etc/secrets /etc/goapp
kubectl exec -n lesson1-6 deploy/goapp-deployment -- cat /etc/secrets/password

# Изменение секрета: файлы в томе обновятся сами (через ~1 минуту), env — только после рестарта
kubectl create secret generic first-secret -n lesson1-6 --from-literal=password=NewPassword \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl rollout restart deployment/goapp-deployment -n lesson1-6

# Уборка
kubectl delete namespace lesson1-6
