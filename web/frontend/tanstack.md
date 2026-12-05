# TanStack: экосистема и аналоги

TanStack — набор библиотек Таннера Линсли (Tanner Linsley) для сложных задач веб-приложений:
серверное состояние, таблицы, роутинг, формы, виртуализация.
Актуальные мажорные версии на декабрь 2026 (npm): Query v5, Router v1, Virtual v3, Table v9. Примеры ниже — для Query v5.

## Философия

- **Headless.** Библиотека даёт логику и состояние через хуки, а разметку и стили вы пишете сами
  (Tailwind, CSS Modules, свой UI-кит). Нет «чужого дизайна», с которым придётся воевать.
- **Ядро на TypeScript + тонкие адаптеры.** `@tanstack/query-core` + `@tanstack/react-query`,
  `@tanstack/vue-query`, Solid, Svelte, Angular. Логика одна, фреймворки разные.
- **Строгая типизация.** Типы выводятся из `queryFn`, колонок таблицы, путей роутера.

## Состав

| Библиотека | Задача |
|---|---|
| **Query** (бывший React Query) | Серверное состояние: запросы, кеш, фоновое обновление, мутации |
| **Table** | Движок таблиц: сортировка, фильтры, группировка, пагинация, закрепление колонок |
| **Router** | Типобезопасный роутер: проверка path и search params в TS, loaders, предзагрузка |
| **Start** | Фуллстек-фреймворк на Router (SSR, server functions), конкурент Next.js |
| **Form** | Формы с типизацией вложенных полей, асинхронной валидацией (Zod/Valibot), точечным ререндером |
| **Virtual** | Виртуализация списков, гридов, таблиц ([virtualization.md](virtualization.md)) |
| **Store** | Маленькое реактивное хранилище (на нём работают Form и Table v9) |
| **DB** | Клиентская реактивная БД: коллекции (в том числе `queryCollectionOptions` поверх Query), live-запросы, оптимистичные изменения |

## Как работает TanStack Query

### Серверное состояние ≠ клиентское

Данные с сервера — это **кеш чужих данных**: они устаревают, их меняют другие люди, их надо перезапрашивать.
Хранить их в Redux или `useState` значит руками писать кеш, дедупликацию, гонки запросов и состояния загрузки.
Query делает это сам. Для клиентского состояния (открыта ли модалка, тема) Query не нужен.

### Ключ запроса

```ts
useQuery({
  queryKey: ['invoices', 'list', { status: 'paid' }],  // адрес в кеше
  queryFn: () => api.get('/invoices', { params: { status: 'paid' } }).then(r => r.data),
});
```

- Ключ — массив, сравнивается **по значению** (порядок полей в объекте не важен).
- Изменились параметры → новый ключ → новый запрос.
- Ключи иерархичны: `invalidateQueries({ queryKey: ['invoices'] })` затронет все вложенные.

### Жизненный цикл: `staleTime` и `gcTime`

| Параметр | По умолчанию | Смысл |
|---|---|---|
| `staleTime` | `0` | Сколько данные считаются **свежими**. Свежие не перезапрашиваются |
| `gcTime` (до v5 — `cacheTime`) | 5 минут | Сколько хранить в кеше данные, на которые **никто не подписан** |

```text
fetch → fresh ──staleTime──► stale ──(нет подписчиков)──gcTime──► удалено из кеша
```

Stale-данные показываются сразу, а в фоне идёт перезапрос (stale-while-revalidate).
По умолчанию фоновый перезапрос stale-данных запускается при монтировании компонента, фокусе окна и восстановлении сети
(`refetchOnMount`, `refetchOnWindowFocus`, `refetchOnReconnect`), а упавший запрос повторяется 3 раза с экспоненциальной задержкой (`retry: 3`).

Типовая настройка: `staleTime: 30_000` для справочников и списков, чтобы не спамить бэкенд при каждом переключении вкладок.

### Дедупликация

Шапка и таблица на одной странице запросили `['invoices', 'list', {status: 'paid'}]` одновременно — уйдёт **один** HTTP-запрос, ответ получат оба.

### Мутации и инвалидация

```ts
const queryClient = useQueryClient();

const createInvoice = useMutation({
  mutationFn: (body: InvoiceCreateIn) => api.post('/invoices', body),
  onSuccess: () => queryClient.invalidateQueries({ queryKey: ['invoices', 'list'] }),
});
```

