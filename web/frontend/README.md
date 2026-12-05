# Frontend

Заметки по фронтенду: архитектура, работа с API, производительность.

| Заметка | О чём |
|---|---|
| [javascript/questions.md](javascript/questions.md) | Вопросы по JS: типы, замыкания, this, event loop, промисы |
| [fsd.md](fsd.md) | Feature-Sliced Design: слои, слайсы, правило импортов |
| [tanstack.md](tanstack.md) | Экосистема TanStack и аналоги |
| [tanstack-query-fsd.md](tanstack-query-fsd.md) | Где жить TanStack Query в FSD: shared / entities / features |
| [orval-openapi-codegen.md](orval-openapi-codegen.md) | Генерация TS-типов и хуков из OpenAPI (Orval, openapi-ts) |
| [virtualization.md](virtualization.md) | Виртуализация длинных списков и таблиц |

Примеры:

- [examples/virtualization](examples/virtualization) — расчёт окна виртуализации на чистом TS, тесты `node --test`.
- [javascript/examples/js_core](javascript/examples/js_core) — event loop, замыкания, TDZ, `this`, `==`, промисы, тесты `node --test`.

Связанное:

- [OpenAPI: лучшие практики на бэкенде](../backend/07-openapi.md)
- [Паттерны авторизации в браузере (SPA JWT, BFF, ...)](../../architecture/auth/browser-auth-patterns.md)
