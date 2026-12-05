# Короткий алиас k и автодополнение для него. Добавить в ~/.bashrc
alias k=kubectl
source <(kubectl completion bash)
complete -o default -F __start_kubectl k

# Для zsh (~/.zshrc):
# alias k=kubectl
# source <(kubectl completion zsh)