`invalidateQueries` помечает данные как stale и перезапрашивает активные. Таблица обновится сама.

### Оптимистичное обновление (набросок)

```ts
useMutation({
  mutationFn: (id: number) => api.patch(`/invoices/${id}`, { status: 'paid' }),
  onMutate: async (id) => {
    const key = ['invoices', 'list'];
    await queryClient.cancelQueries({ queryKey: key });            // не дать старому ответу перетереть
    const previous = queryClient.getQueryData<Invoice[]>(key);
    queryClient.setQueryData<Invoice[]>(key, (old = []) =>
      old.map(i => (i.id === id ? { ...i, status: 'paid' } : i)),
    );
    return { previous };                                            // контекст для отката
  },
  onError: (_err, _id, ctx) => queryClient.setQueryData(['invoices', 'list'], ctx?.previous),
  onSettled: () => queryClient.invalidateQueries({ queryKey: ['invoices'] }), // сверка с сервером
});
```

Есть и упрощённый вариант: рендерить `mutation.variables` как «ожидающую» строку, не трогая кеш.

### Ещё полезное

- `useInfiniteQuery` — бесконечная подгрузка страниц.
- `useSuspenseQuery` — работа с React Suspense (с v5; `data` всегда определена, `enabled` не поддерживается).
- `queryOptions` — типизированное описание запроса для `useQuery`, `prefetchQuery`, `setQueryData` (с v5).
- `prefetchQuery` / `ensureQueryData` — загрузить заранее (в loader роутера, при наведении).
- `select` — преобразовать данные для компонента без лишних ререндеров.
- React Query Devtools — видно все ключи, статусы и данные кеша.

## Аналоги

| Задача | TanStack | Аналог | Честная разница |
|---|---|---|---|
| Серверное состояние | Query | **RTK Query** | Логично, если Redux Toolkit уже в проекте: кеш в Redux-сторе, теги для инвалидации, кодогенерация из OpenAPI. Без Redux тащить его ради запросов незачем |
| | | **SWR** (Vercel) | Проще и меньше по размеру, хорош для чтения. Мутации, инвалидация по префиксу ключа, devtools и infinite-сценарии у Query богаче |
| Таблицы | Table | **AG Grid** | Готовый грид с дизайном, редактированием, Excel-экспортом, огромными объёмами. Часть функций только в платной Enterprise-версии. Кастомизировать внешний вид сложнее |
| | | **MUI DataGrid** | Готовый компонент в стиле Material. Быстрый старт, если уже на MUI; продвинутые функции в платных Pro/Premium |
| | | **Ant Design Table** | Удобно в экосистеме antd, но привязано к её дизайну |
| Роутинг | Router | **React Router v7** | Самый распространённый, есть framework-режим (наследник Remix). Типизация search params слабее, чем у TanStack Router |
| Формы | Form | **React Hook Form** | Стандарт де-факто: огромное комьюнити, простой API, отличная производительность. TanStack Form сильнее в типизации глубоко вложенных полей и не привязан к React |
| | | Formik | Устарел, медленнее на больших формах |
| Виртуализация | Virtual | **react-virtuoso** | Готовые компоненты: разная высота строк, чаты (скролл снизу), группы — «из коробки», меньше ручной работы |
| | | **react-window** | Минимализм и скорость; исторически лучше всего с фиксированной высотой строк (v2 умеет и переменную, `rowHeight` функцией) |

## Что брать в типичный React + Python API стек

- **TanStack Query** — все запросы к бэкенду.
- **TanStack Table** + **Virtual** — реестры и админки.
- **React Hook Form** (или TanStack Form) + **Zod** — формы.
- Типы и хуки — из OpenAPI через [Orval](orval-openapi-codegen.md).
- Redux не нужен для серверных данных; для сложного клиентского стейта — Zustand или Redux Toolkit.

Как это разложить по слоям: [tanstack-query-fsd.md](tanstack-query-fsd.md).

## Источники

- [tanstack.com](https://tanstack.com/)
- [TanStack Query — Important Defaults](https://tanstack.com/query/latest/docs/framework/react/guides/important-defaults)
- [TanStack Query — Optimistic Updates](https://tanstack.com/query/latest/docs/framework/react/guides/optimistic-updates)
- [TanStack Query — Migrating to v5](https://tanstack.com/query/latest/docs/framework/react/guides/migrating-to-v5)
- [TanStack Query — Suspense](https://tanstack.com/query/latest/docs/framework/react/guides/suspense)
