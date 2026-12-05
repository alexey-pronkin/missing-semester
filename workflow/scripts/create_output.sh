#!/usr/bin/env bash
# Создаёт файл с результатом, а если он уже есть, печатает его содержимое.
# Использование: create_output.sh [путь]   (по умолчанию workflow/results/output.log)
set -euo pipefail

out="${1:-workflow/results/output.log}"

if [[ -f "$out" ]]; then
  echo "File already exists: $out"
  cat "$out"
else
  mkdir -p "$(dirname "$out")"
  expr 1 + 1 > "$out"
  echo "Created: $out"
fi
