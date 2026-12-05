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
| [web/backend](web/backend/README.md) | FastAPI, Django, DRF vs Ninja, DI, Content-Type, сессии, структура проекта, N+1, OpenAPI, Go (Huma) и Rust (Axum) |
| [web/frontend](web/frontend/README.md) | FSD, TanStack (Query, Table, Virtual), Orval, виртуализация списков, вопросы по JS |
| [security/appsec](security/appsec/README.md) | IDOR, mass assignment, SSRF, ловушки JWT, чеклист аудита API |
| [architecture/auth](architecture/auth/README.md) | Keycloak, Kerberos и keytab, RBAC на Casbin (`auth_core`), паттерны авторизации в браузере (SPA, BFF) |
| [architecture/llms/rag-wiki](architecture/llms/rag-wiki/index.md) | RAG-вики в стиле LLM Wiki: парсинг, гибридный поиск, PageIndex, SGR, оценка; кейс — финансовые документы для торгового бота |
| [architecture/llms](architecture/llms) | эмбеддинги, метрики |
| [architecture/docker](architecture/docker), [Kubernetes](architecture/kubernetes/README.md) | контейнеры, k8s, Helm |
| [math](math/README.md) | задача про фрукты и эллиптические кривые, «сжатие» математических теорий |
| [sql](sql), [algorithms](algorithms), [golang](golang), [python](python), [machine-learning](machine-learning) | курсы и задачи |

Примеры кода в папках `examples/` запускаются и проверяются тестами: команды лежат в README каждого примера.
