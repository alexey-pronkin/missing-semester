#!/usr/bin/env bash
# Урок 1-4: Namespace, Pod и сервисы ClusterIP, NodePort, LoadBalancer, Ingress.
# Команды выполняю по одной.

# Опционально: локальный кластер
minikube start

kubectl apply -f namespace.yaml
kubectl apply -f pod.yaml
kubectl get pod -n lesson1-4 -o wide --show-labels    # -n — неймспейс

# Проброс порта прямо в под, без сервиса
kubectl port-forward -n lesson1-4 pod/static-web 8080:8080
curl localhost:8080/pod

# ClusterIP: доступен только изнутри кластера
kubectl apply -f cluster-ip.yaml
kubectl get svc,endpointslices -n lesson1-4
kubectl run -n lesson1-4 curl --rm -it --restart=Never --image=curlimages/curl -- \
  curl -s http://my-service/from-cluster          # DNS-имя сервиса внутри неймспейса
kubectl port-forward -n lesson1-4 service/my-service 8080:80

# NodePort: порт 30050 на каждой ноде
kubectl apply -f node-port.yaml
minikube service -n lesson1-4 nodeport-goapp-service --url   # в minikube нода в своей сети

# LoadBalancer: в облаке появится внешний IP; в minikube нужен туннель
kubectl apply -f load-balancer.yaml
minikube tunnel                                   # в отдельном терминале
kubectl get svc -n lesson1-4 my-balancer -w       # EXTERNAL-IP перестанет быть <pending>

# Ingress: нужен Ingress-контроллер
minikube addons enable ingress
kubectl apply -f ingress.yaml
kubectl get ingress -n lesson1-4
curl -H 'Host: goweb.local' http://$(minikube ip)/ingress

# Разное
kubectl get pod -n lesson1-4 static-web -o yaml   # манифест пода с полями status
kubectl exec -it -n lesson1-4 static-web -c web -- sh   # -c — контейнер в поде
kubectl logs -f -n kube-system etcd-minikube      # логи системного пода

# Уборка: удаление неймспейса удаляет всё внутри
kubectl delete namespace lesson1-4
