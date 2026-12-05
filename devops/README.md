# DevOps

Заметки про CI/CD и инфраструктуру. Docker и Kubernetes лежат в [architecture](../architecture/kubernetes/README.md).

| Тема | О чём |
|---|---|
| [GitHub Actions](github-actions.md) | анатомия workflow, composite/JavaScript/Docker actions, reusable workflows, артефакты и кэш, секреты и OIDC, безопасность |

Рабочие файлы, на которые ссылается заметка:

| Файл | Что показывает |
|---|---|
| [examples.yml](../.github/workflows/examples.yml) | CI репозитория: matrix, `include`, `working-directory`, кэш Rust |
| [learn-github-actions.yml](../.github/workflows/learn-github-actions.yml) | минимальный workflow: checkout, setup-node, `run` |
| [workflow-with-actions.yml](../.github/workflows/workflow-with-actions.yml) | локальный composite action, outputs, upload/download artifact, `needs` |
| [create-output/action.yml](../.github/actions/create-output/action.yml) | composite action со входом, выходом и вызовом [скрипта](../workflow/README.md) |
