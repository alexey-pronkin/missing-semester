# missing-semester

[![examples](https://github.com/alexey-pronkin/missing-semester/actions/workflows/examples.yml/badge.svg)](https://github.com/alexey-pronkin/missing-semester/actions/workflows/examples.yml)

Моя открытая база знаний по CS: то, чего не было в магистратуре, и то, что пришлось разбирать на работе.

Главный принцип: знание должно проверяться. Поэтому рядом с заметками лежит код, который запускается в CI,
а в разделе алгоритмов к тестам на корректность добавлены замеры производительности разных подходов к одной задаче.

> Часть заметок собрана из разговоров с LLM, а затем проверена: код запущен, факты сверены с документацией.
> То, что проверить не удалось, помечено `⚠️ не проверено`. Нашли ошибку — откройте issue или PR.
> Формат заметок описан в [CONTRIBUTING.md](CONTRIBUTING.md).

## Карта знаний

| Раздел | Что внутри |
|---|---|
| [algorithms](algorithms/README.md) | n-sum, скользящее окно, расстояния между строками, сортировки, бинарный поиск; тесты и бенчмарки |
| [python](python/README.md) | паттерны: singleton и альтернатива через DI |
| [sql](sql/README.md) | курс «Симулятор SQL», PostgreSQL: оконные функции, индексы и EXPLAIN, изоляция транзакций, JOIN и NULL |
| [web/backend](web/backend/README.md) | FastAPI, Django, DRF vs Ninja, DI, Content-Type, сессии, структура проекта, N+1, OpenAPI, Go (Huma) и Rust (Axum), Django polls |
| [web/frontend](web/frontend/README.md) | JavaScript, FSD, TanStack (Query, Table, Virtual), Orval, виртуализация списков |
| [security](security/README.md) | AppSec: IDOR, mass assignment, SSRF, JWT, OWASP API Top 10; курс про SDL и threat modeling |
| [architecture/auth](architecture/auth/README.md) | Keycloak, Kerberos и keytab, RBAC на Casbin (`auth_core`), схемы авторизации в браузере (SPA, BFF) |
| [architecture/llms](architecture/llms/README.md) | эмбеддинги, метрики, [RAG-вики](architecture/llms/rag-wiki/index.md) в стиле LLM Wiki с кейсом про финансовые документы для торгового бота |
| [architecture/docker](architecture/docker/README.md), [kubernetes](architecture/kubernetes/README.md) | контейнеры, лучшие практики, уроки k8s, Helm, отладка |
| [devops](devops/README.md) | GitHub Actions: устройство, composite actions, безопасность |
| [machine-learning](machine-learning/README.md) | вопросы с собеседований по ML/DL с проверкой на NumPy |
| [math](math/README.md) | задача про фрукты и эллиптические кривые, «сжатие» математических теорий |
| [golang](golang) | подмодуль с курсом по Go |

Примеры кода лежат в папках `examples/`. Каждый запускается одной командой из своего README, все вместе прогоняются в CI.
