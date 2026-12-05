# Orval: TypeScript-клиент из OpenAPI

**Orval** — кодогенератор: берёт OpenAPI-спецификацию (`openapi.json`) бэкенда на FastAPI / Django Ninja / Huma / Utoipa
и генерирует TypeScript-код для работы с API.

Вместо ручного переписывания Pydantic-схем в TS-интерфейсы и десятков `useQuery` — одна команда.
Конфиг ниже проверил генерацией на Orval 8.51 (npm, декабрь 2026).

## Что генерирует

- **Типы.** Схемы, enum-ы, параметры. Поменялось поле на бэкенде → после генерации TS подсветит все места на фронте.
- **Готовые хуки TanStack Query.** `useGetInvoiceById`, `useCreateInvoice` с ключами кеша (`getGetInvoiceByIdQueryKey`).
  Также умеет клиенты для SWR, Vue Query, Angular, чистый fetch/axios.
- **Моки MSW** на Faker.js — фронт разрабатывается, пока бэкенд не готов (нужна только утверждённая схема).
- **Zod-схемы** — валидация ответов в рантайме и схемы для форм.

Качество сгенерированного кода зависит от качества схемы: имена хуков — из `operationId`, файлы — из тегов.
Как готовить схему на бэкенде: [OpenAPI: лучшие практики](../backend/07-openapi.md).

## Конфиг

```ts
// orval.config.ts
import { defineConfig } from 'orval';

export default defineConfig({
  api: {
    input: {
      target: 'http://localhost:8000/api/openapi.json',   // Django Ninja; FastAPI: /openapi.json
      // target: './openapi.json',                         // или файл из репозитория (лучше для CI)
    },
    output: {
      mode: 'tags-split',                                  // папка на каждый тег: invoices/, users/
      target: 'src/shared/api/generated',
      schemas: 'src/shared/api/generated/model',
      client: 'react-query',
      httpClient: 'axios',                                 // с Orval 8 по умолчанию fetch
      mock: true,                                          // *.msw.ts с хендлерами MSW
      clean: true,                                         // чистить папку перед генерацией
      prettier: true,
      override: {
        mutator: {
          path: 'src/shared/api/mutator.ts',               // свой axios с авторизацией
          name: 'customInstance',
        },
        query: {
          useSuspenseQuery: true,                          // + useXxxSuspense для GET
          signal: true,                                    // отмена запросов
        },
      },
    },
  },
  apiZod: {
    input: { target: './openapi.json' },
    output: {
      mode: 'tags-split',
      client: 'zod',
      target: 'src/shared/api/generated/zod',
      fileExtension: '.zod.ts',
    },
  },
});
```

> **Ловушка.** `override.query.useQuery: true` не «включает хуки», а заставляет генерировать `useQuery`
> **для всех операций**, включая POST: `useCreateInvoice` становится запросом, а не мутацией (проверил на Orval 8.51).
> Для GET хуки `useQuery` генерируются и без этого флага.

Что ещё поменялось в Orval 8: пакет стал ESM-only (нужен Node.js 22.18+), задержка моков по умолчанию `false`,
zod-схемы называются в PascalCase (`CreateInvoiceBody`), спецификация всегда валидируется строже;
убраны `override.coerceTypes` (→ `override.zod.coerce`), `override.useNativeEnums` (→ `enumGenerationType: 'enum'`),
`input.validation`. Версию Query Orval определяет по `package.json`;
если не смог — пишет предупреждение и генерирует под v4, тогда помогает `override.query.version: 5`.

## Mutator: свой http-клиент

Через него проходят все сгенерированные запросы — здесь авторизация, baseURL, обработка ошибок.

```ts
// src/shared/api/mutator.ts
import type { AxiosError, AxiosRequestConfig } from 'axios';
import { apiClient } from './base-client';   // с Bearer-интерсептором или withCredentials

export const customInstance = <T>(config: AxiosRequestConfig, options?: AxiosRequestConfig): Promise<T> =>
  apiClient({ ...config, ...options }).then(({ data }) => data);

// типы, которые Orval подставит в хуки
export type ErrorType<E> = AxiosError<E>;
export type BodyType<B> = B;
```

