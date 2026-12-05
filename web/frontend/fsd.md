# Feature-Sliced Design (FSD)

Методология организации кода фронтенда. Решает главную боль больших React-приложений:
спагетти, где всё импортирует всё, и непонятно, куда положить новый код.
Описываю по спецификации FSD 2.1 (в ней главное изменение — «pages first»: сначала держать код в странице,
выносить в `widgets`/`features`/`entities` только то, что реально переиспользуется).

Три уровня: **слои** → **слайсы** → **сегменты**.

## Слои (сверху вниз)

| Слой | Что лежит | Пример |
|---|---|---|
| `app` | Инициализация: провайдеры, роутер, глобальные стили | `QueryProvider`, `RouterProvider`, тема |
| ~~`processes`~~ | Устарел, не использовать. По спецификации его содержимое переносят в `features` и `app` | — |
| `pages` | Страницы целиком, собираются из виджетов и фич | `InvoicesPage`, `ProfilePage` |
| `widgets` | Крупные самостоятельные блоки UI | `Header`, `Sidebar`, `InvoiceTable` с фильтрами |
| `features` | Действия пользователя, приносящие ценность | `create-invoice`, `auth-by-keycloak`, `export-report` |
| `entities` | Бизнес-сущности: типы, карточки, запросы на чтение | `invoice`, `user`, `project` |
| `shared` | Инфраструктура без бизнеса: UI-кит, http-клиент, утилиты | `Button`, `apiClient`, `formatMoney` |

`app` и `shared` не делятся на слайсы — сразу сегменты, и сегменты внутри них могут импортировать друг друга свободно.
Все слои использовать не обязательно: почти в любом проекте есть `app`, `pages` и `shared`, остальные добавляю, когда появляется что выносить.

## Правило импортов

Модуль может импортировать **только из слоёв ниже себя**.

```text
app → pages → widgets → features → entities → shared
```

- `features/create-invoice` может импортировать `entities/invoice` и `shared/*`.
- `features/create-invoice` **не может** импортировать `widgets/*`, `pages/*` и **другую фичу** `features/delete-invoice`.
- Слайсы одного слоя друг друга не знают. Связывает их слой выше (виджет или страница).

Зачем: граф зависимостей становится деревом. Фичу можно удалить, переписать или перенести, и ничего не сломается в соседних фичах.

## Слайсы и сегменты

**Слайс** — папка с бизнес-смыслом внутри слоя (`entities/invoice`, `features/create-invoice`).
**Сегмент** — папка с техническим смыслом внутри слайса:

| Сегмент | Что внутри |
|---|---|
| `ui` | React-компоненты |
| `model` | Стейт, хуки, бизнес-логика, типы |
| `api` | Запросы к бэкенду, query keys |
| `lib` | Утилиты, нужные только этому слайсу |
| `config` | Константы, фича-флаги |

## Public API (`index.ts`)

У каждого слайса один вход — `index.ts`. Снаружи импортируют только его.

```ts
// src/entities/invoice/index.ts
export { InvoiceCard } from './ui/InvoiceCard';
export { invoiceQueries } from './api/invoice.queries';
export type { Invoice, InvoiceStatus } from './model/types';
```

```ts
import { invoiceQueries } from '@/entities/invoice';                  // ✅
import { invoiceQueries } from '@/entities/invoice/api/invoice.queries'; // ❌ лезем во внутренности
```

## Перекрёстные импорты сущностей: `@x`

Сущности иногда неизбежно ссылаются друг на друга (у счёта есть пользователь).
Для этого есть специальный явный public API для конкретного потребителя: `@x`.

```text
entities/user/
├── @x/
│   └── invoice.ts      # то, что user разрешает видеть сущности invoice
├── model/
└── index.ts
```

```ts
// src/entities/user/@x/invoice.ts
export type { User } from '../model/types';

// src/entities/invoice/model/types.ts
import type { User } from '@/entities/user/@x/invoice';

export interface Invoice {
  id: number;
  title: string;
  amount: string; // Decimal с бэкенда приходит строкой
  owner: User;
}
```

Это компромисс: связь видна явно и её легко найти. Злоупотреблять не стоит — часто лучше передать данные через слой выше.

## Пример дерева (домен «счета»)

