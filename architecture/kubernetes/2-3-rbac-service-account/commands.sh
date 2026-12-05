#!/usr/bin/env bash
# Урок 2-3: RBAC — Role, RoleBinding, ClusterRole, ServiceAccount.
# Команды выполняю по одной.

# Опционально: локальный кластер (RBAC в minikube включён по умолчанию)
minikube start

kubectl apply -f namespace.yaml
kubectl apply -f role.yaml -f serviceaccount.yaml -f rolebinding.yaml -f clusterrole.yaml

# Проверка прав без входа под пользователем: --as подменяет субъекта (нужно право impersonate)
kubectl auth can-i list pods -n lesson2-3 --as=ivanov_aa                                  # yes
kubectl auth can-i delete pods -n lesson2-3 --as=ivanov_aa                                # no
kubectl auth can-i list pods -n default --as=ivanov_aa                                    # no: Role действует в одном неймспейсе
kubectl auth can-i list pods -n lesson2-3 --as=system:serviceaccount:lesson2-3:demo-sa    # yes
kubectl auth can-i list nodes --as=system:serviceaccount:lesson2-3:demo-sa                # yes: ClusterRole
kubectl auth can-i --list -n lesson2-3 --as=system:serviceaccount:lesson2-3:demo-sa       # все права субъекта

# Под ходит в API от имени ServiceAccount
kubectl apply -f pod-kubectl.yaml
kubectl logs -n lesson2-3 kubectl-client          # список подов неймспейса

# Короткоживущий токен ServiceAccount (например, для CI)
kubectl create token demo-sa -n lesson2-3 --duration=10m

# Кто есть кто
kubectl get roles,rolebindings -n lesson2-3
kubectl describe rolebinding -n lesson2-3 pod-reader-binding
kubectl auth whoami

# Уборка: ClusterRole и ClusterRoleBinding не в неймспейсе, удаляю отдельно
kubectl delete -f clusterrole.yaml
kubectl delete namespace lesson2-3
