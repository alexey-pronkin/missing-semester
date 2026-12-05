# Алиасы и функции для отладки. Подключить: source aliases.sh (bash или zsh)

alias k="kubectl"
alias kg="kubectl get"
alias kd="kubectl describe"
alias kgp="kubectl get pods"
alias kdp="kubectl describe pod"
alias kl="kubectl logs"
alias kpf="kubectl port-forward"
alias kgd="kubectl get deployment"
alias kgrs="kubectl get rs"
alias kgss="kubectl get statefulset"
alias kgsvc="kubectl get service"
alias kgi="kubectl get ingress"
alias kgcm="kubectl get configmap"
alias kgs="kubectl get secrets"
alias kgn="kubectl get nodes"
alias kgrq="kubectl get resourcequota"
alias kge="kubectl get events --sort-by=.lastTimestamp"

# CRD конкретных инструментов: работают, только если они установлены в кластере
alias kgnp="kubectl get networkpolicies.crd.projectcalico.org"
alias kgns="kubectl get networksets.crd.projectcalico.org"
alias kgvs="kubectl get virtualservices.networking.istio.io"
alias kdvs="kubectl describe virtualservices.networking.istio.io"

# Войти в под, перебирая доступные shell: kex <pod> [namespace]
kex() {
    kubectl exec -it "$1" ${2:+-n "$2"} -- sh -c 'clear; (bash || ash || sh)'
}

# То же для sidecar istio-proxy
kexi() {
    kubectl exec -it "$1" -c istio-proxy ${2:+-n "$2"} -- sh -c 'clear; (bash || ash || sh)'
}

# Сохранить логи пода (текущие и предыдущего контейнера) в файлы: klf <pod> [namespace]
klf() {
    kubectl logs "$1" ${2:+-n "$2"} --all-containers > "./$1.log"
    kubectl logs "$1" ${2:+-n "$2"} --all-containers --previous > "./$1-previous.log" 2>/dev/null
}