Настройка `apiClient` под Bearer или cookie — в [tanstack-query-fsd.md](tanstack-query-fsd.md#авторизация-и-http-клиент).

## Скрипты

```json
{
  "scripts": {
    "gen:api": "orval",
    "gen:api:check": "orval && git diff --exit-code src/shared/api/generated"
  }
}
```

`gen:api:check` в CI ловит ситуацию «бэкенд поменял контракт, а фронт не перегенерировали».

## Как это ложится в FSD

Сгенерированное живёт в `shared/api/generated` и **руками не правится**. В `entities` и `features` его оборачивают.

```ts
// src/entities/invoice/api/invoice.queries.ts
import { queryOptions } from '@tanstack/react-query';
import {
  getInvoiceById,
  getGetInvoiceByIdQueryKey,
} from '@/shared/api/generated/invoices/invoices';

export const invoiceQueries = {
  detail: (id: number) =>
    queryOptions({
      queryKey: getGetInvoiceByIdQueryKey(id),
      queryFn: ({ signal }) => getInvoiceById(id, undefined, signal), // (id, options мутатора, signal)
    }),
};
```

```ts
// src/features/create-invoice/api/use-create-invoice.ts
import { useQueryClient } from '@tanstack/react-query';
import { useCreateInvoice as useCreateInvoiceGenerated } from '@/shared/api/generated/invoices/invoices';

export const useCreateInvoice = () => {
  const queryClient = useQueryClient();
  return useCreateInvoiceGenerated({
    mutation: {
      onSuccess: () => queryClient.invalidateQueries({ queryKey: ['/api/invoices'] }),
    },
  });
};
```

Ключи Orval по умолчанию строятся из URL: список — `['/api/invoices', params]`, карточка — `['/api/invoices/42']`.
Поэтому `['/api/invoices']` инвалидирует все списки, но **не** карточки: путь карточки — другая строка.
Сгенерированный код можно использовать и напрямую в виджете — обёртка нужна там, где добавляется бизнес-логика
(инвалидация, тосты, маппинг).

## Моки (MSW)

```ts
// src/mocks/browser.ts
import { setupWorker } from 'msw/browser';
import { getInvoicesMock } from '@/shared/api/generated/invoices/invoices.msw';

export const worker = setupWorker(...getInvoicesMock());
// в main.tsx: if (import.meta.env.DEV) await worker.start();
```

## Аналоги

| Инструмент | Подход | Когда |
|---|---|---|
| **Orval** | Типы + хуки + моки + zod | Хотите максимум готового кода под TanStack Query |
| **@hey-api/openapi-ts** | Типы, SDK, плагины для TanStack Query, Zod и др. | Чистый код, быстрая генерация, гибкие плагины |
| **openapi-typescript + openapi-fetch** | Только типы + маленькая типизированная обёртка над `fetch` | Минимум сгенерированного кода, всё остальное своё |
| RTK Query codegen | Эндпоинты для RTK Query | Проект на Redux Toolkit |

### openapi-typescript + openapi-fetch

```bash
npx openapi-typescript http://localhost:8000/api/openapi.json -o src/shared/api/schema.d.ts
```

```ts
import createClient from 'openapi-fetch';
import type { paths } from './schema';

const client = createClient<paths>({ baseUrl: '/api', credentials: 'include' });

const { data, error } = await client.GET('/invoices/{invoice_id}', {
  params: { path: { invoice_id: 42 } },   // имя и тип параметра проверяются компилятором
});
```

Есть `openapi-react-query` — тонкая обёртка над этим клиентом для TanStack Query.

### @hey-api/openapi-ts

```ts
// openapi-ts.config.ts
import { defineConfig } from '@hey-api/openapi-ts';

export default defineConfig({
  input: './openapi.json',
  output: 'src/shared/api/generated',
  plugins: ['@hey-api/client-fetch', '@tanstack/react-query', 'zod'],
});
```

## Источники

- [orval.dev](https://orval.dev/)
- [Orval — Upgrading to v8](https://orval.dev/docs/versions/v8/)
- [Orval releases](https://github.com/orval-labs/orval/releases)
- [Hey API](https://heyapi.dev/)
- [openapi-typescript](https://openapi-ts.dev/)
