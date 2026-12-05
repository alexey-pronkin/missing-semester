#!/usr/bin/env bash
# Урок 2-1: Helm — свой чарт test-chart и готовый чарт Grafana.
# Команды выполняю по одной.

# Опционально: локальный кластер
minikube start

# --- Свой чарт ---
# Каркас чарта (test-chart уже создан и переписан, команда для справки)
helm create test-chart

# Проверка без кластера
helm lint test-chart
helm template my-helm-release test-chart -n tst-namespace              # что будет применено
helm template my-dev-release test-chart -f test-chart/dev.yaml         # с dev-переопределениями

# Установка: values.yaml подключается автоматически, -f добавляет переопределения поверх
helm install my-helm-release test-chart -n tst-namespace --create-namespace
helm install my-dev-release test-chart -n dev-namespace -f test-chart/dev.yaml --create-namespace
helm list -A

# Обновление и откат
helm upgrade my-helm-release test-chart -n tst-namespace --set replicas=2
helm history my-helm-release -n tst-namespace
helm rollback my-helm-release 1 -n tst-namespace

# Пароль не из файла, а из переменной окружения
helm upgrade --install my-helm-release test-chart -n tst-namespace --set secret.password="$PASSWORD"

# Удаление релизов
helm uninstall my-helm-release -n tst-namespace
helm uninstall my-dev-release -n dev-namespace

# Упаковать чарт в архив test-chart-<version>.tgz (для публикации в репозиторий чартов)
helm package test-chart

# --- Grafana из публичного репозитория ---
helm repo add grafana https://grafana.github.io/helm-charts
helm repo update
helm show values grafana/grafana | less                 # какие параметры можно переопределить
helm install grafana grafana/grafana -n monitoring --create-namespace
kubectl get pods -n monitoring -w                       # ждём Running, выход — Ctrl+C

# Пароль администратора (логин admin)
kubectl get secret -n monitoring grafana -o jsonpath='{.data.admin-password}' | base64 --decode; echo

# Открыть http://localhost:3000
kubectl port-forward -n monitoring service/grafana 3000:80

helm uninstall grafana -n monitoring
