# workflow

Учебные скрипты, которые вызывают учебные GitHub Actions из [.github](../.github). Разбор самих workflow и actions — в [заметке про GitHub Actions](../devops/github-actions.md).

## scripts/create_output.sh

Создаёт файл с результатом (`expr 1 + 1`, то есть `2`), а если файл уже есть, печатает его содержимое. Путь передаётся первым аргументом, по умолчанию `workflow/results/output.log` относительно текущей папки.

```bash
bash workflow/scripts/create_output.sh                    # Created: workflow/results/output.log
bash workflow/scripts/create_output.sh                    # File already exists: ... и содержимое
bash workflow/scripts/create_output.sh /tmp/demo/out.log  # свой путь, папки создаются сами
```

Кто его вызывает:

```text
.github/workflows/workflow-with-actions.yml   (workflow_dispatch)
└── .github/actions/create-output/action.yml  (composite action)
    └── workflow/scripts/create_output.sh     → output results-file
        └── actions/upload-artifact@v4        → артефакт output-log-file
```

Папку `workflow/results/` скрипт создаёт сам при запуске, в репозитории её нет. Если запускаю скрипт локально, удаляю её после себя.