```text
src/
├── app/
│   ├── providers/
│   │   ├── QueryProvider.tsx
│   │   └── RouterProvider.tsx
│   ├── styles/
│   └── main.tsx
├── pages/
│   └── invoices/
│       ├── ui/InvoicesPage.tsx
│       └── index.ts
├── widgets/
│   └── invoice-table/
│       ├── ui/InvoiceTable.tsx        # TanStack Table + Virtual
│       ├── model/columns.tsx
│       └── index.ts
├── features/
│   ├── create-invoice/
│   │   ├── api/use-create-invoice.ts  # useMutation
│   │   ├── ui/CreateInvoiceForm.tsx
│   │   └── index.ts
│   └── delete-invoice/
│       ├── api/use-delete-invoice.ts
│       ├── ui/DeleteInvoiceButton.tsx
│       └── index.ts
├── entities/
│   ├── invoice/
│   │   ├── api/invoice.queries.ts     # queryOptions + ключи
│   │   ├── model/types.ts
│   │   ├── ui/InvoiceCard.tsx
│   │   └── index.ts
│   └── user/
│       ├── @x/invoice.ts
│       ├── model/types.ts
│       └── index.ts
└── shared/
    ├── api/
    │   ├── base-client.ts
    │   ├── query-client.ts
    │   └── generated/                 # Orval, руками не править
    ├── ui/                            # Button, Input, Modal
    └── lib/                           # formatMoney, formatDate
```

Как TanStack Query раскладывается по этим слоям — в [tanstack-query-fsd.md](tanstack-query-fsd.md).

## Как заставить соблюдать правила

Договорённости без линтера живут до первого дедлайна.

- **[Steiger](https://github.com/feature-sliced/steiger)** — официальный линтер FSD: проверяет структуру,
  public API, запрещённые импорты.

  ```bash
  npx steiger ./src
  ```

- **eslint-plugin-boundaries** — правила импортов между слоями в обычном ESLint.
  В v6 появилось правило `boundaries/dependencies`, в v7 старое `boundaries/element-types` помечено устаревшим
  (проверил на eslint-plugin-boundaries 7.4 и ESLint 9: импорт фичи из фичи и из `widgets` даёт ошибку, импорт `entities` проходит):

  ```js
  // eslint.config.js
  import boundaries from 'eslint-plugin-boundaries';

  const layers = ['app', 'pages', 'widgets', 'features', 'entities', 'shared'];
  const below = (layer) => layers.slice(layers.indexOf(layer) + 1);

  export default [
    {
      files: ['src/**/*.{js,ts,tsx}'],
      plugins: { boundaries },
      settings: {
        'boundaries/elements': [
          { type: 'app', pattern: 'src/app' },                     // без слайсов
          ...layers.slice(1, -1).map((type) => ({ type, pattern: `src/${type}/*` })), // слайс = элемент
          { type: 'shared', pattern: 'src/shared' },               // без слайсов
        ],
      },
      rules: {
        'boundaries/dependencies': ['error', {
          default: 'disallow',
          policies: layers.map((type) => ({
            from: { element: { type } },
            allow: { to: { element: { types: below(type) } } },
          })),
        }],
      },
    },
  ];
  ```

  Импорты внутри одного слайса правило не трогает. Для алиаса `@/` нужен резолвер
  (`eslint-import-resolver-typescript` в `settings['import/resolver']`), иначе плагин не поймёт, куда ведёт импорт.

- Алиас `@/` в `tsconfig.json` (`"paths": { "@/*": ["src/*"] }`) — чтобы импорты читались как адреса в архитектуре.

## Частые ошибки

| Ошибка | Как правильно |
|---|---|
| Всё подряд складывается в `shared` («потом разберём») | В `shared` нет бизнес-слов. Есть `Invoice` в имени — это `entities` или выше |
| Фича импортирует другую фичу | Собрать их в виджете или на странице; общее опустить в `entities` |
| Каждая кнопка — отдельная фича | Фича — действие с бизнес-ценностью, а не любой компонент |
| Мутации в `entities` | Мутации — в `features` (одна фича часто трогает несколько сущностей) |
| Импорт мимо `index.ts` | Только через public API |
| `entities` разрастаются в «god-object» с UI под все страницы | UI под конкретную страницу живёт в `widgets`/`pages` |
| Сырые `fetch` в JSX | Запросы в сегменте `api`, компонент вызывает хук |

## Источники

- [feature-sliced.design](https://feature-sliced.design/)
- [Steiger](https://github.com/feature-sliced/steiger)
- [FSD — Layers](https://feature-sliced.design/docs/reference/layers)
- [Cross-imports и @x](https://feature-sliced.design/docs/reference/public-api)
- [eslint-plugin-boundaries — `dependencies`](https://www.jsboundaries.dev/docs/rules/dependencies/)
