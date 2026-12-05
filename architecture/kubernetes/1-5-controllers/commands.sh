#!/usr/bin/env bash
# Урок 1-5: контроллеры — Deployment (rolling update, rollback), DaemonSet, Job, CronJob.
# Команды выполняю по одной. $POD — имя одного из подов (см. ниже)

# Опционально: локальный кластер
minikube start

kubectl apply -f namespace.yaml

# Deployment на 3 пода
kubectl apply -f deployment.yaml
kubectl get pods -n lesson1-5 -o wide
POD=$(kubectl get pods -n lesson1-5 -l app=goapp -o name | head -n 1 | cut -d/ -f2)
kubectl get deployments -n lesson1-5
kubectl describe deployment -n lesson1-5 goapp-deployment

# Масштабирование
kubectl scale deployment -n lesson1-5 goapp-deployment --replicas=5
kubectl get pods -n lesson1-5 -w

# Самовосстановление
kubectl delete pod -n lesson1-5 "$POD"

# Rolling update: любое изменение template создаёт новый ReplicaSet.
# Обычно меняют образ (kubectl set image deployment/goapp-deployment web=<образ:новый_тег>),
# здесь для демонстрации меняю переменную окружения
kubectl set env deployment/goapp-deployment -n lesson1-5 VERSION=2
kubectl get rs -n lesson1-5 -w                    # старый ReplicaSet уменьшается, новый растёт
kubectl rollout status deployment/goapp-deployment -n lesson1-5
kubectl rollout history deployment/goapp-deployment -n lesson1-5
kubectl rollout undo deployment/goapp-deployment -n lesson1-5      # откат на предыдущую ревизию
kubectl rollout restart deployment/goapp-deployment -n lesson1-5   # плавный перезапуск всех подов

# DaemonSet: подов столько же, сколько нод
kubectl apply -f daemonset.yaml
kubectl get daemonset,pods -n lesson1-5 -o wide

# Job
kubectl apply -f job-pi.yaml
kubectl wait --for=condition=complete job/pi -n lesson1-5 --timeout=180s
kubectl logs -n lesson1-5 job/pi

# CronJob
kubectl apply -f cronjob.yaml
kubectl get cronjob,jobs -n lesson1-5 -w
kubectl create job -n lesson1-5 --from=cronjob/hello hello-manual   # запустить вне расписания

# Уборка
kubectl delete -f deployment.yaml               # поды удаляются вместе с Deployment
kubectl delete namespace lesson1-5
